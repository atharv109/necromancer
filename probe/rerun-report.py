#!/usr/bin/env python3
"""Re-run table: verdict, rules applied, transforms applied, before -> after.

Reads the newest runs/<id>/events.jsonl per package in probe/rerun-t13-list.txt
and writes probe/rerun-report.md with one markdown row per package.
Transforms for a revived-(tests-modernized) run come from the verdict's
tests_modernized / modernize_transforms fields; the test diff can be
reconstructed from work/pristine_src vs work/src in the run dir.
"""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]


def read_run(d):
    baseline = {}
    verdict = None
    rules = []
    for ln in (d / "events.jsonl").read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            e = json.loads(ln)
        except Exception:
            continue
        if e.get("type") == "baseline":
            baseline = e
        if e.get("type") == "verdict":
            verdict = e
        if e.get("type") == "rule_applied":
            rules.append(e.get("rule_id", ""))
    return baseline, verdict, rules


def main():
    list_file = sys.argv[1] if len(sys.argv) > 1 \
        else ROOT / "probe" / "rerun-t13-list.txt"
    wanted = [x.strip() for x in
              pathlib.Path(list_file).read_text(encoding="utf-8").splitlines()
              if x.strip()]
    wanted_lower = {p.lower() for p in wanted}
    latest = {}
    for d in sorted((ROOT / "runs").glob("2026-*/"), reverse=True):
        ef = d / "events.jsonl"
        if not ef.exists():
            continue
        baseline, verdict, rules = read_run(d)
        if verdict is None or not verdict.get("pkg"):
            continue
        key = verdict["pkg"].lower()
        if key in wanted_lower and key not in latest:
            latest[key] = (d.name, baseline, verdict, rules)

    rows = []
    for pkg in wanted:
        key = pkg.lower()
        if key not in latest:
            rows.append("| " + pkg + " | no verdict recorded | - | - | - |")
            continue
        name, baseline, verdict, rules = latest[key]
        status = verdict.get("status", "?")
        if status == "revived" and verdict.get("tests_modernized"):
            verdict_disp = "revived (tests modernized)"
        else:
            verdict_disp = status
        transforms = ", ".join(verdict.get("modernize_transforms") or []) or "-"
        before = verdict.get("before") or {}
        after = verdict.get("after") or {}
        delta = "%d -> %d" % (before.get("passed", 0), after.get("passed", 0))
        rows.append("| " + pkg + " | " + verdict_disp + " | "
                    + (", ".join(rules) if rules else "-") + " | " + transforms
                    + " | " + delta + " |")

    out = [
        "# Re-run table (rule list: " + str(list_file) + ")",
        "",
        "| package | verdict | rules applied | transforms applied | tests passed before -> after |",
        "|---|---|---|---|---|",
    ] + rows
    (ROOT / "probe" / "rerun-report.md").write_text(
        "\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(rows))
    return 0


if __name__ == "__main__":
    main()
