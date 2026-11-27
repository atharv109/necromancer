"""Alias_Table — the single source of truth for unittest alias renames.

Scope and intent (see .kiro/specs/t001-test-modernizer/design.md):

This module holds the 15-entry ``ALIAS_TABLE`` mapping each removed
``unittest.TestCase`` method alias to its exact modern equivalent, matching the
source rule ``r008`` so a test file and a non-test source file are modernized
identically.

``aliases_longest_first`` returns the alias names ordered so that a longer alias
always precedes any shorter alias that is a prefix of it (for example
``assertNotAlmostEquals`` before ``assertAlmostEquals`` and ``assertNotEquals``
before ``assertEquals``). Renaming in that order guarantees a prefix rename can
never corrupt the leading portion of a longer alias.

This table defines data only; the Alias_Rename transform that applies it lives
in ``engine/modernize/transforms.py``.
"""
from __future__ import annotations

# Each supported removed unittest.TestCase alias mapped to its exact modern
# one-to-one equivalent (Req 3.1). Must match source rule r008 byte-for-byte.
ALIAS_TABLE: dict[str, str] = {
    "assertEquals": "assertEqual",
    "assertNotEquals": "assertNotEqual",
    "assertAlmostEquals": "assertAlmostEqual",
    "assertNotAlmostEquals": "assertNotAlmostEqual",
    "failUnless": "assertTrue",
    "failIf": "assertFalse",
    "failUnlessEqual": "assertEqual",
    "failIfEqual": "assertNotEqual",
    "failUnlessRaises": "assertRaises",
    "failUnlessAlmostEqual": "assertAlmostEqual",
    "failIfAlmostEqual": "assertNotAlmostEqual",
    "assert_": "assertTrue",
    "assertRegexpMatches": "assertRegex",
    "assertNotRegexpMatches": "assertNotRegex",
    "assertRaisesRegexp": "assertRaisesRegex",
}


def aliases_longest_first() -> list[str]:
    """Return the alias names ordered longest-first.

    Sorting by descending length ensures that whenever one alias is a prefix of
    another (e.g. ``assertEquals`` is a prefix of ``assertEqualsSomething`` or,
    more concretely here, ``assertAlmostEquals`` of ``assertNotAlmostEquals``
    once reversed), the longer name is renamed first and the shorter rename can
    no longer match the already-rewritten text. The secondary ``str`` sort key
    keeps the ordering deterministic among aliases of equal length.
    """
    return sorted(ALIAS_TABLE, key=lambda alias: (-len(alias), alias))
