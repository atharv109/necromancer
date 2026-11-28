"""Backward-compatibility of the extended run-event contract.

Covers c001 Property 11: a run event that carries none of the new behavior
fields still validates against the committed, extended schema, and a c001 event
sequence written through EventWriter preserves the append-only invariants (seq
from 0 by +1, strictly increasing ts).
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st
from jsonschema import Draft202012Validator

REPO = Path(__file__).resolve().parents[2]
SCHEMA = json.loads(
    (REPO / "contract" / "run-event.schema.json").read_text(encoding="utf-8"))
VALIDATOR = Draft202012Validator(SCHEMA)
LOCAL_SCHEMA = json.loads(
    (Path(__file__).parent / "fixtures" / "run-event.local.schema.json")
    .read_text(encoding="utf-8"))


def _legacy_verdict(status, reason):
    return {"ts": "2026-11-28T09:00:00.000Z", "run_id": "legacy-run",
            "seq": 0, "pkg": "pkg", "type": "verdict", "status": status,
            "reason": reason, "before": {"passed": 0, "failed": 0, "errors": 0},
            "after": {"passed": 1, "failed": 0, "errors": 0}}


# Feature: c001-behavior-match, Property 11: Legacy events remain valid under the extended contract
# Validates: Requirements 7.3, 7.4
@settings(max_examples=100)
@given(st.sampled_from(["revived", "partial", "failed", "blocked", "already_works"]),
       st.text(min_size=3, max_size=40))
def test_legacy_verdict_still_valid(status, reason):
    event = _legacy_verdict(status, reason)
    VALIDATOR.validate(event)
    assert "behavior_matched" not in event
    assert "behavior_calls_kept" not in event


def test_local_schema_copy_has_behavior_fields():
    # The local copy mirrors the committed schema incl. the c001 additions.
    clause = next(
        c for c in LOCAL_SCHEMA["allOf"]
        if c.get("then", {}).get("properties", {}).get("type", {}).get("const")
        == "verdict")
    props = clause["then"]["properties"]
    assert "behavior_matched" in props
    assert "behavior_calls_kept" in props
    assert "behavior_first_mismatch" in props
    type_enum = LOCAL_SCHEMA["properties"]["type"]["enum"]
    assert "behavior_call" in type_enum


# Feature: c001-behavior-match, Property 11: Legacy events remain valid under the extended contract
# Validates: Requirements 7.3, 7.4
def test_event_sequence_preserves_append_only_invariants(tmp_path, monkeypatch):
    import engine.events as events
    monkeypatch.setattr(events, "_RUNS", tmp_path)
    w = events.EventWriter("c001-seq-run", "pkg")
    w.write("run_started", version="1.0", python="3.13")
    for i in range(10):
        w.write("behavior_call", index=i + 1, call=f"m.f{i}()",
                recorded=str(i), replayed=str(i), matched=True)
    w.write("verdict", status="revived",
            reason="behavior matched", before={"passed": 0, "failed": 0, "errors": 0},
            after={"passed": 10, "failed": 0, "errors": 0},
            behavior_matched=True,
            behavior_calls_kept=10, behavior_calls_matched=10, behavior_calls_dropped=0)
    lines = [json.loads(ln) for ln in
             (tmp_path / "c001-seq-run" / "events.jsonl")
             .read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert [e["seq"] for e in lines] == list(range(len(lines)))
    tss = [datetime.fromisoformat(e["ts"]) for e in lines]
    assert tss == sorted(tss)
    assert len(set(tss)) == len(tss)
    # Every event validated through the writer (would have raised otherwise).
    for e in lines:
        VALIDATOR.validate(e)
