"""Property tests for the Verifier trust boundary (accept path).

Scope (task 8.2 of .kiro/specs/t001-test-modernizer/): the three ACCEPT-path
checks of ``engine.modernize.verifier.verify`` — that a legitimately
modernized test-file set passes all three invariants:

* Property 2 — the Verifier's own independent re-application of the applied
  categories is byte-for-byte identical to the Modernizer's output, so the
  byte-identity check passes (Requirements 6.1, 6.3);
* Property 3 (verify side) — the test-function count and the assert-call count
  are unchanged across the whole set (Requirements 7.1, 7.4);
* Property 4 — the multiset of literal expected values in assertions is
  unchanged (Requirements 2.4, 5.3, 8.1, 8.3).

The REJECT path (tampered candidates named by ``failed_check``) belongs to
task 8.3 and is deliberately NOT exercised here.

Approach (no Docker; deterministic on the host)
------------------------------------------------
``verify`` re-applies the reported ``transforms_applied`` categories. Only
``two_to_three`` leaves the host (it shells into a ``python:3.12-slim``
container); the other three categories — ``alias_rename``, ``moved_import``,
``open_mode`` — are pure host-only text rewrites. To keep these property tests
container-free and deterministic we:

1. Generate scenarios that exercise ONLY the three host-only categories (the
   generated modules contain no Python 2 syntax, so ``two_to_three`` never
   changes a file and is never reported as applied). The modules stay parseable
   on Python 3.13, which the AST-based count/literal invariants require.
2. Monkeypatch ``TwoToThree.run`` to an identity no-op as a belt-and-braces
   guard, so neither ``transforms.apply_all`` (used to honestly produce the
   ``modernized`` input) nor ``verify``'s independent re-application can ever
   reach the container, even if a generated module incidentally looked like
   Python 2.

The ``modernized`` input is produced the honest way: by running
``transforms.apply_all`` on the generated pristine set (with ``TwoToThree``
disabled), then feeding its output and the reported ``transforms_applied`` into
``verify``. ``verify`` must ACCEPT — all three checks pass.
"""
from __future__ import annotations

from pathlib import Path

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from engine.modernize import analysis, transforms
from engine.modernize.alias_table import ALIAS_TABLE
from engine.modernize.transforms import TwoToThree
from engine.modernize.verifier import verify


# ---------------------------------------------------------------------------
# Container guard: make TwoToThree a pure identity no-op for every test here.
#
# With this autouse fixture in place, the ``two_to_three`` category can never
# change a file, so it is never reported in ``transforms_applied`` and
# ``verify``'s re-application never invokes the Docker container. ``apply_all``
# still *calls* ``TwoToThree.run`` during its before/after comparison; routing
# that to identity keeps the whole suite host-only and deterministic.
# ---------------------------------------------------------------------------
@pytest.fixture(autouse=True)
def _no_container(monkeypatch):
    monkeypatch.setattr(
        TwoToThree,
        "run",
        lambda self, texts, work, name: dict(texts),
        raising=True,
    )


# ``verify`` needs a ``work`` dir and a package ``name`` only to re-run
# TwoToThree; with the no-op patch above these are never touched, but pass real
# values so nothing depends on their being unused.
_WORK = Path(".")
_NAME = "pkg-under-test"


# ---------------------------------------------------------------------------
# Generators: valid Python 3.13 unittest modules that exercise exactly the
# three host-only transform categories.
# ---------------------------------------------------------------------------

# Assertion method names: the removed unittest aliases plus their modern
# targets. Using an alias lets Alias_Rename legitimately change the module;
# either form is still an assertion call, so neither the assert count nor the
# literal multiset changes.
_ASSERT_METHODS: tuple[str, ...] = tuple(ALIAS_TABLE) + tuple(
    sorted(set(ALIAS_TABLE.values()))
)


def _literal_arg() -> st.SearchStrategy[str]:
    """Source text for one literal assertion argument.

    Restricted to literals none of the three host-only transforms ever touch
    (ints, floats, bools, plain single-quoted ASCII strings), so the literal
    multiset is byte-for-byte preserved across a legitimate modernization.
    """
    return st.one_of(
        st.integers(min_value=-1000, max_value=1000).map(str),
        st.booleans().map(str),
        st.sampled_from(["0.5", "1.0", "3.14", "2.0"]),
        st.from_regex(r"'[a-z]{0,6}'", fullmatch=True),
    )


@st.composite
def _assert_stmt(draw: st.DrawFn) -> str:
    """One assertion statement line inside a test method."""
    kind = draw(st.sampled_from(["bare", "call"]))
    if kind == "bare":
        return f"        assert {draw(_literal_arg())}\n"
    method = draw(st.sampled_from(_ASSERT_METHODS))
    nargs = draw(st.integers(min_value=0, max_value=3))
    args = ", ".join(draw(_literal_arg()) for _ in range(nargs))
    return f"        self.{method}({args})\n"


@st.composite
def _test_method(draw: st.DrawFn, index: int) -> str:
    """A ``test_*`` method with zero or more assertion statements."""
    n = draw(st.integers(min_value=0, max_value=4))
    body = "".join(draw(_assert_stmt()) for _ in range(n))
    if not body:
        body = "        pass\n"
    return f"    def test_{index}(self):\n{body}"


