"""Docker sandbox: sdist extraction + test runs inside throwaway containers.

Settings re-use probe.py's: python:3.13-slim, uid 1000, --memory 2g --cpus 1,
HOME=/tmp, only the run's own work folder mounted. Package code is downloaded,
built and run exclusively inside containers; the host only reads/edits files.
"""

import re
import subprocess
from pathlib import Path

IMAGE = "python:3.13-slim"
PYTEST_IMAGE = "necro-base:3.13"
GIT_IMAGE = "necro-git:3.13"
TWOTO3_IMAGE = "python:3.12-slim"
MEM = "2g"
CPUS = "1"
HOME = "/tmp"
TEST_TIMEOUT_S = 300


class SandboxError(RuntimeError):
    pass


SETUP_SCRIPT = """
set -u
mkdir -p /tmp/dl
python - <<'PYEOF'
# pip download would execute setup.py (build backend) -- pathtools cannot even
# be pip-downloaded on 3.13. Fetch the raw sdist file from the PyPI JSON API
# instead: no build hooks run, so the broken setup.py arrives intact for the
# rule loop to fix.
import json, os, sys, urllib.request
try:
    pkg = "__PKG__"
    info = json.load(urllib.request.urlopen("https://pypi.org/pypi/" + pkg + "/json", timeout=60))
    version = info["info"]["version"]
    url = next(u["url"] for u in info["urls"] if u["packagetype"] == "sdist")
    dest = "/tmp/dl/" + url.rsplit("/", 1)[-1]
    urllib.request.urlretrieve(url, dest)
    print("===SDIST===" + os.path.basename(dest))
    print("===VERSION===" + version)
except Exception as exc:
    print("===DLFAIL===", repr(exc))
    sys.exit(30)
PYEOF
python - <<'PYEOF'
if True:
    import glob, os, tarfile, zipfile
    files = sorted(glob.glob('/tmp/dl/*'))
    assert files, 'no sdist downloaded'
    f = files[0]
    print('===SDIST===' + os.path.basename(f))
    if f.endswith('.zip'):
        zipfile.ZipFile(f).extractall('/work/src')
    else:
        tarfile.open(f).extractall('/work/src', filter='data')
PYEOF
"""

TEST_SCRIPT = r"""
set -u
sd=$(find /work/src -mindepth 1 -maxdepth 1 -type d | head -n1)
[ -n "$sd" ] || { echo "===NO_SDIST==="; exit 33; }
__TEST_DEPS_INSTALL__
pip install --user "$sd" > /tmp/pkg-install.log 2>&1 || { echo "===INSTALLFAIL==="; tail -n 40 /tmp/pkg-install.log; exit 32; }
cd "$sd"
python -m pytest -q --color=no -rfE > /tmp/pt1.log 2>&1
py=$?
if [ "$py" -ne 0 ] && grep -q "import file mismatch" /tmp/pt1.log; then
  # Same test module found twice (source tree + installed package): retry once
  # with importlib import mode. Changes test discovery only, never the tests.
  python -m pytest -q --color=no -rfE --import-mode=importlib
  py=$?
  echo "===PYTEST_FLAGS===--import-mode=importlib"
else
  cat /tmp/pt1.log
fi
echo "===RUNNER===pytest"
if [ "$py" -eq 5 ]; then
  # pytest collected nothing: run the author's own tests via unittest.
  # discover prints results on stderr; "Ran N tests" tells how many ran.
  rm -f /tmp/ut1.log /tmp/ut2.log
  python -m unittest discover -s . -t . -p "test*.py" > /dev/null 2> /tmp/ut1.log
  ran1=$(grep -o "^Ran [0-9]*" /tmp/ut1.log | head -1)
  if [ -n "$ran1" ] && [ "$ran1" != "Ran 0" ]; then
    cat /tmp/ut1.log
    echo "===PTN==test*.py"
    echo "===RUNNER===unittest"
  else
    python -m unittest discover -s . -t . -p "*test*.py" > /dev/null 2> /tmp/ut2.log
    ran2=$(grep -o "^Ran [0-9]*" /tmp/ut2.log | head -1)
    if [ -n "$ran2" ] && [ "$ran2" != "Ran 0" ]; then
      cat /tmp/ut1.log
      cat /tmp/ut2.log
      echo "===PTN==*test*.py"
      echo "===RUNNER===unittest"
    else
      cat /tmp/ut1.log 2>/dev/null
      cat /tmp/ut2.log 2>/dev/null
      echo "===UTEMPTY=="
    fi
  fi
fi
echo ===DONE===
"""


