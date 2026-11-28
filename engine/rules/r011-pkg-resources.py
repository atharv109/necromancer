"""r011-pkg-resources: setuptools removed bundled pkg_resources -> stdlib rewrite or setuptools<82 pin.

Scope: recent setuptools releases removed the bundled `pkg_resources` module.
On Python 3.13 with a modern setuptools, a package that imports `pkg_resources`
fails at import or collection time with
`ModuleNotFoundError: No module named 'pkg_resources'`. The package worked on the
author's machine because an older setuptools still shipped `pkg_resources`; the
dependency on that bundled module was never written down, so a clean Python 3.13
environment surfaces the absence.

Like r009 and r010, this rule is file-aware: it claims the error ONLY when the
owning file is package SOURCE (non-test). A `pkg_resources` import that lives
only in a test file is out of r011's source-rewrite scope -- the migration
policy forbids editing a package's tests -- so r011 makes no change there and
leaves the test file byte-for-byte unchanged.

Once r011 owns a package-source error, it classifies how the triggering source
file uses `pkg_resources` and chooses exactly ONE outcome for that file:

- Tier 1 (preferred): when EVERY use is in the known, safely-rewritable set,
  rewrite each use to its standard-library equivalent with identical runtime
  results, add only the stdlib imports those rewrites require, and remove the
  now-unused `pkg_resources` import.
- Tier 2 (fallback): when the file uses ANYTHING from `pkg_resources` outside
  that set, do not hand-rewrite the unknown use; instead pin `setuptools<82`
  (the last line that still bundles `pkg_resources`) in the package's
  `install_requires`.

Everything else goes to the refuse path: when the use cannot be classified, or
when a Tier-2 pin is required but there is no editable build metadata and no
`setup(...)` call to add one to, the rule makes no change and reports no change.
It refuses rather than half-fixes, reads metadata and source statically, never
executes package code, and never widens scope to force a pass.

Spec: .kiro/specs/r011-pkg-resources/
"""

from __future__ import annotations

import ast
import importlib.util
import re
from pathlib import Path

from engine.guard import is_test_path


