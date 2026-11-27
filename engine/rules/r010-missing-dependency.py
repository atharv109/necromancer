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

from engine.guard import is_test_path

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
    # setuptools provides distutils on Python 3.12+ (the stdlib module was
    # removed in 3.12), so an undeclared `distutils` import is cleared by
    # declaring `setuptools`. This entry fires only on the package-source side
    # of the split with r009; the file-aware matcher gating that scopes it to
    # package-source owners is task 9.2, done separately.
    "distutils": "setuptools",
}


# Captures the quoted module name out of a "No module named '<mod>'" error,
# mirroring r009's matcher style. The capture group holds the full dotted module
# path (e.g. `yaml`, `dateutil.parser`) so matches() can reduce it to its
# top-level segment and test that against MODULE_TO_DIST.
_NO_MODULE_RE = re.compile(r"No module named '([^']+)'")


def matches(error_text, owner_file=None):
    """Return True only for a missing-module error whose top-level is mapped.

    Parse the quoted module name out of `No module named '<mod>'`, reduce it to
    its top-level segment (the first dotted part), and return True only when that
    top-level name is a key in MODULE_TO_DIST. For the eight non-`distutils`
    entries, table membership is the whole matching decision and the optional
    `owner_file` is ignored (Req 8.1) -- the mapped distribution name is never
    consulted here:

    - `No module named 'yaml'` -> True (Req 1.1, 1.3);
    - a submodule form such as `No module named 'dateutil.parser'` -> top-level
      `dateutil`, which is a key -> True (Req 1.2, 1.3);
    - `No module named 'nose'` -> True even though it maps to the differing
      distribution `pynose` (Req 1.3);
    - `No module named 'numpy'` -> top-level `numpy`, not a key -> False
      (Req 1.4);
    - any unrelated failure such as `invalid mode: 'U'`, or text that does not
      parse to a known top-level key -> False (Req 1.5).

    The `distutils` entry is file-aware -- it shares the `No module named
    'distutils'` error with r009, so selection is scoped by the owning file to
    keep the two rules from competing regardless of registry order (Req 8). When
    the top-level segment is `distutils`, membership alone is not enough:

    - `owner_file` is None -> claim it, preserving the pre-split behavior as a
      documented fallback so nothing regresses when the owner cannot be
      determined (Req 8.4);
    - the owner is `setup.py` at the source root -> False, leaving it to r009
      (Req 8.3);
    - the owner is a test file (`is_test_path` true) -> False on the source
      path; the test-dependency branch handles a test-file distutils import
      (Req 8.3);
    - otherwise the owner is package source -> True (Req 8.2).

    The owner path is normalized to forward slashes before the test-file check,
    consistent with the rest of the rule.
    """
    match = _NO_MODULE_RE.search(error_text)
    if match is None:
        return False
    top_level = match.group(1).split(".", 1)[0]
    if top_level not in MODULE_TO_DIST:
        return False

    if top_level == "distutils":
        if owner_file is None:
            # Documented fallback: owner unknown -> preserve the pre-split claim
            # so nothing regresses when the owner cannot be determined (Req 8.4).
            return True
        owner = owner_file.replace("\\", "/")
        if owner == "setup.py":
            # setup.py at the source root is r009's side of the split (Req 8.3).
            return False
        if is_test_path(owner):
            # A test-file distutils import is out of r010's distutils SOURCE
            # scope; the test-dependency branch handles it (Req 8.3).
            return False
        # Package source -> r010 claims the distutils entry (Req 8.2).
        return True

    # All other mapped modules match purely by table membership (Req 8.1).
    return True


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

# setup.py: an `install_requires` assigned from a value COMPUTED from a
# requirements file rather than a literal list. The pattern fires only when
# `install_requires` is set (by keyword argument or a bare assignment) to an
# expression whose right-hand side is not a `[` list literal -- a computed
# value the rule cannot narrowly edit as an inline list. This is the signal to
# try the requirements-file path (Req 9) or, if no literal filename can be found
# statically, to refuse (Req 5.5, 9.3). It never executes any code.
_SETUP_PY_INSTALL_REQUIRES_COMPUTED_RE = re.compile(
    r"install_requires\s*=\s*(?!\[)",
)