def _run(args, timeout_s, name):
    try:
        proc = subprocess.run(args, capture_output=True, text=True,
                              errors="replace", timeout=timeout_s)
        return proc.returncode, (proc.stdout or "") + (proc.stderr or "")
    except subprocess.TimeoutExpired as exc:
        # Killing the CLI may not reap the container on Windows; force it
        # (--rm then also removes the container).
        subprocess.run(["docker", "kill", name], capture_output=True)
        out = ""
        for chunk in (exc.stdout, exc.stderr):
            if chunk:
                out += chunk.decode(errors="replace") if isinstance(chunk, bytes) else chunk
        return 124, out + "\n===TIMEOUT==="


def _container_cmd(image, work, name, script):
    winpath = str(work).replace("\\", "/")
    return [
        "docker", "run", "--rm", "--name", name,
        "--memory", MEM, "--cpus", CPUS,
        "--user", "1000", "-e", f"HOME={HOME}",
        "-v", f"{winpath}:/work",
        "-w", "/work",
        image, "sh", "-c", script,
    ]


def _build_image_if_missing(image_name, build_input):
    probe = subprocess.run(["docker", "image", "inspect", image_name],
                           capture_output=True)
    if probe.returncode == 0:
        return
    proc = subprocess.run(["docker", "build", "--tag", image_name, "-"],
                          input=build_input, text=True, capture_output=True)
    if proc.returncode != 0:
        raise SandboxError(f"image {image_name} build failed:\n{proc.stderr[-1500:]}")


def ensure_base_image():
    """One-time prep: pytest base image + git image + 2to3 image."""
    base_line = "FROM python:3.13-slim"
    pip_line = "RUN pip install --no-cache-dir pytest"
    _build_image_if_missing(PYTEST_IMAGE, base_line + " \n" + pip_line)
    apt_line = "RUN apt-get update && apt-get install -y --no-install-recommends git"
    _build_image_if_missing(GIT_IMAGE, base_line + " \n" + apt_line)
    probe = subprocess.run(["docker", "image", "inspect", TWOTO3_IMAGE],
                           capture_output=True)
    if probe.returncode != 0:
        proc = subprocess.run(["docker", "pull", TWOTO3_IMAGE], capture_output=True)
        if proc.returncode != 0:
            raise SandboxError(f"2to3 image pull failed:\n{proc.stderr[-800:]}")
def extract_sdist(pkg, work, name):
    """Download + unpack the latest sdist into work/src; returns version str."""
    script = SETUP_SCRIPT.replace("__PKG__", pkg)
    code, out = _run(_container_cmd(IMAGE, work, name, script), TEST_TIMEOUT_S, name)
    for line in out.splitlines():
        if line.startswith("===VERSION==="):
            return line.removeprefix("===VERSION===").strip()
        if line.startswith("===SDIST==="):
            stem = _strip_archive_ext(line.removeprefix("===SDIST===").strip())
            mm = re.search(r"-(\d[0-9A-Za-z.+_]*)$", stem)
            return mm.group(1) if mm else stem
    raise SandboxError(f"sdist extraction failed (exit {code}):\n{out[-1200:]}")


