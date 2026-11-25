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


def ensure_base_image():
    """One-time pytest-preinstalled base image (necro-base:3.13)."""
    probe = subprocess.run(["docker", "image", "inspect", PYTEST_IMAGE],
                           capture_output=True)
    if probe.returncode == 0:
        return
    dockerfile = "FROM python:3.13-slim\nRUN pip install --no-cache-dir pytest\n"
    proc = subprocess.run(
        ["docker", "build", "--tag", PYTEST_IMAGE, "-"],
        input=dockerfile, text=True, capture_output=True)
    if proc.returncode != 0:
        raise SandboxError(f"base image build failed:\n{proc.stderr[-1500:]}")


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
