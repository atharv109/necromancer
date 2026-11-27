"""r010-missing-dependency: undeclared third-party import -> mapped PyPI distribution.

Scope: an abandoned package frequently imports a third-party module it never
declared as a dependency -- the module happened to be installed on the author's
machine, so the missing declaration was never noticed. On a clean Python 3.13
build or test environment the undeclared import surfaces at import or collection
time as `ModuleNotFoundError: No module named '<top-level-module>'`.

This rule clears such a failure only when the missing top-level module is a key
in an explicit, hardcoded table (MODULE_TO_DIST) that maps an import name to a
PyPI distribution name. The import name and the distribution name are not always
the same -- `yaml` is published as `PyYAML`, `dateutil` as `python-dateutil`,
and `nose` is revived through `pynose` -- and that relationship cannot be
inferred safely, so it is carried by the table and never guessed.

The fix depends on which file triggered the import. When the importing file is
package SOURCE (non-test), the missing dependency is a real runtime requirement,
so the rule adds the mapped distribution to `install_requires` in the package's
build metadata (`setup.py`, `setup.cfg`, or `pyproject.toml`), preserving the
existing entries and never duplicating one already present. When the importing
file is a TEST file, the dependency is a test-only need: the rule installs the
distribution into the test environment only and records it as a Test_Dependency,
leaving the test file and every package file byte-for-byte unchanged.

Any missing top-level module that is not a key in the table goes to the refuse
path: the rule makes no change and reports no change rather than inventing a
distribution name. It refuses rather than half-fixes; it never widens scope to
force a pass.

Spec: .kiro/specs/r010-missing-dependency/
"""

from __future__ import annotations

import re

RULE_ID = "MR-2026-010-missing-dependency"
TITLE = ("undeclared third-party import (ModuleNotFoundError) -> mapped PyPI "
         "distribution in install_requires, or a test-only env install")
SPEC_PATH = ".kiro/specs/r010-missing-dependency/"

# MODULE_TO_DIST: the rule's single source of truth, both for which missing
# modules it handles (table membership) and for the PyPI distribution each maps
# to (the mapped value). It is the analog of r006's MAPPING_TABLE and r009's
# IMPORT_MAP, and is extended only by adding entries.
#
# The key is a top-level import name; the value is the PyPI distribution the rule
# installs or declares. For `yaml`, `dateutil`, and `nose` the value deliberately
# differs from the key (import name != distribution name); the rule always uses
# the value, never the key, as the distribution. A top-level module that is not a
# key here is handled by the refuse path and is never given a synthesized
# distribution name.
MODULE_TO_DIST: dict[str, str] = {
    "mock": "mock",
    "six": "six",
    "nose": "pynose",
    "yaml": "PyYAML",
    "dateutil": "python-dateutil",
    "simplejson": "simplejson",
    "lxml": "lxml",
    "requests": "requests",
}


# Captures the quoted module name out of a "No module named '<mod>'" error,
# mirroring r009's matcher style. The capture group holds the full dotted module
# path (e.g. `yaml`, `dateutil.parser`) so matches() can reduce it to its
# top-level segment and test that against MODULE_TO_DIST.
_NO_MODULE_RE = re.compile(r"No module named '([^']+)'")


def matches(error_text):
    """Return True only for a missing-module error whose top-level is mapped.

    Parse the quoted module name out of `No module named '<mod>'`, reduce it to
    its top-level segment (the first dotted part), and return True only when that
    top-level name is a key in MODULE_TO_DIST. Table membership is the whole
    matching decision -- the mapped distribution name is never consulted here:

    - `No module named 'yaml'` -> True (Req 1.1, 1.3);
    - a submodule form such as `No module named 'dateutil.parser'` -> top-level
      `dateutil`, which is a key -> True (Req 1.2, 1.3);
    - `No module named 'nose'` -> True even though it maps to the differing
      distribution `pynose` (Req 1.3);
    - `No module named 'numpy'` -> top-level `numpy`, not a key -> False
      (Req 1.4);
    - any unrelated failure such as `invalid mode: 'U'`, or text that does not
      parse to a known top-level key -> False (Req 1.5).
    """
    match = _NO_MODULE_RE.search(error_text)
    if match is None:
        return False
    top_level = match.group(1).split(".", 1)[0]
    return top_level in MODULE_TO_DIST