# A PyPI distribution name (optionally carrying an extras group and/or a PEP 440
# version specifier) requested as a TEST-ENVIRONMENT dependency by a rule. The
# requested requirement is interpolated into the in-container pip command, so it
# is validated against this closed, conservative grammar before it can reach the
# shell -- exactly as 2to3 fixer names are (see _FIXER_NAME_RE) -- so no
# requirement string can smuggle in a flag or a shell metacharacter. The grammar
# admits only: a leading distribution name (letters, digits, `.`, `_`, `-`), an
# optional `[extra,extra]` extras group, and an optional version specifier built
# from the PEP 440 operators and version tokens. Anything else is rejected.
_TEST_DEP_RE = re.compile(
    r"^[A-Za-z0-9][A-Za-z0-9._-]*"          # distribution name
    r"(?:\[[A-Za-z0-9._,\s-]+\])?"           # optional extras group
    r"(?:\s*(?:==|!=|~=|>=|<=|>|<|===)\s*[A-Za-z0-9._*+!-]+"
    r"(?:\s*,\s*(?:==|!=|~=|>=|<=|>|<|===)\s*[A-Za-z0-9._*+!-]+)*)?$"
)


def run_tests(work, name, timeout_s=TEST_TIMEOUT_S, test_dependencies=None):
    """Install the (possibly rule-patched) sdist and run its pytest suite.

    ``test_dependencies`` is an optional iterable of PyPI distribution
    requirements to install into the TEST ENVIRONMENT ONLY before the package
    itself is installed -- the channel r010 uses to satisfy a test-file import
    without editing the frozen test suite or the package's `install_requires`.
    Each requirement is validated against ``_TEST_DEP_RE`` and rejected (loudly)
    if it is not a plain distribution name + optional extras + optional PEP 440
    version specifier, so no requirement can smuggle a flag or shell
    metacharacter into the in-container pip command. The install runs inside the
    throwaway test container (never on the host), consistent with every other
    install this module performs.

    Returns (exit_code, combined_output)."""
    deps = list(test_dependencies or [])
    bad = [d for d in deps if not _TEST_DEP_RE.match(str(d).strip())]
    if bad:
        raise SandboxError(f"invalid test-environment dependency requirement(s): {bad!r}")
    if deps:
        quoted = " ".join('"%s"' % str(d).strip() for d in deps)
        install_line = (
            'pip install --user %s > /tmp/test-deps-install.log 2>&1 '
            '|| { echo "===TESTDEPFAIL==="; tail -n 40 /tmp/test-deps-install.log; exit 34; }'
            % quoted)
    else:
        install_line = ""
    script = TEST_SCRIPT.replace("__TEST_DEPS_INSTALL__", install_line)
    return _run(_container_cmd(PYTEST_IMAGE, work, name, script),
                timeout_s, name)


def _strip_archive_ext(fname):
    for ext in (".tar.gz", ".tgz", ".tar.bz2", ".zip"):
        if fname.endswith(ext):
            return fname[: -len(ext)]
    return fname


LS_REMOTE_SCRIPT = r"""
set -u
git ls-remote REPOURL 2>/dev/null || true
"""

# One level down, like an unpacked sdist: TEST_SCRIPT and the runner take the
# first directory under /work/src as the package root (flat would pick .git).
GIT_CHECKOUT = "repo"

CLONE_SCRIPT = r"""
set -u
git clone --depth 1 --branch REF REPOURL /work/src_git/__CHECKOUT__ 2>&1 || { echo "===CLONEFAIL==="; exit 40; }
echo ===CLONED===
"""

TWOTO3_SCRIPT = r"""
set -u
find /work -name '*.py' -print0 | xargs -0 -r python -m lib2to3 -w -n --no-diffs
echo ===TWOTO3_DONE===
"""


