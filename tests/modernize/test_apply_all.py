"""Property tests for the whole-Transform_Set entry point ``apply_all``.

Scope (task 6.2 of .kiro/specs/t001-test-modernizer/): the closed
``TRANSFORM_SET`` registry and ``apply_all(pristine_tests, work, name)`` in
``engine.modernize.transforms``. Two correctness properties are exercised, each
tagged 1:1 with its statement in design.md:

* Property 1  — Transform idempotence (applying the set twice equals once; an
                already-modern set yields an empty Transforms_Applied list).
* Property 10 — Transform attribution (a category is listed iff it changed a
                file; the list is a subset of the four category names).

Docker avoidance
----------------
``apply_all`` routes its ``two_to_three`` leg through
``TwoToThree.run(texts, work, name)``, which shells into a ``python:3.12-slim``
Docker container (``twoto3.run_2to3_subset``). To exercise idempotence and
attribution over the HOST-ONLY categories deterministically and WITHOUT Docker,
these tests monkeypatch ``transforms.TwoToThree.run`` to a no-op that returns
its input texts unchanged (so the container is never invoked). With the 2to3 leg
neutralized, ``two_to_three`` never changes a file and so never appears in
``transforms_applied`` — which is exactly the host-only attribution behaviour we
want to pin down. The real container-backed 2to3 path is covered by task 5.3's
integration tests, not here.

``work`` and ``name`` are still passed through ``apply_all`` to the (patched)
``run``; the test supplies a throwaway ``Path`` and a label that the no-op
ignores, so no filesystem or container resource is touched.
"""
from __future__ import annotations

from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from engine.modernize import transforms
from engine.modernize.transforms import (
    TRANSFORM_NAMES,
    TRANSFORM_SET,
    TwoToThree,
    apply_all,
)

# A work directory and package label handed to apply_all. The patched
# TwoToThree.run ignores both, so these never reach a container or the disk.
_WORK = Path("unused-work-dir")
_NAME = "pkg"


@pytest.fixture(autouse=True)
def _no_docker_twoto3(monkeypatch):
    """Neutralize the only Docker-dependent transform for every test here.

    Replaces ``TwoToThree.run`` with a no-op that returns its ``texts`` argument
    unchanged, so ``apply_all`` never shells into the 2to3 container. This keeps
    idempotence and attribution deterministic and host-only; the real 2to3
    behaviour is exercised by the integration tests (task 5.3).
    """
    monkeypatch.setattr(
        TwoToThree, "run", lambda self, texts, work, name: texts
    )


# ---------------------------------------------------------------------------
# Generators: small Python test modules exercising the host-only categories.
# ---------------------------------------------------------------------------

# Statements that DO trigger one of the three host-only categories.
_alias_stmt = st.sampled_from(
    [
        "        self.assertEquals(a, b)\n",
        "        self.assertNotEquals(a, b)\n",
        "        self.failUnless(a)\n",
        "        self.assertRegexpMatches(s, p)\n",
    ]
)
_moved_import_stmt = st.sampled_from(
    [
        "from flask.ext.cache import Cache\n",
        "import flask.ext.sqlalchemy\n",
        "x = collections.Mapping\n",
        "from collections import Sequence\n",
    ]
)
_open_mode_stmt = st.sampled_from(
    [
        "        f = open(path, 'U')\n",
        "        f = open(path, 'rU')\n",
        '        f = io.open(path, "U")\n',
    ]
)

# Lines that trigger NOTHING (already-modern / inert).
_inert_stmt = st.sampled_from(
    [
        "        self.assertEqual(a, b)\n",
        "        self.assertTrue(a)\n",
        "        f = open(path, 'r')\n",
        "import os\n",
        "        value = 1 + 2\n",
        "        # a comment\n",
    ]
)

# Body lines mixing triggering and inert statements.
_body_line = st.one_of(
    _alias_stmt, _moved_import_stmt, _open_mode_stmt, _inert_stmt
)


@st.composite
def _test_module(draw):
    """A small, 3.13-parseable test module as a single ``{rel: text}`` file.

    The module always contains a ``TestCase`` subclass with one ``test_*``
    method whose body is a random mix of triggering and inert statements. The
    exact statements determine which host-only categories fire, which is what
    both properties inspect.
    """
    n = draw(st.integers(min_value=1, max_value=6))
    body = "".join(draw(_body_line) for _ in range(n))
    module = (
        "import collections\n"
        "import io\n"
        "import unittest\n"
        "\n"
        "class T(unittest.TestCase):\n"
        "    def test_it(self):\n"
        f"{body}"
        "        pass\n"
    )
    rel = draw(st.sampled_from(["tests/test_mod.py", "test_a.py", "a_test.py"]))
    return {rel: module}


