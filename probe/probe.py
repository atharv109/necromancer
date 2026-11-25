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
  - Ancient sdists run arbitrary setup.py code at install time; that is
    exactly why this never touches the host. (Note: `pip download` itself
    executes setup.py via the build backend, so download failures ARE build
    failures and classified accordingly.)

Run from the Windows host:
    python probe\\probe.py                 # full container run -> results.jsonl
    python probe\\probe.py --from-logs     # re-parse saved logs -> results.jsonl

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
#             pytest's own exit code (0=pass, 1=failures, 2=collection error,
#             4=usage error, 5=no tests collected).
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
_SKIP_LINE_RE = re.compile(
    r"^(ImportError while importing test module|Hint:)")
_WRAPPED_IMPORT_RE = re.compile(r"ImportError while importing test module")
# Errors whose fix lives in the sdist's own source/build files.
_DEAD_API_RE = re.compile(
    r"No module named 'imp'|No module named 'flask\.ext|invalid mode: 'U'"
    r"|Invalid version:|requires the 2to3 tool|use_2to3")
# Errors that need a beefier build environment (compilers etc.).
_TOOLCHAIN_RE = re.compile(
    r"Rust compiler|can't find (Rust|C) compiler|Microsoft Visual C"
    r"|gcc |Failed building wheel|getting requirements to build wheel")
# A failing import that names a module still installable from PyPI.
_MISSING_MOD_RE = re.compile(
    r"No module named '(\w[\w.]*)'|ImportError: '(\w+)' package is required")
_FRAME_RE = re.compile(r"^(\S+\.py):\d+: in <module>")
_COLLECT_ERR_RE = re.compile(r"ERROR collecting (\S+)")
_TESTISH_FILE_RE = re.compile(
    r"(^|/)(tests?/|functional_tests/|[^/]*_test\.py$|test_[^/]*\.py$)")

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

    # pytest -q prints its summary without '===' decorations ("1 error in 0.3s",
    # "191 passed, 2 skipped, 1 warning in 1.5s"); last metric line wins.
    passed = failed = errors = 0
    for s in out.splitlines():
        if re.search(r"\bin\s+\d+(?:\.\d+)?s\b", s) and \
                re.search(r"\d+\s+(?:passed|failed|errors?)\b", s):
            for m in re.finditer(r"(\d+)\s+(passed|failed|errors?)\b", s):
                v, k = int(m.group(1)), m.group(2)
                if k == "passed": passed = v
                elif k == "failed": failed = v
                else: errors = v

    no_tests = "no tests ran" in out or code == 5
    has_tests = (not no_tests) and (passed + failed + errors) > 0

    # First genuine error line, skipping pytest's import-module wrapper lines.
    first_error = ""
    first_error_idx = -1
    lines = out.splitlines()
    for i, line in enumerate(lines):
        if _FAIL_LINE_RE.search(line) and not _SKIP_LINE_RE.match(line.strip()):
            first_error = line.strip()[:300]
            first_error_idx = i
            break

    # Which file imports the thing that failed? The last "path.py:NN: in
    # <module>" frame before the error line tells test-file vs package-source;
    # for collection errors pytest instead prints "ERROR collecting <path>".
    owner_file = ""
    if first_error_idx >= 0:
        for i in range(max(0, first_error_idx - 1), -1, -1):
            m = _FRAME_RE.match(lines[i])
            if m:
                owner_file = m.group(1)
                break
    if not owner_file:
        cm = _COLLECT_ERR_RE.search(out)
        if cm:
            owner_file = cm.group(1)

    stage_m = re.search(r"===(DLFAIL|PYTESTFAIL|INSTALLFAIL)===", out)
    stage = stage_m.group(1) if stage_m else None
    timed_out = "===TIMEOUT===" in out
    usage_err = "unrecognized arguments" in out
    install_ok = stage is None and not timed_out

    row = {
        "name": name,
        "version": version,
        "has_tests": has_tests,
        "install_ok": install_ok,
        "passed": passed,
        "failed": failed,
        "errors": errors,
        "first_error": first_error,
        "exit_code": code,
        "owner_file": owner_file,
        "category": None,
        "policy_blocker": False,
        "blocker": "",
    }
    row.update(categorize(row, stage, timed_out, usage_err, no_tests, lines, first_error_idx))
    return row