def list_remote_refs(image, work, name, repo_url):
    """ls-remote inside the container; returns list of full ref names."""
    script = LS_REMOTE_SCRIPT.replace("REPOURL", repo_url)
    code, out = _run(_container_cmd(image, work, name, script), TEST_TIMEOUT_S, name)
    refs = []
    for line in out.splitlines():
        parts = line.split()
        if len(parts) == 2 and "/" in parts[1] and not line.lower().startswith(("warning", "note")):
            refs.append(parts[1])
    return refs


def clone_tagged_source(image, work, name, repo_url, ref):
    """Clone the exact ref inside the container. Raises on failure."""
    script = (CLONE_SCRIPT.replace("REF", ref).replace("REPOURL", repo_url)
              .replace("__CHECKOUT__", GIT_CHECKOUT))
    code, out = _run(_container_cmd(image, work, name, script), TEST_TIMEOUT_S, name)
    if "===CLONED===" not in out:
        raise SandboxError(f"git clone of {repo_url}@{ref} failed (exit {code}):\n{out[-800:]}")


VERIFY_SCRIPT = r"""
set -u
rm -rf /work/vrepo /work/cand
git clone -q --no-checkout REPOURL /work/vrepo || { echo "===NOMATCH==="; exit 41; }
python - <<'PYEOF'
import io, os, re, shutil, subprocess, sys, tarfile

REPO = "/work/vrepo"
CAND = "/work/cand"
BEFORE = "__BEFORE__"


def is_test_rel(rel):
    parts = rel.replace(os.sep, "/").split("/")
    if parts[0] in ("tests", "test"):
        return True
    fn = parts[-1]
    return fn.startswith("test_") or fn.endswith("_test.py") or fn == "conftest.py"


def is_pkg_artifact(rel):
    rel = rel.replace(os.sep, "/")
    return rel == "PKG-INFO" or ".egg-info/" in rel


def read_bytes(path):
    # CRLF -> LF: py2-era repos often commit CRLF while sdist packaging
    # normalizes to LF; identity of CONTENT is what the check guarantees.
    with open(path, "rb") as fh:
        return fh.read().replace(b"\r\n", b"\n")


# prefer the staged pristine copy (rules may have patched /work/src)
PRISTINE = "/work/pristine_src" if (os.path.isdir("/work/pristine_src") and os.listdir("/work/pristine_src")) else "/work/src"
sdist_root = None
for d in sorted(os.listdir(PRISTINE)):
    p = os.path.join(PRISTINE, d)
    if os.path.isdir(p):
        sdist_root = p
        break
if not sdist_root:
    print("===NOMATCH===")
    sys.exit(42)
sdist_files = {}
for root, dirs, files in os.walk(sdist_root):
    dirs[:] = [d for d in dirs if d != ".git" and not d.endswith(".egg-info")
               and d not in ("build", "dist", "__pycache__", ".pytest_cache", ".cache")]
    for f in files:
        full = os.path.join(root, f)
        rel = os.path.relpath(full, sdist_root).replace(os.sep, "/")
        if is_pkg_artifact(rel) or is_test_rel(rel):
            continue
        sdist_files[rel] = read_bytes(full)
if not sdist_files:
    print("===NOMATCH===")
    sys.exit(42)


def cfg_semantic_equal(sdist_cfg, repo_cfg):
    # setup.cfg: compare parsed INI sections, dropping the auto-stamped
    # [egg_info] section setuptools appends when building the sdist.
    import configparser

    def load(b):
        cp = configparser.ConfigParser()
        cp.read_string(b.decode("utf-8", "replace"))
        return {s: {k: cp.get(s, k, raw=True) for k in cp[s]} for s in cp.sections()}

    try:
        s, r = load(sdist_cfg), load(repo_cfg)
    except Exception:
        return False
    return {k: v for k, v in s.items() if k != "egg_info"} == r


def tree_of(sha):
    shutil.rmtree(CAND, ignore_errors=True)
    os.makedirs(CAND)
    tar = subprocess.run(["git", "-C", REPO, "archive", sha], capture_output=True)
    if tar.returncode != 0:
        return None
    tarfile.open(fileobj=io.BytesIO(tar.stdout)).extractall(CAND)
    out = {}
    for root, dirs, files in os.walk(CAND):
        for f in files:
            full = os.path.join(root, f)
            rel = os.path.relpath(full, CAND).replace(os.sep, "/")
            out[rel] = read_bytes(full)
    return out


shas = subprocess.run(
    ["git", "-C", REPO, "rev-list", "-n", "300", "--all", "--before=" + BEFORE],
    capture_output=True, text=True).stdout.split()
shas = [s for s in shas if len(s) == 40]
for sha in shas[:60]:
    tree = tree_of(sha)
    if tree is None:
        continue
    ok = True
    for rel, data in sdist_files.items():
        repo_bytes = tree.get(rel)
        if repo_bytes == data:
            continue
        if rel == "setup.cfg" and repo_bytes and cfg_semantic_equal(data, repo_bytes):
            continue  # sdist setup.cfg is configparser-rewritten + egg_info stamped
        ok = False
        break
    if ok:
        # swap /work/src to the verified commit tree
        shutil.rmtree("/work/sdist_orig", ignore_errors=True)
        shutil.move(sdist_root, "/work/sdist_orig")
        target = "/work/src/" + os.path.basename(sdist_root).replace("-patched", "") + "-v" + sha[:8]
        shutil.copytree(CAND, target)
        shutil.rmtree(CAND, ignore_errors=True)
        print("===FOUND===" + sha)
        sys.exit(0)
print("===NOMATCH===")
sys.exit(43)
PYEOF
"""


