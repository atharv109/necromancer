"""Re-run the packages that broke on Python 3.13 after new rules land.

  uv run --no-sync python probe/funnel/rerun.py select
  uv run --no-sync python probe/funnel/rerun.py dry-run
  uv run --no-sync python probe/funnel/rerun.py run [N]
  uv run --no-sync python probe/funnel/rerun.py report

The original funnel jsonl files are inputs only.  Results are resumable in
rerun.jsonl; infrastructure failures are recorded separately and retried.
"""
import collections
import json
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from behavior_match import CALLS, run_one as run_behavior
from common import HERE, REPO, append_jsonl, disk_low, read_jsonl
from engine.tiers import BROUGHT_BACK
from guard import START, Gate, OomWatcher
from report import btier, run_tier, table
from step4 import run_one as run_tests

OUT = HERE / "rerun.jsonl"
TRANSIENT = HERE / "rerun-transient.jsonl"
REPORT = REPO / "probe" / "rerun-report.md"

TEST_TIERS = {
    "revived", "revived (tests modernized)", "restored to era",
    "alive (matches era)", "alive (no rule applied)", "partial", "failed", "blocked",
}
C001_TIER = "failed: breaks on 3.13 before behavior-match (install/import)"
EXPECTED = {"tests": 280, "c001": 32}


def selected(here=HERE):
    """Return selected work rows, carrying the original audited tier."""
    era_by = {r["name"]: r for r in read_jsonl(here / "era.jsonl")}
    tests = []
    for old in read_jsonl(here / "revive.jsonl"):
        if not old.get("run_id"):
            continue
        era = era_by.get(old["name"])
        tier = run_tier(old, era)
        if tier in TEST_TIERS:
            if era is None:
                print("selection warning: %s has no era row; cannot re-run" % old["name"])
                continue
            tests.append(dict(era, group="tests", original_tier=tier))

    c001 = []
    for old in read_jsonl(here / "behavior-revive.jsonl"):
        if btier(dict(old)) == C001_TIER:
            c001.append(dict(old, group="c001", original_tier=C001_TIER))
    return tests, c001


def print_counts(tests, c001):
    print("selected tests=%d c001=%d total=%d" % (len(tests), len(c001), len(tests) + len(c001)))
    for group, rows in (("tests", tests), ("c001", c001)):
        expected = EXPECTED[group]
        if len(rows) != expected:
            print("WARNING %s: expected %d, selected %d; selection follows audited tiers in current jsonl"
                  % (group, expected, len(rows)))


def command(row):
    if row["group"] == "c001":
        return ["uv", "run", "--no-sync", "necro", "revive", row["name"],
                "--calls", str(CALLS / (row["name"] + ".py"))]
    era = {k: row[k] for k in ("collected", "passed", "failed", "errors")}
    if "failing_ids" in row:
        era["failing_ids"] = row["failing_ids"]
    return ["uv", "run", "--no-sync", "necro", "revive", row["name"],
            "--era", json.dumps(era)]


def shell_command(row):
    """Readable Windows-safe rendering of the exact subprocess argv."""
    return " ".join(('"' + part.replace('"', '\\"') + '"') if any(c.isspace() or c == '"' for c in part)
                    else part for part in command(row))


def events_for(run_id):
    return read_jsonl(REPO / "runs" / str(run_id) / "events.jsonl") if run_id else []


def source_fields(events):
    starts = [e for e in events if e.get("type") == "run_started"]
    source = (starts[-1].get("source") or {}) if starts else {}
    kind = source.get("kind", "unknown")
    note = source.get("url") or source.get("repo") or source.get("ref") or ""
    if source.get("ref") and source.get("ref") not in note:
        note = (note + " @ " + str(source["ref"])).strip()
    return kind, note