def _load_r010():
    """Load the r010 rule module so its install_requires helpers can be reused.

    r010 lives in a dashed-filename module (`r010-missing-dependency.py`) that is
    not importable with a normal `import` statement, so it is loaded the same way
    the rule registry loads every rule -- via `importlib.util.spec_from_file_location`
    against the sibling file (see `engine/rules/__init__._load`). Loading it here
    (rather than copying its functions) keeps r010's narrow, static,
    dedupe-aware `install_requires` editing the single source of truth: the
    Tier-2 pin reuses those helpers verbatim with `dist = TIER2_PIN`, so a fix or
    change to r010's metadata editing is shared by r011 automatically (design
    "Reusing r010's install_requires editing").
    """
    fname = "r010-missing-dependency"
    spec = importlib.util.spec_from_file_location(
        "necro_rule_" + fname.replace("-", "_"),
        Path(__file__).resolve().parent / f"{fname}.py",
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# The r010 rule module, loaded once. Its `install_requires`-editing helpers --
# the metadata probe order, the setup.py list-literal append, the setup.cfg
# indented-block append, the pyproject.toml array append, the
# computed-from-requirements-file and variable-chase paths, and the
# no-`install_requires` setup() insert -- are the single implementation the
# Tier-2 pin reuses verbatim (just with `dist = TIER2_PIN`).
_r010 = _load_r010()

RULE_ID = "MR-2026-011-pkg-resources"
TITLE = (
    "pkg_resources removed from setuptools -> stdlib rewrite (Tier 1) or "
    "setuptools<82 pin (Tier 2)"
)
SPEC_PATH = ".kiro/specs/r011-pkg-resources/"


# --- Data models (see design.md "Data Models") ---------------------------------
#
# TIER1_REWRITES is the single source of truth for which `pkg_resources` uses
# Tier 1 handles and what each rewrites to. It is keyed by canonical member name;
# each entry records the target-expression template and which stdlib import the
# target needs. The classifier (which members are used) and the span-local
# rewriter both key off this same table, so the Tier-1 set is defined in exactly
# one place and is extended ONLY by adding entries here -- never by widening a
# rewrite's scope in the apply logic.
#
# `target` is a human-readable template, not a format string: the rewriter builds
# the concrete replacement from each use's own AST spans (it does not interpolate
# into these strings). `import_` names the single stdlib module the target form
# needs, so Tier 1 can add `importlib.metadata` iff a metadata rewrite fired and
# `importlib.resources` iff a resource rewrite fired, and add nothing a rewrite
# does not use.
#
# Conservative edges recorded by the design live with the classifier/rewriter,
# not here: only `get_distribution(X).version` (not a bare `get_distribution(X)`)
# is Tier 1; `require` is limited to the single-literal "ensure present / read
# version" shape; `iter_entry_points` targets the Python 3.13 `entry_points`
# selection API; and `resource_filename` is rewritten only when a bounded
# `with`-style consumption preserves identical path-lifetime semantics, else the
# file falls to Tier 2.

_IMPORTLIB_METADATA = "importlib.metadata"
_IMPORTLIB_RESOURCES = "importlib.resources"

TIER1_REWRITES: dict[str, dict[str, str]] = {
    "get_distribution": {
        "target": "importlib.metadata.version(X)",
        "import_": _IMPORTLIB_METADATA,
    },
    "require": {
        "target": "importlib.metadata.version(X)",
        "import_": _IMPORTLIB_METADATA,
    },
    "iter_entry_points": {
        "target": "importlib.metadata.entry_points(group=...)",
        "import_": _IMPORTLIB_METADATA,
    },
    "resource_string": {
        "target": "importlib.resources.files(pkg).joinpath(name).read_bytes()",
        "import_": _IMPORTLIB_RESOURCES,
    },
    "resource_stream": {
        "target": 'importlib.resources.files(pkg).joinpath(name).open("rb")',
        "import_": _IMPORTLIB_RESOURCES,
    },
    "resource_filename": {
        "target": "importlib.resources.as_file(files(pkg).joinpath(name))",
        "import_": _IMPORTLIB_RESOURCES,
    },
}

# TIER2_PIN is the single setuptools version specifier the Tier-2 fallback adds to
# `install_requires`. setuptools 82.0.0 removed the bundled `pkg_resources`
# module; every version satisfying `setuptools<82` (<= 81.x) still bundles it, so
# pinning this specifier guarantees `pkg_resources` stays importable in the
# build/test environment (Req 4.3). It is an upper bound rather than an exact pin
# so the resolver may still pick the newest 81.x.
TIER2_PIN = "setuptools<82"


# --- File-aware matcher (see design.md "Matcher") ------------------------------

# Captures the quoted module name out of a "No module named '<mod>'" error, the
# same narrow shape r009 and r010 use. The capture group holds the full dotted
# module path (e.g. `pkg_resources`, `pkg_resources.extern`) so matches() can
# reduce it to its top-level segment and compare that against `pkg_resources`.
_NO_MODULE_RE = re.compile(r"No module named '([^']+)'")


def matches(error_text, owner_file=None):
    """Return True only for a missing-`pkg_resources` error on a source owner.

    Parse the quoted module name out of `No module named '<mod>'`, reduce it to
    its top-level segment (the first dotted part), and consider the error only
    when that top-level name is exactly `pkg_resources`:

    - `No module named 'pkg_resources'` -> top-level `pkg_resources` (Req 1.1);
    - a submodule form such as `No module named 'pkg_resources.extern'` reduces
      to top-level `pkg_resources` and is still considered (Req 1.4);
    - any other quoted top-level (e.g. `No module named 'numpy'`) or an unrelated
      failure (e.g. `invalid mode: 'U'`) -> False (Req 1.3).

    Once the error is a `pkg_resources` error, gate the claim on the owner,
    mirroring r010's distutils gate. The owner path is normalized to forward
    slashes before the test-file check, consistent with the rest of the rule:

    - `owner_file` is None -> claim it, preserving a documented fallback so
      nothing regresses when the owner cannot be determined (Req 5.4);
    - the owner is a test file (`is_test_path` true) -> False, leaving a
      test-file `pkg_resources` import unedited (Req 1.2, 5.3);
    - otherwise the owner is package source -> True (Req 1.1, 5.2).

    `matches` performs no file I/O and never executes code: it decides purely
    from the error text and the owner path (Req 7.1).
    """
    match = _NO_MODULE_RE.search(error_text)
    if match is None:
        return False
    top_level = match.group(1).split(".", 1)[0]
    if top_level != "pkg_resources":
        return False

    if owner_file is None:
        # Documented fallback: owner unknown -> claim the error so nothing
        # regresses when the owner cannot be determined (Req 5.4).
        return True
    owner = owner_file.replace("\\", "/")
    if is_test_path(owner):
        # A test-file pkg_resources import is out of r011's source-rewrite
        # scope; leave it unedited (Req 1.2, 5.3).
        return False
    # Package source -> r011 claims the pkg_resources error (Req 1.1, 5.2).
    return True

# --- Static use analysis (see design.md "Static use analysis") -----------------
#
# The classifier answers two questions about a whole file, statically: WHICH
# `pkg_resources` members are used, and WHERE each use sits in the source text.
# It parses the file with the stdlib `ast` module and walks the tree with an
# `ast.NodeVisitor`; `ast.parse` is a pure operation that never runs the module
# (Req 7.1). A file that does not parse is unclassifiable and is reported as such
# so the later Tier decision (task 3.2) can route it to the Refuse_Path.
#
# This module implements ONLY the data-collection half of the classifier: it
# resolves both import forms, records each use's canonical member name and exact
# source span, the bound `pkg_resources` aliases, and the set of existing
# imports. It makes NO Tier decision and performs NO rewrite -- those are later
# tasks (3.2, 5, 7). Deciding what a use maps to is deliberately left out here;
# the collector only observes.

# The dotted module whose uses the collector resolves. The qualified import form
# binds this name (or an alias of it) and the direct form imports members out of
# it; both are reduced to the same canonical member names below.
_PKG_RESOURCES = "pkg_resources"


class _Use:
    """One recorded `pkg_resources` use: its canonical member and source span.

    `member` is the canonical member name reached (e.g. `get_distribution`,
    `resource_string`, or the raw attribute/name for anything else); the Tier
    decision keys off this. `called` records whether the member was the function
    of a call (`pkg_resources.foo(...)`) rather than merely referenced as a value
    (`pkg_resources.working_set` passed around) -- a member accessed but not
    called is a non-Tier-1 use (the rule rewrites calls it knows, not arbitrary
    references), which the later Tier decision reads off this flag.

    The span is the use's exact location in the source text as reported by `ast`
    (`lineno`/`col_offset` are 1-based line / 0-based column of the start;
    `end_lineno`/`end_col_offset` the end, available since Python 3.8 -- the
    target runtime is 3.13). The span is recorded now so the later span-local
    rewrite (task 5) can edit only these offsets and preserve every other byte;
    this collector does not use the span itself.
    """

    __slots__ = ("member", "called", "lineno", "col_offset",
                 "end_lineno", "end_col_offset", "node", "rewrite_node")

    def __init__(self, member, called, node, rewrite_node=None):
        self.member = member
        self.called = called
        self.lineno = node.lineno
        self.col_offset = node.col_offset
        self.end_lineno = node.end_lineno
        self.end_col_offset = node.end_col_offset
        # `node` is the ast node the use was recorded at (the Call for a called
        # member, the Attribute/Name for a bare reference). `rewrite_node` is the
        # node whose span the Tier-1 rewriter replaces -- usually `node`, but for
        # `get_distribution(X).version` it is the whole `.version` attribute-access
        # expression, which is WIDER than the recorded Call span (the task-3.1
        # collector records the Call; the rewriter widens to the attribute parent
        # so the replacement covers `get_distribution(X).version`, not just the
        # call). Both are kept so the shape-aware guard and the rewriter can read
        # a use's own argument AST without re-walking the tree.
        self.node = node
        self.rewrite_node = rewrite_node if rewrite_node is not None else node

    def __repr__(self):  # pragma: no cover - debugging aid only
        return (
            "_Use(member=%r, called=%r, span=(%r, %r, %r, %r))"
            % (self.member, self.called, self.lineno, self.col_offset,
               self.end_lineno, self.end_col_offset)
        )


class _Analysis:
    """The classifier's in-memory result for one file (see design "Analysis record").

    - `parsed` is False when `ast.parse` could not read the file (Python 2-only
      syntax, etc.); such a file is unclassifiable and the later Tier decision
      routes it to the Refuse_Path. Every other field is empty in that case.
    - `uses` is the list of recorded `pkg_resources` uses in source order, each a
      `_Use` carrying a canonical member name, whether it was called, and its
      exact span.
    - `members` is the set of canonical member names used -- the input to the
      Tier decision ("is every member in TIER1_REWRITES?").
    - `qualified_aliases` is the set of names bound to the `pkg_resources` module
      by a qualified import (`import pkg_resources` binds `pkg_resources`; `import
      pkg_resources as pr` binds `pr`).
    - `direct_members` maps each locally-bound name from a direct import to the
      canonical `pkg_resources` member it refers to (`from pkg_resources import
      foo` -> {"foo": "foo"}; `... import foo as g` -> {"g": "foo"}).
    - `existing_imports` is the set of top-level module names already imported in
      the file (e.g. `importlib.metadata`, `os`), so the later rewrite can add a
      stdlib import idempotently.

    It drives the Tier decision and the span-local rewrite and is discarded after
    `apply` returns.
    """

    __slots__ = ("parsed", "uses", "members", "qualified_aliases",
                 "direct_members", "existing_imports")

    def __init__(self):
        self.parsed = True
        self.uses: list[_Use] = []
        self.members: set[str] = set()
        self.qualified_aliases: set[str] = set()
        self.direct_members: dict[str, str] = {}
        self.existing_imports: set[str] = set()


class _PkgResourcesVisitor(ast.NodeVisitor):
    """Walk a parsed module and record every `pkg_resources` use statically.

    The visitor resolves the two import forms the design pins down and records
    each use onto a shared `_Analysis`. It is a pure traversal of the parsed tree
    -- it never evaluates any node (Req 7.1).

    Import binding is collected first, during the normal walk, so a use is only
    attributed to `pkg_resources` when it is actually bound to it in this file:

    1. Qualified -- `import pkg_resources` / `import pkg_resources as pr`. The
       bound alias (`pkg_resources` or `pr`) is remembered; later a call
       `Attribute(value=Name(alias), attr=foo)` is recorded with canonical member
       `foo`.
    2. Direct -- `from pkg_resources import foo` / `... as g`. Each imported name
       and its local binding (`foo`, or the alias `g`) is remembered against its
       canonical member (`foo`); later a call `Call(func=Name(binding))` is
       recorded with that canonical member.

    Every other `import ...` / `from ... import ...` contributes to
    `existing_imports` (top-level module name) so the later rewrite can insert a
    stdlib import idempotently.

    A `pkg_resources` member reached as a value but not called -- an attribute
    access `pkg_resources.working_set` not used as a call's function, or a direct
    name used outside a call -- is recorded with `called=False`. The rule rewrites
    calls it knows, not arbitrary references, so such a use is a non-Tier-1 member
    (the Tier decision reads this off the record). To avoid double-counting, a
    call's own function sub-node is not revisited as a bare reference.
    """

    def __init__(self, analysis: _Analysis):
        self._a = analysis
        # ast node ids of the func sub-nodes of calls already recorded as calls,
        # so the generic Attribute/Name visit does not also record them as bare
        # (uncalled) references.
        self._handled_call_funcs: set[int] = set()

    # --- Import binding ---------------------------------------------------------

    def visit_Import(self, node: ast.Import) -> None:
        """Record `import pkg_resources [as pr]` aliases and other top-level imports."""
        for alias in node.names:
            top_level = alias.name.split(".", 1)[0]
            if alias.name == _PKG_RESOURCES:
                # `import pkg_resources` binds `pkg_resources`; `... as pr` binds `pr`.
                self._a.qualified_aliases.add(alias.asname or alias.name)
            else:
                # Any other import contributes its full dotted name and its
                # top-level segment to the existing-imports set, so an idempotence
                # check for e.g. `import importlib.metadata` can see it.
                self._a.existing_imports.add(alias.name)
                self._a.existing_imports.add(top_level)
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        """Record `from pkg_resources import foo [as g]` bindings and other imports."""
        module = node.module or ""
        if module == _PKG_RESOURCES and node.level == 0:
            for alias in node.names:
                # Skip a star import: it binds no analyzable name the rewriter
                # could resolve, so record nothing for it here.
                if alias.name == "*":
                    continue
                local = alias.asname or alias.name
                # Local binding -> canonical pkg_resources member name.
                self._a.direct_members[local] = alias.name
        else:
            # A non-pkg_resources `from X import ...` contributes X and its
            # top-level segment to existing imports.
            if module:
                self._a.existing_imports.add(module)
                self._a.existing_imports.add(module.split(".", 1)[0])
        self.generic_visit(node)

    # --- Use collection ---------------------------------------------------------

    def visit_Call(self, node: ast.Call) -> None:
        """Record a `pkg_resources` call through either import form."""
        func = node.func
        member = self._called_member(func)
        if member is not None:
            # The whole call expression is the recorded span (so a later rewrite
            # replaces `pkg_resources.foo(...)` / `foo(...)` as one unit). For
            # `get_distribution`, the Tier-1 rewrite target is the enclosing
            # `.version` attribute access, not the bare call; detect that parent
            # here and record it as the use's rewrite_node so the span-local
            # rewrite covers `get_distribution(X).version` as one unit. A
            # `get_distribution(...)` NOT immediately read for `.version` has no
            # widened rewrite_node; its shape is non-Tier-1 and the guard drops
            # the file to Tier 2.
            rewrite_node = None
            if member == "get_distribution":
                parent = getattr(node, "_r011_parent", None)
                if (
                    isinstance(parent, ast.Attribute)
                    and parent.attr == "version"
                    and parent.value is node
                ):
                    rewrite_node = parent
            self._record(member, called=True, node=node, rewrite_node=rewrite_node)
            # Mark the func sub-node so the generic Attribute/Name visit below
            # does not also count it as a bare (uncalled) reference.
            self._handled_call_funcs.add(id(func))
        self.generic_visit(node)

    def visit_Attribute(self, node: ast.Attribute) -> None:
        """Record a qualified `pkg_resources.<member>` reference that is not a call."""
        if id(node) in self._handled_call_funcs:
            self.generic_visit(node)
            return
        if (
            isinstance(node.value, ast.Name)
            and node.value.id in self._a.qualified_aliases
        ):
            # `pkg_resources.working_set` (etc.) reached as a value, not called:
            # a non-Tier-1 use recorded with called=False.
            self._record(node.attr, called=False, node=node)
        self.generic_visit(node)

    def visit_Name(self, node: ast.Name) -> None:
        """Record a direct-imported `pkg_resources` member referenced, not called."""
        if id(node) in self._handled_call_funcs:
            self.generic_visit(node)
            return
        member = self._a.direct_members.get(node.id)
        if member is not None:
            # A directly-imported member used as a value (not the function of a
            # call): non-Tier-1, recorded with called=False.
            self._record(member, called=False, node=node)
        self.generic_visit(node)

    # --- Helpers ----------------------------------------------------------------

    def _called_member(self, func) -> str | None:
        """The canonical `pkg_resources` member a call's function refers to, or None.

        Resolves both import forms for the function position of a call:
        `Attribute(value=Name(alias), attr=foo)` where `alias` is a bound
        qualified alias -> `foo`; `Name(binding)` where `binding` was introduced
        by a direct import -> its canonical member. Returns None when the call's
        function is not a `pkg_resources` member.
        """
        if (
            isinstance(func, ast.Attribute)
            and isinstance(func.value, ast.Name)
            and func.value.id in self._a.qualified_aliases
        ):
            return func.attr
        if isinstance(func, ast.Name):
            return self._a.direct_members.get(func.id)
        return None

    def _record(self, member: str, called: bool, node, rewrite_node=None) -> None:
        """Append a `_Use` for `member` at `node`'s span and track the member set."""
        self._a.uses.append(_Use(member, called, node, rewrite_node))
        self._a.members.add(member)


def analyze(text: str) -> _Analysis:
    """Parse a file's text and collect its `pkg_resources` uses statically.

    Returns an `_Analysis` describing how the file reaches `pkg_resources`: the
    set of canonical members used, each use's exact source span, the bound
    qualified aliases and direct-import bindings, and the set of existing imports.
    Parsing is static -- `ast.parse` never runs the module (Req 7.1).

    When `ast.parse` raises (a file that does not parse, e.g. Python 2-only
    syntax), the returned `_Analysis` has `parsed=False` and all other fields
    empty; the later Tier decision treats an unparseable file as unclassifiable
    and routes it to the Refuse_Path rather than guessing. This function makes NO
    Tier decision and performs NO rewrite -- it only observes.
    """
    analysis = _Analysis()
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        analysis.parsed = False
        return analysis
    # Annotate each node with its parent so the visitor can widen a
    # `get_distribution(...)` call to its enclosing `.version` attribute access
    # (the Tier-1 rewrite target) without a second tree walk.
    for parent in ast.walk(tree):
        for child in ast.iter_child_nodes(parent):
            child._r011_parent = parent
    _PkgResourcesVisitor(analysis).visit(tree)
    return analysis


# --- The Tier decision (see design.md "The Tier decision") ---------------------
#
# The decision is per file and TOTAL: a file resolves to exactly one of Tier 1,
# Tier 2, or Refuse -- never a mix (Req 8.3). It reads only the `_Analysis` record
# produced by `analyze` (the set of canonical members, whether each use was
# called, and the bound `pkg_resources` import names); it performs no rewrite and
# no file I/O. The later `apply` (task 7) dispatches on this verdict to the Tier-1
# rewrite (task 5), the Tier-2 pin (task 6), or the Refuse_Path.
#
# The three outcomes are named sentinels rather than bare strings so a caller
# dispatches on identity (`decision is TIER1`) and a typo is a NameError, not a
# silently-missed branch.


class _Tier:
    """A Tier-decision outcome sentinel (TIER1 / TIER2 / REFUSE).

    Instances are compared by identity; the three module-level singletons below
    are the only ones ever created. `name` is for readable reprs and debugging
    only -- callers dispatch on `is`, never on the string.
    """

    __slots__ = ("name",)

    def __init__(self, name: str):
        self.name = name

    def __repr__(self) -> str:  # pragma: no cover - debugging aid only
        return "_Tier(%s)" % self.name


# The three total outcomes of the per-file decision.
TIER1 = _Tier("TIER1")
TIER2 = _Tier("TIER2")
REFUSE = _Tier("REFUSE")


# --- Tier-1 span-local rewrite (see design.md "Tier 1 -> rewrite to stdlib") ---
#
# This section implements ONLY task 5.1: turning each recorded Tier-1 use into
# its stdlib replacement TEXT and splicing those replacements into the original
# source at the use's `ast`-reported span, editing nothing else. The imports a
# rewrite needs (task 5.2), the guarded write and the changed-list report
# (task 5.3), and the `apply` wiring (task 7) are deliberately NOT here.
#
# The design (see "Why ast, not regex") splits the work: `ast` decided WHAT and
# WHERE; this rewriter replaces only those spans in the original text and leaves
# every other byte untouched. Each replacement is built from the use's OWN
# argument AST (`_build_replacement`), so a replacement reuses the caller's exact
# argument source (the segment the author wrote for `X`, `pkg`, `name`, ...) and
# the surrounding code stays byte-for-byte identical (Req 3.1, Req 8.1).
#
# A member whose specific call shape cannot be mapped to an identical runtime
# result yields NO replacement (`_build_replacement` returns None); the Tier
# decision's `_use_adaptable_to_identical` reads that as non-Tier-1 and the file
# falls to Tier 2 (Req 3.2), so the rewriter never emits a lossy edit.


def _line_start_offsets(text: str) -> list[int]:
    """Absolute character offset of the start of each 1-based source line.

    Index 0 is unused (there is no line 0); `offsets[n]` is the character index
    in `text` where line `n` begins, matching `ast`'s 1-based `lineno`. Built
    once per file so a span's (line, column) can be turned into an absolute slice
    bound in O(1).
    """
    offsets = [0, 0]
    idx = 0
    for ch in text:
        idx += 1
        if ch == "\n":
            offsets.append(idx)
    return offsets


def _span_to_slice(text: str, line_offsets: list[int], lineno: int,
                   col_offset: int, end_lineno: int, end_col_offset: int):
    """Turn an `ast` (line, col)-(line, col) span into a (start, end) char slice.

    `ast` reports `col_offset`/`end_col_offset` as UTF-8 BYTE offsets within the
    line, while the source here is a `str`; convert each byte column to a
    character index by decoding the line-prefix of that many bytes. For the ASCII
    identifiers and punctuation `pkg_resources` rewrites touch the byte and
    character columns coincide, but the conversion stays correct when earlier
    columns on the line contain multibyte characters.
    """
    def char_index(line: int, byte_col: int) -> int:
        line_start = line_offsets[line]
        # Decode just enough of the line to map the byte column to a char column.
        line_text = text[line_start:]
        prefix = line_text.encode("utf-8")[:byte_col].decode("utf-8", "ignore")
        return line_start + len(prefix)

    return char_index(lineno, col_offset), char_index(end_lineno, end_col_offset)


class _SegmentReader:
    """Reads the exact source segment of any ast node, bound to one file's text.

    The span-local rewrite must reproduce the caller's own argument text (so `X`,
    `pkg`, `name`, ... survive byte-for-byte); this reader slices the original
    text at each node's `ast` span to get that text, rather than unparsing (which
    would not preserve the author's formatting).
    """

    def __init__(self, text: str, line_offsets: list[int]):
        self._text = text
        self._offsets = line_offsets

    def read(self, node) -> str:
        start, end = _span_to_slice(
            self._text, self._offsets,
            node.lineno, node.col_offset,
            node.end_lineno, node.end_col_offset,
        )
        return self._text[start:end]


def _positional_args(call: ast.Call):
    """The positional argument nodes of a call, or None if it has any *-unpacking.

    A `*args` splat (`ast.Starred`) in the positional list means the concrete
    argument count is not statically known, so the shape-sensitive rewrites
    cannot be built identically; such a call is reported as non-mappable by
    returning None.
    """
    args = call.args
    if any(isinstance(a, ast.Starred) for a in args):
        return None
    return args


def _build_replacement(use: _Use, reader: "_SegmentReader | None" = None) -> str | None:
    """The stdlib replacement TEXT for one Tier-1 use, or None if not mappable.

    Dispatches on the canonical member and inspects the use's own `ast` node to
    decide whether the SPECIFIC call shape maps to an identical runtime result
    (Req 3.2). Returns the replacement expression text to splice over the use's
    `rewrite_node` span, or None when the shape cannot be made identical (the
    Tier decision reads None as non-Tier-1 and drops the file to Tier 2).

    `reader` reproduces each argument's exact source segment. It is optional so
    the Tier decision can call this purely as a yes/no adaptability probe
    (`reader=None`): in that mode the builders still perform every shape check
    but return a non-None sentinel string instead of real argument text, so the
    predicate is decided without the file text. The real rewrite passes a bound
    reader and gets the concrete replacement.
    """
    node = use.node
    if not isinstance(node, ast.Call):
        return None

    def arg_text(argnode) -> str:
        # In probe mode (no reader) return a placeholder; the shape is what the
        # probe cares about, not the concrete text.
        return reader.read(argnode) if reader is not None else "\x00"

    member = use.member

    if member == "get_distribution":
        # Only `get_distribution(X).version` is Tier-1; the use must have been
        # widened to its `.version` attribute parent (task 3.1 / visit_Call). A
        # bare `get_distribution(X)` read for anything else has no widened
        # rewrite_node and is non-Tier-1.
        if not (isinstance(use.rewrite_node, ast.Attribute)
                and use.rewrite_node.attr == "version"):
            return None
        args = _positional_args(node)
        if args is None or len(args) != 1 or node.keywords:
            return None
        return "importlib.metadata.version(%s)" % arg_text(args[0])

    if member == "require":
        # Only the single-literal "ensure present / read version" shape reduces
        # to an identical `importlib.metadata.version(X)`. Multiple requirements,
        # keyword arguments, or any consumption of the returned objects are not
        # reducible identically -> non-Tier-1.
        args = _positional_args(node)
        if args is None or len(args) != 1 or node.keywords:
            return None
        return "importlib.metadata.version(%s)" % arg_text(args[0])

    if member == "iter_entry_points":
        # Designed to the Python 3.13 entry_points selection API (the target
        # runtime). `iter_entry_points(group)` -> entry_points(group=group);
        # `iter_entry_points(group, name)` -> the name-filtered comprehension.
        args = _positional_args(node)
        if args is None or node.keywords or len(args) not in (1, 2):
            return None
        group = arg_text(args[0])
        if len(args) == 1:
            return "importlib.metadata.entry_points(group=%s)" % group
        name = arg_text(args[1])
        return (
            "[e for e in importlib.metadata.entry_points(group=%s) "
            "if e.name == %s]" % (group, name)
        )

    if member == "resource_string":
        args = _positional_args(node)
        if args is None or len(args) != 2 or node.keywords:
            return None
        pkg, name = arg_text(args[0]), arg_text(args[1])
        return (
            "importlib.resources.files(%s).joinpath(%s).read_bytes()"
            % (pkg, name)
        )

    if member == "resource_stream":
        args = _positional_args(node)
        if args is None or len(args) != 2 or node.keywords:
            return None
        pkg, name = arg_text(args[0]), arg_text(args[1])
        return (
            'importlib.resources.files(%s).joinpath(%s).open("rb")'
            % (pkg, name)
        )

    if member == "resource_filename":
        # The caveat (design "resource_filename -> the caveat", Req 2.5/3.2):
        # `resource_filename` returns a path valid for the life of the process,
        # but `importlib.resources.as_file(...)` only guarantees the path inside
        # a `with` block. A span-local, byte-preserving edit cannot reproduce
        # "a path valid for the rest of the function" -- wrapping the following
        # statements in a `with` is not a span-local edit -- so the
        # identical-result mapping CANNOT be constructed from a bare expression.
        # No bounded `with`-style consumption whose semantics a span edit can
        # preserve is expressible as an expression-for-expression replacement, so
        # every `resource_filename` use is reported non-mappable here and the file
        # falls to Tier 2 rather than receiving a lossy, lifetime-changing rewrite.
        return None

    return None


def _rewrite_uses(text: str, analysis: _Analysis) -> str:
    """Replace every Tier-1 `pkg_resources` use's span with its stdlib equivalent.

    This is task 5.1's deliverable: a span-local, byte-preserving rewrite of the
    USE expressions only. For each recorded use it builds the stdlib replacement
    from the use's own argument AST and splices it over the use's rewrite span
    (the `.version` attribute access for `get_distribution`, the call expression
    otherwise). Edits are applied STRICTLY bottom-to-top (highest start offset
    first) so each splice leaves every earlier offset valid, and every byte
    outside an edited span is preserved exactly (Req 2.2-2.5, 3.1, 8.1).

    It rewrites only uses for which `_build_replacement` yields a replacement; a
    non-mappable shape (handled by the Tier decision upstream) is skipped, so a
    file that reaches this function as Tier 1 has every use replaced. Import
    insertion/removal (task 5.2) and writing/reporting (task 5.3) are NOT done
    here -- this function returns the rewritten text and nothing else.
    """
    line_offsets = _line_start_offsets(text)
    reader = _SegmentReader(text, line_offsets)
    edits = _use_edits(text, analysis, line_offsets, reader)
    return _apply_edits(text, edits)


def _use_edits(text: str, analysis: _Analysis, line_offsets: list[int],
               reader: "_SegmentReader") -> list[tuple[int, int, str]]:
    """The (start, end, replacement) splices for every Tier-1 use in the file.

    Factored out of `_rewrite_uses` so the import insertion/removal (task 5.2) can
    merge these use splices with its own import splices and apply the whole set
    against the ORIGINAL text in one bottom-to-top pass -- keeping every `ast`
    span (use spans and import spans alike) valid, because no edit shifts an
    offset that an earlier edit still refers to. Each splice replaces a use's
    `rewrite_node` span (the `.version` attribute access for `get_distribution`,
    the call expression otherwise) with the replacement built from the use's own
    argument AST; a non-mappable shape yields no replacement and is skipped.
    """
    edits: list[tuple[int, int, str]] = []
    for use in analysis.uses:
        replacement = _build_replacement(use, reader)
        if replacement is None:
            continue
        target = use.rewrite_node
        start, end = _span_to_slice(
            text, line_offsets,
            target.lineno, target.col_offset,
            target.end_lineno, target.end_col_offset,
        )
        edits.append((start, end, replacement))
    return edits


def _apply_edits(text: str, edits: list[tuple[int, int, str]]) -> str:
    """Apply (start, end, replacement) splices to `text` strictly bottom-to-top.

    Sorting by start offset descending means each splice leaves every earlier
    offset valid, so spans computed against the original `text` stay correct
    through the whole pass and every byte outside an edited span is preserved
    exactly (Req 3.1, Req 8.1). A pure insertion is a zero-width splice
    (`start == end`); ties sort the later-ending edit first, and an insertion at
    an offset sorts after a replacement ending at that same offset so the two do
    not interleave.
    """
    edits = sorted(edits, key=lambda e: (e[0], e[1]), reverse=True)
    out = text
    for start, end, replacement in edits:
        out = out[:start] + replacement + out[end:]
    return out


# --- Tier-1 import insertion and removal (see design "Imports added, old import
# removed", Req 2.1, Req 3.3) ---------------------------------------------------
#
# This is task 5.2: once the use expressions are rewritten (task 5.1), add the
# stdlib imports those rewrites need and remove the now-dead `pkg_resources`
# import, as span splices on the ORIGINAL text so they compose with the use
# splices in a single bottom-to-top pass.
#
# Three decisions, each driven only by what actually fired:
#   - WHICH stdlib imports to add: `importlib.metadata` iff at least one metadata
#     rewrite produced a replacement, `importlib.resources` iff at least one
#     resource rewrite did -- read off each rewritten use's `TIER1_REWRITES`
#     `import_`. An import no rewrite uses is never added (Req 3.3).
#   - WHETHER to add each: idempotently -- skip one already present in the parsed
#     tree's existing-imports set (`import importlib.metadata` already in the
#     file). New imports are inserted right after the file's existing import
#     block so no line above a later span moves (Req 2.1).
#   - WHETHER to remove the `pkg_resources` import: only when no `pkg_resources`
#     use remains after the rewrites. Because a Tier-1 file has every recorded use
#     replaced (a non-rewritable use would have dropped the file to Tier 2), the
#     exact `import pkg_resources` / `from pkg_resources import ...` statement span
#     is removed. A `from pkg_resources import a, b` line only reaches here when
#     every imported name was rewritten (otherwise the file is Tier 2), so the
#     whole line is dead and is removed as one span (Req 2.1).


def _imports_needed(analysis: _Analysis, reader: "_SegmentReader") -> list[str]:
    """The stdlib modules whose import a fired Tier-1 rewrite needs, in order.

    Looks only at uses that actually produced a replacement (`_build_replacement`
    non-None) and collects each one's `TIER1_REWRITES[member]["import_"]`, so an
    import is returned iff a rewrite that uses it fired (Req 3.3). The result is
    de-duplicated and ordered `importlib.metadata` before `importlib.resources`
    for a stable, readable insertion.
    """
    needed: set[str] = set()
    for use in analysis.uses:
        if _build_replacement(use, reader) is None:
            continue
        entry = TIER1_REWRITES.get(use.member)
        if entry is not None:
            needed.add(entry["import_"])
    order = [_IMPORTLIB_METADATA, _IMPORTLIB_RESOURCES]
    return [mod for mod in order if mod in needed]


def _import_statement_nodes(tree: ast.Module):
    """Every top-level `import ...` / `from ... import ...` statement node.

    Used to locate where the file's leading import block ends so a new stdlib
    import is inserted after it (never above a later span). Only module-level
    statements are considered; imports nested inside functions or classes do not
    extend the top-level import block.
    """
    return [
        node for node in tree.body
        if isinstance(node, (ast.Import, ast.ImportFrom))
    ]


def _pkg_resources_import_nodes(tree: ast.Module):
    """The top-level import statements that import `pkg_resources`, for removal.

    Matches `import pkg_resources [as ...]` (an `ast.Import` whose names include
    `pkg_resources`) and `from pkg_resources import ...` (a level-0 `ast.ImportFrom`
    whose module is `pkg_resources`). These are the exact statement spans the dead
    import removal deletes.
    """
    nodes = []
    for node in tree.body:
        if isinstance(node, ast.Import):
            if any(a.name == _PKG_RESOURCES for a in node.names):
                nodes.append(node)
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0 and (node.module or "") == _PKG_RESOURCES:
                nodes.append(node)
    return nodes


def _statement_line_slice(text: str, line_offsets: list[int], node) -> tuple[int, int]:
    """The (start, end) char slice covering a statement's whole source line(s).

    Removal deletes the entire `import` line including its trailing newline, so
    the start is the beginning of the statement's first line and the end is the
    start of the line after its last line (or end-of-text). This leaves no blank
    remnant where the import was and disturbs no other line.
    """
    start = line_offsets[node.lineno]
    last_line = node.end_lineno
    if last_line + 1 < len(line_offsets):
        end = line_offsets[last_line + 1]
    else:
        end = len(text)
    return start, end


def _import_block_insertion_offset(text: str, line_offsets: list[int],
                                   import_nodes) -> int:
    """Char offset just after the file's leading import block (insertion point).

    New stdlib imports go at the start of the line following the last top-level
    import statement, so they sit with the existing imports and no line above a
    later span moves. With no existing imports, inserts at the very top of the
    file (offset 0). The returned offset is a line start, so the inserted text is
    a whole line (`import X\n`).
    """
    if not import_nodes:
        return 0
    last = max(import_nodes, key=lambda n: n.end_lineno)
    last_line = last.end_lineno
    if last_line + 1 < len(line_offsets):
        return line_offsets[last_line + 1]
    return len(text)


def _import_edits(text: str, analysis: _Analysis, line_offsets: list[int],
                  reader: "_SegmentReader", tree: ast.Module
                  ) -> list[tuple[int, int, str]]:
    """Span splices that add the needed stdlib imports and remove the dead one.

    Returns edits against the ORIGINAL `text` (merged with the use edits and
    applied bottom-to-top by `_apply_edits`): a zero-width insertion after the
    import block for each needed, not-already-present stdlib import (Req 2.1,
    3.3), plus a line-deletion splice for each `pkg_resources` import statement,
    emitted only when no `pkg_resources` use remains after the rewrites. In a
    Tier-1 file every recorded use was rewritten, so the imports are always dead
    and removed.
    """
    edits: list[tuple[int, int, str]] = []

    import_nodes = _import_statement_nodes(tree)

    # (a) Add stdlib imports the rewrites need, idempotently. Insert all needed
    # imports as one block at the insertion offset so a single zero-width splice
    # carries them in declaration order.
    needed = _imports_needed(analysis, reader)
    to_add = [mod for mod in needed if mod not in analysis.existing_imports]
    if to_add:
        offset = _import_block_insertion_offset(text, line_offsets, import_nodes)
        block = "".join("import %s\n" % mod for mod in to_add)
        edits.append((offset, offset, block))

    # (b) Remove the now-dead pkg_resources import(s). A Tier-1 file has every
    # recorded use rewritten, so no pkg_resources use remains and the import is
    # dead; delete its whole statement line span.
    if not _pkg_resources_use_remains(analysis):
        for node in _pkg_resources_import_nodes(tree):
            start, end = _statement_line_slice(text, line_offsets, node)
            edits.append((start, end, ""))

    return edits


def _pkg_resources_use_remains(analysis: _Analysis) -> bool:
    """Whether any recorded `pkg_resources` use was left un-rewritten.

    In a Tier-1 file `decide` has already established that every recorded use is
    adaptable, so `_build_replacement` yields a replacement for all of them and
    this returns False -- the `pkg_resources` import is dead and safe to remove.
    The guard is kept explicit so the removal is gated on "no use remains" rather
    than merely on "the file was Tier 1". `_build_replacement` is called in probe
    mode (no reader) since only whether a replacement exists matters here.
    """
    return any(_build_replacement(use) is None for use in analysis.uses)


def _rewrite_tier1(text: str, analysis: _Analysis) -> str:
    """Full Tier-1 text transform: rewrite uses, add imports, drop the dead one.

    Composes task 5.1 (use-span rewrites) and task 5.2 (import insertion/removal)
    into one bottom-to-top splice pass over the ORIGINAL text, so every `ast`
    span -- use spans and import spans alike -- stays valid and every byte outside
    an edited span is preserved exactly (Req 2.1, 2.2-2.5, 3.1, 3.3, 8.1). The
    file is re-parsed here (a pure, static operation that never runs the module,
    Req 7.1) to recover the import statement nodes the collector did not retain.
    Writing and reporting the result (task 5.3) is not done here.
    """
    line_offsets = _line_start_offsets(text)
    reader = _SegmentReader(text, line_offsets)
    tree = ast.parse(text)
    edits = _use_edits(text, analysis, line_offsets, reader)
    edits += _import_edits(text, analysis, line_offsets, reader, tree)
    return _apply_edits(text, edits)


def _use_adaptable_to_identical(use: _Use) -> bool:
    """Whether one recorded use can be adapted to an identical runtime result.

    This is the per-use half of the Req 3.2 guard. A use counts toward Tier 1
    only when ALL of the following hold:

    - its canonical `member` is a key of `TIER1_REWRITES` -- the rule knows a
      standard-library equivalent for it at all;
    - the use is actually a call (`called` is True). A `pkg_resources` member
      reached as a value but not called (e.g. `pkg_resources.working_set` passed
      around) has no call to rewrite, so even a member that is otherwise in the
      Tier-1 table is a non-Tier-1 use here and forces the file to Tier 2; and
    - the call's SPECIFIC SHAPE maps to an identical runtime result. Task 3.1
      recorded each use's ast node, so this guard inspects the call's own
      argument AST (via `_build_replacement`): a bare `get_distribution(X)` read
      for something other than `.version`, a multi-requirement or keyword-bearing
      `require(...)`, a lifetime-sensitive `resource_filename`, and any
      wrong-arity resource/entry-point call are "member present but specific call
      shape not mappable identically". The rewriter cannot construct an
      identical-result replacement for them, so they are non-Tier-1 and push the
      file to Tier 2 rather than receiving a lossy rewrite.

    Deciding adaptability by asking the rewriter to build the replacement -- and
    treating "no replacement could be built" as non-adaptable -- keeps the
    Tier-1 set defined in exactly one place: a use is Tier-1 iff the span-local
    rewriter can produce an identical-result replacement for it.
    """
    if not (use.called and use.member in TIER1_REWRITES):
        return False
    return _build_replacement(use) is not None


def decide(analysis: _Analysis) -> _Tier:
    """Resolve one file to exactly one of TIER1, TIER2, or REFUSE.

    Reads only the `_Analysis` from `analyze` and returns a total verdict
    (Req 8.3) without any rewrite or file I/O:

    - REFUSE when the file could not be classified: it did not parse, or it binds
      `pkg_resources` (a bare `import pkg_resources` / `from pkg_resources import
      ...`) yet records no analyzable use of it -- an import present but used in a
      way the analyzer cannot see, which the rule declines rather than guess at
      (Req 6.1).
    - TIER1 when every recorded member is a `TIER1_REWRITES` key AND every use can
      be adapted to an identical runtime result (the Req 3.2 guard, via
      `_use_adaptable_to_identical`): a Tier-1 member whose specific call shape
      cannot be mapped identically -- or a member accessed but not called -- is
      treated as non-Tier-1 and pushes the file to Tier 2 rather than a lossy
      rewrite.
    - TIER2 otherwise: the file uses something from `pkg_resources` the rule will
      not hand-rewrite, so the fallback pins a setuptools that still bundles it.
    """
    if not analysis.parsed:
        # An unparseable file cannot be classified -> Refuse (Req 6.1).
        return REFUSE

    members = analysis.members
    if not members:
        # No analyzable use recorded. If the file nonetheless binds
        # `pkg_resources` (qualified import or a direct `from pkg_resources
        # import ...`), that is an import present but used in a way the analyzer
        # cannot see -> Refuse rather than guess (Req 6.1).
        if analysis.qualified_aliases or analysis.direct_members:
            return REFUSE
        # No pkg_resources binding and no use at all: nothing in the file is a
        # pkg_resources member outside the Tier-1 set, so there is nothing to
        # hand-rewrite; the fallback pin is the safe, total outcome.
        return TIER2

    # Every recorded member must be rewritable AND every individual use must be
    # adaptable to an identical result; a single non-adaptable use drops the whole
    # file to Tier 2 (the decision is total, never a mix -- Req 8.3).
    if all(_use_adaptable_to_identical(use) for use in analysis.uses):
        return TIER1
    return TIER2


# --- Tier-2 pin (see design.md "Tier 2 -> pin setuptools<82") ------------------
#
# When the classifier returns TIER2, r011 makes NO source rewrite; it adds the
# single pin `setuptools<82` (TIER2_PIN) to the package's `install_requires`,
# reusing r010's narrow, static, dedupe-aware `install_requires` editing VERBATIM
# with `dist = TIER2_PIN`. The helpers are r010's own functions (loaded above as
# `_r010`), not copies, so the probe order, the three list-format appends, the
# computed-from-requirements-file and variable-chase paths, and the
# no-`install_requires` `setup(...)` insert all behave byte-for-byte as they do in
# r010 -- the only r011-specific input is the pin string.
#
# This function implements the "add the pin" path (task 6.1): deciding WHERE the
# pin goes among the metadata formats and the computed/variable paths, and the
# no-`install_requires` insert. It also carries the dedupe of an already-present
# `setuptools` entry (task 6.2) -- see `_declares_setuptools_by_name` below for
# why r010's dedupe cannot be relied on as-is for a SPECIFIER pin. The `apply`
# wiring that reaches this from the Tier decision is task 7; it is not added here.


def _declares_setuptools_by_name(src_dir, dist):
    """Whether `dist`'s distribution is ALREADY declared, deduped by bare NAME.

    This is the task-6.2 dedupe gate, and it exists because r010's dedupe cannot
    be relied on as-is for a SPECIFIER pin. r010's readers
    (`_declares_distribution`, `_variable_list_declares`,
    `_requirements_file_declares`) each compare the WHOLE `dist` string against a
    set/scan of BARE declared names: `dist.strip().lower() in <bare names>`. In
    r010 `dist` is always a bare name (e.g. `PyYAML`), so that works. But the
    Tier-2 pin r011 passes is the SPECIFIER `setuptools<82`, and
    `"setuptools<82" in {"setuptools"}` is False -- so r010's own dedupe would
    NOT fire, and an existing `setuptools>=40` entry would wrongly get a second
    `setuptools<82` appended.

    The fix (design "Dedupe -- existing setuptools entry", Req 4.2) is to reduce
    the pin to its bare distribution name BEFORE the membership check:
    `_dist_name("setuptools<82")` returns `"setuptools"`. This function reuses
    r010's name-based readers VERBATIM, but passes that bare name so they compare
    `"setuptools"` against the declared names -- deduping `setuptools`,
    `setuptools>=X`, even `setuptools>=99` (any specifier), case-insensitively,
    ignoring the specifier/extras. It never tightens or rewrites an existing
    entry; a present name means "leave it alone".

    It mirrors r010's probe/path selection so it inspects exactly the region the
    matching append helper would edit (and no other): the computed/variable path
    reads the setup.py variable list literal or the referenced requirements file;
    the inline-list path probes `("setup.py", "setup.cfg", "pyproject.toml")` in
    order. Returns True as soon as the bare name is found declared, else False.
    All reads are static and never execute package code (Req 7.1).
    """
    bare = _r010._dist_name(dist)
    if bare is None:  # pragma: no cover - TIER2_PIN always has a name token
        return False

    # (1) Computed-from-requirements-file / variable-chase path: when setup.py
    # assigns install_requires a COMPUTED (non-inline-list) value, that
    # assignment owns the whole setup.py case, so dedupe exactly where that path
    # would append -- the variable's list literal, or the referenced
    # requirements file -- and nowhere else.
    if src_dir.exists("setup.py") and not src_dir.is_test("setup.py"):
        setup_text = src_dir.read("setup.py")
        if (_r010._SETUP_PY_INSTALL_REQUIRES_COMPUTED_RE.search(setup_text) is not None
                and _r010._SETUP_PY_INSTALL_REQUIRES_RE.search(setup_text) is None):
            var_name = _r010._install_requires_variable(setup_text)
            if var_name is not None:
                # Variable-chase: a list-literal RHS is deduped in place; a
                # requirements-file RHS is deduped in the referenced file.
                if _r010._variable_list_declares(setup_text, var_name, bare):
                    return True
                req_name = _r010._requirements_filename_via_variable(setup_text, var_name)
            else:
                req_name = _r010._requirements_filename_from_setup(setup_text)
            if req_name is not None:
                req_rel = req_name.replace("\\", "/")
                if src_dir.exists(req_rel) and not src_dir.is_test(req_rel):
                    if _r010._requirements_file_declares(src_dir.read(req_rel), bare):
                        return True
            # The computed path owns setup.py exclusively; do not fall through to
            # probe other metadata for this package.
            return False

    # (2) Inline-list path: probe the metadata files in r010's order and dedupe
    # against the first file that declares the dependency list, mirroring
    # `_add_dependency_to_metadata` (which stops at the first file that owns it).
    for rel in _r010._METADATA_FILES:
        if not src_dir.exists(rel) or src_dir.is_test(rel):
            continue
        if _r010._declares_distribution(src_dir.read(rel), rel, bare):
            return True
    return False


def _add_pin_to_metadata(src_dir, dist):
    """Add the Tier-2 setuptools pin to `install_requires`, reusing r010's helpers.

    This is the Tier-2 metadata edit. It dispatches over the package's build
    metadata exactly as r010's source-import branch does, but with the pin string
    (`setuptools<82`) in place of r010's mapped distribution, so every editing
    decision -- probe order, which format to touch, how to format the appended
    element, and the dedupe-by-name short-circuit -- is r010's, shared verbatim:

    1. Computed-from-requirements-file / variable-chase path. When `setup.py`
       assigns `install_requires` a COMPUTED (non-inline-list) value, that
       assignment owns the whole setup.py case: if it is
       `install_requires=<variable>`, follow the variable to its module-level
       assignment (a `[ ... ]` list literal is appended to; a literal
       requirements filename reachable from it -- possibly one hop further -- is
       appended to); otherwise a literal requirements filename named inline on the
       assignment is appended to. If neither resolves, this path REFUSES (returns
       nothing changed) rather than falling through to edit some other region
       (r010 `_add_dependency_via_variable` / `_add_dependency_to_requirements_file`).
    2. No-`install_requires` insert. When `setup.py` calls `setup(...)` but the
       word `install_requires` is absent entirely, insert a fresh
       `install_requires=["setuptools<82"]` keyword argument into that call,
       leaving every other argument and line byte-identical (r010
       `_add_install_requires_to_setup_py` / `_insert_install_requires`, Req 4.5).
    3. Inline-list path. Otherwise probe `("setup.py", "setup.cfg",
       "pyproject.toml")` in order and append the pin to the first file that
       declares an editable dependency list -- the setup.py list literal, the
       setup.cfg indented block, or the pyproject.toml array -- deduping an
       existing `setuptools` by name (r010 `_add_dependency_to_metadata`).

    Returns the list of changed relpaths (at most one), empty when nothing was
    changed -- a dedupe no-op, a refuse, or no editable metadata. Every helper
    reads metadata STATICALLY and never executes package code (Req 7.1, 7.2); all
    writes go through the guarded `src_dir.write` inside r010's helpers, which
    never touch a test path (Req 9.3).

    The three setup.py shapes (computed/variable, no-install_requires, inline
    list) are mutually exclusive and tried in that order, matching r010 so the
    same package produces the same file edit whichever rule reaches it.

    Dedupe (task 6.2, Req 4.2): before any edit, if `setuptools` is already
    declared in any form (`setuptools`, `setuptools>=X`, even `setuptools>=99`),
    this returns an empty changed list and writes nothing -- the pin is never
    duplicated and an existing entry is never tightened to `<82`. The dedupe is
    by bare distribution NAME (case-insensitive, ignoring specifier/extras): the
    pin is reduced to its name via r010's `_dist_name` BEFORE the membership
    check, because r010's own dedupe compares the whole `dist` string and so
    would not fire for the specifier `setuptools<82` (see
    `_declares_setuptools_by_name`).
    """
    changed: list[str] = []

    # Dedupe by bare name first (task 6.2, Req 4.2): an already-declared
    # `setuptools` (any specifier) leaves the file byte-for-byte unchanged and
    # the pin is never duplicated or tightened. This must precede the edit paths
    # because r010's helpers dedupe against the whole `dist` string and would
    # miss the `setuptools<82` specifier.
    if _declares_setuptools_by_name(src_dir, dist):
        return changed

    # (1) Computed-from-requirements-file / variable-chase path. Mirror r010: this
    # path owns setup.py exclusively when `install_requires` is assigned a
    # computed (non-inline-list) value, so detect that shape statically and, when
    # present, decide the outcome here without falling through to other metadata.
    if src_dir.exists("setup.py") and not src_dir.is_test("setup.py"):
        setup_text = src_dir.read("setup.py")
        if (_r010._SETUP_PY_INSTALL_REQUIRES_COMPUTED_RE.search(setup_text) is not None
                and _r010._SETUP_PY_INSTALL_REQUIRES_RE.search(setup_text) is None):
            if _r010._install_requires_variable(setup_text) is not None:
                edited = _r010._add_dependency_via_variable(src_dir, dist)
            else:
                edited = _r010._add_dependency_to_requirements_file(src_dir, dist)
            if edited is not None:
                changed.append(edited)
            return changed

    # (2) No-`install_requires` insert: a setup() call that declares none gets a
    # fresh `install_requires=["setuptools<82"]` keyword argument (Req 4.5).
    if src_dir.exists("setup.py") and not src_dir.is_test("setup.py"):
        setup_text = src_dir.read("setup.py")
        if "install_requires" not in setup_text:
            edited = _r010._add_install_requires_to_setup_py(src_dir, dist)
            if edited is not None:
                changed.append(edited)
                return changed

    # (3) Inline-list path: append the pin to the first metadata file that
    # declares an editable dependency list, deduping an existing setuptools entry.
    edited = _r010._add_dependency_to_metadata(src_dir, dist)
    if edited is not None:
        changed.append(edited)
    return changed

# --- Tier-1 write and report (see design "Imports added, old import removed",
# Req 2.6, Req 3.1, Req 3.4, Req 8.1) -------------------------------------------
#
# This is task 5.3: wrap the full Tier-1 text transform (task 5.1 use rewrites +
# task 5.2 import insertion/removal, composed by `_rewrite_tier1`) into the
# write-and-report step for the Tier-1 path. It is the single place the Tier-1
# path commits its result, and the only write channel it uses is the guarded
# `src_dir.write` (the SourceTree write that refuses a test path), so the
# never-touch-tests policy is enforced structurally here too.
#
# The report follows the engine-wide "changed iff written" discipline: the file
# is reported in the changed list exactly when it was written, and it is written
# exactly when the rewrite actually altered a byte. A Tier-1 transform that
# produces text identical to the original (nothing to rewrite after all) writes
# nothing and reports nothing -- the rule never writes a file it does not report
# and never reports a file it did not change.


def _apply_tier1(src_dir, owner, text, analysis):
    """Write the Tier-1 rewrite of `owner` and report it, else report unchanged.

    Compute the full Tier-1 transformed text with `_rewrite_tier1` (the composed
    use-span rewrites and import insertion/removal) and compare it to the
    original `text`:

    - when the transformed text DIFFERS from the original, write it through the
      guarded `src_dir.write(owner, new)` -- the only write channel, which raises
      on a test path -- and return `[owner]` as the changed list (Req 2.6, 8.1);
    - when the transformed text is IDENTICAL to the original, write nothing and
      return `[]`, reporting the file unchanged (Req 3.4).

    Every byte outside the rewritten use spans and the edited import lines is
    preserved exactly, because `_rewrite_tier1` splices only those spans against
    the original text (Req 3.1). This helper performs no classification and no
    rewrite of its own; it only commits the already-computed Tier-1 result. The
    `apply` dispatch that reaches it from the Tier decision is task 7.
    """
    new = _rewrite_tier1(text, analysis)
    if new == text:
        # Nothing changed: write nothing, report nothing (Req 3.4).
        return []
    src_dir.write(owner, new)
    return [owner]

# --- The Refuse_Path and the apply() wiring (see design "Refuse_Path",
# "apply(src_dir, ctx)", Req 6, Req 7.2, Req 8.3, Req 9.1) ----------------------
#
# This is task 7: the single entry point the runner calls, wiring the matcher's
# saved owner (ctx["owner_file"]) through the static classifier (analyze +
# decide) to exactly one of the three total outcomes for that file -- Tier 1
# (source rewrite, task 5.3's `_apply_tier1`), Tier 2 (metadata pin, task 6's
# `_add_pin_to_metadata`), or Refuse (nothing).
#
# The Refuse_Path is the structural no-change outcome: make no change, report an
# empty changed list, and leave the tree byte-for-byte unchanged. It is taken
# whenever the rule cannot act unambiguously (Req 6.3, 6.4):
#
#   - the owner is unknown or unreadable -- ctx is None, ctx["owner_file"] is
#     absent/empty, or the owner path cannot be read -- so the rule cannot even
#     locate the file to classify;
#   - the owner is a test path -- apply() never writes a test file, mirroring the
#     matcher's gate as a structural backstop even if apply() is reached directly
#     (Req 9.1);
#   - the owning file's use cannot be classified: it did not parse, or it binds
#     `pkg_resources` with no analyzable use (REFUSE from `decide`, Req 6.1);
#   - a Tier-2 pin is required but there is no editable build metadata and no
#     `setup(...)` call to add one to -- `_add_pin_to_metadata` returns an empty
#     changed list, having created no metadata file (Req 6.2); or
#   - deciding where to add the pin would require evaluating package code -- a
#     computed `install_requires`, a runtime-computed requirements filename, or a
#     value behind a conditional the static readers refuse to chase -- which
#     surfaces as the same empty changed list from `_add_pin_to_metadata`
#     (Req 7.2).
#
# In every refuse case the rule writes nothing and returns []. Tier 1 and Tier 2
# are mutually exclusive per file (Req 8.3): `decide` returns exactly one verdict
# and apply() dispatches to exactly one branch, never both. The rule never writes
# a file it does not report and never reports a file it did not change -- each
# branch returns precisely the changed list its write step produced.


def apply(src_dir, ctx=None):
    """Classify the owning file and apply exactly one of Tier 1, Tier 2, or Refuse.

    Read the owning file named by `ctx["owner_file"]`, classify its
    `pkg_resources` use statically (`analyze` + `decide`), and dispatch to the one
    matching outcome, returning the accumulated list of changed relpaths (empty
    when nothing changed). The decision is total and per file -- exactly one of
    Tier 1 (source rewrite), Tier 2 (metadata pin), or Refuse (no change) -- never
    a mix (Req 8.3).

    Refuse_Path (make no change, return [], leave the tree byte-for-byte
    unchanged -- Req 6.3, 6.4):

    - `ctx` is None, carries no `owner_file`, or `owner_file` is empty: the rule
      cannot locate the file to classify, so it refuses rather than guess.
    - the owner is a test path (`src_dir.is_test`): apply() never writes a test
      file; this mirrors the matcher's gate as a structural backstop for a direct
      or forced call (Req 9.1).
    - the owner cannot be read (it does not exist on disk): nothing to classify,
      so refuse.
    - `decide` returns REFUSE: the file did not parse, or it binds
      `pkg_resources` with no analyzable use (Req 6.1).
    - `decide` returns TIER2 but `_add_pin_to_metadata` changes nothing: there is
      no editable build metadata and no `setup(...)` call to add one to (Req 6.2),
      a `setuptools` entry is already declared (dedupe, Req 4.2), or deciding
      where to add the pin would require evaluating package code -- a computed
      `install_requires`, a runtime-computed requirements filename, or a value
      behind a conditional the static readers decline to chase (Req 7.2). In each
      case no metadata file is created and the changed list is empty.

    All reads are static and never execute package code (Req 7.1); the Tier
    branches write only through the guarded `SourceTree.write`, which refuses a
    test path (Req 9.1).
    """
    changed: list[str] = []

    # Owner resolution. Without a readable, non-test owner the rule cannot
    # classify anything -> Refuse (Req 6.4).
    if ctx is None:
        return changed
    owner = ctx.get("owner_file")
    if not owner:
        return changed
    if src_dir.is_test(owner):
        # Structural backstop for the never-touch-tests policy: apply() never
        # writes a test path even if reached directly (Req 9.1).
        return changed
    if not src_dir.exists(owner):
        return changed
    try:
        text = src_dir.read(owner)
    except (OSError, UnicodeError):
        # Unreadable owner -> cannot classify -> Refuse.
        return changed

    # Static classification: analyze the owning file's pkg_resources use, then
    # resolve it to a total verdict. Neither step runs package code (Req 7.1).
    analysis = analyze(text)
    verdict = decide(analysis)

    if verdict is TIER1:
        # Tier 1: rewrite the known uses to their stdlib equivalents and report
        # the owner iff a byte actually changed (Req 2.6, 3.4, 8.3).
        return _apply_tier1(src_dir, owner, text, analysis)

    if verdict is TIER2:
        # Tier 2: make NO source rewrite; add the setuptools<82 pin to the
        # package's install_requires. An empty result here IS the Refuse_Path --
        # no editable metadata / no setup() call (Req 6.2), an existing setuptools
        # entry (dedupe, Req 4.2), or code-dependent metadata the static readers
        # decline (Req 7.2) -- so nothing is written and the changed list stays
        # empty (Req 8.3).
        return _add_pin_to_metadata(src_dir, TIER2_PIN)

    # REFUSE: the use could not be classified -- unparseable file, or a bare
    # `import pkg_resources` with no analyzable use (Req 6.1). Make no change,
    # write nothing, and return the empty changed list; the tree is byte-for-byte
    # unchanged (Req 6.3, 6.4).
    return changed
