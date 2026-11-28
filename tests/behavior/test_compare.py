"""Match-decision test (c001 Property 7, revised 2026-11-28): a call matches iff
its results are equal after normalization (install paths, NumPy 2 scalar
reprs), or both raised the same exception type. replay.replay sets
ReplayedCall.matched from compare.results_match.
"""
from __future__ import annotations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from engine.behavior.compare import results_match
from engine.behavior.model import RecordedResult

_result = st.builds(
    RecordedResult,
    kind=st.sampled_from(["value", "raised"]),
    repr=st.text(max_size=12))


def V(s):
    return RecordedResult("value", s)


def R(s):
    return RecordedResult("raised", s)


# Feature: c001-behavior-match, Property 7
# Validates: Requirements 5.4
@settings(max_examples=100)
@given(_result)
def test_identical_results_match(result):
    assert results_match(result, result)


@settings(max_examples=100)
@given(_result, _result)
def test_a_value_never_matches_a_raise(a, b):
    if a.kind != b.kind:
        assert not results_match(a, b)


@pytest.mark.parametrize("recorded, replayed", [
    (R("ValueError: max() arg is an empty sequence"),
     R("ValueError: max() iterable argument is empty")),
    (V("<module 'pkg.cmd' from '/tmp/venv/lib/python3.8/site-packages/pkg/cmd.py'>"),
     V("<module 'pkg.cmd' from '/tmp/.local/lib/python3.13/site-packages/pkg/cmd.py'>")),
    (V("5100.0"), V("np.float64(5100.0)")),
    (V("(1, True, [0.5])"), V("(np.int64(1), np.True_, [np.float32(0.5)])")),
])
def test_revised_matches(recorded, replayed):
    assert results_match(recorded, replayed)


@pytest.mark.parametrize("recorded, replayed", [
    (R("ValueError: bad"), R("TypeError: bad")),
    (V("[1, 'a', 'b']"), R("TypeError: 'classmethod' object is not callable")),
    (V("5100.0"), V("np.float64(5100.5)")),
    (V("'/tmp/venv/x'"), V("'/tmp/other/x'")),
    (R("ValueError: x"), R("MissingReplay: no result row")),
])
def test_real_differences_still_mismatch(recorded, replayed):
    assert not results_match(recorded, replayed)
