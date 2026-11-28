"""Step 3: era baseline on python:3.8-slim, plus the behavior-candidate check.

  uv run python probe/funnel/era.py era       # step-2 survivors -> era.jsonl
  uv run python probe/funnel/era.py behavior  # step-2 "none"    -> behavior.jsonl

Package code runs only in containers built by engine.sandbox._container_cmd.
Dependencies resolve as of the release date. Attempts, in order, first install
wins (the row records which): release date; release date without build
isolation; and for pre-2020 releases a 2020-01-01 cutoff (older dependencies
often have no cp38 wheel). pytest uses max(release date, 2019-11-01), since
earlier pytest releases predate Python 3.8.

Resumable: finished rows are skipped; network/docker failures go to
*-transient.jsonl and are retried on the next start. Each work dir under
C:/necro-cache is deleted once its row is written.
"""
import hashlib
import json
import re
import shutil
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from common import CACHE, HERE, Transient, append_jsonl, disk_low, read_jsonl
from engine import sandbox
from engine.runner import counts_of, failing_ids_of, first_error_of, run_meta
from guard import DOCKER_RE, START, Gate, OomStrikes, OomWatcher, wait_for_docker

IMAGE = "necro-era:3.8"
TIMEOUT_S = 600
PREFIX = "necro-era-"

EXTRACT = r"""
set -u
python - <<'PYEOF'
import sys, tarfile, time, urllib.error, urllib.request, zipfile
url, f = __URL__, '/tmp/' + __FNAME__
for attempt in range(5):
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'necro-funnel'})
        with urllib.request.urlopen(req, timeout=60) as r, open(f, 'wb') as out:
            out.write(r.read())
        break
    except urllib.error.HTTPError as exc:
        if exc.code in (404, 410, 451):
            sys.exit(31)
        print('===DLRETRY===', exc)
    except Exception as exc:
        print('===DLRETRY===', repr(exc))
    time.sleep(3 * 2 ** attempt)
else:
    sys.exit(30)
if f.endswith('.zip'):
    zipfile.ZipFile(f).extractall('/work/src')
else:
    tarfile.open(f).extractall('/work/src', filter='data')
PYEOF
rc=$?; [ $rc -eq 0 ] || exit $rc
export UV_CACHE_DIR=/tmp/uv-cache UV_HTTP_TIMEOUT=60 VIRTUAL_ENV=/tmp/venv
export PATH=/tmp/venv/bin:$PATH SETUPTOOLS_SCM_PRETEND_VERSION=__VERSION__
"""

INSTALL = r"""
: > /tmp/pkg-install.log
try_install() {
  rm -rf /tmp/venv
  echo "== attempt cutoff=$1 mode=$2" >> /tmp/pkg-install.log
  if [ "$2" = noiso ]; then
    uv venv -q --seed --python /usr/local/bin/python3.8 /tmp/venv >> /tmp/pkg-install.log 2>&1 &&
    uv pip install --no-build-isolation --exclude-newer "${1}T23:59:59Z" "$sd" >> /tmp/pkg-install.log 2>&1
  else
    uv venv -q --python /usr/local/bin/python3.8 /tmp/venv >> /tmp/pkg-install.log 2>&1 &&
    uv pip install --exclude-newer "${1}T23:59:59Z" "$sd" >> /tmp/pkg-install.log 2>&1
  fi && echo "===CUTOFF===$1 $2"
}
{ __ATTEMPTS__; } || { echo "===INSTALLFAIL==="; tail -n 80 /tmp/pkg-install.log; exit 32; }
uv pip install --exclude-newer "__PYTEST_CUT__T23:59:59Z" --reinstall-package setuptools pytest setuptools wheel > /tmp/pytest-install.log 2>&1 ||
  { echo "===INSTALLFAIL==="; tail -n 30 /tmp/pytest-install.log; exit 32; }
"""

BEHAVIOR = r"""
sd=$(find /work/src -mindepth 1 -maxdepth 1 -type d | head -n1)
[ -n "$sd" ] || { echo "===NO_SDIST==="; exit 33; }
__INSTALL__
cd /tmp
python - <<'PYEOF'
import json, re, subprocess, sys
from importlib import metadata

def norm(n):
    return re.sub(r"[-_.]+", "-", n or "").lower()

dist = next((d for d in metadata.distributions()
             if norm(d.metadata["Name"]) == "__NAME__"), None)
mods, errors = set(), {}
for f in (dist.files or []) if dist else []:
    parts = f.parts
    top = parts[0]
    if top == ".." or top.endswith((".dist-info", ".egg-info", ".data")):
        continue
    if len(parts) == 1:
        m = re.match(r"^([A-Za-z]\w*)(\.py|\..*\.so)$", top)
        if m:
            mods.add(m.group(1))
    elif parts[-1].endswith(".py") and re.match(r"^[A-Za-z]\w*$", top):
        mods.add(top)
for m in sorted(mods):
    try:
        p = subprocess.run([sys.executable, "-c", "import " + m],
                           capture_output=True, text=True, timeout=60)
        if p.returncode:
            errors[m] = (p.stderr.strip().splitlines() or ["exit %d" % p.returncode])[-1][:200]
    except subprocess.TimeoutExpired:
        errors[m] = "import timed out"
print("===MODULES===" + json.dumps({"modules": sorted(mods), "errors": errors}))
PYEOF
"""