def _resolve_distribution(ctx):
    """Resolve the mapped distribution from the current error text.

    Re-parse the quoted module out of the error text the runner carries in
    `ctx["first_error"]` (the same text `matches` saw), reduce it to its
    top-level (first dotted) segment, and look that segment up in
    MODULE_TO_DIST. Membership was already guaranteed by `matches`, but the
    lookup is repeated here because `apply` owns the actual distribution name
    (Req 1.1).

    Returns the mapped distribution name, or None when the distribution cannot
    be resolved -- no ctx, no error text, an error that does not parse to a
    quoted module, or a top-level segment absent from the table. None signals the
    Refuse_Path (handled fully in task 4): the caller changes nothing and returns
    an empty list rather than synthesizing a distribution name.
    """
    if not ctx:
        return None
    error_text = ctx.get("first_error") or ctx.get("error_text")
    if not error_text:
        return None
    match = _NO_MODULE_RE.search(error_text)
    if match is None:
        return None
    top_level = match.group(1).split(".", 1)[0]
    return MODULE_TO_DIST.get(top_level)


# Build-metadata files probed, in a fixed order, for an editable dependency
# list. The first file that both exists and declares a list the rule can
# narrowly locate is the one edited; the rest are left untouched. The order
# (setup.py, setup.cfg, pyproject.toml) matches the design's probe order.
_METADATA_FILES = ("setup.py", "setup.cfg", "pyproject.toml")

# setup.py: the `install_requires=[ ... ]` keyword-argument list literal passed
# to setup(). The pattern captures the kwarg name + `=` + opening bracket (the
# region prefix) and the full body up to the matching close bracket. It is
# deliberately narrow -- it only fires on a real `[ ... ]` list literal, not on a
# computed value (`install_requires=deps`) which falls to the refuse path -- and
# it never crosses a nested bracket because the body is non-`]` characters only.
_SETUP_PY_INSTALL_REQUIRES_RE = re.compile(
    r"(install_requires\s*=\s*\[)([^\]]*)(\])",
    re.DOTALL,
)

# pyproject.toml (PEP 621): the `dependencies = [ ... ]` array under [project].
# Same narrow shape as the setup.py literal -- a real array, not a computed or
# dynamic value.
_PYPROJECT_DEPENDENCIES_RE = re.compile(
    r"(^[ \t]*dependencies\s*=\s*\[)([^\]]*)(\])",
    re.DOTALL | re.MULTILINE,
)


def _append_list_element(text, pattern, dist):
    """Append a `"<dist>"` element to the bracketed list the pattern locates.

    The pattern must capture three groups: the region prefix through the opening
    `[`, the existing body between the brackets, and the closing `]`. Only that
    bracketed region is rewritten; every byte outside it -- other setup() keyword
    arguments, other TOML tables, comments, trailing whitespace -- is preserved
    exactly (Req 7.1). Returns the edited text, or None when the pattern does not
    match (the list is absent or in a form too wide to locate narrowly), which is
    the refuse signal for this file.

    The new element is formatted to blend with the existing body: if the body
    already holds entries, the new one is appended after the last with the same
    leading indentation and a comma; an empty list gets the single element with
    no surrounding whitespace. The body is never reflowed and existing entries
    are never reordered or rewritten (Req 3.2).
    """
    match = pattern.search(text)
    if match is None:
        return None

    prefix, body, suffix = match.group(1), match.group(2), match.group(3)
    element = '"%s"' % dist

    if body.strip() == "":
        # Empty list: insert the single element, leaving any whitespace that
        # separated the brackets (e.g. a blank multiline `[\n]`) untouched.
        new_body = element if body == "" else body + element
    else:
        stripped = body.rstrip()
        trailing_ws = body[len(stripped):]
        if stripped.endswith(","):
            # Already comma-terminated: append after the comma, matching the
            # indentation of the final existing entry when the list is multiline.
            indent = _last_entry_indent(stripped)
            if indent is not None:
                new_body = stripped + indent + element + "," + trailing_ws
            else:
                new_body = stripped + " " + element + "," + trailing_ws
        else:
            indent = _last_entry_indent(stripped)
            if indent is not None:
                new_body = stripped + "," + indent + element + "," + trailing_ws
            else:
                new_body = stripped + ", " + element + trailing_ws

    return text[:match.start()] + prefix + new_body + suffix + text[match.end():]


