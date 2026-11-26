"""The four transform categories and the closed Transform_Set registry.

Scope and intent (see .kiro/specs/t001-test-modernizer/design.md):

This module will hold the exactly-four permitted transform categories —
Alias_Rename, Two_To_Three, Moved_Import, and Open_Mode — behind a closed
``TRANSFORM_SET`` registry, together with ``apply_all`` which applies every
transform to every test file in a fixed order and reports which categories
actually changed a file (the ``Transforms_Applied`` list).

Each transform is a pure, deterministic, idempotent function over text; none of
them may change what a test asserts. The three text-only transforms reuse the
proven mechanics of the source rules (r008, r005/r007, r002); ``Two_To_Three``
delegates to ``twoto3`` and is the only transform that leaves the host.

The three text-only transforms expose a per-text ``apply(text) -> str``;
``Two_To_Three`` is set-based (``run(texts, work, name) -> dict[str, str]``)
because ``2to3`` rewrites files in place inside a mounted directory. The closed
``TRANSFORM_SET`` registry and ``apply_all`` reconcile those two shapes.
"""
from __future__ import annotations

import re
from pathlib import Path

from .alias_table import ALIAS_TABLE, aliases_longest_first
from .twoto3 import run_2to3_subset


class TwoToThree:
    """Convert Python 2 syntax using the closed 2to3 fixer subset.

    Unlike the three text-only transforms, this is the only category that leaves
    the host: ``2to3`` rewrites files in place inside a directory, so it cannot
    be a pure ``apply(text)`` over a single string. It instead operates over the
    whole ``{rel: text}`` test-file set at once, delegating to
    ``twoto3.run_2to3_subset`` which copies the pristine test files into a
    throwaway scratch directory, runs the named ``FIXER_SUBSET`` inside a
    ``python:3.12-slim`` container, and reads the converted bytes back — never
    pointing the converter at the live source tree (Req 4.2, Req 4.3). Requests
    for any fixer outside the subset, and container failures, surface as
    ``ModernizeError`` (Req 4.4, Req 12.2).
    """

    name = "two_to_three"

    def run(
        self, texts: dict[str, str], work: Path, name: str
    ) -> dict[str, str]:
        """Return the test-file set with Python 2 syntax converted.

        Delegates to ``twoto3.run_2to3_subset``; the returned mapping has the
        same keys as ``texts`` with each value replaced by its converted source.
        """
        return run_2to3_subset(texts, work, name)


class AliasRename:
    """Rename removed unittest method aliases to their modern equivalents.

    This transform mirrors source rule r008: it rewrites only the alias
    method-name token at an attribute/call site (e.g. ``self.assertEquals(...)``
    or ``case.failUnless(...)``), reading the one-to-one mapping from
    ``ALIAS_TABLE``. Every call argument is left byte-for-byte unchanged, so the
    transform changes what method is called but never what a test asserts
    (Req 3.2); because an assertion call stays an assertion call, the
    Assert_Call_Count is preserved (Req 3.3).

    Matching is restricted to attribute position — the alias must be preceded by
    a ``.`` (an attribute access on a receiver such as ``self``) — and bounded by
    ``\\b`` on the trailing side so a longer identifier that merely starts with an
    alias name is never touched. Aliases are substituted longest-first
    (``aliases_longest_first``) so a shorter alias that is a prefix of a longer
    one can never corrupt the longer alias.
    """

    name = "alias_rename"

    # One compiled pattern per alias, bound to attribute position: a ``.``
    # lookbehind (which matches the dot without consuming it, so it is preserved
    # verbatim) immediately before the alias token, with a trailing word
    # boundary. ``assert_`` ends in an underscore,
    # which is itself a word character, so ``\b`` correctly anchors between the
    # ``_`` and a following non-word character such as ``(``.
    _PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = tuple(
        (
            re.compile(r"(?<=\.)" + re.escape(alias) + r"\b"),
            ALIAS_TABLE[alias],
        )
        for alias in aliases_longest_first()
    )

    def apply(self, text: str) -> str:
        """Return ``text`` with every aliased attribute token renamed.

        Pure and deterministic. Idempotent: the modern targets are not
        themselves aliases, so a second application matches nothing and returns
        identical output.
        """
        for pattern, modern in self._PATTERNS:
            text = pattern.sub(modern, text)
        return text


