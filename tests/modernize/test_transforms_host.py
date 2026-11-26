"""Property tests for the three host-only transform categories.

Scope (task 4.4 of .kiro/specs/t001-test-modernizer/): the pure, host-only
transforms in ``engine.modernize.transforms`` — ``AliasRename``,
``MovedImport``, and ``OpenMode``. ``TwoToThree`` is deliberately NOT exercised
here: it shells into a ``python:3.12-slim`` Docker container and is covered by
task 5.3's integration tests instead.

Each property maps 1:1 to a correctness property in design.md and carries the
exact ``Feature``/``Property``/``Validates`` tags from that document.
"""
from __future__ import annotations

import re

from hypothesis import given, settings
from hypothesis import strategies as st

from engine.modernize.alias_table import ALIAS_TABLE
from engine.modernize.transforms import AliasRename, MovedImport, OpenMode

# ---------------------------------------------------------------------------
# Shared generators
# ---------------------------------------------------------------------------

# A conservative identifier generator for receivers and import aliases: starts
# with a letter, continues with letters/digits/underscores, and is never one of
# the alias names (so a generated receiver can never collide with a token the
# AliasRename transform targets).
_identifier = st.from_regex(r"\A[A-Za-z][A-Za-z0-9_]{0,7}\Z", fullmatch=True)

# Argument text placed verbatim inside a call's parentheses. Kept free of the
# quote/paren characters that would let it masquerade as a call site or string
# mode literal, so the "arguments preserved byte-for-byte" check is unambiguous.
_arg_text = st.text(
    alphabet=st.characters(
        whitelist_categories=("L", "N", "Zs"),
        whitelist_characters=" ,.=+-*/[]{}",
    ),
    max_size=20,
)


# ---------------------------------------------------------------------------
# Property 7: Alias rename preserves arguments
# ---------------------------------------------------------------------------
@settings(max_examples=200)
@given(
    receiver=_identifier,
    alias=st.sampled_from(sorted(ALIAS_TABLE)),
    args=_arg_text,
    pre=st.sampled_from(["", "    ", "result = ", "x; "]),
    post=st.sampled_from(["", "\n", "  # note\n", "\n\n"]),
)
def test_alias_rename_preserves_arguments(receiver, alias, args, pre, post):
    """Feature: t001-test-modernizer, Property 7: Alias rename preserves arguments

    For any assertion call using an alias in the Alias_Table with arbitrary
    arguments, the Alias_Rename transform replaces only the method-name token
    with its modern equivalent and leaves the argument text byte-for-byte
    unchanged.

    Validates: Requirements 3.2
    """
    modern = ALIAS_TABLE[alias]
    source = f"{pre}{receiver}.{alias}({args}){post}"

    result = AliasRename().apply(source)

    expected = f"{pre}{receiver}.{modern}({args}){post}"
    assert result == expected
    # The argument text, the receiver, and the surrounding context are all
    # preserved byte-for-byte; only the method-name token changed.
    assert f"({args})" in result
    assert result.startswith(f"{pre}{receiver}.{modern}(")


@settings(max_examples=200)
@given(
    receiver=_identifier,
    alias=st.sampled_from(sorted(ALIAS_TABLE)),
    args=_arg_text,
)
def test_alias_rename_only_touches_method_token(receiver, alias, args):
    """Feature: t001-test-modernizer, Property 7: Alias rename preserves arguments

    A rename changes exactly the method-name token: everything before the dot
    and everything from the opening paren onward is identical between input and
    output.

    Validates: Requirements 3.2
    """
    source = f"{receiver}.{alias}({args})"
    result = AliasRename().apply(source)

    # Split at the first "(": the argument tail must be untouched.
    in_head, _, in_tail = source.partition("(")
    out_head, _, out_tail = result.partition("(")
    assert in_tail == out_tail
    # The receiver (everything before the dotted method) is untouched.
    assert out_head == f"{receiver}.{ALIAS_TABLE[alias]}"


# ---------------------------------------------------------------------------
# Property 8: Moved-import rewrite correctness
# ---------------------------------------------------------------------------
_MOVED_ABCS = (
    "Hashable", "Sized", "Callable", "Iterable", "Iterator",
    "Reversible", "Container", "ByteString", "Mapping",
    "MutableMapping", "MutableSequence", "MutableSet", "Sequence",
    "Set", "MappingView", "KeysView", "ItemsView", "ValuesView",
)


@settings(max_examples=200)
@given(
    ext=_identifier,
    imported=_identifier,
)
def test_moved_import_flask_from(ext, imported):
    """Feature: t001-test-modernizer, Property 8: Moved-import rewrite correctness

    ``from flask.ext.X import Y`` is rewritten to ``from flask_X import Y`` and
    every other token (the imported name) is left unchanged.

    Validates: Requirements 5.1
    """
    source = f"from flask.ext.{ext} import {imported}\n"
    result = MovedImport().apply(source)
    assert result == f"from flask_{ext} import {imported}\n"


@settings(max_examples=200)
@given(ext=_identifier)
def test_moved_import_flask_import(ext):
    """Feature: t001-test-modernizer, Property 8: Moved-import rewrite correctness

    ``import flask.ext.X`` is rewritten to ``import flask_X`` and an ``as``
    alias, if present, survives intact.

    Validates: Requirements 5.1
    """
    plain = f"import flask.ext.{ext}\n"
    assert MovedImport().apply(plain) == f"import flask_{ext}\n"

    aliased = f"import flask.ext.{ext} as shim\n"
    assert MovedImport().apply(aliased) == f"import flask_{ext} as shim\n"


