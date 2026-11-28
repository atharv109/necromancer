"""Behavior-match funnel for packages with no runnable tests (c001).

  uv run --no-sync python probe/funnel/behavior_match.py prep         # extract sources for workers
  uv run --no-sync python probe/funnel/behavior_match.py check NAME   # static check of calls/NAME.py
  uv run --no-sync python probe/funnel/behavior_match.py run [N]      # necro revive --calls (3.8 record, 3.13 replay)

Candidates come from behavior.jsonl (era.py behavior). `prep` extracts each
candidate's sdist inside a container into C:/necro-cache/behavior-src/<slug>/src
so herdr workers can READ it; workers never run package code. A worker writes
calls/<name>.py; `check` validates it without executing anything (c001
validate_supplied plus: the root is one of the package's public modules).
`run` passes accepted scripts to the engine. Results: behavior-revive.jsonl.
"""
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

from common import CACHE, HERE, REPO, Transient, append_jsonl, disk_low, read_jsonl, rmtree_force
from engine import sandbox
from engine.behavior import check_supplied_against_tree
from engine.behavior.validator import CallScriptRejected, validate_supplied
from engine.guard import SourceTree
from guard import DOCKER_RE, START, Gate, OomWatcher, wait_for_docker
from step4 import discard, kill_containers, owns, read_logs, slug

SRC = CACHE / "behavior-src"
CALLS = HERE / "calls"
PREP = HERE / "behavior-prep.jsonl"
OUT = HERE / "behavior-revive.jsonl"
TRANSIENT = HERE / "behavior-revive-transient.jsonl"
ROOT = CACHE / "behavior-revive"
RUN_TIMEOUT_S = 2700


def candidates():
    return [r for r in read_jsonl(HERE / "behavior.jsonl") if r.get("candidate")]


def src_dir(name):
    base = SRC / slug(name) / "src"
    dirs = [p for p in base.iterdir() if p.is_dir()] if base.is_dir() else []
    return dirs[0] if dirs else None


def prep_one(row):
    name = row["name"]
    work = SRC / slug(name)
    if src_dir(name):
        return None
    rmtree_force(work)
    work.mkdir(parents=True)
    wait_for_docker()
    try:
        version = sandbox.extract_sdist(name, work, "necro-setup-bsrc-" + slug(name))
    except sandbox.SandboxError as exc:
        rmtree_force(work)
        return {"name": name, "prepped": False, "error": str(exc)[:300]}
    if version != row["version"]:  # the engine revives whatever PyPI calls latest
        rmtree_force(work)
        return {"name": name, "prepped": False, "status": "version_mismatch",
                "pypi_version": version}
    return {"name": name, "prepped": True, "src": str(src_dir(name))}


def prep():
    done = {r["name"] for r in read_jsonl(PREP)}
    todo = [r for r in candidates() if r["name"] not in done]
    print("prep: %d to extract, %d done" % (len(todo), len(done)), flush=True)
    with ThreadPoolExecutor(4) as ex:
        for res in ex.map(prep_one, todo):
            if res:
                append_jsonl(PREP, res)


def check(name):
    """Return 'OK <n> calls ...' or 'REJECTED: ...'; never executes the script."""
    row = next((r for r in candidates() if r["name"] == name), None)
    path = CALLS / (name + ".py")
    if row is None or not path.is_file():
        return "REJECTED: no candidate %r or no %s" % (name, path)
    try:
        script = validate_supplied(path.read_text(encoding="utf-8"))
    except CallScriptRejected as exc:
        return "REJECTED: %s" % exc
    src = src_dir(name)
    if src is None:
        return "REJECTED: source not prepped for %r" % name
    if script.module_name not in row["modules"]:
        return "REJECTED: root %r must be one of the package's public modules %s" % (
            script.module_name, row["modules"])
    try:
        check_supplied_against_tree(script, SourceTree(src))
    except CallScriptRejected as exc:
        return "REJECTED: %s" % exc
    return "OK %d calls on %s" % (len(script.calls), script.module_name)


