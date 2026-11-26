"""Example tests for the two closed sets that bound the Modernizer tier.

These pin the single sources of truth to their exact contents so the tier
cannot be widened by accident:

* ``TRANSFORM_NAMES`` (engine.modernize.transforms) — the four transform
  category names (Req 2.1).
* ``FIXER_SUBSET`` (engine.modernize.twoto3) — the eight 2to3 fixer names
  (Req 4.1).
"""
from engine.modernize.transforms import TRANSFORM_NAMES
from engine.modernize.twoto3 import FIXER_SUBSET


def test_transform_names_are_exactly_the_four_categories():
    """TRANSFORM_NAMES equals exactly the four category names (Req 2.1)."""
    assert TRANSFORM_NAMES == frozenset(
        {"alias_rename", "two_to_three", "moved_import", "open_mode"}
    )


def test_fixer_subset_is_exactly_the_eight_fixers():
    """FIXER_SUBSET equals exactly the eight fixer names (Req 4.1)."""
    assert FIXER_SUBSET == (
        "print",
        "except",
        "raise",
        "ne",
        "numliterals",
        "unicode",
        "has_key",
        "dict",
    )