def verify_sdist_commit(image, work, name, repo_url, before_iso):
    """Find the newest commit <= before_iso whose non-test files match the
    sdist byte for byte (modulo CRLF->LF line-ending normalization); on
    match, swap work/src to that commit's tree.

    Returns the verified commit sha; raises SandboxError when no commit matches."""
    script = VERIFY_SCRIPT.replace("REPOURL", repo_url).replace("__BEFORE__", before_iso)
    last_err = None
    for attempt in (1, 2):  # one retry: transient OneDrive locks can fail the clone
        code, out = _run(_container_cmd(image, work, name, script),
                         5 * TEST_TIMEOUT_S, name)
        for line in out.splitlines():
            if line.startswith("===FOUND==="):
                return line.removeprefix("===FOUND===").strip()
        last_err = f"no commit matching the sdist (exit {code}): " + out[-600:]
        if "CLONEFAIL" in out or code == 41:  # clone flake -> retry, not a real miss
            continue
        break
    raise SandboxError(last_err or "no commit matching the sdist")


def run_2to3_over(src_dir, name):
    """Run the stock 2to3 (python:3.12-slim) over the whole tree, in-container."""
    code, out = _run(_container_cmd(TWOTO3_IMAGE, src_dir, name, TWOTO3_SCRIPT),
                     TEST_TIMEOUT_S, name)
    if "===TWOTO3_DONE===" not in out:
        raise SandboxError(f"2to3 run failed (exit {code}):\n{out[-800:]}")


# 2to3 fixer names are a fixed closed set of short identifier tokens; reject
# anything else before it can reach the shell command so no fixer name can
# smuggle in flags or shell metacharacters.
_FIXER_NAME_RE = re.compile(r"^[a-z0-9_]+$")

TWOTO3_FIXERS_SCRIPT = r"""
set -u
find /work -name '*.py' -print0 | xargs -0 -r python -m lib2to3 -w -n --no-diffs FIXERFLAGS
echo ===TWOTO3_DONE===
"""