NETWORK_RE = re.compile(
    r"error sending request|Failed to fetch|Connection reset|connection closed|"
    r"Temporary failure in name resolution|operation timed out|dns error", re.I)

_active = set()
_stop = threading.Event()


def install_error(lines):
    """The most specific cause in an install log: the last Python exception or
    failed compiler command; failing that, uv's own error and its explanation."""
    for pattern in (r"^\W*([\w.]+(Error|Exception)\b.*:|error: (command|Microsoft|can't|metadata))",
                    r"Because .*(no version|there are no|not found|unsatisfiable|depends on)",
                    r"^\W*(error:)"):
        hits = [ln for ln in lines if re.search(pattern, ln)]
        if hits:
            return hits[-1]
    return lines[-1] if lines else ""


def install_script(release_date):
    attempts = ["try_install %s iso" % release_date, "try_install %s noiso" % release_date]
    if release_date < "2020-01-01":
        attempts.append("try_install 2020-01-01 noiso")
    return (INSTALL.replace("__ATTEMPTS__", " || ".join(attempts))
            .replace("__PYTEST_CUT__", max(release_date, "2019-11-01")))


def era_test_script(release_date, version):
    """sandbox.TEST_SCRIPT with only its pip install line swapped, so test
    discovery and the unittest fallback match the 3.13 engine run exactly."""
    lines = sandbox.TEST_SCRIPT.split("\n")
    hit = [i for i, ln in enumerate(lines) if ln.startswith('pip install --user "$sd"')]
    assert len(hit) == 1, "sandbox.TEST_SCRIPT changed shape"
    lines[hit[0]] = install_script(release_date)
    return (EXTRACT.replace("__VERSION__", safe_version(version))
            + "\n".join(lines).replace("__TEST_DEPS_INSTALL__", ""))


def safe_version(v):
    return re.sub(r"[^A-Za-z0-9.+!_-]", "", v) or "0"


def source_url(pool_row, test_row):
    if test_row["has_tests"] == "repo":
        base = pool_row["repo_url"].removesuffix(".git").replace(
            "https://github.com/", "https://codeload.github.com/")
        ref = test_row["ref"]
        return "%s/tar.gz/refs/tags/%s" % (base, ref), "repo-%s.tar.gz" % ref.replace("/", "_")
    url = pool_row["sdist_url"]
    return url, url.rsplit("/", 1)[-1]