# setup.py: `install_requires=<NAME>` where the value is a bare variable name
# (an identifier, not a `[` list literal and not an inline call). The capture
# holds the variable name so the rule can follow it to its assignment elsewhere
# in setup.py (Req 9.4). A trailing `.` / `(` / `[` after the name means the
# value is an attribute access, call, or subscript rather than a plain variable,
# so those shapes do not match here and take the existing inline/requirements
# paths or the refuse path.
_INSTALL_REQUIRES_VARIABLE_RE = re.compile(
    r"install_requires\s*=\s*([A-Za-z_]\w*)\s*(?![\w.(\[])",
)


def _assignment_rhs(text, name):
    """The right-hand side expression of the top-level `name = <RHS>` assignment.

    Reads `setup.py` statically (Req 5.4): finds a module-level (column-0)
    `name = ...` assignment and returns its RHS as text, spanning any lines the
    expression wraps across until the next top-level statement or a blank line.
    Returns the RHS string, or None when `name` has no such assignment. Never
    executes code.
    """
    assign_re = re.compile(r"(?m)^%s\s*=\s*(.*)$" % re.escape(name))
    m = assign_re.search(text)
    if m is None:
        return None
    start = m.start(1)
    lines = text[start:].splitlines(keepends=True)
    collected = [lines[0]] if lines else []
    # Continue while the following lines are indented (continuation of the
    # expression) or the expression has an unclosed bracket; stop at the next
    # column-0 statement or a blank line.
    for line in lines[1:]:
        if line.strip() == "":
            break
        if line[:1] not in (" ", "\t"):
            break
        collected.append(line)
    return "".join(collected)

# A literal requirements filename appearing in the vicinity of a computed
# install_requires -- the argument to a `read`/`open`/`parse_requirements` helper
# or a `Path(...)` wrapper. The filename must be a STRING LITERAL; a name/variable
# argument never matches, so a runtime-computed filename takes the refuse path
# (Req 9.3, 5.5). Common shapes:
#   open('requirements.txt')          read('requirements.txt')
#   parse_requirements('requirements.txt')
#   Path('requirements.txt').read_text()
# The capture group holds the literal filename between the quotes.
_REQUIREMENTS_FILENAME_RE = re.compile(
    r"""(?:open|read|parse_requirements|Path)\s*\(\s*['"]([^'"]+)['"]""",
)

# setup.py: the opening of the `setup(` call, used by the no-install_requires
# path (Req 10) to insert a new `install_requires=["<dist>"]` keyword argument.
# The pattern matches the `setup` name (optionally module-qualified, e.g.
# `setuptools.setup`) immediately followed by its opening parenthesis, so the new
# keyword argument can be inserted right after `setup(`. It is narrow: it anchors
# on the call-open only and rewrites nothing but the inserted kwarg, leaving every
# existing argument and line byte-identical. It never executes any code.
_SETUP_CALL_OPEN_RE = re.compile(r"(\bsetup\s*\()")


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


def _requirements_filename_from_setup(text):
    """The literal requirements filename `install_requires` is computed from, or None.

    Reads `setup.py` STATICALLY (Req 5.4) to recognize the narrow pattern where
    `install_requires` is assigned not an inline `[ ... ]` list but a value
    computed from a requirements file named by a LITERAL string -- for example
    `install_requires = open('requirements.txt').read().splitlines()`,
    `install_requires = read('requirements.txt')`,
    `install_requires = parse_requirements('requirements.txt')`, or
    `install_requires = Path('requirements.txt').read_text().splitlines()`.

    Returns the literal filename when both (a) `install_requires` is assigned a
    computed (non-list-literal) value and (b) a literal requirements filename
    appears on that same logical assignment. Returns None otherwise -- including
    when `install_requires` is a plain `[ ... ]` list literal (the inline-list
    path owns that), when no `install_requires` assignment is present, or when the
    computed value carries no literal filename (filename in a variable/computed at
    runtime), which is the refuse path (Req 9.3, 5.5). The rule never executes the
    code to learn the filename.
    """
    computed = _SETUP_PY_INSTALL_REQUIRES_COMPUTED_RE.search(text)
    if computed is None:
        return None
    # Scan from the `install_requires =` assignment to the end of its statement
    # for a literal requirements filename. A logical statement may span wrapped
    # lines (e.g. `.read()\n.splitlines()`); limit the scan to the assignment's
    # own expression by stopping at the next top-level `install_requires` or at a
    # blank line, but in practice the filename sits immediately after the `=`.
    region = text[computed.end():]
    fname = _REQUIREMENTS_FILENAME_RE.search(region)
    if fname is None:
        # install_requires is computed but no literal filename is statically
        # visible -> refuse (Req 9.3, 5.5).
        return None
    return fname.group(1)