def categorize(row, stage, timed_out, usage_err, no_tests, lines, err_idx):
    """Data-driven classification:
       fixable  = the fix lives in the sdist's own source/build files
                  (removed stdlib module, dead dependency API, py2-only
                  source syntax, stale behavioral code)
       env      = fix is environment provisioning (compiler, installable
                  dependencies, test-extra plugins) or no source exists
       already_works / no_tests = literal
       A test-file-owned break (syntax or dead import inside the package's
       own tests) sets policy_blocker: the migration policy forbids editing
       tests, so such packages are excluded from revive recommendations."""
    out_text = "\n".join(lines)
    owner_is_test = bool(row["owner_file"]) and \
        bool(_TESTISH_FILE_RE.search(row["owner_file"]))

    if stage == "DLFAIL" or stage in ("INSTALLFAIL", "PYTESTFAIL"):
        if _DEAD_API_RE.search(out_text):
            return {"category": "fixable",
                    "blocker": "setup/build scripts use a removed API "
                               "(fix in sdist source)"}
        if _TOOLCHAIN_RE.search(out_text):
            return {"category": "env",
                    "blocker": "needs compiler/toolchain not in the image"}
        return {"category": "env", "blocker": "build failed for other reason"}

    if timed_out:
        return {"category": "env", "blocker": "timeout in container"}

    if usage_err:
        return {"category": "env",
                "blocker": "pytest config (inifile) demands extra plugins "
                           "(e.g. pytest-cov); install test extras"}

    if not row["has_tests"]:
        return {"category": "no_tests"}

    if row["failed"] == 0 and row["errors"] == 0 and row["passed"] > 0:
        return {"category": "already_works"}

    # Tests ran but something failed or a collection error surfaced.
    root = row["first_error"]

    if _DEAD_API_RE.search(root):
        r = {"category": "fixable",
             "blocker": "removed/dead API - fix in package source"}
        if owner_is_test:
            r["policy_blocker"] = True
            r["blocker"] += "; breakage is inside a test file (policy forbids test edits)"
        return r

    miss = _MISSING_MOD_RE.search(root) or _MISSING_MOD_RE.search(out_text)
    if miss:
        mod = miss.group(1) or miss.group(2)
        if re.search(r"SyntaxError", root):
            r = {"category": "env", "blocker": "py2-era syntax"}
        else:
            r = {"category": "env",
                 "blocker": f"missing dependency '{mod}' (install in env)"}
        # A test file importing an installable dep is still provisionable in
        # the environment without touching tests - not policy-blocked.
        if re.search(r"No module named 'flask\.ext", mod):
            r = {"category": "fixable",
                 "blocker": "dead API in package source"}
        return r

    syntax = re.search(r"SyntaxError", out_text)
    if syntax:
        if owner_is_test:
            return {"category": "env", "policy_blocker": True,
                    "blocker": "py2-era syntax inside test files (policy "
                               "forbids editing tests)"}
        return {"category": "fixable", "blocker": "py2-era syntax in source"}

    if row["errors"] > 0:
        return {"category": "env", "blocker": "collection error, cause unclear"}

    return {"category": "fixable",
            "blocker": "behavioral test failures - fix in package source"}


def parse_log_pair(name: str, code: int, log_path: Path) -> dict:
    return parse(name, code, log_path.read_text(encoding="utf-8", errors="replace"))


def report(rows):
    order = {"fixable": 0, "env": 1, "already_works": 2, "no_tests": 3}
    rows.sort(key=lambda r: (order.get(r["category"], 9),
                             r.get("policy_blocker", False), r["name"]))
    hdr = (f"{'name':<22} {'version':<12} {'category':<14} {'inst':<5} "
           f"{'tests':<5} {'P':>4} {'F':>4} {'E':>4} {'!':>1}  first_error")
    print("\n" + hdr)
    print("-" * len(hdr))
    for r in rows:
        print(f"{r['name']:<22} {r['version'][:12]:<12} {r['category']:<14} "
              f"{str(r['install_ok']):<5} {str(r['has_tests']):<5} "
              f"{r['passed']:>4} {r['failed']:>4} {r['errors']:>4} "
              f"{'*' if r.get('policy_blocker') else ' ':>1}  "
              f"{r['first_error'][:90]}")

    fixable = [r for r in rows
               if r["category"] == "fixable" and not r.get("policy_blocker")]
    # Proven error counts (tests actually ran) rank ahead of build-stage
    # blockers whose post-fix cost is still unknown.
    fixable.sort(key=lambda r: (0 if r["has_tests"] else 1,
                                r["failed"] + r["errors"], r["name"]))
    print("\n=== recommendation: day-one revive targets (policy-clean) ===")
    for r in fixable[:3]:
        print(f"- {r['name']} {r['version']}: F={r['failed']} E={r['errors']} "
              f"{'(error count proven by test run)' if r['has_tests'] else '(post-fix cost unknown: build-stage blocker)'}"
              f" | {r['blocker']}")


def main():
    from_logs = "--from-logs" in sys.argv
    names = [ln.strip() for ln in (PROBE_DIR / "candidates.txt").read_text(
        encoding="utf-8").splitlines()
        if ln.strip() and not ln.strip().startswith("#")]

    if from_logs:
        # Re-parse saved container logs; original exit codes come from the
        # existing results.jsonl.
        codes = {}
        if RESULTS.exists():
            for ln in RESULTS.read_text(encoding="utf-8").splitlines():
                if ln.strip():
                    row = json.loads(ln)
                    codes[row["name"]] = row.get("exit_code", 0)
        rows = []
        for n in names:
            log = LOG_DIR / f"{n}.log"
            if not log.exists():
                print(f"[missing log] {n}", file=sys.stderr)
                continue
            rows.append(parse_log_pair(n, codes.get(n, 0), log))
        if RESULTS.exists():
            RESULTS.unlink()
        for r in rows:
            _append_result(r)
        report(rows)
        return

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
        _append_result(row)
        print(f"[done] {name:<22} {row['category']:<13} "
              f"p={row['passed']} f={row['failed']} e={row['errors']} "
              f"{row['first_error'][:80]}", file=sys.stderr)
        return row

    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_CONTAINERS) as ex:
        rows = list(ex.map(probe, names))

    report(rows)


if __name__ == "__main__":
    main()
