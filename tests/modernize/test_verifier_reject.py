"""Rejection + failed-check naming tests for ``engine.modernize.verifier``.

Covers task 8.3 of the t001-test-modernizer spec.

**Feature: t001-test-modernizer, Property 5: Rejection and restoration on any
violated invariant** — **Validates: Requirements 6.2, 7.2, 7.3, 8.2, 9.1, 9.2**

Property 5 is about *rejection and restoration*. This file owns the
``verify``-side half of it: for any candidate ``modernized`` that is tampered
relative to the honest re-application of ``transforms_applied`` to the pristine
set, ``verify`` must REJECT (``accepted is False``) and ``VerifierResult.
failed_check`` must name the failing check (Req 9.3). The *restoration* half
(restoring pristine bytes on rejection, Req 9.1) lives in
``engine/modernize/__init__.py``'s ``try_modernize`` / ``_restore_test_files``
and in the write-containment property (task 9.3, Property 6); ``verify`` itself
is pure and performs no writes, so it is tested here only for the
reject-and-name behavior, with no on-disk assertions.

Scope coordination with task 9.3 (activation / containment): 9.3 asserts the
on-disk files are restored to pristine byte-for-byte after a rejection; this
file asserts the verifier's verdict and ``failed_check`` label that *drive* that
restoration. No overlap, no gap.

A structural finding about the verifier's check order is documented and pinned
by ``test_counts_and_literals_branches_unreachable_by_candidate_tamper`` below:
because all three checks compare the same independent re-application
(``reapplied``) against the same ``modernized`` candidate, and byte-identity is
checked first, any tamper that changes ``modernized`` relative to ``reapplied``
trips ``byte_identity`` first. A tampered candidate alone can therefore never
reach the ``counts`` or ``literals`` branch — those branches are defensive
redundancy that only an independent change to the *pristine side* could ever
exercise, which no candidate tamper can produce. This is a property of the
engine's design, reported (not fixed) per the task's instructions.
"""
from __future__ import annotations

from pathlib import Path

from hypothesis import HealthCheck, assume, given, settings
from hypothesis import strategies as st

from engine.modernize import analysis
from engine.modernize.transforms import AliasRename, MovedImport, OpenMode
from engine.modernize.verifier import verify


# ``verify`` takes ``work`` and ``name`` only to re-run the container-backed
# Two_To_Three transform, and only when ``"two_to_three"`` is among the applied
# categories. Every module generated here is valid Python 3.13 with NO Python 2
# syntax, and the honest modernization below applies only the three pure
# host-only transforms, so ``two_to_three`` never appears in
# ``transforms_applied``; the verifier's independent re-application therefore
# stays entirely on the host and never shells into Docker. A placeholder work
# dir and name are inert.
#
# (The tier's own ``transforms.apply_all`` always invokes the Two_To_Three
# container runner regardless of input, so it is deliberately NOT used here:
# this test exercises ``verify`` in isolation on the host-only path, which is
# the surface task 8.3 targets.)
_WORK = Path("/tmp/necro-verifier-reject-does-not-exist")
_NAME = "verifier-reject-test"

# The three pure, host-only transforms, in TRANSFORM_SET order. Two_To_Three is
# intentionally omitted (it needs Docker); see the note above.
_HOST_TRANSFORMS = (AliasRename(), MovedImport(), OpenMode())


# --- generators for valid Python 3.13 test modules --------------------------
#
# These mirror the grammar in test_analysis.py: unittest.TestCase modules with
# ``test_*`` methods whose bodies hold assertion statements over literal
# arguments, plus imports / open-mode calls that the pure host-only transforms
# actually rewrite. Keeping the modules transform-sensitive means the honest
# re-application is a real modernization (non-empty ``transforms_applied``),
# not a trivial no-op, so the byte-identity comparison is meaningful.


def _literal_arg() -> st.SearchStrategy[str]:
    """Source text for one literal assertion argument the transforms leave be."""
    return st.one_of(
        st.integers(min_value=-1000, max_value=1000).map(str),
        st.booleans().map(str),
        st.sampled_from(["0.5", "1.0", "3.14"]),
        st.from_regex(r"'[a-z]{1,5}'", fullmatch=True),
    )


@st.composite
def _assert_stmt(draw: st.DrawFn) -> str:
    """One assertion statement line (bare ``assert`` or a ``self.assert*`` call)."""
    kind = draw(st.sampled_from(["bare", "call"]))
    if kind == "bare":
        return f"        assert {draw(_literal_arg())}\n"
    # Use aliases so the Alias_Rename transform actually changes the module.
    method = draw(
        st.sampled_from(["assertEquals", "assertEqual", "failUnless", "assertTrue"])
    )
    nargs = draw(st.integers(min_value=1, max_value=3))
    args = ", ".join(draw(_literal_arg()) for _ in range(nargs))
    return f"        self.{method}({args})\n"


@st.composite
def _test_method(draw: st.DrawFn, index: int) -> str:
    """A ``test_*`` method with one or more assertion statements."""
    n = draw(st.integers(min_value=1, max_value=4))
    body = "".join(draw(_assert_stmt()) for _ in range(n))
    return f"    def test_{index}(self):\n{body}"