def _install_requires_variable(text):
    """The bare variable name `install_requires` is assigned, or None.

    Recognizes the narrow `install_requires=<NAME>` shape (Req 9.4) where the
    value is a plain identifier rather than an inline `[ ... ]` list literal or an
    inline call/attribute/subscript expression. Returns the identifier, or None
    when `install_requires` is not a bare variable (an inline list, a call such as
    `open(...).read()`, an attribute access, or absent). Static read only.
    """
    m = _INSTALL_REQUIRES_VARIABLE_RE.search(text)
    if m is None:
        return None
    return m.group(1)


# A bare variable name appearing inside an expression (used to follow one hop
# further when a requirements variable is itself computed from another variable,
# e.g. `requirements = filter(..., packages)` referencing `packages`).
_BARE_NAME_RE = re.compile(r"\b([A-Za-z_]\w*)\b")

# Keywords/builtins the one-hop chase should not treat as a followable variable
# assignment (they are never module-level requirement variables in practice).
_CHASE_SKIP = frozenset({
    "filter", "map", "set", "list", "open", "read", "parse_requirements",
    "Path", "lambda", "x", "if", "in", "not", "for", "and", "or", "None",
    "True", "False",
})


def _requirements_filename_via_variable(text, var_name, _depth=0):
    """A literal requirements filename reachable from `var_name`'s assignment, or None.

    Follows the `install_requires=<var>` variable to its module-level assignment
    in setup.py and looks for a literal requirements filename named by an
    `open`/`read`/`parse_requirements`/`Path` call in that assignment's RHS
    (Req 9.4). When the RHS is itself computed from another bare variable (for
    example `requirements = filter(lambda x: ..., packages)` where
    `packages = set(open('requirements.txt').read().splitlines())`), the chase
    follows that referenced variable one additional hop. The recursion is bounded
    to two hops total so a cyclic or deep chain cannot loop. Returns the literal
    filename, or None when none is statically reachable (the refuse signal,
    Req 9.3). Never executes code.
    """
    if _depth > 2:
        return None
    rhs = _assignment_rhs(text, var_name)
    if rhs is None:
        return None
    # A literal filename named directly in this assignment wins.
    fname = _REQUIREMENTS_FILENAME_RE.search(rhs)
    if fname is not None:
        return fname.group(1)
    # Otherwise chase each bare name referenced in the RHS one hop further.
    for m in _BARE_NAME_RE.finditer(rhs):
        ref = m.group(1)
        if ref == var_name or ref in _CHASE_SKIP:
            continue
        found = _requirements_filename_via_variable(text, ref, _depth + 1)
        if found is not None:
            return found
    return None


def _append_variable_list_literal(text, var_name, dist):
    """Append `"<dist>"` to a `var_name = [ ... ]` list-literal assignment in setup.py.

    Implements the list-literal branch of Req 9.4: when `install_requires=<var>`
    and `<var>` is assigned an inline `[ ... ]` list literal elsewhere in
    setup.py, append the mapped distribution to THAT list literal, preserving
    every other line byte-for-byte. Returns the edited text, or None when
    `var_name` is not assigned a locatable `[ ... ]` list literal (the refuse
    signal). The same `_append_list_element` formatter used for the inline
    `install_requires=[...]` case is reused so the appended element blends with
    the existing entries.
    """
    pattern = re.compile(
        r"(?m)^(%s\s*=\s*\[)([^\]]*)(\])" % re.escape(var_name),
        re.DOTALL,
    )
    return _append_list_element(text, pattern, dist)


