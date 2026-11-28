"""r012-configparser: SafeConfigParser / readfp removed in 3.12 -> ConfigParser / read_file.

Scope: Python 3.12 removed two long-deprecated `configparser` aliases, and both
remain absent in Python 3.13:

- `configparser.SafeConfigParser` -- an exact alias of `configparser.ConfigParser`
  since Python 3.2, removed in 3.12. It surfaces as an `AttributeError`
  (`module 'configparser' has no attribute 'SafeConfigParser'`) when used as a
  qualified attribute, or as an `ImportError`
  (`cannot import name 'SafeConfigParser' from 'configparser'`) when imported by
  name.
- `RawConfigParser.readfp()` -- an exact alias of `read_file()`, removed in 3.12.
  It surfaces as an `AttributeError` on its receiver
  (`'ConfigParser' object has no attribute 'readfp'`).

Because each removed name was an EXACT alias of its surviving counterpart,
rewriting each to its modern name is behavior-identical: the meaning of the
source is unchanged.

This rule edits ONLY the package's own NON-TEST source files (including `setup.py`
at the source root, which is non-test build source), and rewrites ONLY the exact
mapped alias forms recorded in ALIAS_MAP:

- `configparser.SafeConfigParser` (qualified attribute) -> `configparser.ConfigParser`;
- `from configparser import SafeConfigParser` in all of its forms (bare, aliased
  `as X`, and within a multi-name import list) -> `... ConfigParser ...`, with any
  alias and every other imported name and the list order preserved;
- `.readfp(` (method call on any receiver) -> `.read_file(`.

Everything outside those exact mapped alias forms goes to the refuse path: an
already-correct `configparser.ConfigParser` or `read_file`, any other
`configparser` usage the table does not cover, and an ambiguous bare
`SafeConfigParser` free name that was not imported unaliased, are each left
byte-for-byte unchanged. Each pattern is narrow, whitespace-tolerant, and
word-boundary anchored so a longer identifier such as
`configparser.SafeConfigParserFoo` or `.myreadfp(` is never touched. The rule
refuses rather than half-fixes; it never widens scope to force a pass.

Spec: .kiro/specs/r012-configparser/
"""

from __future__ import annotations

import ast
import re

from engine.guard import is_test_path

RULE_ID = "MR-2026-012-configparser"
TITLE = ("configparser.SafeConfigParser / RawConfigParser.readfp removed in "
         "Python 3.12 -> ConfigParser / read_file")
SPEC_PATH = ".kiro/specs/r012-configparser/"


def _rewrite_import_list(match: re.Match) -> str:
    """Replacement for row 1: rename only `SafeConfigParser` inside a multi-name
    `from configparser import ...` list, preserving every other imported name,
    any `as X` alias on the renamed name, and the list order.

    Each comma-delimited element's leading name is compared as a whole token,
    so only an element whose name is exactly
    `SafeConfigParser` (optionally `SafeConfigParser as X`) is rewritten to
    `ConfigParser` (keeping its `as X`). A name that merely contains those
    letters, such as `SafeConfigParserFoo`, is left untouched. Every element's
    original surrounding whitespace is preserved byte-for-byte by rewriting only
    its leading-name span.
    """
    names = match.group("names")
    rewritten_names = re.sub(
        r"(?P<prefix>(?:^|,)[ \t\r\n]*)SafeConfigParser\b",
        r"\g<prefix>ConfigParser",
        names,
    )
    whole = match.group(0)
    names_start = match.start("names") - match.start(0)
    names_end = match.end("names") - match.start(0)
    return whole[:names_start] + rewritten_names + whole[names_end:]


