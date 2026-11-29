"""Step 4: `necro revive` (Python 3.13) on every "worked then" package.

  uv run --no-sync python probe/funnel/step4.py

State: revive.jsonl (final results, skipped on restart), revive-transient.jsonl.
Work dirs live under common.CACHE / "revive" and are deleted once a row is
written; runs/<id>/ keeps events.jsonl, modernize.diff and log-tail.txt.
An infra or network failure discards the whole run: it is not a package result.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

from common import CACHE, HERE, REPO, Transient, append_jsonl, disk_low, read_jsonl, rmtree_force
from engine import events, source
from engine.runner import FRAME_RE, SUMM_FRAME_RE, UT_FILE_RE, output_tail, reason_error_of
from era import NETWORK_RE, install_error
from guard import DOCKER_RE, START, Gate, OomStrikes, OomWatcher, wait_for_docker

OUT = HERE / "revive.jsonl"
TRANSIENT = HERE / "revive-transient.jsonl"
ROOT = CACHE / "revive"
RUN_TIMEOUT_S = 2700
PIP_NET_RE = re.compile(
    r"NewConnectionError|ReadTimeoutError|ConnectionResetError\(104|Max retries exceeded with url|"
    r"Temporary failure in name resolution|PYPIFAIL|DLFAIL")


def slug(name):
    return re.sub(r"[^a-z0-9-]", "-", name.lower())[:30]


def owns(name):
    """Selects this package's engine containers (necro-[setup-|test-]<slug>...)."""
    pat = re.compile(r"^necro-(setup-|test-|pyjson)?%s($|-)" % re.escape(slug(name)))
    return lambda container: bool(pat.match(container))


def error_location(out, err):
    """'file.py:NN' of the frame nearest the error line, or ''."""
    lines = out.splitlines()
    idx = next((i for i, ln in enumerate(lines)
                if err and ln.strip().startswith(err[:60])), None)
    if idx is None:
        return ""
    for step in range(1, 40):
        for pos in (idx - step, idx + step):
            if 0 <= pos < len(lines):
                s = lines[pos].strip()
                m = UT_FILE_RE.match(s)
                if m:
                    num = re.search(r'line (\d+)', s)
                    return "%s:%s" % (m.group(1), num.group(1))
                m = SUMM_FRAME_RE.match(s)
                if m:
                    return "%s:%s" % (m.group(1), m.group(2))
                if FRAME_RE.match(s):
                    return s.split(": in ")[0]
    return ""


def discard(run_id):
    """Remove a run that must not count: its folder and its packages.json entry."""
    if not run_id:
        return
    shutil.rmtree(REPO / "runs" / run_id, ignore_errors=True)
    path = REPO / "runs" / "packages.json"
    with events._locked(path):
        entries = json.loads(path.read_text(encoding="utf-8"))
        kept = [e for e in entries if e.get("latest_run_id") != run_id]
        if len(kept) != len(entries):
            tmp = path.with_name(path.name + ".tmp")
            with tmp.open("w", encoding="utf-8", newline="") as fh:
                json.dump(kept, fh, ensure_ascii=False, indent=2)
                fh.write("\n")
            events._replace(tmp, path)


def kill_containers(name):
    ps = subprocess.run(["docker", "ps", "--format", "{{.Names}}"], capture_output=True, text=True)
    for c in ps.stdout.split():
        if owns(name)(c):
            subprocess.run(["docker", "kill", c], capture_output=True)


def read_logs(work_root):
    logs = sorted(work_root.glob("*/*.log"), key=lambda p: p.stat().st_mtime)
    return [(p.name, p.read_text(encoding="utf-8", errors="replace")) for p in logs]


