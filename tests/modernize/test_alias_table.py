"""Example tests for the Alias_Table (Req 3.1).

Feature: t001-test-modernizer, task 2.2.

These assert that ``engine.modernize.alias_table`` holds exactly the 15 removed
``unittest.TestCase`` aliases mapped to their modern equivalents, and that
``aliases_longest_first()`` orders the names so no alias is ever preceded by a
shorter alias that is a prefix of it (which would let a prefix rename corrupt a
longer alias).
"""
from __future__ import annotations

from engine.modernize.alias_table import ALIAS_TABLE, aliases_longest_first

# The 15 mappings exactly as specified in requirements Req 3.1 / design.md.
# Kept as an independent literal here so the test fails loudly if the shipped
# table drifts from the spec.
EXPECTED_MAPPINGS: dict[str, str] = {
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


def test_alias_table_has_exactly_fifteen_entries() -> None:
    assert len(ALIAS_TABLE) == 15


def test_alias_table_mappings_present_and_exact() -> None:
    # Every expected alias is present and maps to the exact modern equivalent,
    # and there are no extra aliases beyond the expected set.
    assert ALIAS_TABLE == EXPECTED_MAPPINGS


def test_alias_table_mappings_checked_individually() -> None:
    # Pinpoints which specific alias drifted if the whole-dict compare fails.
    for alias, modern in EXPECTED_MAPPINGS.items():
        assert alias in ALIAS_TABLE, f"missing alias: {alias}"
        assert ALIAS_TABLE[alias] == modern, (
            f"{alias} maps to {ALIAS_TABLE[alias]!r}, expected {modern!r}"
        )


def test_aliases_longest_first_covers_every_alias_exactly_once() -> None:
    ordered = aliases_longest_first()
    assert sorted(ordered) == sorted(ALIAS_TABLE)
    assert len(ordered) == len(set(ordered)) == len(ALIAS_TABLE)


def test_aliases_longest_first_is_non_increasing_in_length() -> None:
    ordered = aliases_longest_first()
    lengths = [len(name) for name in ordered]
    assert lengths == sorted(lengths, reverse=True), ordered


def test_aliases_longest_first_no_prefix_precedes_its_longer_alias() -> None:
    # The core safety property: for any two aliases where one is a prefix of the
    # other, the longer one must come first in the ordering.
    ordered = aliases_longest_first()
    position = {name: i for i, name in enumerate(ordered)}
    for shorter in ALIAS_TABLE:
        for longer in ALIAS_TABLE:
            if shorter != longer and longer.startswith(shorter):
                assert position[longer] < position[shorter], (
                    f"{shorter!r} (prefix) precedes longer alias {longer!r}"
                )


def test_aliases_longest_first_concrete_prefix_pairs() -> None:
    # Concrete cases named in the spec/design.
    ordered = aliases_longest_first()
    position = {name: i for i, name in enumerate(ordered)}
    assert position["assertNotAlmostEquals"] < position["assertAlmostEquals"]
    assert position["assertNotEquals"] < position["assertEquals"]