class MovedImport:
    """Rewrite relocated imports to their current Python 3.13 forms.

    This transform mirrors source rules r007 (``flask.ext``) and r005
    (``collections`` ABCs), combining their two supported import forms into one
    pure text rewrite (Req 5.1):

    * ``from flask.ext.X import Y`` -> ``from flask_X import Y`` and
      ``import flask.ext.X`` -> ``import flask_X`` (an optional ``as Z`` alias is
      not consumed by the pattern, so it survives intact), where ``X`` is a
      single identifier segment -- Flask 1.0 removed the ``flask.ext``
      compatibility namespace.
    * ``collections.<ABC>`` -> ``collections.abc.<ABC>`` for the standard set of
      ABCs moved by PEP 594, and ``from collections import <moved...>`` ->
      ``from collections.abc import <moved...>`` only when every named import was
      moved. ``collections.abc.*`` is never double-prefixed.

    The moved-ABC name set matches r005 exactly so a test and a non-test file are
    modernized identically. Only import targets and attribute receivers are
    touched; the imported-names list, call arguments, and every Expected_Literal
    are left byte-for-byte unchanged (Req 5.3). Idempotent: ``flask_X`` is not
    ``flask.ext.X`` and ``collections.abc.X`` is excluded by the negative
    lookbehind, so a second application matches nothing.
    """

    name = "moved_import"

    # The ABCs relocated from ``collections`` to ``collections.abc`` (PEP 594),
    # matching source rule r005's ``_MOVED`` set exactly.
    _MOVED_ABCS: tuple[str, ...] = (
        "Hashable", "Sized", "Callable", "Iterable", "Iterator",
        "Reversible", "Container", "ByteString", "Mapping",
        "MutableMapping", "MutableSequence", "MutableSet", "Sequence",
        "Set", "MappingView", "KeysView", "ItemsView", "ValuesView",
    )
    _ABC_NAMES = "|".join(_MOVED_ABCS)

    # `from flask.ext.X import Y` -> `from flask_X import Y`; the imported-names
    # list Y and any trailing content on the line are left untouched.
    _FLASK_FROM: re.Pattern[str] = re.compile(
        r"\bfrom flask\.ext\.([A-Za-z_]\w*) import\b"
    )
    # `import flask.ext.X` -> `import flask_X`; an optional `as Z` alias is not
    # consumed by the pattern, so it survives intact.
    _FLASK_IMPORT: re.Pattern[str] = re.compile(
        r"\bimport flask\.ext\.([A-Za-z_]\w*)\b"
    )

    # `collections.<ABC>` attribute use, excluding `collections.abc.<ABC>` so an
    # already-modern reference is never double-prefixed.
    _ABC_ATTR: re.Pattern[str] = re.compile(
        r"(?<!abc\.)\bcollections\.(" + _ABC_NAMES + r")\b"
    )
    # `from collections import <names>` lines; rewritten only when every named
    # import was moved (see _fix_collections_import).
    _ABC_FROM: re.Pattern[str] = re.compile(
        r"^from collections import ([A-Za-z_, ]+)$", re.M
    )

    @classmethod
    def _fix_collections_import(cls, m: re.Match[str]) -> str:
        names = [n.strip() for n in m.group(1).split(",")]
        if names and all(n in cls._MOVED_ABCS for n in names):
            return "from collections.abc import " + ", ".join(names)
        return m.group(0)

    def apply(self, text: str) -> str:
        """Return ``text`` with relocated imports rewritten to current forms.

        Pure, deterministic, and idempotent.
        """
        text = self._FLASK_FROM.sub(r"from flask_\1 import", text)
        text = self._FLASK_IMPORT.sub(r"import flask_\1", text)
        if "collections" in text:
            text = self._ABC_ATTR.sub(r"collections.abc.\1", text)
            text = self._ABC_FROM.sub(self._fix_collections_import, text)
        return text