def run_one(row, gate, oom, level, strikes=None):
    name = row["name"]
    work_root = ROOT / slug(name)
    rmtree_force(work_root)
    work_root.mkdir(parents=True)
    run_id = None
    keep = False
    try:
        wait_for_docker()
        # the engine tests whatever PyPI calls latest; the pool index has gaps
        try:
            info = source.pypi_info(name, work=work_root, cname="necro-pyjson-" + slug(name))
        except Exception as exc:
            raise Transient("PyPI metadata: " + repr(exc)[:200])
        latest = info.get("info", {}).get("version")
        if latest != row["version"]:
            keep = True
            return {"name": name, "version": row["version"], "status": "version_mismatch",
                    "pypi_version": latest}
        mark = len(oom.names)
        env = dict(os.environ, NECRO_WORK_ROOT=str(work_root), PYTHONIOENCODING="utf-8")
        era = {k: row[k] for k in ("collected", "passed", "failed", "errors")}
        if "failing_ids" in row:
            era["failing_ids"] = row["failing_ids"]
        try:
            proc = subprocess.run(
                ["uv", "run", "--no-sync", "necro", "revive", name, "--era", json.dumps(era)],
                cwd=REPO, env=env,
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                timeout=RUN_TIMEOUT_S)
            code, console = proc.returncode, proc.stdout + proc.stderr
        except subprocess.TimeoutExpired as exc:
            kill_containers(name)
            console = (exc.stderr or b"")
            console = console.decode(errors="replace") if isinstance(console, bytes) else console
            code = 124
        m = re.search(r"\[(\d{4}-\d{2}-\d{2}-\d{6}-[a-z0-9-]*)\]", console)
        run_id = m.group(1) if m else next((p.name for p in work_root.iterdir() if p.is_dir()), None)
        logs = read_logs(work_root)

        infra = memory = None
        if oom.hit(mark, owns(name)):
            memory = infra = "revive %s: memory kill (OOM / exit 137)" % name
        else:
            for text in [console] + [t for _, t in logs]:
                if "===DONE===" not in text and DOCKER_RE.search(text):
                    infra = "revive %s: docker error: %s" % (name, text[-200:])
                    break
        if infra:
            # only the package's own container memory cap is a strike; docker
            # daemon errors stay plain infra retries
            quarantine = strikes.hit(name, "revive", memory) if memory and strikes else None
            if quarantine:
                keep = True
                discard(run_id)
                return {"name": name, "version": row["version"], "status": "quarantined",
                        "quarantined": True, "reason": quarantine}
            gate.infra(level, infra)
            raise Transient(infra)

        events_path = REPO / "runs" / str(run_id) / "events.jsonl"
        evs = read_jsonl(events_path) if run_id else []
        verdict = next((e for e in reversed(evs) if e["type"] == "verdict"), None)
        baselines = [e for e in evs if e["type"] == "baseline"]
        if baselines and not baselines[-1]["install_ok"]:
            net = next((t for _, t in logs if PIP_NET_RE.search(t) or NETWORK_RE.search(t)), None)
            if net:
                raise Transient("network during engine install: " + net[-200:])
        base = {"name": name, "version": row["version"]}
        if verdict is None:
            if code == 124:
                keep = True
                discard(run_id)
                return dict(base, status="engine_timeout")
            if PIP_NET_RE.search(console) or NETWORK_RE.search(console) or "urlopen error" in console:
                raise Transient("network: " + console[-300:])
            keep = True
            tail = [ln.strip() for ln in console.splitlines() if ln.strip()]
            discard(run_id)
            return dict(base, status="engine_abort", reason=" | ".join(tail[-4:])[:600])

        keep = True
        starts = [e for e in evs if e["type"] == "run_started"]
        git = any((e.get("source") or {}).get("kind") == "git" for e in starts)
        final_log = logs[-1][1] if logs else ""
        install_ok = baselines[-1]["install_ok"] if baselines else False
        # after a git restart the engine saves no log of the new baseline
        stale = git and len(logs) == 1 and logs[0][0] == "baseline.log"
        tail20 = []
        if verdict["status"] in ("already_works", "revived"):
            err = loc = ""
        elif stale:
            err, loc = (baselines[-1].get("first_error")
                        or verdict.get("reason", "").partition("remaining error: ")[2]), ""
        else:
            err = reason_error_of(final_log) or (baselines[-1].get("first_error") or "")
            if "===INSTALLFAIL===" in final_log:
                err = install_error([ln.strip() for ln in final_log.splitlines() if ln.strip()])[:300]
            loc = error_location(final_log, err)
            if not err:
                tail20 = output_tail(final_log, 20)
        run_dir = REPO / "runs" / run_id
        tail = [ln for ln in final_log.splitlines() if ln.strip()][-60:]
        (run_dir / "log-tail.txt").write_text("\n".join(tail) + "\n", encoding="utf-8")
        return dict(
            base, status=verdict["status"], run_id=run_id, reason=verdict.get("reason", ""),
            tests_modernized=bool(verdict.get("tests_modernized")),
            restored_to_era=bool(verdict.get("restored_to_era")),
            git_source=git, repo_baseline_unlogged=stale,
            install_ok=install_ok,
            baseline={k: baselines[-1][k] for k in ("collected", "passed", "failed", "errors")}
            if baselines else None,
            after=verdict.get("after"),
            rules=[e["rule_id"] for e in evs if e["type"] == "rule_applied"],
            error=err, location=loc, **({"error_tail": tail20} if tail20 else {}))
    finally:
        if not keep:
            discard(run_id)
        rmtree_force(work_root)


def main(limit=None):
    ROOT.mkdir(parents=True, exist_ok=True)
    seen = {r["name"] for r in read_jsonl(OUT)}
    # a killed batch leaves work dirs behind: their unrecorded runs are partial
    recorded = {r.get("run_id") for r in read_jsonl(OUT)}
    for left in ROOT.glob("*/*"):
        if left.is_dir() and left.name not in recorded and re.match(r"\d{4}-\d\d-\d\d-\d{6}-", left.name):
            discard(left.name)
    todo = [r for r in read_jsonl(HERE / "era.jsonl")
            if r.get("worked") and r["name"] not in seen][:limit]
    print("revive: %d to run, %d already recorded" % (len(todo), len(seen)), flush=True)
    gate, oom, strikes = Gate(), OomWatcher(), OomStrikes()
    done, paused = [], threading.Event()

    def one(row):
        if disk_low():
            paused.set()
            return
        level = gate.acquire()
        if level is None:
            return
        try:
            res = run_one(row, gate, oom, level, strikes)
        except Exception as exc:
            append_jsonl(TRANSIENT, {"name": row["name"], "error": str(exc)[:400]})
        else:
            append_jsonl(OUT, res)
            done.append(res)
            print("%d %s %s" % (len(done), res["name"], res["status"]), flush=True)
        finally:
            gate.release()

    with ThreadPoolExecutor(START) as ex:
        list(ex.map(one, todo))
    oom.close()
    if gate.stopped.is_set():
        print("STOP: infra failure repeated at 1 container; recorded=%d" % len(done), flush=True)
        sys.exit(4)
    if paused.is_set():
        print("PAUSE: free space under 1.5 GB; recorded=%d" % len(done), flush=True)
        sys.exit(3)
    print("DONE revive recorded=%d" % len(done), flush=True)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else None)