def _variable_list_declares(text, var_name, dist):
    """Whether `dist` is already in the `var_name = [ ... ]` list literal.

    Scans only that assignment's bracketed body (not the whole file) and compares
    by distribution name, case-insensitively, ignoring any version/extras tail
    (Req 3.3, 7.2). Returns False when the variable is not a list literal.
    """
    pattern = re.compile(
        r"(?m)^(%s\s*=\s*\[)([^\]]*)(\])" % re.escape(var_name),
        re.DOTALL,
    )
    match = pattern.search(text)
    if match is None:
        return False
    want = dist.strip().lower()
    for quoted in re.findall(r"""["']([^"']*)["']""", match.group(2)):
        name = _dist_name(quoted)
        if name is not None and name.lower() == want:
            return True
    return False


def _requirements_file_declares(text, dist):
    """Whether `dist` is already a line in a requirements-file text.

    Compares by distribution NAME, case-insensitively, ignoring any version
    specifier or extras (Req 9.2): a `PyYAML>=5` or `pyyaml` line already present
    counts as `PyYAML`, so the rule adds no duplicate and leaves the file
    byte-for-byte unchanged. Blank lines and comment lines carry no distribution
    name and never count.
    """
    want = dist.strip().lower()
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        name = _dist_name(stripped)
        if name is not None and name.lower() == want:
            return True
    return False


def _append_requirements_line(text, dist):
    """Append a `<dist>` line to a requirements-file text, one per line.

    Preserves the existing content exactly and adds the distribution on its own
    line. If the file does not already end with a newline, a newline is inserted
    before the appended line so entries stay one-per-line (Req 9.2). An empty file
    gets just `<dist>` (no leading blank line).
    """
    if text == "":
        return dist + "\n"
    if text.endswith("\n"):
        return text + dist + "\n"
    return text + "\n" + dist + "\n"


def _add_dependency_to_requirements_file(src_dir, dist):
    """Append the mapped distribution to a requirements file setup.py reads from.

    Implements the computed-from-requirements-file source path (Req 9). When
    `setup.py` exists and computes `install_requires` from a requirements file
    named by a LITERAL filename, and that file EXISTS in the source tree, append
    the mapped distribution to that file (one requirement per line, deduped by
    distribution name case-insensitively ignoring any version specifier), write it
    through the guarded `src_dir.write`, and return that requirements file's
    relpath. Returns None -- the refuse signal (Req 9.3, 5.5) -- when:

    - there is no `setup.py`;
    - `install_requires` is not computed from a requirements file (a plain inline
      list, or no assignment at all) -- handled by the inline-list path instead;
    - the referenced filename is not a literal (computed at runtime); or
    - the named requirements file does not exist in the source tree.

    When the distribution is already present in the requirements file, the file is
    left byte-for-byte unchanged and None is returned (no change reported). The
    rule reads metadata statically and never executes package code (Req 5.4).
    """
    if not src_dir.exists("setup.py") or src_dir.is_test("setup.py"):
        return None
    setup_text = src_dir.read("setup.py")
    req_name = _requirements_filename_from_setup(setup_text)
    if req_name is None:
        return None
    # Normalize to the tree's relpath convention; the literal is used as-is.
    req_rel = req_name.replace("\\", "/")
    if not src_dir.exists(req_rel) or src_dir.is_test(req_rel):
        # The referenced requirements file does not exist (or is a test path) ->
        # refuse rather than create or guess one (Req 9.3).
        return None
    req_text = src_dir.read(req_rel)
    if _requirements_file_declares(req_text, dist):
        # Dedupe (Req 9.2): already present -> leave byte-for-byte unchanged.
        return None
    new = _append_requirements_line(req_text, dist)
    if new == req_text:
        return None
    src_dir.write(req_rel, new)
    return req_rel


def _append_to_named_requirements_file(src_dir, req_name, dist):
    """Append `dist` to the named requirements file in the source tree.

    Shared by the direct computed path and the variable-chase path. Normalizes
    the literal filename to the tree's relpath, refuses when the file is absent
    or a test path (Req 9.3), dedupes by distribution name (Req 9.2), and writes
    through the guarded `src_dir.write`. Returns the requirements file's relpath
    on a real change, or None on refusal or an already-present no-op.
    """
    req_rel = req_name.replace("\\", "/")
    if not src_dir.exists(req_rel) or src_dir.is_test(req_rel):
        return None
    req_text = src_dir.read(req_rel)
    if _requirements_file_declares(req_text, dist):
        return None
    new = _append_requirements_line(req_text, dist)
    if new == req_text:
        return None
    src_dir.write(req_rel, new)
    return req_rel