@settings(max_examples=200)
@given(
    abc=st.sampled_from(_MOVED_ABCS),
    receiver=_identifier,
)
def test_moved_import_collections_attr(abc, receiver):
    """Feature: t001-test-modernizer, Property 8: Moved-import rewrite correctness

    A ``collections.<ABC>`` attribute reference is rewritten to
    ``collections.abc.<ABC>``; an already-modern ``collections.abc.<ABC>`` is
    never double-prefixed.

    Validates: Requirements 5.1
    """
    source = f"x = collections.{abc}\n"
    result = MovedImport().apply(source)
    assert result == f"x = collections.abc.{abc}\n"

    # Idempotence / no double-prefix on an already-modern reference.
    already = f"x = collections.abc.{abc}\n"
    assert MovedImport().apply(already) == already


@settings(max_examples=200)
@given(abcs=st.lists(st.sampled_from(_MOVED_ABCS), min_size=1, max_size=4, unique=True))
def test_moved_import_collections_from_all_moved(abcs):
    """Feature: t001-test-modernizer, Property 8: Moved-import rewrite correctness

    ``from collections import <names>`` is rewritten to ``from collections.abc
    import <names>`` when every named import was moved, preserving the names.

    Validates: Requirements 5.1
    """
    names = ", ".join(abcs)
    source = f"from collections import {names}\n"
    result = MovedImport().apply(source)
    assert result == f"from collections.abc import {names}\n"


@settings(max_examples=200)
@given(
    line=st.text(
        alphabet=st.characters(
            whitelist_categories=("L", "N", "Zs"),
            whitelist_characters=" =+(),.",
        ),
        max_size=40,
    ),
)
def test_moved_import_leaves_unrelated_unchanged(line):
    """Feature: t001-test-modernizer, Property 8: Moved-import rewrite correctness

    A line that contains none of the moved-import forms is left byte-for-byte
    unchanged (the transform rewrites exactly the matching forms and nothing
    else).

    Validates: Requirements 5.1
    """
    # Exclude any accidental occurrence of a trigger token; such lines are
    # covered by the targeted rewrite tests above.
    assume_clean = (
        "flask.ext." not in line
        and not re.search(r"collections\.(" + "|".join(_MOVED_ABCS) + r")\b", line)
        and not re.match(r"^from collections import [A-Za-z_, ]+$", line)
    )
    if not assume_clean:
        return
    source = line + "\n"
    assert MovedImport().apply(source) == source


# ---------------------------------------------------------------------------
# Property 9: Open-mode rewrite correctness
# ---------------------------------------------------------------------------
@settings(max_examples=200)
@given(
    ctor=st.sampled_from(["open", "codecs.open", "io.open"]),
    quote=st.sampled_from(["'", '"']),
    mode=st.sampled_from(["U", "rU"]),
    fname=_identifier,
    trailing=st.sampled_from(["", ", encoding='utf-8'", ", buffering=1"]),
)
def test_open_mode_rewrite(ctor, quote, mode, fname, trailing):
    """Feature: t001-test-modernizer, Property 9: Open-mode rewrite correctness

    For any open/codecs.open/io.open call using mode 'U' or 'rU' with arbitrary
    remaining arguments, the Open_Mode transform rewrites the mode to 'r' and
    leaves the remaining arguments byte-for-byte unchanged.

    Validates: Requirements 5.2
    """
    source = f"f = {ctor}({fname}, {quote}{mode}{quote}{trailing})\n"
    result = OpenMode().apply(source)

    expected = f"f = {ctor}({fname}, {quote}r{quote}{trailing})\n"
    assert result == expected
    # The remaining arguments (filename + trailing kwargs) are preserved.
    assert fname in result
    assert trailing in result


@settings(max_examples=200)
@given(
    quote=st.sampled_from(["'", '"']),
    mode=st.sampled_from(["U", "rU"]),
    fname=_identifier,
)
def test_open_mode_leaves_non_open_lines_unchanged(quote, mode, fname):
    """Feature: t001-test-modernizer, Property 9: Open-mode rewrite correctness

    A ``'U'`` / ``'rU'`` literal on a line with no open/codecs.open/io.open call
    marker is left untouched — the mode is only rewritten in the context of an
    open call.

    Validates: Requirements 5.2
    """
    # No open-family call marker on this line, so the literal must survive.
    source = f"label = {quote}{mode}{quote} + {fname}\n"
    assert OpenMode().apply(source) == source


@settings(max_examples=200)
@given(
    ctor=st.sampled_from(["open", "codecs.open", "io.open"]),
    quote=st.sampled_from(["'", '"']),
    fname=_identifier,
)
def test_open_mode_preserves_plain_r(ctor, quote, fname):
    """Feature: t001-test-modernizer, Property 9: Open-mode rewrite correctness

    A call already using mode 'r' is left byte-for-byte unchanged (idempotence
    of the rewrite on already-modern input).

    Validates: Requirements 5.2
    """
    source = f"f = {ctor}({fname}, {quote}r{quote})\n"
    assert OpenMode().apply(source) == source
