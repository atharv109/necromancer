import json
import sys
from pathlib import Path

FUNNEL = Path(__file__).resolve().parents[1] / "probe" / "funnel"
sys.path.insert(0, str(FUNNEL))

import rerun


def write_jsonl(path, rows):
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


def test_selection_both_groups_and_excluded_tiers(tmp_path, monkeypatch):
    write_jsonl(tmp_path / "era.jsonl", [
        {"name": "broken", "version": "1", "collected": 2, "passed": 0, "failed": 2, "errors": 0},
        {"name": "fine", "version": "1", "collected": 2, "passed": 2, "failed": 0, "errors": 0},
    ])
    write_jsonl(tmp_path / "revive.jsonl", [
        {"name": "broken", "run_id": "r1", "status": "failed"},
        {"name": "fine", "run_id": "r2", "status": "already_works"},
        {"name": "abort", "status": "engine_abort"},
    ])
    write_jsonl(tmp_path / "behavior-revive.jsonl", [
        {"name": "calls", "version": "2", "status": "failed", "behavior_ran": False},
        {"name": "matched", "version": "2", "status": "revived", "behavior_ran": True},
    ])
    monkeypatch.setattr(rerun, "run_tier", lambda row, era: row["status"])
    monkeypatch.setattr(rerun, "btier", lambda row: rerun.C001_TIER if row["name"] == "calls" else "other")

    tests, c001 = rerun.selected(tmp_path)

    assert [(r["name"], r["original_tier"]) for r in tests] == [("broken", "failed")]
    assert [(r["name"], r["group"]) for r in c001] == [("calls", "c001")]


def test_resume_skips_names_already_recorded(tmp_path, monkeypatch):
    tests = [{"name": "a"}, {"name": "b"}]
    c001 = [{"name": "c"}]
    monkeypatch.setattr(rerun, "selected", lambda here: (tests, c001))
    out = tmp_path / "rerun.jsonl"
    write_jsonl(out, [{"name": "b"}])

    todo, seen, _, _ = rerun.todo_rows(here=tmp_path, out=out)

    assert [r["name"] for r in todo] == ["a", "c"]
    assert seen == 1


def test_report_counts_moved_and_brought_back_names(tmp_path):
    out = tmp_path / "rerun.jsonl"
    report = tmp_path / "report.md"
    write_jsonl(out, [
        {"name": "alpha", "original_tier": "failed", "tier": "revived", "rules": ["r011"],
         "source_note": "alpha.tar.gz"},
        {"name": "beta", "original_tier": "failed", "tier": "failed", "rules": [],
         "source_note": "beta.tar.gz"},
        {"name": "gamma", "original_tier": "partial", "tier": "restored to era", "rules": ["r011"],
         "source_note": "git.example/gamma"},
    ])

    rerun.write_report(out, report)
    text = report.read_text(encoding="utf-8")

    assert "| failed | 2 | 1 |" in text
    assert "| revived | 0 | 1 |" in text
    assert "alpha | failed -> revived | r011 | alpha.tar.gz" in text
    assert "beta | failed -> failed" not in text
    assert "## revived (1)\n\nalpha" in text
    assert "## restored to era (1)\n\ngamma" in text
    assert "## revived (tests modernized) (0)\n\n(none)" in text
    assert "## revived (behavior-matched) (0)\n\n(none)" in text