# ALIAS_MAP: the rule's single source of truth for what it may rewrite -- an
# ordered table of (Mapped_Form pattern -> modern-equivalent replacement)
# compiled regex/replacement pairs, the analog of r009's IMPORT_MAP. Each entry
# pairs a narrow, whitespace-tolerant, word-boundary-anchored pattern with the
# exact modern replacement, so only the precise alias shape it names matches and
# a longer identifier (`configparser.SafeConfigParserFoo`, `.myreadfp(`) is never
# touched.
#
# Ordering matters, mirroring how r009 orders its two-name `distutils.core`
# pattern before its single-name form:
#   - parenthesized and one-line multi-name lists are applied before the
#     single-name forms, so a narrow pattern can never partially rewrite one;
#   - the aliased single-name form is applied before the bare form, so the bare
#     pattern can never
#     mis-rewrite a longer import line;
#   - the whole from-import family (rows 1-3) is applied BEFORE the
#     qualified-attribute form (row 4), so the two never overlap;
#   - the `.readfp(` method-call rename (row 5) is independent of the others.
#
# A conditional sixth transform -- bare `SafeConfigParser` name -> `ConfigParser`
# in a file that imported the name unaliased (matched row 3) -- is NOT a table
# row because it is sound only per file; `apply` performs it separately (later
# subtasks 1.3-1.4).
ALIAS_MAP = (
    # Parenthesized import lists may span lines. Match only a conservative list
    # of imported names (with optional aliases and a trailing comma); if the
    # statement has any more complex shape it is refused unchanged.
    (
        re.compile(
            r"^(?P<lead>[ \t]*from[ \t]+configparser[ \t]+import[ \t]+\()"
            r"(?P<names>[ \t\r\n]*\w+(?:[ \t]+as[ \t]+\w+)?"
            r"(?:[ \t\r\n]*,[ \t\r\n]*\w+(?:[ \t]+as[ \t]+\w+)?)*"
            r"[ \t\r\n]*,?[ \t\r\n]*)\)(?P<trail>[ \t]*)$",
            re.MULTILINE,
        ),
        _rewrite_import_list,
    ),
    # Row 1: SafeConfigParser within a multi-name `from configparser import ...`
    # list. The pattern matches a whole line-anchored import whose name list has
    # at least one comma (the inner `(?:, ...)+` makes a second name mandatory),
    # so a single-name import (bare or aliased) does NOT match row 1 and falls to
    # rows 2-3 instead. `_rewrite_import_list` then renames only the
    # `SafeConfigParser` element to `ConfigParser`, preserving any `as X` alias on
    # it and every other imported name and the list order; `SafeConfigParserFoo`
    # is compared as a whole token and left untouched.
    (
        re.compile(
            r"^(?P<lead>[ \t]*from[ \t]+configparser[ \t]+import[ \t]+)"
            r"(?P<names>\w+(?:[ \t]+as[ \t]+\w+)?"
            r"(?:[ \t]*,[ \t]*\w+(?:[ \t]+as[ \t]+\w+)?)+)"
            r"[ \t]*$",
            re.MULTILINE,
        ),
        _rewrite_import_list,
    ),
    # Row 2: aliased single-name import -- preserve the local alias X.
    # from configparser import SafeConfigParser as X -> ... ConfigParser as X
    (
        re.compile(
            r"^(?P<prefix>[ \t]*from[ \t]+configparser[ \t]+import[ \t]+)"
            r"SafeConfigParser(?P<suffix>[ \t]+as[ \t]+\w+[ \t]*)$",
            re.MULTILINE,
        ),
        r"\g<prefix>ConfigParser\g<suffix>",
    ),
    # Row 3: bare single-name import.
    # from configparser import SafeConfigParser -> from configparser import ConfigParser
    (
        re.compile(
            r"^(?P<prefix>[ \t]*from[ \t]+configparser[ \t]+import[ \t]+)"
            r"SafeConfigParser(?P<suffix>[ \t]*)$",
            re.MULTILINE,
        ),
        r"\g<prefix>ConfigParser\g<suffix>",
    ),
    # Row 4: qualified attribute usage -- whitespace-tolerant around the dot,
    # word-boundary anchored so `configparser.SafeConfigParserFoo` is never
    # touched. Every other token on the line is preserved.
    (
        re.compile(r"(?P<prefix>\bconfigparser[ \t]*\.[ \t]*)SafeConfigParser\b"),
        r"\g<prefix>ConfigParser",
    ),
    # Row 5: readfp method call on any receiver -- a word boundary before
    # `readfp` ensures an identifier that merely ends in `readfp` such as
    # `.myreadfp(` is never touched; the receiver and call arguments are left
    # byte-for-byte unchanged.
    (
        re.compile(r"(?P<prefix>\.[ \t]*)\breadfp\b(?P<suffix>[ \t]*\()"),
        r"\g<prefix>read_file\g<suffix>",
    ),
)

# Bare `SafeConfigParser` free-name usage. The negative lookbehind
# `(?<![A-Za-z0-9_.])` keeps the qualified `configparser.SafeConfigParser` form
# (handled by ALIAS_MAP row 4) and any `Foo.SafeConfigParser` attribute, plus any
# longer identifier whose prefix contains the name, untouched; the word-boundary
# `\b` keeps `SafeConfigParserFoo` untouched. Only the free name is renamed to
# `ConfigParser`, and only in a file that imported it unaliased.
_BARE_NAME_RE = re.compile(r"(?<![A-Za-z0-9_.])SafeConfigParser\b")


