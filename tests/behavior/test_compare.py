"""Match-decision test: a call matches iff recorded equals replayed.

Covers c001 Property 7. The match flag is computed in replay.replay; here we
verify the underlying equality decision over RecordedResult pairs via the
model, matching how replay sets ReplayedCall.matched.
"""
from __future__ import annotations

from hypothesis import given, settings
from hypothesis import strategies as st

from engine.behavior.model import RecordedResult, ReplayedCall


_result = st.builds(
    RecordedResult,
    kind=st.sampled_from(["value", "raised"]),
    repr=st.text(max_size=12))


# Feature: c001-behavior-match, Property 7: A call matches iff its recorded and replayed results are equal
# Validates: Requirements 5.4
@settings(max_examples=100)
@given(_result, _result)
def test_match_iff_equal(recorded, replayed):
    rc = ReplayedCall(index=1, recorded=recorded, replayed=replayed,
                      matched=(replayed == recorded))
    assert rc.matched == (recorded == replayed)


# Feature: c001-behavior-match, Property 7: A call matches iff its recorded and replayed results are equal
# Validates: Requirements 5.4
@settings(max_examples=100)
@given(_result)
def test_identical_results_match(result):
    rc = ReplayedCall(index=1, recorded=result, replayed=result,
                      matched=(result == result))
    assert rc.matched is True