class OpenMode:
    """Rewrite the removed ``'U'`` / ``'rU'`` file modes to ``'r'``.

    This transform mirrors source rule r002: operating one line at a time, it
    rewrites the universal-newline mode literal — ``'U'``/``"U"`` or
    ``'rU'``/``"rU"`` — to ``'r'``/``"r"`` on lines that call ``open(``,
    ``codecs.open(``, or ``io.open(``. Python 3 removed the ``'U'`` mode, so this
    restores a valid mode without otherwise touching the call: every remaining
    argument (the filename, encoding, any keyword) is left byte-for-byte
    unchanged (Req 5.2, 5.3).

    The mode literal is matched with its surrounding quote captured and replayed
    (the ``([\'"])`` group), so a single-quoted ``'U'`` stays single-quoted and a
    double-quoted ``"U"`` stays double-quoted. The two patterns run ``rU`` after
    ``U`` on the same line; because the output mode ``'r'`` contains neither a
    standalone quoted ``U`` nor a quoted ``rU``, a second application matches
    nothing — the transform is pure, deterministic, and idempotent (Req 11.1).
    """

    name = "open_mode"

    # The three constructors whose presence on a line gates the rewrite, matching
    # r002 exactly; a line without one of these is returned verbatim so unrelated
    # ``'U'`` string literals elsewhere are never touched.
    _CALL_MARKERS: tuple[str, ...] = ("open(", "codecs.open(", "io.open(")

    # ``'U'`` / ``"U"`` and ``'rU'`` / ``"rU"`` mode literals; group 1 captures the
    # opening quote and the backreference requires the same quote to close, so the
    # quote style is preserved verbatim in the replacement.
    _U_RE: re.Pattern[str] = re.compile(r"(['\"])U\1")
    _RU_RE: re.Pattern[str] = re.compile(r"(['\"])rU\1")

    def apply(self, text: str) -> str:
        """Return ``text`` with ``'U'`` / ``'rU'`` open modes rewritten to ``'r'``.

        Pure, deterministic, and idempotent. Line endings are preserved because
        the text is split with ``keepends=True`` and rejoined verbatim.
        """
        out: list[str] = []
        for ln in text.splitlines(keepends=True):
            if any(marker in ln for marker in self._CALL_MARKERS):
                new = self._U_RE.sub(r"\1r\1", ln)
                new = self._RU_RE.sub(r"\1r\1", new)
                ln = new
            out.append(ln)
        return "".join(out)


# The closed Transform_Set: exactly the four permitted transform categories, in
# a fixed order (Req 2.1). It is a module constant, not configuration — the tier
# cannot be widened at runtime. ``apply_all`` applies the categories in this
# order, and ``transforms_applied`` reports them in this order.
TRANSFORM_SET: tuple[object, ...] = (
    AliasRename(),
    TwoToThree(),
    MovedImport(),
    OpenMode(),
)

# The four category names, derived from TRANSFORM_SET so the registry stays the
# single source of truth (Req 2.1). This equals
# ``{"alias_rename", "two_to_three", "moved_import", "open_mode"}``; it is the
# set of names an accepted ``Transforms_Applied`` list may contain.
TRANSFORM_NAMES: frozenset[str] = frozenset(t.name for t in TRANSFORM_SET)


def apply_all(
    pristine_tests: dict[str, str], work: Path, name: str
) -> tuple[dict[str, str], list[str]]:
    """Apply the whole Transform_Set to the test-file set once.

    Reconciles the two transform shapes behind one call: ``AliasRename``,
    ``MovedImport``, and ``OpenMode`` each expose a pure per-text
    ``apply(text) -> str`` applied to every file; ``TwoToThree`` is set-based
    (``run(texts, work, name) -> dict[str, str]``) because ``2to3`` rewrites
    files in place inside a mounted directory, so it needs the run's scratch
    ``work`` directory and the package ``name`` to shell into its container.

    Args:
        pristine_tests: The ``{rel: source}`` mapping of the pristine (unedited)
            test files.
        work: The run's scratch/work directory, mounted into the ``2to3``
            container by ``TwoToThree`` (passed straight through to
            ``twoto3.run_2to3_subset``). Callers such as task 9.1's
            ``try_modernize`` supply ``ctx["work"]``.
        name: The package name, used to label the ``2to3`` container
            (``ctx["cname"]`` at the call site).

    Returns:
        ``(modernized_texts, transforms_applied)`` where ``modernized_texts`` is
        a fresh ``{rel: source}`` mapping with the same keys as
        ``pristine_tests`` after every category has run, and
        ``transforms_applied`` lists the category names — in ``TRANSFORM_SET``
        order — that changed at least one file (Req 2.2, Req 10.4). A category is
        listed if and only if its application altered some file, so an
        already-modern test set yields an empty list and ``modernized_texts``
        byte-for-byte equal to ``pristine_tests`` (Req 2.3, non-matching input is
        returned verbatim).

    The categories are applied in ``TRANSFORM_SET`` order, each over the running
    (already partly transformed) set, so a later category sees the output of the
    earlier ones. Pure aside from ``TwoToThree``'s container call.
    """
    texts = dict(pristine_tests)
    transforms_applied: list[str] = []

    for transform in TRANSFORM_SET:
        before = texts
        if isinstance(transform, TwoToThree):
            after = transform.run(before, work, name)
        else:
            after = {rel: transform.apply(src) for rel, src in before.items()}
        if any(after[rel] != before[rel] for rel in before):
            transforms_applied.append(transform.name)
        texts = after

    return texts, transforms_applied