def _imports_safe_config_parser_unaliased(text):
    """Whether valid Python imports the removed name without a local alias."""
    try:
        module = ast.parse(text)
    except SyntaxError:
        return None
    return any(
        isinstance(node, ast.ImportFrom)
        and node.module == "configparser"
        and node.level == 0
        and any(alias.name == "SafeConfigParser" and alias.asname is None
                for alias in node.names)
        for node in ast.walk(module)
    )


# The three removed-alias error signals, each a narrow regex mirroring r009's
# matcher style. `SafeConfigParser` and `readfp` are matched as whole words
# (`\b...\b`) so a longer identifier that merely contains those letters (for
# example `SafeConfigParserFoo` or `myreadfp`) never claims the error.
#
# - row 1: `SafeConfigParser` AttributeError, e.g.
#   `module 'configparser' has no attribute 'SafeConfigParser'`;
# - row 2: `SafeConfigParser` ImportError, e.g.
#   `cannot import name 'SafeConfigParser' from 'configparser'`;
# - row 3: `readfp` AttributeError on its receiver, e.g.
#   `'ConfigParser' object has no attribute 'readfp'`.
_SAFECONFIGPARSER_ATTR_RE = re.compile(
    r"has no attribute '\bSafeConfigParser\b'")
_SAFECONFIGPARSER_IMPORT_RE = re.compile(
    r"cannot import name '\bSafeConfigParser\b' from 'configparser'")
_READFP_ATTR_RE = re.compile(r"has no attribute '\breadfp\b'")

_ERROR_SIGNALS = (
    _SAFECONFIGPARSER_ATTR_RE,
    _SAFECONFIGPARSER_IMPORT_RE,
    _READFP_ATTR_RE,
)


def matches(error_text, owner_file=None):
    """Return True only for a SafeConfigParser/readfp removed-alias error that is
    not owned by a test file.

    First decide whether the error text is one of the three removed-alias errors
    the rule claims, using the narrow whole-word regexes in `_ERROR_SIGNALS`:

    - a `SafeConfigParser` `AttributeError` such as `module 'configparser' has no
      attribute 'SafeConfigParser'` -> candidate (Req 1.1);
    - a `SafeConfigParser` `ImportError` such as `cannot import name
      'SafeConfigParser' from 'configparser'` -> candidate (Req 1.2);
    - a `readfp` `AttributeError` such as `'ConfigParser' object has no attribute
      'readfp'` -> candidate (Req 1.3);
    - any unrelated failure such as `invalid mode: 'U'` or `No module named
      'imp'`, or any error with no `SafeConfigParser`/`readfp` signal -> False
      (Req 1.4).

    A candidate error is then gated on the owning file (Req 9). Unlike r009/r010,
    r012 owns the `SafeConfigParser`/`readfp` error for ALL non-test source --
    there is no sibling rule splitting it -- so the optional `owner_file`, which
    the runner forwards through the shared
    `first_matching_rule(error_text, owner_file=None)`, only narrows the claim by
    declining a test-file owner:

    - `owner_file` is None -> True, preserving the pre-split behavior as a
      documented fallback so nothing regresses when the owner cannot be
      determined (Req 9.4);
    - the owner is a test file (`is_test_path` true) -> False, so a
      `SafeConfigParser`/`readfp` usage that appears only inside a frozen test
      never selects r012 and the test stays untouched (Req 9.3);
    - otherwise the owner is non-test source, including `setup.py` at the source
      root -> True; r012 owns the rewrite (Req 9.2).

    The owner path is normalized to forward slashes before the test-file check so
    the classification is platform-independent. The second parameter is optional
    and additive: it only narrows the claim and does NOT change `apply`, which
    still edits every non-test source file. Matching is otherwise independent of
    which alias failed; `matches` only decides this is a removed-alias error r012
    may own, and `apply` then decides what it can actually rewrite.
    """
    if not any(signal.search(error_text) for signal in _ERROR_SIGNALS):
        return False

    if owner_file is None:
        # Documented fallback: owner unknown -> preserve the pre-split claim so
        # nothing regresses when the owner cannot be determined (Req 9.4).
        return True
    owner = owner_file.replace("\\", "/")
    if is_test_path(owner):
        # A SafeConfigParser/readfp usage that lives only inside a frozen test
        # must never select r012; leave the test untouched (Req 9.3).
        return False
    # Non-test source (including setup.py at the source root) -> r012 owns the
    # rewrite (Req 9.2).
    return True


