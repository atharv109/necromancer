#!/usr/bin/env python3
"""Necromancer probe.

Measures each candidate package's status on Python 3.13 by running its own
original tests inside a throwaway Docker container (python:3.13-slim).

SECURITY (binding):
  - The host never downloads, builds, or imports a candidate package. All
    package code is fetched, built and run INSIDE a per-package container:
    uid 1000, 2 GB RAM, 1 CPU, HOME redirected to /tmp, and the only host
    filesystem exposure is that package's own empty work folder (all staging
    stays in the container's /tmp).
  - Ancient sdists run arbitrary setup.py code at install time; that is exactly
    why this never touches the host.

Run from the Windows host:
    python probe\\probe.py

Writes one JSON line per candidate to probe/results.jsonl and full per-package
container output to probe/logs/<name>.log.
"""

import concurrent.futures
import json
import re
import subprocess
import sys
import threading
from pathlib import Path

IMAGE = "python:3.13-slim"
TIMEOUT_S = 180          # per-package container budget
MAX_CONTAINERS = 4       # at most 4 containers at a time

PROBE_DIR = Path(__file__).resolve().parent
WORK_DIR = PROBE_DIR / "work"
LOG_DIR = PROBE_DIR / "logs"
RESULTS = PROBE_DIR / "results.jsonl"

# In-container pipeline. __PKG__ is substituted per package.
# Exit codes: 30 = download failure, 31 = pytest installer failure,
#             32 = package install failure; otherwise the container exits with
#             pytest's own exit code.
CONTAINER_SCRIPT = r"""
set -u
mkdir -p /tmp/stage/dl /tmp/stage/src
cd /tmp/stage
echo "===STAGE=download==="
pip download __PKG__ --no-deps --no-binary :all: -d dl > dl.log 2>&1 \
  || { echo "===DLFAIL==="; tail -n 20 dl.log; exit 30; }
echo "===SDIST-EXTRACT==="
python - <<'PYEOF'
import glob, os, tarfile, zipfile
files = sorted(glob.glob('dl/*'))
assert files, 'no sdist downloaded'
f = files[0]
print('===SDIST===' + os.path.basename(f))
if f.endswith('.zip'):
    zipfile.ZipFile(f).extractall('src')
else:
    tarfile.open(f).extractall('src', filter='data')
PYEOF
sd=$(find src -mindepth 1 -maxdepth 1 -type d | head -n1)
[ -n "$sd" ] || { echo "===INSTALLFAIL==="; echo "no sdist root dir found"; exit 32; }
echo "===STAGE=install-pytest==="
pip install --user pytest > pytest-install.log 2>&1 \
  || { echo "===PYTESTFAIL==="; tail -n 20 pytest-install.log; exit 31; }
echo "===STAGE=install-pkg==="
pip install --user "$sd" > pkg-install.log 2>&1 \
  || { echo "===INSTALLFAIL==="; tail -n 40 pkg-install.log; exit 32; }
echo "===STAGE=pytest==="
cd "$sd"
python -m pytest -q -x --color=no
echo "===DONE==="
"""

_SDIST_RE = re.compile(r"===SDIST===(.+)")
_FAIL_LINE_RE = re.compile(
    r"(ModuleNotFoundError|ImportError|AttributeError|SyntaxError)")
_SUMMARY_RE = re.compile(r"=+\s+.*\s+in\s+[\d.]+s\s*=+\s*$")

_write_lock = threading.Lock()


def _append_result(row: dict) -> None:
    with _write_lock:
        with RESULTS.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def _run_container(name: str, workdir: Path) -> tuple[int, str]:
    """Run one package probe; returns (exit_code, combined_output)."""
    cname = "necro-probe-" + re.sub(r"[^a-z0-9]", "-", name.lower())[:40]
    script = CONTAINER_SCRIPT.replace("__PKG__", name)
    winpath = str(workdir).replace("\\", "/")
    cmd = [
        "docker", "run", "--rm", "--name", cname,
        "--memory", "2g", "--cpus", "1",
        "--user", "1000", "-e", "HOME=/tmp",
        "-v", f"{winpath}:/work",
        "-w", "/work",
        IMAGE, "sh", "-c", script,
    ]
    try:
        proc = subprocess.run(
            cmd, capture_output=True, text=True,
            errors="replace", timeout=TIMEOUT_S,
        )
        return proc.returncode, (proc.stdout or "") + (proc.stderr or "")
    except subprocess.TimeoutExpired as exc:
        # Killing the docker CLI does not always reap the container on Windows;
        # force it so --rm cleanup happens.
        subprocess.run(["docker", "kill", cname], capture_output=True)
        out = ""
        for chunk in (exc.stdout, exc.stderr):
            if chunk:
                out += chunk.decode(errors="replace") if isinstance(chunk, bytes) else chunk
        return 124, out + "\n===TIMEOUT==="