@st.composite
def _test_module(draw: st.DrawFn) -> str:
    """A valid Python 3.13 ``unittest.TestCase`` module the transforms rewrite."""
    imports = "import unittest\n"
    if draw(st.booleans()):
        imports += "from collections import Mapping\n"
    n_methods = draw(st.integers(min_value=1, max_value=3))
    methods = "".join(draw(_test_method(i)) for i in range(n_methods))
    if draw(st.booleans()):
        body = "        f = open('data.txt', 'U')\n        f.close()\n"
    else:
        body = "        pass\n"
    tail = f"    def test_open(self):\n{body}"
    return f"{imports}\n\nclass T(unittest.TestCase):\n{methods}{tail}"


@st.composite
def _pristine_set(draw: st.DrawFn) -> dict[str, str]:
    """A ``{rel: source}`` pristine test-file set of 1–3 modules."""
    modules = draw(st.lists(_test_module(), min_size=1, max_size=3))
    return {f"test_{i}.py": src for i, src in enumerate(modules)}


def _honest(pristine: dict[str, str]) -> tuple[dict[str, str], list[str]]:
    """The honest host-only modernization and the categories that changed a file.

    Applies the three pure host-only transforms in TRANSFORM_SET order over the
    running set, exactly as ``apply_all`` would for the non-container
    categories, and records a category name iff it altered some file. This
    reproduces the Modernizer's own output and ``transforms_applied`` for inputs
    that need no Python 2 conversion — without invoking the Two_To_Three
    container — so the verifier's independent re-application matches it
    byte-for-byte on the host.
    """
    texts = dict(pristine)
    applied: list[str] = []
    for transform in _HOST_TRANSFORMS:
        after = {rel: transform.apply(src) for rel, src in texts.items()}
        if any(after[rel] != texts[rel] for rel in texts):
            applied.append(transform.name)
        texts = after
    return texts, applied


# --- control: the honest re-application is accepted -------------------------


@settings(max_examples=100, suppress_health_check=[HealthCheck.too_slow])
@given(_pristine_set())
def test_honest_reapplication_is_accepted(pristine: dict[str, str]):
    """Control: an untampered candidate (the honest modernization) is accepted.

    Grounds the rejection cases below — it shows the generator produces inputs
    the verifier *would* accept, so each rejection is caused by the tamper and
    not by a malformed starting point.
    """
    modernized, applied = _honest(pristine)
    result = verify(pristine, modernized, applied, _WORK, _NAME)
    assert result.accepted is True
    assert result.failed_check is None


# --- Property 5: tampered candidates are rejected, failed_check named --------
#
# Each tamper below mutates the honest ``modernized`` candidate. The task frames
# three tamper kinds mapped to three intended branches:
#   * inject an extra byte   -> intended "byte_identity"
#   * drop an assertion      -> intended "counts"
#   * change a literal value -> intended "literals"
# All three are *byte* differences from the honest re-application, and
# byte-identity is the first check, so all three legitimately land on
# ``failed_check == "byte_identity"``. That is the correct, specified behavior
# (Req 6.2 fires first); the count/literal branches are provably unreachable by
# candidate tamper and are documented as a finding in the dedicated test below.


def _inject_byte(text: str) -> str:
    """Tamper: append a comment line — a pure extra byte, still parseable."""
    return text + "\n# injected\n"


def _drop_assertion(text: str) -> str | None:
    """Tamper: remove one ``self.assert*`` / bare ``assert`` line.

    Returns None when the module has no removable assertion line, so the caller
    can skip inputs where this tamper is a no-op.
    """
    lines = text.splitlines(keepends=True)
    for i, ln in enumerate(lines):
        stripped = ln.strip()
        if stripped.startswith("self.assert") or stripped.startswith("assert "):
            del lines[i]
            return "".join(lines)
    return None


def _change_literal(text: str) -> str | None:
    """Tamper: change an expected literal value (``, 1`` arg ``1`` -> ``999``).

    Rewrites the first standalone integer literal appearing as an assertion
    argument. Returns None when there is none to change.
    """
    import re

    # A digit run that is an argument (preceded by ``(`` or ``, ``) — crude but
    # enough to flip one expected value in the generated modules.
    m = re.search(r"([(,] ?)(\d+)", text)
    if m is None:
        return None
    start, end = m.span(2)
    return text[:start] + "999999" + text[end:]


