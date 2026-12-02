"""Final one-engine pass: give every counted verdict an engine-01d5171c run.

  uv run --no-sync python probe/funnel/final_rerun.py pre        # ezodf, phonetics (pre-funnel)
  uv run --no-sync python probe/funnel/final_rerun.py batch1     # batch 1 rows without a rerun.jsonl verdict
  uv run --no-sync python probe/funnel/final_rerun.py sample     # 4b: 20 seeded brought-back from batches 1-2
  uv run --no-sync python probe/funnel/final_rerun.py behavior   # the 171 behavior-match scripts
  uv run --no-sync python probe/funnel/final_rerun.py report

Rows go to final-rerun.jsonl with group, original_tier and tier; inputs are untouched.
"""
import json
import random
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

from behavior_match import run_one as run_behavior
from common import HERE, REPO, append_jsonl, read_jsonl
from guard import START, Gate, OomWatcher
from report import btier, latest_results, run_tier
from rerun import events_for, result_row
from step4 import run_one as run_tests

OUT = HERE / "final-rerun.jsonl"
TRANSIENT = HERE / "final-rerun-transient.jsonl"
PRE = ["ezodf", "phonetics"]
SEED = 20261201


def batch_end(n):
    return json.loads((HERE / "batches.json").read_text())[str(n + 1)]["offsets"]["revive.jsonl"]


def era_by():
    return {r["name"]: r for r in read_jsonl(HERE / "era.jsonl")}


def tier_of(row, era):
    return run_tier(row, era.get(row["name"])) if row.get("run_id") else row["status"]


def select(group):
    era = era_by()
    revive = read_jsonl(HERE / "revive.jsonl")
    rerun = {r["name"] for r in read_jsonl(HERE / "rerun.jsonl")}
    if group == "batch1":
        rows = revive[:batch_end(1)]
        return [dict(era[r["name"]], group="batch1", original_tier=tier_of(r, era))
                for r in rows if r["name"] not in rerun and r["name"] in era]
    if group == "sample":
        latest = latest_results(revive[:batch_end(2)], read_jsonl(HERE / "rerun.jsonl"))
        brought = sorted(r["name"] for r in latest
                         if tier_of(r, era) in ("revived", "revived (tests modernized)", "restored to era"))
        by = {r["name"]: r for r in latest}
        pick = random.Random(SEED).sample(brought, 20)
        return [dict(era[n], group="sample", original_tier=tier_of(by[n], era)) for n in pick]
    if group == "behavior":
        return [dict(r, group="behavior", original_tier=btier(dict(r)))
                for r in read_jsonl(HERE / "behavior-revive.jsonl")]
    raise SystemExit("unknown group " + group)


def run_pre():
    for name in PRE:
        proc = subprocess.run(["uv", "run", "--no-sync", "necro", "revive", name], cwd=REPO,
                              capture_output=True, text=True, encoding="utf-8", errors="replace")
        run_id = sorted(p.name for p in (REPO / "runs").iterdir() if p.name.endswith("-" + name))[-1]
        events = events_for(run_id)
        verdict = next((e for e in reversed(events) if e.get("type") == "verdict"), {})
        base = next((e for e in events if e.get("type") == "baseline"), {})
        row = {"name": name, "group": "pre", "run_id": run_id, "exit": proc.returncode,
               "status": verdict.get("status"), "tier": verdict.get("tier") or run_tier({"run_id": run_id}, None),
               "before": verdict.get("before"), "after": verdict.get("after"),
               "baseline_collected": base.get("collected"),
               "modernize_transforms": verdict.get("modernize_transforms"),
               "rules": [e["rule_id"] for e in events if e.get("type") == "rule_applied"],
               "reason": verdict.get("reason")}
        append_jsonl(OUT, row)
        print(json.dumps(row), flush=True)


def run_group(group, limit_s=None):
    seen = {(r["group"], r["name"]) for r in read_jsonl(OUT)}
    todo = [r for r in select(group) if (group, r["name"]) not in seen]
    print("%s: %d to run" % (group, len(todo)), flush=True)
    era = era_by()
    gate, oom, n = Gate(), OomWatcher(), [0]

    def one(row):
        level = gate.acquire()
        if level is None:
            return
        try:
            if group == "behavior":
                result = run_behavior(row, gate, oom, level)
                saved = dict(result, group=group, original_tier=row["original_tier"])
                saved["tier"] = btier(dict(saved))
            else:
                result = run_tests(row, gate, oom, level)
                saved = result_row(dict(row, group=group), result)
                saved["tier"] = tier_of(saved, era)
        except Exception as exc:
            append_jsonl(TRANSIENT, {"name": row["name"], "group": group, "error": str(exc)[:400]})
        else:
            append_jsonl(OUT, saved)
            n[0] += 1
            print("%d %s %s -> %s" % (n[0], row["name"], row["original_tier"], saved["tier"]), flush=True)
        finally:
            gate.release()

    with ThreadPoolExecutor(START) as ex:
        list(ex.map(one, todo))
    oom.close()
    print("DONE %s recorded=%d" % (group, n[0]), flush=True)


def report():
    import collections
    rows = read_jsonl(OUT)
    for group in ("pre", "batch1", "sample", "behavior"):
        g = [r for r in rows if r["group"] == group]
        moved = [r for r in g if r.get("original_tier") and r["original_tier"] != r.get("tier")]
        print("== %s rows=%d moved=%d after=%s" % (group, len(g), len(moved),
              collections.Counter(r.get("tier") for r in g).most_common()))
        for r in moved:
            print("   %s: %s -> %s" % (r["name"], r["original_tier"], r.get("tier")))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "pre":
        run_pre()
    elif cmd in ("batch1", "sample", "behavior"):
        run_group(cmd)
    elif cmd == "report":
        report()
    elif cmd == "select":
        for g in ("batch1", "sample", "behavior"):
            rows = select(g)
            import collections
            print(g, len(rows), collections.Counter(r["original_tier"] for r in rows).most_common())
    else:
        raise SystemExit(__doc__)