def _add_dependency_via_variable(src_dir, dist):
    """Add `dist` by following `install_requires=<variable>` to its assignment.

    Implements Req 9.4. When `setup.py` sets `install_requires` to a bare variable
    name, follow that variable to its module-level assignment in setup.py:

    - RHS is an inline `[ ... ]` list literal -> append the mapped distribution to
      THAT list literal (deduped), write `setup.py`, and return `setup.py`.
    - RHS (possibly via one further variable hop, e.g.
      `requirements = filter(..., packages)` where `packages` opens a requirements
      file) names a LITERAL requirements filename that exists in the tree ->
      append the mapped distribution to that requirements file (deduped, one per
      line) and return that file's relpath.
    - otherwise -> refuse (return None): neither a locatable list literal nor a
      reachable literal requirements filename.

    Reads metadata statically and never executes package code (Req 5.4).
    """
    if not src_dir.exists("setup.py") or src_dir.is_test("setup.py"):
        return None
    setup_text = src_dir.read("setup.py")
    var_name = _install_requires_variable(setup_text)
    if var_name is None:
        return None

    # List-literal branch: the variable is assigned `[ ... ]`.
    if _variable_list_declares(setup_text, var_name, dist):
        return None  # already present -> no-op, byte-for-byte unchanged
    new = _append_variable_list_literal(setup_text, var_name, dist)
    if new is not None and new != setup_text:
        src_dir.write("setup.py", new)
        return "setup.py"

    # Requirements-file branch: the variable (or one hop further) is computed
    # from a literal requirements filename.
    req_name = _requirements_filename_via_variable(setup_text, var_name)
    if req_name is not None:
        return _append_to_named_requirements_file(src_dir, req_name, dist)

    # Neither branch applies -> refuse.
    return None


def _insert_install_requires(text, dist):
    """Insert a new `install_requires=["<dist>"]` keyword into the setup() call.

    Implements the no-`install_requires` source path (Req 10.1). When `setup.py`
    calls `setup(...)` with NO `install_requires` keyword argument, locate the
    opening of that call and insert a fresh `install_requires=["<dist>"]` keyword
    argument right after `setup(`, leaving every other argument and line
    byte-identical (Req 7.1). The new kwarg is followed by `, ` so the first
    existing argument stays a valid, comma-separated argument; when the call has
    no arguments at all (`setup()`) the kwarg is inserted with no trailing comma.
    Returns the edited text, or None when no `setup(` call can be located narrowly
    (the refuse signal for this path). The caller guarantees there is no
    `install_requires` keyword before calling this, so this never duplicates one.
    """
    match = _SETUP_CALL_OPEN_RE.search(text)
    if match is None:
        return None

    insert_at = match.end()  # just past the opening `(`
    element = 'install_requires=["%s"]' % dist

    # Look at the first non-whitespace character after `setup(` to decide whether
    # the call already has arguments (needing a separating comma) or is empty.
    rest = text[insert_at:]
    stripped = rest.lstrip(" \t\r\n")
    if stripped.startswith(")"):
        # Empty call `setup()` (possibly with whitespace): insert the single
        # keyword argument with no trailing comma.
        new_fragment = element
    else:
        # The call has at least one existing argument: insert the new keyword
        # first, followed by `, ` so the existing arguments remain valid.
        new_fragment = element + ", "

    return text[:insert_at] + new_fragment + text[insert_at:]


