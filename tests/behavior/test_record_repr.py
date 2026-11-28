"""Pure-core tests for stable_repr, exception shaping, and the filter.

Covers c001 Properties 4, 5, and 6: stable_repr is deterministic and
variation-masked, exceptions are shaped as type name plus message, and the
nondeterminism filter keeps exactly the reproducible calls. No Docker; these
exercise the pure functions in engine/behavior/record.py.
"""
from __future__ import annotations

from hypothesis import given, settings
from hypothesis import strategies as st

from engine.behavior.record import (
    nondeterminism_filter, recorded_raised, recorded_value, stable_repr)
from engine.behavior.model import RecordedResult


class _AddrObj:
    """An object with the default address-bearing repr."""


# Values spanning the generator pool the design calls for.
_values = st.recursive(
    st.one_of(
        st.integers(), st.floats(allow_nan=False), st.booleans(),
        st.none(), st.text()),
    lambda children: st.one_of(
        st.lists(children), st.tuples(children),
        st.frozensets(st.one_of(st.integers(), st.text())),
        st.dictionaries(st.one_of(st.integers(), st.text()), children)),
    max_leaves=12)


# Feature: c001-behavior-match, Property 4: Stable repr is deterministic and variation-masked
# Validates: Requirements 3.4, 5.3
@settings(max_examples=100)
@given(_values)
def test_stable_repr_deterministic(value):
    assert stable_repr(value) == stable_repr(value)


# Feature: c001-behavior-match, Property 4: Stable repr is deterministic and variation-masked
# Validates: Requirements 3.4, 5.3
def test_stable_repr_masks_object_address():
    a, b = _AddrObj(), _AddrObj()
    # Two distinct objects at (almost certainly) different addresses render the
    # same once the hex address is masked.
    assert stable_repr(a) == stable_repr(b)
    assert "0xADDR" in stable_repr(a) or " at ADDR" in stable_repr(a)


# Feature: c001-behavior-match, Property 4: Stable repr is deterministic and variation-masked
# Validates: Requirements 3.4, 5.3
@settings(max_examples=100)
@given(st.sets(st.integers(), min_size=0, max_size=8))
def test_stable_repr_set_order_invariant(items):
    # Building the same set from a shuffled list gives the same stable repr.
    import random
    shuffled = list(items)
    random.shuffle(shuffled)
    assert stable_repr(set(items)) == stable_repr(set(shuffled))


@settings(max_examples=100)
@given(st.dictionaries(st.integers(), st.integers(), max_size=8))
def test_stable_repr_dict_order_invariant(d):
    reordered = dict(reversed(list(d.items())))
    assert stable_repr(d) == stable_repr(reordered)


_exc_types = st.sampled_from([ValueError, TypeError, KeyError, RuntimeError,
                              ZeroDivisionError, AttributeError])


# Feature: c001-behavior-match, Property 5: Exceptions are shaped as type name plus message
# Validates: Requirements 3.5, 5.3
@settings(max_examples=100)
@given(_exc_types, st.text())
def test_exception_shaping(exc_type, message):
    exc = exc_type(message)
    result = recorded_raised(exc)
    assert result.kind == "raised"
    assert result.repr == f"{exc_type.__name__}: {exc}"


def test_recorded_value_carries_stable_repr():
    assert recorded_value([1, 2, 3]) == RecordedResult(kind="value", repr="[1, 2, 3]")


def _result(kind, rep):
    return RecordedResult(kind=kind, repr=rep)


# Feature: c001-behavior-match, Property 6: The nondeterminism filter keeps exactly the reproducible calls
# Validates: Requirements 4.1, 4.2, 4.3, 4.4
@settings(max_examples=100)
@given(st.dictionaries(
    st.integers(min_value=1, max_value=30),
    st.tuples(st.text(max_size=5), st.text(max_size=5)),
    max_size=20))
def test_nondeterminism_filter(pairs):
    run_a = {i: _result("value", a) for i, (a, _b) in pairs.items()}
    run_b = {i: _result("value", b) for i, (_a, b) in pairs.items()}
    calls = {i: f"m.f{i}()" for i in pairs}
    rec = nondeterminism_filter("m", run_a, run_b, calls)
    kept_indices = {idx for idx, _c, _r in rec.kept_calls}
    expected_kept = {i for i, (a, b) in pairs.items() if a == b}
    assert kept_indices == expected_kept
    assert rec.dropped_count == len(pairs) - len(expected_kept)
    # Kept calls carry the identical result and are in index order.
    for idx, call, result in rec.kept_calls:
        assert result == run_a[idx] == run_b[idx]
        assert call == calls[idx]
    assert [i for i, _c, _r in rec.kept_calls] == sorted(kept_indices)


def test_filter_drops_index_present_in_only_one_run():
    run_a = {1: _result("value", "x"), 2: _result("value", "y")}
    run_b = {1: _result("value", "x")}
    rec = nondeterminism_filter("m", run_a, run_b, {1: "m.f()", 2: "m.g()"})
    assert {i for i, _c, _r in rec.kept_calls} == {1}
    assert rec.dropped_count == 1