def _last_entry_indent(stripped_body):
    """The newline+indentation preceding the last entry of a multiline list.

    Returns a string like "\n    " to reuse as the separator before the appended
    element so it lines up with the existing entries, or None when the body is a
    single line (no newline), in which case the caller uses inline spacing.
    """
    newline = stripped_body.rfind("\n")
    if newline == -1:
        return None
    line = stripped_body[newline + 1:]
    indent = line[: len(line) - len(line.lstrip(" \t"))]
    return "\n" + indent


def _append_setup_cfg_install_requires(text, dist):
    """Append an indented `<dist>` line to a setup.cfg `install_requires =` block.

    setup.cfg declares dependencies as an `install_requires =` key under
    `[options]`, with one requirement per indented continuation line. The rule
    locates that key, finds the span of its indented continuation lines, and
    inserts a new continuation line carrying `<dist>` after the last one,
    indented to match. Only that block is rewritten; every other key, section,
    and line is preserved exactly (Req 7.1). Returns the edited text, or None
    when no `install_requires =` key with an indented block is present (the
    refuse signal for this file).
    """
    lines = text.splitlines(keepends=True)
    key_re = re.compile(r"^(install_requires)[ \t]*=[ \t]*(.*)$")
    for i, line in enumerate(lines):
        m = key_re.match(line)
        if m is None:
            continue

        # Collect the indented continuation lines that follow the key. A
        # one-per-line block has its requirements on the lines after the key;
        # a blank line or a non-indented line ends the block.
        j = i + 1
        last_entry_idx = None
        entry_indent = None
        while j < len(lines):
            cont = lines[j]
            stripped = cont.strip()
            if stripped == "":
                break
            leading = cont[: len(cont) - len(cont.lstrip(" \t"))]
            if leading == "":
                break  # not indented -> next key/section, block ended
            last_entry_idx = j
            if entry_indent is None:
                entry_indent = leading
            j += 1

        inline_value = m.group(2).strip()
        if last_entry_idx is None and inline_value == "":
            # `install_requires =` with no indented entries and no inline value:
            # too empty/ambiguous to locate a block narrowly -> refuse this file.
            return None

        indent = entry_indent if entry_indent is not None else "    "
        # Preserve the line ending already in use in the file.
        newline = "\n"
        anchor = last_entry_idx if last_entry_idx is not None else i
        anchor_line = lines[anchor]
        if anchor_line.endswith("\r\n"):
            newline = "\r\n"
        elif anchor_line.endswith("\n"):
            newline = "\n"

        new_line = indent + dist + newline
        # Ensure the anchor line ends with a newline before we append after it.
        if not lines[anchor].endswith(("\n", "\r\n", "\r")):
            lines[anchor] = lines[anchor] + newline
        lines.insert(anchor + 1, new_line)
        return "".join(lines)

    return None


# A requirement string carries the distribution name up front, optionally
# followed by an extras group in [] and/or a version specifier. This splits the
# bare distribution name off the rest so dedupe can compare names alone:
# everything from the first version operator, extras bracket, or whitespace
# onward is the specifier/extras tail, not part of the name. It fires only on the
# leading name token and never crosses into another requirement.
_DIST_NAME_RE = re.compile(r"^\s*([A-Za-z0-9._-]+)")


def _dist_name(requirement):
    """The bare distribution name of a requirement string, or None.

    Strips any extras group (`[...]`), version specifier (`==`, `>=`, `<=`,
    `~=`, `!=`, `>`, `<`, `===`), and surrounding whitespace, returning only the
    leading distribution-name token. `PyYAML`, `PyYAML>=5`, `PyYAML==5.4`, and
    `PyYAML[fast]` all reduce to `PyYAML`. Returns None when the string holds no
    name token (empty or punctuation only), so such a fragment never counts as a
    declared distribution.
    """
    match = _DIST_NAME_RE.match(requirement)
    if match is None:
        return None
    return match.group(1)