def run_one(row, gate, oom, level):
    name = row["name"]
    base = {"name": name, "version": row["version"]}
    accepted = check(name)
    if not accepted.startswith("OK"):
        return dict(base, status="no_call_script", reason=accepted[:300])
    work_root = ROOT / slug(name)
    rmtree_force(work_root)
    work_root.mkdir(parents=True)
    run_id, keep = None, False
    try:
        wait_for_docker()
        mark = len(oom.names)
        env = dict(os.environ, NECRO_WORK_ROOT=str(work_root), PYTHONIOENCODING="utf-8")
        try:
            proc = subprocess.run(
                ["uv", "run", "--no-sync", "necro", "revive", name,
                 "--calls", str(CALLS / (name + ".py"))],
                cwd=REPO, env=env, capture_output=True, text=True, encoding="utf-8",
                errors="replace", timeout=RUN_TIMEOUT_S)
            code, console = proc.returncode, proc.stdout + proc.stderr
        except subprocess.TimeoutExpired as exc:
            kill_containers(name)
            console = exc.stderr or b""
            console = console.decode(errors="replace") if isinstance(console, bytes) else console
            code = 124
        m = re.search(r"\[(\d{4}-\d{2}-\d{2}-\d{6}-[a-z0-9-]*)\]", console)
        run_id = m.group(1) if m else next((p.name for p in work_root.iterdir() if p.is_dir()), None)
        logs = read_logs(work_root)
        infra = None
        if oom.hit(mark, owns(name)):
            infra = "behavior %s: memory kill (OOM / exit 137)" % name
        else:
            for text in [console] + [t for _, t in logs]:
                if "===DONE===" not in text and DOCKER_RE.search(text):
                    infra = "behavior %s: docker error: %s" % (name, text[-200:])
                    break
        if infra:
            gate.infra(level, infra)
            raise Transient(infra)
        evs = read_jsonl(REPO / "runs" / str(run_id) / "events.jsonl") if run_id else []
        verdict = next((e for e in reversed(evs) if e["type"] == "verdict"), None)
        keep = True
        if verdict is None:
            discard(run_id)
            tail = [ln.strip() for ln in console.splitlines() if ln.strip()]
            return dict(base, status="engine_timeout" if code == 124 else "engine_abort",
                        reason=" | ".join(tail[-4:])[:600])
        return dict(
            base, status=verdict["status"], run_id=run_id, reason=verdict.get("reason", ""),
            behavior_matched=bool(verdict.get("behavior_matched")),
            behavior_ran="behavior_calls_kept" in verdict,
            kept=verdict.get("behavior_calls_kept"), matched=verdict.get("behavior_calls_matched"),
            dropped=verdict.get("behavior_calls_dropped"),
            first_mismatch=verdict.get("behavior_first_mismatch"),
            rules=[e["rule_id"] for e in evs if e["type"] == "rule_applied"])
    finally:
        if not keep:
            discard(run_id)
        rmtree_force(work_root)


def run(limit=None):
    ROOT.mkdir(parents=True, exist_ok=True)
    seen = {r["name"] for r in read_jsonl(OUT)}
    # an interrupted run leaves its work dir behind: its unrecorded run is partial
    recorded = {r.get("run_id") for r in read_jsonl(OUT)}
    for left in ROOT.glob("*/*"):
        if left.is_dir() and left.name not in recorded and re.match(r"\d{4}-\d\d-\d\d-\d{6}-", left.name):
            discard(left.name)
    for work in ROOT.iterdir():
        rmtree_force(work)
    prepped = {r["name"] for r in read_jsonl(PREP) if r.get("prepped")}
    finished = {ln.split("\t")[0] for p in BATCHES.glob("b*.txt")
                if p.with_suffix(".done").exists()
                for ln in p.read_text(encoding="utf-8").splitlines() if ln}
    todo = [r for r in candidates() if r["name"] in prepped and r["name"] not in seen
            and r["name"] in finished and (CALLS / (r["name"] + ".py")).is_file()][:limit]
    print("behavior run: %d to run, %d recorded" % (len(todo), len(seen)), flush=True)
    gate, oom = Gate(), OomWatcher()
    done = []

    def one(row):
        if disk_low():
            return
        level = gate.acquire()
        if level is None:
            return
        try:
            res = run_one(row, gate, oom, level)
        except Exception as exc:
            append_jsonl(TRANSIENT, {"name": row["name"], "error": str(exc)[:400]})
        else:
            append_jsonl(OUT, res)
            done.append(res)
            print("%d %s %s %s/%s" % (len(done), res["name"], res["status"],
                                      res.get("matched"), res.get("kept")), flush=True)
        finally:
            gate.release()

    with ThreadPoolExecutor(START) as ex:
        list(ex.map(one, todo))
    oom.close()
    print("DONE behavior run recorded=%d" % len(done), flush=True)


BATCHES = HERE / "batches"


def batches(size=10):
    """Write batches/bNNN.txt (name<TAB>module<TAB>src) for prepped candidates
    that have no calls file, no .skip and are in no batch yet."""
    BATCHES.mkdir(exist_ok=True)
    taken = {ln.split("\t")[0] for p in BATCHES.glob("b*.txt")
             for ln in p.read_text(encoding="utf-8").splitlines() if ln}
    rows = {r["name"]: r for r in candidates()}
    todo = [p for p in read_jsonl(PREP) if p.get("prepped") and p["name"] not in taken
            and not (CALLS / (p["name"] + ".py")).exists()
            and not (CALLS / (p["name"] + ".skip")).exists()]
    n = len(list(BATCHES.glob("b*.txt")))
    for i in range(0, len(todo), size):
        n += 1
        lines = ["%s\t%s\t%s" % (p["name"], ",".join(rows[p["name"]]["modules"]), p["src"])
                 for p in todo[i:i + size]]
        (BATCHES / ("b%03d.txt" % n)).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("batches: %d packages in %d new batch files" % (len(todo), -(-len(todo) // size)))


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "batches":
        batches()
    elif cmd == "prep":
        prep()
    elif cmd == "check":
        print(check(sys.argv[2]))
    elif cmd == "run":
        run(int(sys.argv[2]) if len(sys.argv) > 2 else None)