def run_2to3_fixers(src_dir, fixers, name):
    """Run 2to3 restricted to an explicit fixer subset, in-container.

    Invokes ``python -m lib2to3 -w -n --no-diffs`` with ``-f <fixer>`` repeated
    for each requested fixer and nothing else -- a restricted variant of
    ``run_2to3_over`` that only enables the named fixers. Runs in a
    python:3.12-slim container under the standard sandbox limits (uid 1000,
    --memory 2g --cpus 1, HOME=/tmp, only ``src_dir`` mounted); the host never
    runs the converter. Raises SandboxError if the container cannot run."""
    fixers = list(fixers)
    if not fixers:
        raise SandboxError("run_2to3_fixers requires at least one fixer")
    bad = [f for f in fixers if not _FIXER_NAME_RE.match(f)]
    if bad:
        raise SandboxError(f"invalid 2to3 fixer name(s): {bad!r}")
    fixer_flags = " ".join(f"-f {fixer}" for fixer in fixers)
    script = TWOTO3_FIXERS_SCRIPT.replace("FIXERFLAGS", fixer_flags)
    code, out = _run(_container_cmd(TWOTO3_IMAGE, src_dir, name, script),
                     TEST_TIMEOUT_S, name)
    if "===TWOTO3_DONE===" not in out:
        raise SandboxError(f"2to3 fixer run failed (exit {code}):\n{out[-800:]}")


PYPI_JSON_SCRIPT = r"""
python - <<'PYEOF'
import json, sys, urllib.request
try:
    info = json.load(urllib.request.urlopen("https://pypi.org/pypi/__PKG__/json", timeout=60))
except Exception as exc:
    print("===PYPIFAIL===", repr(exc))
    sys.exit(50)
print("===PYPIJSON===")
print(json.dumps(info))
PYEOF
"""


def fetch_pypi_json(work, name, pkg):
    """PyPI metadata via the sandbox container (host may reset the connection)."""
    import json as _json
    script = PYPI_JSON_SCRIPT.replace("__PKG__", pkg)
    code, out = _run(_container_cmd(IMAGE, work, name, script), TEST_TIMEOUT_S, name)
    if code != 0 or "===PYPIJSON===" not in out:
        raise SandboxError(f"PyPI metadata fetch failed (exit {code}): " + out[-600:])
    body = out.split("===PYPIJSON===", 1)[1]
    return _json.loads(body.strip())


IMPORT_PROBE_SCRIPT = r"""
set -u
sd=$(find /work/src -mindepth 1 -maxdepth 1 -type d | head -n1)
[ -n "$sd" ] || { echo "===NO_SDIST==="; exit 33; }
pip install --user "$sd" > /tmp/imp-install.log 2>&1 || { echo "===IMPORTERR==="; tail -n 5 /tmp/imp-install.log; exit 0; }
cd "$sd"
python - <<'PYEOF'
import importlib, sys
try:
    importlib.import_module("__MODULE__")
    print("===IMPORTOK===")
except Exception as exc:
    print("===IMPORTERR===" + type(exc).__name__ + ": " + str(exc))
PYEOF
echo ===DONE===
"""


def import_probe_error(work, name, module_name):
    """Return the first import-time error text for ``module_name`` on 3.13, or ''.

    Installs the (possibly rule-patched) sdist in a ``python:3.13-slim``
    container under the standard hardening and imports the top-level module.
    Returns the ``TypeName: message`` of the first import error, or an empty
    string when the module imports cleanly. The host never runs the code.
    This is the import-driven error source c001's ``apply_rules`` callback uses
    to drive the existing source rules when there is no test suite.
    """
    mod = module_name if module_name.isidentifier() else (
        re.sub(r"[^A-Za-z0-9_]", "", module_name.split("-")[0].split("_")[0]) or module_name)
    script = IMPORT_PROBE_SCRIPT.replace("__MODULE__", mod)
    code, out = _run(_container_cmd(IMAGE, work, name, script), TEST_TIMEOUT_S, name)
    for line in out.splitlines():
        if line.startswith("===IMPORTERR==="):
            return line.removeprefix("===IMPORTERR===").strip()
    return ""