def apply(src_dir, ctx=None):
    """Rewrite the mapped `configparser` alias forms across non-test source.

    Unlike r009 (which edits only `setup.py`), a `SafeConfigParser`/`readfp`
    usage can live in any module, so `apply` iterates every candidate `.py` file
    in the tree via `src_dir.relpaths(".py")`. A file is skipped -- never even
    read for rewriting -- when `src_dir.is_test(rel)` is true, so the frozen
    acceptance oracle is never touched (Req 8.1). `setup.py` at the source root
    is non-test build source and is processed like any other source file
    (Req 8.2).

    For each non-test file, the current text is read and the ordered `ALIAS_MAP`
    substitutions are applied in sequence (Req 2-5): the multi-name and aliased
    from-import forms (rows 1-2) before the bare from-import form (row 3), the
    whole from-import family before the qualified-attribute form (row 4), then
    `.readfp(` -> `.read_file(` (row 5). Each rewrite is narrow and
    word-boundary anchored, so the surrounding source is preserved byte-for-byte
    except the mapped tokens -- for the qualified form every other token on the
    line is unchanged, and for `.readfp(` the receiver expression and the call
    arguments are unchanged.

    After the ALIAS_MAP rewrites, a conditional bare-name call-site rewrite is
    applied per file (the key subtlety). Any unaliased import of
    `SafeConfigParser` from `configparser` rewrites the import to
    bind the new name `ConfigParser`, which would leave any bare
    `SafeConfigParser(...)` call-site in the same file referring to a name that
    is now unbound. So, and ONLY when the ORIGINAL file text contained that
    unaliased bare import, `apply` also rewrites bare `SafeConfigParser` free
    names to `ConfigParser` in that file -- word-boundary anchored and not
    preceded by a dot, so the qualified `configparser.SafeConfigParser` form
    (row 4) is never touched. When the file imported the name aliased
    (`... as X`), the local name `X` is unchanged by the import rewrite and no
    call-site rewrite is performed. A bare `SafeConfigParser` free name in a file
    that did NOT import it unaliased from `configparser` is ambiguous and stays
    on the refuse path -- the rule does not rewrite a free name it cannot prove
    was the removed alias (Req 3.1, 5.1, 5.2, 6.2).

    When the transformed text differs from the text read, it is written back
    through the guarded `src_dir.write(rel, new)` and `rel` is recorded in the
    changed list (Req 7.1); when identical, no write happens and the file is left
    byte-for-byte unchanged (Req 7.2). Refusal is structural: a `configparser`
    form outside the `ALIAS_MAP` simply matches no pattern, so `new` stays equal
    to the text read and the file is refused rather than guessed at. Returns the
    accumulated list of changed relative paths (empty when nothing changed).
    """
    changed = []
    for rel in src_dir.relpaths(".py"):
        # Never read or rewrite a test file -- skip it before reading so the
        # frozen test suite is untouched (Req 8.1).
        if src_dir.is_test(rel):
            continue

        text = src_dir.read(rel)
        # Decide the conditional bare-name rewrite against the ORIGINAL text:
        # any unaliased `SafeConfigParser` member of a configparser from-import
        # makes a bare use genuinely unbound after the import rewrite. Parse the
        # original source so list position and parenthesized formatting cannot
        # affect that binding decision.
        had_unaliased_import = _imports_safe_config_parser_unaliased(text)

        # Import/call-site coupling is only safe when the original file parses:
        # otherwise we cannot prove which local name the import binds. Refuse
        # the whole file rather than risk rewriting only half of the pair.
        if had_unaliased_import is None:
            continue

        new = text
        # Apply the mapped rewrites in ALIAS_MAP order. An unmapped form matches
        # no pattern and leaves `new` unchanged, which is the refuse path.
        for pattern, replacement in ALIAS_MAP:
            new = pattern.sub(replacement, new)

        # Conditional bare-name call-site rewrite: sound only in a file that
        # imported the name unaliased (see docstring). Not preceded by a dot, so
        # the qualified form (already handled by row 4) is never double-touched;
        # the aliased form and an unexplained free name stay on the refuse path.
        if had_unaliased_import:
            new = _BARE_NAME_RE.sub("ConfigParser", new)

        if new != text:
            src_dir.write(rel, new)
            changed.append(rel)
    return changed