# Optional module-level imports the Moved_Import transform rewrites. None of
# them is an assertion, so they never affect the counts or the literal multiset.
_MOVED_IMPORTS: tuple[str, ...] = (
    "from collections import Mapping\n",
    "from flask.ext.sql import db\n",
    "import flask.ext.login\n",
)


@st.composite
def _test_module(draw: st.DrawFn) -> str:
    """A valid Python 3.13 ``unittest.TestCase`` module.

    Carries optional moved-imports and an optional ``open(..., 'U')`` call so a
    legitimate modernization genuinely changes the module (exercising
    alias_rename / moved_import / open_mode) while leaving the test count, the
    assert count, and the literal multiset fixed. Contains no Python 2 syntax,
    so ``two_to_three`` never applies.
    """
    imports = "import unittest\n"
    for line in draw(
        st.lists(st.sampled_from(_MOVED_IMPORTS), max_size=2, unique=True)
    ):
        imports += line

    n_methods = draw(st.integers(min_value=1, max_value=4))
    methods = "".join(draw(_test_method(i)) for i in range(n_methods))

    extra = ""
    if draw(st.booleans()):
        # An ``open(..., 'U')`` call Open_Mode rewrites; not an assertion.
        extra = "        f = open('data.txt', 'U')\n"
    open_body = extra if extra else "        pass\n"

    return (
        f"{imports}\n\nclass T(unittest.TestCase):\n"
        f"{methods}"
        f"    def test_open(self):\n{open_body}"
    )


@st.composite
def _pristine_set(draw: st.DrawFn) -> dict[str, str]:
    """A ``{rel: source}`` pristine test-file set of one to four modules."""
    modules = draw(st.lists(_test_module(), min_size=1, max_size=4))
    return {f"test_{i}.py": src for i, src in enumerate(modules)}


# ---------------------------------------------------------------------------
# Property 2: Verifier re-application determinism (byte-identity)
# ---------------------------------------------------------------------------
@settings(max_examples=150, suppress_health_check=[HealthCheck.too_slow])
@given(_pristine_set())
def test_verify_accepts_legitimate_modernization_byte_identity(pristine):
    """Feature: t001-test-modernizer, Property 2: Verifier re-application
    determinism (byte-identity).

    For any pristine test-file set, the files the Modernizer produces are
    byte-for-byte identical to the files the Verifier produces when it
    independently re-applies the same Transforms_Applied to the pristine set,
    so the byte-identity check passes and the modernization is accepted.

    Validates: Requirements 6.1, 6.3
    """
    modernized, applied = transforms.apply_all(pristine, _WORK, _NAME)

    result = verify(pristine, modernized, applied, _WORK, _NAME)

    assert result.byte_identity_ok is True
    assert result.accepted is True
    assert result.failed_check is None
    # two_to_three never changes a parseable-py3 module, so it is never applied.
    assert "two_to_three" not in applied


# ---------------------------------------------------------------------------
# Property 3 (verify side): test-function and assert-call count invariance
# ---------------------------------------------------------------------------
@settings(max_examples=150, suppress_health_check=[HealthCheck.too_slow])
@given(_pristine_set())
def test_verify_accepts_count_invariant_modernization(pristine):
    """Feature: t001-test-modernizer, Property 3: Test-function and assert-call
    count invariance (verify side).

    For any pristine test-file set, a legitimate modernization preserves both
    the Test_Function_Count and the Assert_Call_Count across the whole set, so
    the Verifier's count-invariance check passes.

    Validates: Requirements 7.1, 7.4
    """
    modernized, applied = transforms.apply_all(pristine, _WORK, _NAME)

    result = verify(pristine, modernized, applied, _WORK, _NAME)

    assert result.counts_ok is True
    assert result.accepted is True
    # The invariant the check encodes, asserted independently of verify().
    assert analysis.test_function_count(modernized) == (
        analysis.test_function_count(pristine)
    )
    assert analysis.assert_call_count(modernized) == (
        analysis.assert_call_count(pristine)
    )


# ---------------------------------------------------------------------------
# Property 4: expected-literal multiset invariance
# ---------------------------------------------------------------------------
@settings(max_examples=150, suppress_health_check=[HealthCheck.too_slow])
@given(_pristine_set())
def test_verify_accepts_literal_multiset_invariant_modernization(pristine):
    """Feature: t001-test-modernizer, Property 4: Expected-literal multiset
    invariance.

    For any pristine test-file set, a legitimate modernization produces a
    modernized set whose multiset of Expected_Literal values equals the
    pristine multiset exactly, so the Verifier's literal-invariance check
    passes.

    Validates: Requirements 2.4, 5.3, 8.1, 8.3
    """
    modernized, applied = transforms.apply_all(pristine, _WORK, _NAME)

    result = verify(pristine, modernized, applied, _WORK, _NAME)

    assert result.literals_ok is True
    assert result.accepted is True
    # The invariant the check encodes, asserted independently of verify().
    assert analysis.expected_literals(modernized) == (
        analysis.expected_literals(pristine)
    )