# A multi-file variant to exercise the "changed at least one file" quantifier.
@st.composite
def _test_module_set(draw):
    count = draw(st.integers(min_value=1, max_value=3))
    merged: dict[str, str] = {}
    rels = ["tests/test_0.py", "tests/test_1.py", "tests/test_2.py"]
    for i in range(count):
        single = draw(_test_module())
        (text,) = single.values()
        merged[rels[i]] = text
    return merged


# ---------------------------------------------------------------------------
# Property 1: Transform idempotence
# ---------------------------------------------------------------------------
@settings(max_examples=150)
@given(pristine=_test_module_set())
def test_apply_all_is_idempotent(pristine):
    """Feature: t001-test-modernizer, Property 1: Transform idempotence

    For any test-file set, applying the full Transform_Set twice produces output
    byte-for-byte identical to applying it once (a fixed point), and re-applying
    the set to the already-modernized output changes nothing and yields an empty
    Transforms_Applied list.

    Validates: Requirements 2.3, 10.4, 11.1, 11.2
    """
    once, applied_once = apply_all(pristine, _WORK, _NAME)
    twice, applied_twice = apply_all(once, _WORK, _NAME)

    # Fixed point: a second pass over the modernized set reproduces it exactly.
    assert twice == once
    # Re-applying to an already-modernized set changes nothing (Req 11.2, 10.4).
    assert applied_twice == []


@settings(max_examples=150)
@given(pristine=_test_module_set())
def test_apply_all_on_already_modern_is_noop(pristine):
    """Feature: t001-test-modernizer, Property 1: Transform idempotence

    Running the Transform_Set on an already-modernized test set is a no-op: the
    texts are byte-for-byte unchanged and Transforms_Applied is empty (Req 2.3,
    11.2). This is the "yields an empty Transforms_Applied list" half of
    Property 1 in isolation.

    Validates: Requirements 2.3, 10.4, 11.1, 11.2
    """
    modern, _ = apply_all(pristine, _WORK, _NAME)

    again, applied = apply_all(modern, _WORK, _NAME)

    assert again == modern
    assert applied == []


# ---------------------------------------------------------------------------
# Property 10: Transform attribution
# ---------------------------------------------------------------------------
@settings(max_examples=200)
@given(pristine=_test_module_set())
def test_apply_all_attribution_subset_and_order(pristine):
    """Feature: t001-test-modernizer, Property 10: Transform attribution

    Transforms_Applied is always a subset of the four Transform_Set category
    names, contains no duplicates, and is ordered as the categories appear in
    TRANSFORM_SET.

    Validates: Requirements 2.2
    """
    _, applied = apply_all(pristine, _WORK, _NAME)

    assert set(applied) <= TRANSFORM_NAMES
    assert len(applied) == len(set(applied))

    registry_order = [t.name for t in TRANSFORM_SET]
    positions = [registry_order.index(name) for name in applied]
    assert positions == sorted(positions)


@settings(max_examples=200)
@given(pristine=_test_module_set())
def test_apply_all_attribution_iff_changed(pristine):
    """Feature: t001-test-modernizer, Property 10: Transform attribution

    A category appears in Transforms_Applied if and only if applying that single
    category changed at least one test file. This is checked by replaying each
    host-only category independently over the running set (in TRANSFORM_SET
    order) and comparing membership. The ``two_to_three`` leg is the patched
    no-op, so it must never appear.

    Validates: Requirements 2.2
    """
    modernized, applied = apply_all(pristine, _WORK, _NAME)
    applied_set = set(applied)

    # The no-op 2to3 leg changes nothing, so it must never be attributed.
    assert "two_to_three" not in applied_set

    # Replay each category independently over the running set, mirroring
    # apply_all's own fixed-order fold, and record whether it changed any file.
    running = dict(pristine)
    for transform in TRANSFORM_SET:
        before = running
        if isinstance(transform, TwoToThree):
            # Mirror the patched no-op used inside apply_all.
            after = before
        else:
            after = {rel: transform.apply(src) for rel, src in before.items()}
        changed = any(after[rel] != before[rel] for rel in before)
        assert (transform.name in applied_set) == changed
        running = after

    # The running fold must reproduce apply_all's own output byte-for-byte.
    assert running == modernized


@settings(max_examples=150)
@given(
    pristine=st.dictionaries(
        keys=st.sampled_from(["tests/test_a.py", "tests/test_b.py"]),
        values=st.sampled_from(
            [
                "import os\n",
                "x = 1\n",
                "        self.assertEqual(a, b)\n",
            ]
        ),
        min_size=1,
        max_size=2,
    )
)
def test_apply_all_no_change_gives_empty_attribution(pristine):
    """Feature: t001-test-modernizer, Property 10: Transform attribution

    When no category changes any file (inert / already-modern input), the
    Transforms_Applied list is empty and the texts are returned verbatim
    (Req 2.2, and the 10.4 empty-list behaviour).

    Validates: Requirements 2.2
    """
    modernized, applied = apply_all(pristine, _WORK, _NAME)

    assert applied == []
    assert modernized == pristine