def _add_install_requires_to_setup_py(src_dir, dist):
    """Insert a new `install_requires` keyword into a setup() call with none.

    Implements Req 10 on the source path. When `setup.py` exists, is non-test
    build source, declares NO `install_requires` keyword argument at all (neither
    an inline list literal nor a computed assignment), and calls `setup(...)`,
    insert a new `install_requires=["<dist>"]` keyword argument into that call,
    write the edited file through the guarded `src_dir.write`, and return
    `setup.py`. Returns None -- the refuse signal -- when there is no `setup.py`,
    when `setup.py` already declares `install_requires` (that is the inline-list
    or computed path's territory), or when no `setup(` call can be located. A
    package with NO metadata file at all is handled by the caller (never creating
    one). The rule reads metadata statically and never executes package code
    (Req 5.4, 10.3).
    """
    if not src_dir.exists("setup.py") or src_dir.is_test("setup.py"):
        return None
    text = src_dir.read("setup.py")
    # Only the genuine no-install_requires case belongs here: if an
    # `install_requires` keyword exists in any form (inline list or computed),
    # another path owns it and this one refuses so the three cases stay disjoint.
    if "install_requires" in text:
        return None
    new = _insert_install_requires(text, dist)
    if new is None or new == text:
        return None
    src_dir.write("setup.py", new)
    return "setup.py"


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
    # install_requires.
    #
    # Computed-from-requirements-file path (Req 9): when `setup.py` computes
    # install_requires from a requirements file named by a LITERAL filename, that
    # file -- not an inline list -- is where the declaration lives, so it owns the
    # whole setup.py case. Detect that specific assignment shape statically
    # (`install_requires` set to a non-list value carrying a literal requirements
    # filename). When it is present, this path decides the outcome exclusively: if
    # the literal filename resolves to an existing file, the distribution is
    # appended there (deduped, one per line) and that file is reported changed; if
    # the filename is not a literal or the named file does not exist, the rule
    # REFUSES (empty changed list) rather than falling through to edit some other
    # metadata region (Req 9.3, 5.5). The rule never executes the code to learn
    # the filename (Req 5.4).
    if src_dir.exists("setup.py") and not src_dir.is_test("setup.py"):
        setup_text = src_dir.read("setup.py")
        if (_SETUP_PY_INSTALL_REQUIRES_COMPUTED_RE.search(setup_text) is not None
                and _SETUP_PY_INSTALL_REQUIRES_RE.search(setup_text) is None):
            # install_requires is assigned a COMPUTED (non-inline-list) value --
            # one of two mutually exclusive static shapes owns this setup.py.
            #
            # (a) `install_requires=<variable>` (Req 9.4): follow the variable to
            #     its module-level assignment. If that assignment is a `[ ... ]`
            #     list literal, append there; if it is (possibly via one hop)
            #     computed from a literal requirements file, append to that file;
            #     otherwise refuse.
            # (b) `install_requires=open('requirements.txt')...` with the literal
            #     filename named inline on the assignment: append to that file.
            #
            # The variable shape is tried first because its RHS, not the inline
            # expression, is where a list literal or requirements filename lives.
            if _install_requires_variable(setup_text) is not None:
                edited = _add_dependency_via_variable(src_dir, dist)
            else:
                edited = _add_dependency_to_requirements_file(src_dir, dist)
            if edited is not None:
                changed.append(edited)
            return changed

    # No-install_requires path (Req 10): when setup.py calls setup(...) but
    # declares NO `install_requires` keyword argument at all (neither an inline
    # list nor a computed value -- the two cases above already returned when
    # either was present), insert a fresh `install_requires=["<dist>"]` keyword
    # argument into the setup() call, leaving every other argument and line
    # byte-identical (Req 10.1, 10.2, 7.1). This supersedes the earlier "refuse
    # when no install_requires declared" wording for the setup.py case
    # specifically: a setup() call now gets one added. A package with NO metadata
    # file at all is NOT handled here -- `_add_install_requires_to_setup_py`
    # refuses when there is no setup.py, and the inline-list fallback below finds
    # no file to edit, so the rule still refuses and creates nothing (Req 10.3).
    # The three setup.py cases (inline list, computed-from-requirements, no
    # install_requires) are mutually exclusive: this one fires only when the word
    # `install_requires` is absent from setup.py entirely.
    if src_dir.exists("setup.py") and not src_dir.is_test("setup.py"):
        setup_text = src_dir.read("setup.py")
        if "install_requires" not in setup_text:
            edited = _add_install_requires_to_setup_py(src_dir, dist)
            if edited is not None:
                changed.append(edited)
                return changed

    # Inline-list path (Req 3): locate the first build-metadata file that declares
    # an editable dependency list and append the mapped distribution, preserving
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