@settings(max_examples=150, suppress_health_check=[HealthCheck.too_slow])
@given(_pristine_set(), st.sampled_from(["inject", "drop", "literal"]))
def test_tampered_candidate_is_rejected(
    pristine: dict[str, str], tamper: str
):
    """Feature: t001-test-modernizer, Property 5: Rejection and restoration on
    any violated invariant.

    For any candidate modernization tampered relative to the honest
    re-application, ``verify`` rejects it and names the failed check. Because
    every tamper is a byte difference and byte-identity is checked first, the
    named check is ``byte_identity`` — the first violated invariant (Req 6.2).

    Validates: Requirements 6.2, 7.2, 7.3, 8.2, 9.1, 9.2
    """
    modernized, applied = _honest(pristine)

    # Tamper one file of the candidate set.
    rel = sorted(modernized)[0]
    if tamper == "inject":
        tampered_text: str | None = _inject_byte(modernized[rel])
    elif tamper == "drop":
        tampered_text = _drop_assertion(modernized[rel])
    else:
        tampered_text = _change_literal(modernized[rel])

    # Discard inputs where this tamper is a no-op (nothing to drop / change):
    # there is then no violation to detect, which is out of this property's
    # scope. ``assume`` marks these as invalid rather than vacuously-passing, so
    # the reported passing count reflects only genuinely-tampered candidates.
    assume(tampered_text is not None and tampered_text != modernized[rel])

    candidate = dict(modernized)
    candidate[rel] = tampered_text

    result = verify(pristine, candidate, applied, _WORK, _NAME)

    # Rejected (Req 9.1/9.2 side effects are driven by this verdict).
    assert result.accepted is False
    # The reason names a real check (Req 9.3).
    assert result.failed_check in {"byte_identity", "counts", "literals"}
    # Every candidate tamper is a byte difference, and byte-identity runs first.
    assert result.failed_check == "byte_identity"
    assert result.byte_identity_ok is False


def test_missing_file_in_candidate_rejected_on_byte_identity():
    """A candidate missing a path the re-application produces is rejected.

    The byte-identity check requires the path *sets* to match, so dropping a
    whole file (not just bytes within one) is also a ``byte_identity`` failure.
    """
    pristine = {
        "test_a.py": (
            "import unittest\n\n\nclass T(unittest.TestCase):\n"
            "    def test_x(self):\n        self.assertEquals(a, 1)\n"
        ),
        "test_b.py": (
            "import unittest\n\n\nclass T(unittest.TestCase):\n"
            "    def test_y(self):\n        self.assertEquals(b, 2)\n"
        ),
    }
    modernized, applied = _honest(pristine)
    candidate = {"test_a.py": modernized["test_a.py"]}  # drop test_b.py

    result = verify(pristine, candidate, applied, _WORK, _NAME)
    assert result.accepted is False
    assert result.failed_check == "byte_identity"


# --- FINDING: the counts / literals rejection branches are unreachable -------
#     by a tampered candidate alone (check-order property of verify).


def test_counts_and_literals_branches_unreachable_by_candidate_tamper():
    """Finding (reported, not a bug fix): ``verify``'s check order makes the
    ``counts`` and ``literals`` rejection branches unreachable by tampering only
    the ``modernized`` candidate.

    ``verify`` derives the pristine-side value of ALL THREE checks from the same
    independent re-application ``reapplied``, and compares it against the same
    ``modernized`` candidate. Byte-identity runs first and requires
    ``reapplied == modernized`` byte-for-byte over an identical path set. If that
    passes, the counts and literal multisets computed from ``reapplied`` and
    ``modernized`` are necessarily equal (they are computed from byte-identical
    text by the deterministic ``analysis`` helpers), so ``counts_ok`` and
    ``literals_ok`` can never be False once the ``counts`` / ``literals`` code is
    reached. Conversely, any candidate tamper that would change a count or a
    literal is itself a byte difference, so it trips ``byte_identity`` first.

    This test pins that reasoning concretely: a candidate that drops an assertion
    (a count change) and one that changes a literal are BOTH reported as
    ``byte_identity`` — not ``counts`` / ``literals`` — confirming the branches
    are defensive redundancy rather than independently reachable via candidate
    tamper. Only an independent change to the *pristine side* of a check (which
    no candidate tamper can cause) could ever exercise them.

    Per the task instructions this is reported as a finding; the engine is NOT
    modified.
    """
    pristine = {
        "test_a.py": (
            "import unittest\n\n\nclass T(unittest.TestCase):\n"
            "    def test_x(self):\n"
            "        self.assertEquals(a, 1)\n"
            "        self.assertEquals(b, 2)\n"
        )
    }
    modernized, applied = _honest(pristine)
    rel = "test_a.py"

    # A dropped assertion changes assert_call_count — yet it is reported as a
    # byte_identity failure, because byte-identity is checked first.
    dropped = _drop_assertion(modernized[rel])
    assert dropped is not None and dropped != modernized[rel]
    # Sanity: the drop really would change the count the "counts" check guards.
    assert analysis.assert_call_count({rel: dropped}) != (
        analysis.assert_call_count({rel: modernized[rel]})
    )
    res_drop = verify(pristine, {rel: dropped}, applied, _WORK, _NAME)
    assert res_drop.failed_check == "byte_identity"
    assert res_drop.failed_check != "counts"

    # A changed literal changes the expected-literal multiset — yet it too is
    # reported as a byte_identity failure.
    changed = _change_literal(modernized[rel])
    assert changed is not None and changed != modernized[rel]
    assert analysis.expected_literals({rel: changed}) != (
        analysis.expected_literals({rel: modernized[rel]})
    )
    res_lit = verify(pristine, {rel: changed}, applied, _WORK, _NAME)
    assert res_lit.failed_check == "byte_identity"
    assert res_lit.failed_check != "literals"
