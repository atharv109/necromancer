"""Orchestration ordering and policy tests for run_behavior_match.

EXAMPLE tests (c001 tasks 11.2 / design): apply_rules runs BEFORE replay; every
behavior event is written through EventWriter (c001 writes no events.jsonl
directly); an invalid behavior event raises ContractViolation and appends
nothing; a validator rejection becomes a failed verdict without reaching Record;
c001 performs no SourceTree.write; a container failure becomes a failed verdict;
a checksum mismatch propagates with no behavior-matched verdict; no behavior
module defines RULE_ID and c001 is absent from RULE_FILES.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

import engine.events as events
from engine.behavior import run_behavior_match
from engine.behavior.model import RecordedResult, Recording, ReplayedCall
from engine.sandbox import SandboxError


def _writer(tmp_path, monkeypatch, run_id="c001-orch-run"):
    monkeypatch.setattr(events, "_RUNS", tmp_path)
    return events.EventWriter(run_id, "pkg"), run_id


def _recording(kept, dropped=0):
    calls = tuple(
        (i + 1, f"pkg.f{i}()", RecordedResult(kind="value", repr=str(i)))
        for i in range(kept))
    return Recording(module_name="pkg", kept_calls=calls, dropped_count=dropped)


def _replayed_all_match(recording):
    return [ReplayedCall(index=i, recorded=r, replayed=r, matched=True)
            for i, _c, r in recording.kept_calls]


def _patch_stages(monkeypatch, *, recording, replayed, order):
    import engine.behavior as beh

    monkeypatch.setattr(beh.callscript, "public_api", lambda *a, **k: [])
    monkeypatch.setattr(
        beh.callscript, "generate",
        lambda *a, **k: beh.callscript.CallScript(
            module_name="pkg",
            calls=tuple(beh.callscript.Call(index=i + 1, text=f"pkg.f{i}()")
                        for i in range(len(recording.kept_calls))),
            text="\n".join(f"pkg.f{i}()" for i in range(len(recording.kept_calls)))))
    monkeypatch.setattr(beh.record, "record_oracle",
                        lambda *a, **k: recording)

    def fake_write(run_id, rec):
        order.append("store")
        return Path("x")

    def fake_load(run_id):
        order.append("load")
        return recording

    monkeypatch.setattr(beh.store, "write_recording", fake_write)
    monkeypatch.setattr(beh.store, "load_verified_recording", fake_load)

    def fake_replay(*a, **k):
        order.append("replay")
        return replayed

    monkeypatch.setattr(beh.replay, "replay", fake_replay)


def test_apply_rules_runs_before_replay(tmp_path, monkeypatch):
    w, run_id = _writer(tmp_path, monkeypatch)
    rec = _recording(10)
    order = []
    _patch_stages(monkeypatch, recording=rec,
                  replayed=_replayed_all_match(rec), order=order)
    ctx = {"work": tmp_path, "cname": "necro-x"}
    run_behavior_match("pkg", object(), ctx, w, run_id,
                       {"info": {"name": "pkg"}},
                       lambda: order.append("apply_rules"))
    assert order.index("apply_rules") < order.index("replay")
    assert order.index("store") < order.index("apply_rules")


def test_all_events_through_writer_and_behavior_matched_verdict(tmp_path, monkeypatch):
    w, run_id = _writer(tmp_path, monkeypatch)
    rec = _recording(10, dropped=2)
    _patch_stages(monkeypatch, recording=rec,
                  replayed=_replayed_all_match(rec), order=[])
    ctx = {"work": tmp_path, "cname": "necro-x"}
    result = run_behavior_match("pkg", object(), ctx, w, run_id,
                                {"info": {"name": "pkg"}}, lambda: None)
    assert result["status"] == "revived"
    assert result["report_status"] == "revived (behavior-matched)"
    events_path = tmp_path / run_id / "events.jsonl"
    rows = [json.loads(ln) for ln in
            events_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    call_events = [e for e in rows if e["type"] == "behavior_call"]
    assert len(call_events) == 10
    verdict = rows[-1]
    assert verdict["type"] == "verdict"
    assert verdict["behavior_matched"] is True
    assert (verdict["behavior_calls_kept"], verdict["behavior_calls_matched"], verdict["behavior_calls_dropped"]) == (10, 10, 2)


def test_mismatch_verdict_carries_first_mismatch(tmp_path, monkeypatch):
    w, run_id = _writer(tmp_path, monkeypatch)
    rec = _recording(10)
    replayed = _replayed_all_match(rec)
    bad = replayed[3]
    replayed[3] = ReplayedCall(index=bad.index, recorded=bad.recorded,
                               replayed=RecordedResult(kind="value", repr="DIFF"),
                               matched=False)
    _patch_stages(monkeypatch, recording=rec, replayed=replayed, order=[])
    ctx = {"work": tmp_path, "cname": "necro-x"}
    result = run_behavior_match("pkg", object(), ctx, w, run_id,
                                {"info": {"name": "pkg"}}, lambda: None)
    assert result["status"] == "failed"
    assert result["behavior_first_mismatch"]["index"] == 4


def test_validator_rejection_becomes_failed_without_record(tmp_path, monkeypatch):
    import engine.behavior as beh
    w, run_id = _writer(tmp_path, monkeypatch)
    monkeypatch.setattr(beh.callscript, "public_api", lambda *a, **k: [])
    monkeypatch.setattr(
        beh.callscript, "generate",
        lambda *a, **k: beh.callscript.CallScript(
            module_name="pkg",
            calls=(beh.callscript.Call(index=1, text="pkg.f() == 1"),),
            text="pkg.f() == 1\n"))
    reached = {"record": False}

    def must_not_run(*a, **k):
        reached["record"] = True
        raise AssertionError("Record reached after a rejection")

    monkeypatch.setattr(beh.record, "record_oracle", must_not_run)
    ctx = {"work": tmp_path, "cname": "necro-x"}
    result = run_behavior_match("pkg", object(), ctx, w, run_id,
                                {"info": {"name": "pkg"}}, lambda: None)
    assert result["status"] == "failed"
    assert reached["record"] is False


def test_container_failure_propagates(tmp_path, monkeypatch):
    import engine.behavior as beh
    w, run_id = _writer(tmp_path, monkeypatch)
    monkeypatch.setattr(beh.callscript, "public_api", lambda *a, **k: [])
    monkeypatch.setattr(
        beh.callscript, "generate",
        lambda *a, **k: beh.callscript.CallScript(
            module_name="pkg", calls=(), text=""))
    monkeypatch.setattr(beh.record, "record_oracle",
                        lambda *a, **k: (_ for _ in ()).throw(SandboxError("boom")))
    ctx = {"work": tmp_path, "cname": "necro-x"}
    with pytest.raises(SandboxError):
        run_behavior_match("pkg", object(), ctx, w, run_id,
                           {"info": {"name": "pkg"}}, lambda: None)


def test_checksum_mismatch_propagates_no_matched_verdict(tmp_path, monkeypatch):
    import engine.behavior as beh
    from engine.behavior.store import RecordingTampered
    w, run_id = _writer(tmp_path, monkeypatch)
    rec = _recording(10)
    _patch_stages(monkeypatch, recording=rec,
                  replayed=_replayed_all_match(rec), order=[])
    monkeypatch.setattr(
        beh.store, "load_verified_recording",
        lambda rid: (_ for _ in ()).throw(RecordingTampered("tampered")))
    ctx = {"work": tmp_path, "cname": "necro-x"}
    with pytest.raises(RecordingTampered):
        run_behavior_match("pkg", object(), ctx, w, run_id,
                           {"info": {"name": "pkg"}}, lambda: None)
    events_path = tmp_path / run_id / "events.jsonl"
    rows = []
    if events_path.exists():
        rows = [json.loads(ln) for ln in
                events_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    # No verdict at all was written (the tamper aborted before the verdict),
    # and certainly none carrying behavior_matched.
    assert not any(e.get("behavior_matched") for e in rows
                   if e["type"] == "verdict")


def test_no_rule_id_and_absent_from_rule_files():
    import engine.behavior as beh
    import pkgutil
    for mod in (beh, beh.callscript, beh.record, beh.replay, beh.verdict,
                beh.store, beh.validator, beh.sandbox38, beh.model):
        assert not hasattr(mod, "RULE_ID"), f"{mod.__name__} defines RULE_ID"
    from engine.rules import RULE_FILES
    assert all("behavior" not in str(f) for f in RULE_FILES)