def parse(name: str, code: int, out: str) -> dict:
    sdist = _SDIST_RE.search(out)
    version = ""
    if sdist:
        stem = re.sub(r"\.(tar\.gz|tgz|tar\.bz2|zip)$", "", sdist.group(1).strip())
        m = re.search(r"-(\d[0-9A-Za-z.+_]*)$", stem)
        version = m.group(1) if m else stem

    passed = failed = errors = 0
    no_tests = bool(re.search(r"^\s*no tests ran", out, re.M))
    for line in out.splitlines():
        if _SUMMARY_RE.search(line):
            for kind, rx in (("p", r"(\d+) passed"),
                             ("f", r"(\d+) failed"),
                             ("e", r"(\d+) errors?")):
                m = re.search(rx, line)
                if m:
                    if kind == "p": passed = int(m.group(1))
                    elif kind == "f": failed = int(m.group(1))
                    else: errors = int(m.group(1))

    first_error = ""
    for line in out.splitlines():
        if _FAIL_LINE_RE.search(line):
            first_error = line.strip()[:300]
            break

    stage_fail = re.search(r"===(DLFAIL|PYTESTFAIL|INSTALLFAIL)===", out)
    stage = stage_fail.group(1) if stage_fail else None
    install_ok = stage != "INSTALLFAIL" and "===TIMEOUT===" not in out

    row = {
        "name": name,
        "version": version,
        "has_tests": (not no_tests) and (passed + failed + errors) > 0,
        "install_ok": bool(install_ok),
        "passed": passed,
        "failed": failed,
        "errors": errors,
        "first_error": first_error,
    }
    row["category"] = categorize(row, stage, out)
    return row


def categorize(row: dict, stage: str | None, out: str) -> str:
    """Heuristic:
       fixable       = removed-stdlib / dead-dependency source breakage
       env           = compiler / network / services needed, or source unavailable
       already_works / no_tests = literal"""
    if stage == "DLFAIL":
        return "env"          # source not obtainable at all
    if stage == "PYTESTFAIL":
        return "env"
    if stage == "INSTALLFAIL":
        # A removed stdlib module imported by setup.py / packaging glue is the
        # classic one-line source fix; other install failures (missing C
        # compiler, ancient packaging stack, dead setup deps that won't build)
        # are environmental.
        if _FAIL_LINE_RE.search(row["first_error"]):
            return "fixable"
        return "env"
    if "===TIMEOUT===" in out:
        return "env"
    if not row["has_tests"]:
        return "no_tests"
    if row["failed"] == 0 and row["errors"] == 0 and row["passed"] > 0:
        return "already_works"
    # Tests ran and failed. Missing-module errors at test time are typically a
    # dead/renamed dependency or a removed stdlib call site -> fixable; other
    # source-level failures are still the probe's "fixable" bucket.
    return "fixable"


def main():
    names = [ln.strip() for ln in (PROBE_DIR / "candidates.txt").read_text(
        encoding="utf-8").splitlines()
        if ln.strip() and not ln.strip().startswith("#")]
    WORK_DIR.mkdir(exist_ok=True)
    LOG_DIR.mkdir(exist_ok=True)
    if RESULTS.exists():
        RESULTS.unlink()

    print(f"probing {len(names)} candidates: {MAX_CONTAINERS} containers, "
          f"{TIMEOUT_S}s budget each", file=sys.stderr)

    def probe(name: str) -> dict:
        workdir = WORK_DIR / re.sub(r"[^A-Za-z0-9._-]", "_", name)
        workdir.mkdir(parents=True, exist_ok=True)
        code, out = _run_container(name, workdir)
        (LOG_DIR / f"{name}.log").write_text(out, encoding="utf-8", errors="replace")
        row = parse(name, code, out)
        row["exit_code"] = code
        _append_result(row)
        print(f"[done] {name:<22} {row['category']:<13} "
              f"p={row['passed']} f={row['failed']} e={row['errors']} "
              f"{row['first_error'][:80]}", file=sys.stderr)
        return row

    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_CONTAINERS) as ex:
        rows = list(ex.map(probe, names))

    order = {"fixable": 0, "env": 1, "already_works": 2, "no_tests": 3}
    rows.sort(key=lambda r: (order.get(r["category"], 9), r["name"]))
    hdr = (f"{'name':<22} {'version':<12} {'category':<14} {'inst':<5} "
           f"{'tests':<5} {'P':>4} {'F':>4} {'E':>4}  first_error")
    print("\n" + hdr)
    print("-" * len(hdr))
    for r in rows:
        print(f"{r['name']:<22} {r['version'][:12]:<12} {r['category']:<14} "
              f"{str(r['install_ok']):<5} {str(r['has_tests']):<5} "
              f"{r['passed']:>4} {r['failed']:>4} {r['errors']:>4}  "
              f"{r['first_error'][:100]}")

    fixable = [r for r in rows if r["category"] == "fixable"]
    print("\n=== recommendation: day-one revive targets ===")
    for r in fixable[:3]:
        print(f"- {r['name']} {r['version']}: "
              f"P={r['passed']} F={r['failed']} E={r['errors']} | "
              f"{r['first_error'][:120]}")


if __name__ == "__main__":
    main()
