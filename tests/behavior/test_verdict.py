"""Verdict tests: the behavior-matched threshold and first-mismatch report.

Covers c001 Property 8 (behavior-matched exactly at the threshold) and
Property 9 (a mismatch failure reports the first mismatching call), plus the
ten-call-floor edge case for every kept count in 0..9.
"""
from __future__ import annotations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from engine.behavior.model import RecordedResult, Recording, ReplayedCall
from engine.behavior.verdict import MIN_KEPT, decide


def _recording(kept, dropped=0):
    calls = tuple(
        (i + 1, f"m.f{i}()", RecordedResult(kind="value", repr=str(i)))
        for i in range(kept))
    return Recording(module_name="m", kept_calls=calls, dropped_count=dropped)


def _replayed(recording, matched_flags):
    out = []
    for (index, _call, recorded), ok in zip(recording.kept_calls, matched_flags):
        replayed = recorded if ok else RecordedResult(kind="value", repr="DIFF")
        out.append(ReplayedCall(index=index, recorded=recorded,
                                replayed=replayed, matched=ok))
    return out


# Feature: c001-behavior-match, Property 8: The verdict is behavior-matched exactly at the threshold
# Validates: Requirements 6.1, 6.2, 6.3, 6.5
@settings(max_examples=100)
@given(st.integers(min_value=0, max_value=25),
       st.integers(min_value=0, max_value=5),
       st.data())
def test_verdict_threshold(kept, dropped, data):
    flags = data.draw(st.lists(st.booleans(), min_size=kept, max_size=kept))
    rec = _recording(kept, dropped)
    bv = decide(rec, _replayed(rec, flags))
    matched = sum(flags)
    expect_revived = (matched == kept and kept >= MIN_KEPT)
    if expect_revived:
        assert bv.status == "revived"
        assert bv.report_status == "revived (behavior-matched)"
    else:
        assert bv.status == "failed"
        assert bv.report_status == "failed"
    # Counts are always reported (Req 6.2).
    assert bv.kept == kept
    assert bv.matched == matched
    assert bv.dropped == dropped


# Feature: c001-behavior-match, Property 8: The verdict is behavior-matched exactly at the threshold
# Validates: Requirements 6.1, 6.2, 6.3, 6.5
@pytest.mark.parametrize("kept", list(range(0, MIN_KEPT)))
def test_ten_call_floor_fails_even_when_all_match(kept):
    rec = _recording(kept)
    bv = decide(rec, _replayed(rec, [True] * kept))
    assert bv.status == "failed"
    assert bv.matched == kept
    assert str(kept) in bv.reason


def test_exactly_ten_all_match_is_revived():
    rec = _recording(MIN_KEPT)
    bv = decide(rec, _replayed(rec, [True] * MIN_KEPT))
    assert bv.report_status == "revived (behavior-matched)"


# Feature: c001-behavior-match, Property 9: A mismatch failure reports the first mismatching call
# Validates: Requirements 6.4
@settings(max_examples=100)
@given(st.integers(min_value=MIN_KEPT, max_value=25), st.data())
def test_first_mismatch_reported(kept, data):
    flags = data.draw(st.lists(st.booleans(), min_size=kept, max_size=kept))
    # Guarantee at least one mismatch.
    if all(flags):
        flags[data.draw(st.integers(min_value=0, max_value=kept - 1))] = False
    rec = _recording(kept)
    replayed = _replayed(rec, flags)
    bv = decide(rec, replayed)
    assert bv.status == "failed"
    expected_first = min(i + 1 for i, ok in enumerate(flags) if not ok)
    assert bv.first_mismatch is not None
    assert bv.first_mismatch["index"] == expected_first
    fm = next(r for r in replayed if r.index == expected_first)
    assert bv.first_mismatch["recorded"] == fm.recorded.repr
    assert bv.first_mismatch["replayed"] == fm.replayed.repr


def test_zero_kept_fails_without_crash():
    rec = _recording(0)
    bv = decide(rec, [])
    assert bv.status == "failed"
    assert bv.kept == 0