def run_one(mode, pool_row, test_row, gate, oom, level, strikes=None):
    name = pool_row["name"]
    cname = PREFIX + hashlib.sha1((mode + name).encode()).hexdigest()[:16]
    work = CACHE / "era" / cname
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    try:
        url, fname = source_url(pool_row, test_row)
        base = {"name": name, "version": pool_row["version"],
                "release_date": pool_row["release_date"]}
        if mode == "era":
            script = era_test_script(pool_row["release_date"], pool_row["version"])
        else:
            script = EXTRACT.replace("__VERSION__", safe_version(pool_row["version"])) + (
                BEHAVIOR.replace("__INSTALL__", install_script(pool_row["release_date"]))
                .replace("__NAME__", re.sub(r"[-_.]+", "-", name).lower()))
        script = script.replace("__URL__", repr(url)).replace("__FNAME__", repr(fname))
        wait_for_docker()
        mark = len(oom.names)
        _active.add(cname)
        t0 = time.monotonic()
        try:
            code, out = sandbox._run(
                sandbox._container_cmd(IMAGE, work, cname, script), TIMEOUT_S, cname)
        finally:
            _active.discard(cname)
        if _stop.is_set():
            raise Transient("killed by disk guard")
        finished = "===DONE===" in out or "===MODULES===" in out
        infra = memory = None
        if code == 125 or (code not in (0, 124) and not finished and DOCKER_RE.search(out)):
            infra = "%s %s: docker error: %s" % (mode, name, out[-200:])
        elif code == 137:
            memory = infra = "%s %s: exit 137" % (mode, name)
        elif oom.hit(mark, lambda n: n == cname):
            memory = infra = "%s %s: OOM kill" % (mode, name)
        if infra:
            quarantine = strikes.hit(name, mode, memory) if memory and strikes else None
            if quarantine:
                return dict(base, source=test_row["has_tests"], install_ok=None,
                            worked=False, candidate=False, quarantined=True,
                            first_error=quarantine)
            gate.infra(level, infra)
            raise Transient(infra)
        if code == 30:
            raise Transient("source download: " + out[-200:])
        if code == 31:
            return dict(base, install_ok=False, worked=False, candidate=False,
                        first_error="source file gone (404)")
        cut = re.search(r"^===CUTOFF===(\S+) (\S+)", out, re.M)
        install_ok = cut is not None and "===INSTALLFAIL===" not in out
        if not install_ok and NETWORK_RE.search(out):
            raise Transient("network during install: " + out[-200:])
        row = dict(base, source=test_row["has_tests"], exit_code=code, install_ok=install_ok,
                   duration_s=round(time.monotonic() - t0),
                   cutoff=cut.group(1) if cut else None, build=cut.group(2) if cut else None)
        if not install_ok:
            tail = [ln.strip() for ln in out.splitlines() if ln.strip()]
            row["first_error"] = ("timeout" if code == 124 else install_error(tail))[:300]
        if mode == "era":
            # pytest < 5.3 ends with "in 0.98 seconds"; the engine's counts_of only
            # knows the modern "in 0.98s" summary, so normalize before counting.
            out = re.sub(r"\bin (\d+(?:\.\d+)?) seconds\b", r"in \1s", out)
            counts = counts_of(out) if install_ok else {"passed": 0, "failed": 0, "errors": 0}
            total = sum(counts.values())
            row.update(counts, collected=total, runner=run_meta(out)["runner"],
                       worked=bool(total and counts["passed"] / total >= 0.80))
            ids = failing_ids_of(out)
            # only a list that names every failure can be compared by ID
            if len(ids) == counts["failed"] + counts["errors"]:
                row["failing_ids"] = ids
            row.setdefault("first_error", first_error_of(out)[:300])
            if install_ok and not total:
                # keep the evidence: "no tests" can also be a crashed runner
                row["output_tail"] = [ln[:200] for ln in out.splitlines() if ln.strip()][-15:]
            if code == 124:
                row["first_error"] = "timeout"
        else:
            m = re.search(r"^===MODULES===(.*)$", out, re.M)
            info = json.loads(m.group(1)) if m else {"modules": [], "errors": {}}
            row.update(info, candidate=bool(install_ok and info["modules"] and not info["errors"]))
        return row
    finally:
        shutil.rmtree(work, ignore_errors=True)


def disk_watchdog():
    while not _stop.is_set():
        if disk_low():
            _stop.set()
            print("PAUSE: free space under 1.5 GB; killing funnel containers", flush=True)
            for name in list(_active):
                subprocess.run(["docker", "kill", name], capture_output=True)
            return
        time.sleep(5)


def main(mode, limit=None):
    sandbox._build_image_if_missing(IMAGE, "FROM python:3.8-slim\nRUN pip install --no-cache-dir uv\n")
    pool = {r["name"]: r for r in read_jsonl(HERE / "pool.jsonl")}
    wanted = ("sdist", "repo") if mode == "era" else ("none",)
    out_path = HERE / ("%s.jsonl" % mode)
    seen = {r["name"] for r in read_jsonl(out_path)}
    todo = [r for r in read_jsonl(HERE / "has-tests.jsonl")
            if r["has_tests"] in wanted and r["name"] not in seen]
    if mode == "behavior":
        # the archive for a "none" package is its sdist
        todo = [dict(r, has_tests="sdist") for r in todo]
    todo = todo[:limit]
    print("%s: %d to run, %d already recorded" % (mode, len(todo), len(seen)), flush=True)
    threading.Thread(target=disk_watchdog, daemon=True).start()
    gate, oom, strikes = Gate(), OomWatcher(), OomStrikes()
    done = []

    def one(test_row):
        if _stop.is_set():
            return
        level = gate.acquire()
        if level is None:
            return
        name = test_row["name"]
        try:
            row = run_one(mode, pool[name], test_row, gate, oom, level, strikes)
        except Exception as exc:
            append_jsonl(HERE / ("%s-transient.jsonl" % mode),
                         {"name": name, "error": str(exc)[:300]})
        else:
            append_jsonl(out_path, row)
            done.append(row)
        finally:
            gate.release()
        if len(done) % 25 == 0:
            key = "worked" if mode == "era" else "candidate"
            print("recorded=%d %s=%d" % (len(done), key, sum(bool(r.get(key)) for r in done)), flush=True)

    with ThreadPoolExecutor(START) as ex:
        list(ex.map(one, todo))
    oom.close()
    if _stop.is_set() and disk_low():
        sys.exit(3)
    if gate.stopped.is_set():
        _stop.set()
        print("STOP: infra failure repeated at 1 container; recorded=%d" % len(done), flush=True)
        sys.exit(4)
    _stop.set()
    print("DONE %s recorded=%d" % (mode, len(done)), flush=True)


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else None)
