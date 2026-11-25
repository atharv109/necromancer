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
pip install --user "$sd" > /tmp/pkg-install.log 2>&1 \
  || { echo "===INSTALLFAIL==="; tail -n 40 /tmp/pkg-install.log; exit 32; }
cd "$sd"
python -m pytest -q --color=no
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


def run_tests(work, name, timeout_s=TEST_TIMEOUT_S):
    """Install the (possibly rule-patched) sdist and run its pytest suite.

    Returns (exit_code, combined_output)."""
    return _run(_container_cmd(PYTEST_IMAGE, work, name, TEST_SCRIPT),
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

CLONE_SCRIPT = r"""
set -u
git clone --depth 1 --branch REF REPOURL /work/src_git 2>&1 || { echo "===CLONEFAIL==="; exit 40; }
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
    script = CLONE_SCRIPT.replace("REF", ref).replace("REPOURL", repo_url)
    code, out = _run(_container_cmd(image, work, name, script), TEST_TIMEOUT_S, name)
    if "===CLONED===" not in out:
        raise SandboxError(f"git clone of {repo_url}@{ref} failed (exit {code}):" + NLCHAR + out[-800:])


def run_2to3_over(src_dir, name):
    """Run the stock 2to3 (python:3.12-slim) over the whole tree, in-container."""
    code, out = _run(_container_cmd(TWOTO3_IMAGE, src_dir, name, TWOTO3_SCRIPT),
                     TEST_TIMEOUT_S, name)
    if "===TWOTO3_DONE===" not in out:
        raise SandboxError(f"2to3 run failed (exit {code}):" + NLCHAR + out[-800:])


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