def _setup_cfg_install_requires_block(text):
    """The text of a setup.cfg `install_requires =` continuation block, or None.

    Locates the `install_requires =` key and returns the concatenation of its
    inline value (if any) and its indented continuation lines -- the span the
    append targets -- so dedupe scans exactly the declared requirements and no
    other key or section. Returns None when the key is absent, mirroring the
    locator `_append_setup_cfg_install_requires` uses.
    """
    lines = text.splitlines(keepends=True)
    key_re = re.compile(r"^(install_requires)[ \t]*=[ \t]*(.*)$")
    for i, line in enumerate(lines):
        m = key_re.match(line)
        if m is None:
            continue
        block = [m.group(2)]
        j = i + 1
        while j < len(lines):
            cont = lines[j]
            if cont.strip() == "":
                break
            leading = cont[: len(cont) - len(cont.lstrip(" \t"))]
            if leading == "":
                break  # not indented -> next key/section
            block.append(cont)
            j += 1
        return "".join(block)
    return None


def _declared_dist_names(text, rel):
    """The set of lowercased distribution names declared in `rel`'s dep list.

    Scopes extraction to the dependency-list region the matching append locator
    uses, so only real declared requirements are considered -- never an unrelated
    identifier, import, or string elsewhere in the file:

    - `setup.py` / `pyproject.toml`: the `[ ... ]` list literal located by the
      format's regex; each quoted string element is reduced to its bare name.
    - `setup.cfg`: the `install_requires =` block under `[options]`; each
      non-empty continuation line is reduced to its bare name.

    Returns an empty set when the dependency list is absent or in a form the rule
    does not edit (the append locator would refuse that file anyway).
    """
    names: set[str] = set()

    if rel == "setup.cfg":
        block = _setup_cfg_install_requires_block(text)
        if block is None:
            return names
        for line in block.splitlines():
            name = _dist_name(line)
            if name is not None:
                names.add(name.lower())
        return names

    pattern = (_SETUP_PY_INSTALL_REQUIRES_RE if rel == "setup.py"
               else _PYPROJECT_DEPENDENCIES_RE)
    match = pattern.search(text)
    if match is None:
        return names
    body = match.group(2)
    for quoted in re.findall(r"""["']([^"']*)["']""", body):
        name = _dist_name(quoted)
        if name is not None:
            names.add(name.lower())
    return names


def _declares_distribution(text, rel, dist):
    """Whether `dist` is already declared in `rel`'s dependency list.

    Compares by distribution NAME, case-insensitively, ignoring any version
    specifier or extras group (Req 3.3): a `PyYAML>=5` or `pyyaml` already in the
    list counts as `PyYAML` being present, so the rule adds no duplicate and
    leaves the file byte-for-byte unchanged (Req 7.2). The scan is confined to the
    declared dependency list for the file's format (see `_declared_dist_names`),
    never the whole file, so an unrelated identifier never spuriously blocks the
    edit.
    """
    return dist.strip().lower() in _declared_dist_names(text, rel)


def _add_dependency_to_metadata(src_dir, dist):
    """Edit the first metadata file that declares an editable dependency list.

    Probe setup.py, setup.cfg, then pyproject.toml in order. For each that
    exists and is non-test build source, try the format-appropriate narrow edit;
    the first file that yields a changed text is written through the guarded
    `src_dir.write` and its relpath is returned. A file that exists but declares
    its dependencies in a form the rule cannot narrowly locate is skipped (the
    next file is tried), and when none can be edited the function returns None --
    the refuse signal the caller turns into an empty changed list (Req 5, the
    "no editable install_requires" error-handling case).

    Returns the edited relpath on success, or None when no file was edited.
    """
    for rel in _METADATA_FILES:
        if not src_dir.exists(rel):
            continue
        # Build metadata is non-test build source; honor the guard uniformly and
        # never read or rewrite a path the guard classifies as a test (Req 6.1).
        if src_dir.is_test(rel):
            continue

        text = src_dir.read(rel)
        # Dedupe (Req 3.3, 7.2): if this file already declares the mapped
        # distribution -- by name, case-insensitively, ignoring any version
        # specifier or extras -- leave it byte-for-byte unchanged and perform no
        # write. The file still "owns" the dependency list, so probing stops here
        # rather than appending a duplicate to a later file.
        if _declares_distribution(text, rel, dist):
            return None

        if rel == "setup.py":
            new = _append_list_element(text, _SETUP_PY_INSTALL_REQUIRES_RE, dist)
        elif rel == "setup.cfg":
            new = _append_setup_cfg_install_requires(text, dist)
        else:  # pyproject.toml
            new = _append_list_element(text, _PYPROJECT_DEPENDENCIES_RE, dist)

        if new is None or new == text:
            continue
        src_dir.write(rel, new)
        return rel

    return None


