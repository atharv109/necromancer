import json
import sys
from pathlib import Path

FUNNEL = Path(__file__).resolve().parents[1] / "probe" / "funnel"
sys.path.insert(0, str(FUNNEL))

import batch
import guard
import report


def write_jsonl(path, rows):
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


def test_strike_counting_quarantines_second_without_guard_drop(tmp_path, monkeypatch):
    monkeypatch.setattr(guard, "host_free_bytes", lambda: None)
    gate = guard.Gate(tmp_path / "level", tmp_path / "infra", notify=lambda _: None)
    strikes = guard.OomStrikes(tmp_path / "oom.jsonl", tmp_path / "quarantine.md")

    assert strikes.hit("heavy", "era", "exit 137") is None
    gate.infra(8, "exit 137")
    assert gate.level == 4

    reason = strikes.hit("heavy", "revive", "OOM kill")
    assert reason == "quarantined: container memory cap hit twice (era, revive)"
    assert gate.level == 4  # callers do not call infra for a quarantine
    assert [r["step"] for r in guard.read_jsonl(tmp_path / "oom.jsonl")] == ["era", "revive"]
    assert "heavy" in (tmp_path / "quarantine.md").read_text(encoding="utf-8")


def test_batch_mark_offsets_and_reuses_latest_on_resume(tmp_path):
    for name, count in zip(batch.FILES, (3, 2, 1, 4)):
        (tmp_path / name).write_text("{}\n" * count, encoding="utf-8")
    marked = batch.mark(2, tmp_path)
    assert marked["offsets"] == dict(zip(batch.FILES, (3, 2, 1, 4)))
    assert batch.mark(2, tmp_path) == marked
    assert json.loads((tmp_path / "batches.json").read_text())["2"] == marked

    batch.mark(3, tmp_path)
    try:
        batch.mark(2, tmp_path)
    except SystemExit as exc:
        assert "already complete" in str(exc)
    else:
        raise AssertionError("a completed batch mark was reused")


def test_batch_offsets_split_and_combined_prefers_rerun(tmp_path):
    (tmp_path / "batches.json").write_text(json.dumps({"2": {"offsets": {
        "has-tests.jsonl": 1, "era.jsonl": 1, "revive.jsonl": 1}}}), encoding="utf-8")
    has = [{"name": "one"}, {"name": "two"}]
    era = [{"name": "one"}, {"name": "two"}]
    rev = [{"name": "one", "status": "failed"}, {"name": "two", "status": "failed"}]
    views = report.batch_views(tmp_path, has, era, rev)
    assert [r["name"] for r in views["batch 1"]["rev"]] == ["one"]
    assert [r["name"] for r in views["batch 2"]["rev"]] == ["two"]
    latest = report.latest_results(rev, [{"name": "one", "status": "revived", "tier": "revived"}])
    assert latest[0]["status"] == "revived"


def test_targets_use_latest_packages_across_both_batches():
    original = [
        {"name": "old", "run_id": "r1", "status": "failed", "error": "No module named 'gone'"},
        {"name": "new", "run_id": "r2", "status": "failed", "error": "No module named 'shared'"},
    ]
    combined = report.latest_results(original, [
        {"name": "old", "run_id": "r3", "status": "failed", "error": "No module named 'shared'"}
    ])
    families = report.failure_families(combined)
    assert families[0][0] == "ModuleNotFoundError: shared"
    assert {r["name"] for r in families[0][1]} == {"old", "new"}