def result_row(work, result):
    events = events_for(result.get("run_id"))
    verdict = next((e for e in reversed(events) if e.get("type") == "verdict"), {})
    kind, note = source_fields(events)
    return {
        "name": work["name"], "group": work["group"], "run_id": result.get("run_id"),
        "status": verdict.get("status", result.get("status")), "tier": verdict.get("tier"),
        "source": kind, "source_note": note,
        "rules": [e["rule_id"] for e in events if e.get("type") == "rule_applied"],
        "original_tier": work["original_tier"],
        # step4.run_one's error fields, so report.latest_results never keeps a
        # superseded revive row's stale error line
        **{k: result[k] for k in ("install_ok", "error", "location", "restored_to_era", "after")
           if k in result},
    }


def todo_rows(limit=None, here=HERE, out=OUT):
    tests, c001 = selected(here)
    seen = {r["name"] for r in read_jsonl(out)}
    rows = [r for r in tests + c001 if r["name"] not in seen]
    return rows[:limit], len(seen), tests, c001


def run(limit=None):
    todo, seen, tests, c001 = todo_rows(limit)
    print_counts(tests, c001)
    print("rerun: %d to run, %d already recorded" % (len(todo), seen), flush=True)
    gate, oom = Gate(), OomWatcher()
    done, paused = [], threading.Event()

    def one(row):
        if disk_low():
            paused.set()
            return
        level = gate.acquire()
        if level is None:
            return
        try:
            fn = run_tests if row["group"] == "tests" else run_behavior
            result = fn(row, gate, oom, level)
        except Exception as exc:
            append_jsonl(TRANSIENT, {"name": row["name"], "group": row["group"],
                                     "error": str(exc)[:400]})
        else:
            saved = result_row(row, result)
            append_jsonl(OUT, saved)
            done.append(saved)
            print("%d %s %s %s" % (len(done), saved["name"], saved["status"], saved["tier"]),
                  flush=True)
        finally:
            gate.release()

    with ThreadPoolExecutor(START) as executor:
        list(executor.map(one, todo))
    oom.close()
    if gate.stopped.is_set():
        print("STOP: infra failure repeated at 1 container; recorded=%d" % len(done), flush=True)
        return 4
    if paused.is_set():
        print("PAUSE: free space under 1.5 GB; recorded=%d" % len(done), flush=True)
        return 3
    print("DONE rerun recorded=%d" % len(done), flush=True)
    return 0


def write_report(out=OUT, path=REPORT):
    rows = read_jsonl(out)
    before = collections.Counter(r["original_tier"] for r in rows)
    after = collections.Counter(r.get("tier") or "(no verdict tier)" for r in rows)
    tiers = sorted(set(before) | set(after))
    lines = ["# Broken-on-3.13 re-run report", "", "## Tiers before vs after", ""]
    lines += table([[tier, before[tier], after[tier]] for tier in tiers],
                   ["tier", "before", "after"])
    moved = sorted((r for r in rows if r["original_tier"] != r.get("tier")),
                   key=lambda r: r["name"].lower())
    lines += ["", "## Moved", ""]
    lines += table([[r["name"], "%s -> %s" % (r["original_tier"], r.get("tier")),
                     ", ".join(r.get("rules") or []) or "-", r.get("source_note") or "-"]
                    for r in moved], ["name", "before -> after", "rules applied", "source note"])
    for tier in BROUGHT_BACK:
        names = sorted(r["name"] for r in rows if r.get("tier") == tier)
        lines += ["", "## %s (%d)" % (tier, len(names)), "", ", ".join(names) or "(none)"]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("wrote %s (%d rows)" % (path, len(rows)))


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] not in ("select", "dry-run", "run", "report"):
        raise SystemExit("usage: rerun.py select|dry-run|run [N]|report")
    cmd = argv[0]
    if cmd in ("select", "dry-run"):
        tests, c001 = selected()
        print_counts(tests, c001)
        if cmd == "select":
            for row in tests + c001:
                print("%s\t%s\t%s" % (row["group"], row["name"], row["original_tier"]))
        else:
            for row in tests + c001:
                print(shell_command(row))
    elif cmd == "run":
        raise SystemExit(run(int(argv[1]) if len(argv) > 1 else None))
    else:
        write_report()


if __name__ == "__main__":
    main()