def _importing_file(src_dir, ctx):
    """The relative path of the file whose import triggered the error.

    The runner computes the owning file of the first error (`owner_file_of`) and
    carries it in `ctx["owner_file"]`; reuse that rather than re-deriving it. The
    path is normalized to forward slashes so `SourceTree.is_test` classifies it
    the same way the guard does. Returns None when no owning file is available,
    in which case the source path cannot pin the import to a file.
    """
    if not ctx:
        return None
    owner = ctx.get("owner_file")
    if not owner:
        return None
    return owner.replace("\\", "/")


def apply(src_dir, ctx=None):
    """Add the mapped distribution (source) or request a test-env install (test).

    Resolve the mapped distribution from the current error text, classify the
    importing file, then dispatch to the per-outcome branch. Every path returns
    the accumulated list of changed relative paths, which is empty on any
    refusal; the rule never writes a file it does not report, never reports a
    file it did not change, and never synthesizes a distribution name. An empty
    result is read by the runner as "no progress" rather than letting a half-fix
    win (Req 5.1, 5.2, 5.3, 7.2).

    Resolution + classification (Req 1.1, 3.1, 6.1):
    - Re-parse the quoted module from `ctx["first_error"]`, reduce it to its
      top-level segment, and map it through MODULE_TO_DIST. A top-level segment
      absent from the table (or an unresolvable error) is the Refuse_Path: make
      no change, return the empty changed list, synthesize no name. (An unmapped
      module is already rejected in `matches`, so `apply` is normally entered
      only for a mapped module; this guard is the structural backstop for a
      forced or re-parse-less call.)
    - Classify the importing file with `src_dir.is_test(rel)`. A test-owned break
      is routed to the Blocked_By_Test / test-modernizer path by the runner
      before a source-only rule runs, so on the source path the import is treated
      as package source; the rule never iterates into or reads a test path for a
      source-path rewrite (Req 6.1).
    """
    changed: list[str] = []

    dist = _resolve_distribution(ctx)
    if dist is None:
        # Refuse_Path (Req 5.1-5.3, 7.2): unmapped or unresolvable module. Make
        # no change, write nothing, synthesize no distribution name, and return
        # the empty changed list -- the source tree is byte-for-byte unchanged.
        return changed

    rel = _importing_file(src_dir, ctx)
    if rel is not None and src_dir.is_test(rel):
        # Test-import branch (Req 4): the dependency is a test-only need, not a
        # runtime requirement. The rule makes NO file edit -- it signals the
        # test-environment install through the ctx channel instead. The runner
        # (`_revive_inner` in engine/runner.py) owns a `ctx["test_dependencies"]`
        # list it drains into the set of distributions installed into the
        # throwaway test container before the frozen suite is rerun, so the test
        # import resolves without the test file, install_requires, or any package
        # file being touched (Req 4.1, 4.2, 4.4, 6.2, 7.3). We append the bare
        # mapped distribution string -- the exact shape `drain_test_dependencies`
        # reads -- and guard against a ctx with no such list (a forced/standalone
        # call) by initializing it, so the signal is never silently dropped.
        deps = ctx.get("test_dependencies")
        if not isinstance(deps, list):
            deps = []
            ctx["test_dependencies"] = deps
        if dist not in deps:
            deps.append(dist)
        # Return the empty changed list: no package file was edited. The
        # test-environment effect is carried by the ctx channel, not by the
        # apply() return value or any SourceTree.write (Req 7.3).
        return changed

    # Source-import branch: the import is package source, so `dist` belongs in
    # install_requires. Locate the first build-metadata file that declares an
    # editable dependency list and append the mapped distribution, preserving
    # every other line (Req 3.1, 3.2, 7.1). When a file is edited it is written
    # through the guarded `src_dir.write` inside `_add_dependency_to_metadata`
    # and its relpath is the only thing recorded here (Req 3.4, 6.3). When no
    # file declares an editable list, or the distribution is already present,
    # `_add_dependency_to_metadata` returns None: nothing is written and the
    # changed list stays empty -- the Refuse_Path the runner reads as "no
    # progress" (Req 5.1, 7.2), never a half-fix.
    edited = _add_dependency_to_metadata(src_dir, dist)
    if edited is not None:
        changed.append(edited)
    return changed
