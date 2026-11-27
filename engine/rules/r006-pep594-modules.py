"""r006-pep594-modules: PEP 594 removed stdlib modules -> stdlib or backport.

Scope: the "dead battery" standard-library modules removed in Python 3.13 by
PEP 594 -- cgi, cgitb, imghdr, pipes, telnetlib, uu, xdrlib, sndhdr, sunau,
nntplib, mailcap, crypt, audioop, chunk, spwd, nis, msilib, ossaudiodev.

For each covered module a data-driven mapping table records EITHER a direct,
behavior-identical stdlib replacement (e.g. cgi.escape -> html.escape) OR a
maintained PyPI backport added to build metadata (e.g. cgi -> legacy-cgi,
imghdr -> standard-imghdr), never both. A module with no entry -- or an entry
recording neither kind -- falls through to the refuse path: the rule makes no
change rather than half-fixing.

The `imp` removal is deliberately excluded here: r001 owns it, and r001 is
consulted before r006, so an `imp` error never reaches this rule.

Spec: .kiro/specs/r006-pep594-modules/
"""

from __future__ import annotations

import re

RULE_ID = "MR-2026-006-pep594-modules"
TITLE = ("PEP 594 removed stdlib modules -> stdlib replacement or backport "
         "requirement")
SPEC_PATH = ".kiro/specs/r006-pep594-modules/"

# The PEP 594 removal set this rule covers. `imp` is deliberately absent:
# r001 owns the `imp` removal, and keeping it out of this set means matches()
# returns false for `imp` so the two rules never compete.
PEP594_MODULES = frozenset({
    "cgi", "cgitb", "imghdr", "pipes", "telnetlib", "uu", "xdrlib", "sndhdr",
    "sunau", "nntplib", "mailcap", "crypt", "audioop", "chunk", "spwd", "nis",
    "msilib", "ossaudiodev",
})

# Tags distinguishing the two mutually exclusive kinds of mapping-table entry.
# Every entry is tagged with exactly one of these; an entry tagged with neither
# (or a module absent from the table entirely) falls through to the refuse path.
STDLIB_REPLACEMENT = "stdlib_replacement"
BACKPORT_REQUIREMENT = "backport_requirement"

# Mapping_Table: the single source of truth for what this rule may do.
#
# Keyed by removed module -- and, where a replacement targets a specific call,
# by the specific API (e.g. "cgi.escape"). Each entry records EITHER a
# Stdlib_Replacement OR a Backport_Requirement, never both.
#
# Stdlib_Replacement entries carry:
#   - kind:          STDLIB_REPLACEMENT
#   - module:        the stdlib module the replacement call lives in
#   - import_needed: the import statement to add when the source lacks it
# Backport_Requirement entries carry:
#   - kind:          BACKPORT_REQUIREMENT
#   - requirement:   the PyPI distribution to add to build metadata
MAPPING_TABLE = {
    # cgi.escape -> html.escape (quote=False default; quote=True preserved).
    "cgi.escape": {
        "kind": STDLIB_REPLACEMENT,
        "module": "html",
        "import_needed": "import html",
    },
    # cgi (module) -> maintained backport, metadata-only.
    "cgi": {
        "kind": BACKPORT_REQUIREMENT,
        "requirement": "legacy-cgi",
    },
    # imghdr -> maintained backport, metadata-only.
    "imghdr": {
        "kind": BACKPORT_REQUIREMENT,
        "requirement": "standard-imghdr",
    },
}


# Captures the quoted module name out of a "No module named '<mod>'" error.
_NO_MODULE_RE = re.compile(r"No module named '([^']+)'")


def matches(error_text):
    """Return True only for a PEP 594 removed-module import error.

    Parse the quoted module name out of `No module named '<mod>'` and
    membership-test it against PEP594_MODULES. Set-membership (not a loose
    substring search) keeps the rule from firing on modules it has no mapping
    for and keeps ordering with r001 unambiguous:

    - a captured name in PEP594_MODULES (e.g. `cgi`, `imghdr`) -> True (Req 1.1);
    - `imp` is not in PEP594_MODULES, so an `imp` error -> False, leaving that
      removal to r001 (Req 1.2);
    - an unrelated failure such as `invalid mode: 'U'`, or any error with no
      quoted module in the set -> False (Req 1.3).
    """
    match = _NO_MODULE_RE.search(error_text)
    if match is None:
        return False
    return match.group(1) in PEP594_MODULES


# cgi.escape(s) with no quote argument -> html.escape(s, quote=False).
# The capture group holds the single argument; a trailing comma or a second
# positional argument would not match, so those shapes fall through untouched
# (Req 4.2 / the refuse path: do not guess at unmapped call shapes).
_CGI_ESCAPE_NOQUOTE_RE = re.compile(
    r"\bcgi\.escape\(\s*([^,()]+?)\s*\)")
# cgi.escape(s, quote=True) -> html.escape(s, quote=True). Only the exact
# keyword `quote=True` shape is rewritten; anything else (quote passed
# positionally, via a variable, or quote=False) is left for the refuse path.
_CGI_ESCAPE_QUOTE_TRUE_RE = re.compile(
    r"\bcgi\.escape\(\s*([^,()]+?)\s*,\s*quote\s*=\s*True\s*\)")

# Already-present `import html` (plain or dotted), used to decide whether the
# replacement's required import must be injected (Req 2.4).
_HTML_IMPORT_RE = re.compile(r"^\s*import\s+html\b", re.M)

# `from cgi import escape` on its own line (the import form, Req 2.5). Only the
# bare single-name import is recognized: a trailing alias (`as ...`) or a second
# imported name (`from cgi import escape, parse`) does not match, so those shapes
# fall through to the refuse path (Req 4.2) rather than being guessed at. Leading
# indentation is tolerated but the capture spans exactly the one import line.
_FROM_CGI_IMPORT_ESCAPE_RE = re.compile(
    r"^([ \t]*)from[ \t]+cgi[ \t]+import[ \t]+escape[ \t]*$", re.M)

# The module-level Escape_Shim that replaces a `from cgi import escape` line
# (Req 2.5/2.6): a non-colliding alias import of html.escape plus a wrapper that
# keeps the `escape` name bound and reproduces cgi.escape's quote=False default.
_ESCAPE_SHIM = (
    "from html import escape as _html_escape\n"
    "\n"
    "\n"
    "def escape(s, quote=False):\n"
    "    return _html_escape(s, quote=quote)"
)

# A `import cgi` statement on its own line (plain, no alias and no second
# imported module). Only this bare single-module form is removed when every
# `cgi.` attribute use in the file is `cgi.escape`; an aliased or multi-module
# import is left for the refuse path (Req 2.7).
_IMPORT_CGI_RE = re.compile(r"^[ \t]*import[ \t]+cgi[ \t]*(?:#.*)?$", re.M)

# Any reference to the `cgi` name as a whole word (attribute access `cgi.x`, a
# bare `cgi` reference, etc.), used to decide whether `import cgi` has become
# dead. After the import line itself is removed, if this still matches anywhere
# the module is still referenced, so the import must be kept. The word boundary
# keeps it from matching `cgitb`, `recgi`, and similar.
_CGI_NAME_RE = re.compile(r"\bcgi\b")


def _rewrite_stdlib(text, entry):
    """Apply a Stdlib_Replacement entry to one file's text.

    The `cgi.escape` entry covers two independent source forms (Req 2):

    - *Call-site form* (`import cgi` + `cgi.escape(...)`, Req 2.1-2.4): the mapped
      call shapes are rewritten in place; the quote=True form is handled before
      the no-quote form so the single-argument pattern does not mis-capture a
      two-argument call. When a call rewrite occurs and the source lacks the
      replacement's import, that import is added (Req 2.4).
    - *Import form* (`from cgi import escape`, Req 2.5-2.6): the import line is
      replaced by the Escape_Shim, which supplies its own `from html import escape
      as _html_escape` import and a wrapper that keeps the `escape` name bound and
      defaults `quote` to False.
    - *Dead `import cgi` removal* (Req 2.7): a bare `import cgi` statement is a
      build-time break on Python 3.13 even after its `cgi.escape(...)` calls are
      rewritten, because the module itself is gone. When EVERY `cgi.<attr>` access
      in the file is `cgi.escape` (including the degenerate case of no `cgi.`
      access at all, e.g. an `import cgi` left dead), the rewritten file no longer
      references the `cgi` module, so the now-dead `import cgi` line is removed.
      If any other `cgi.<attr>` access remains (e.g. `cgi.parse_qs`), the import
      is kept and the module falls to the backport path instead.

    Both forms may apply to the same file and are applied independently. Returns
    the (possibly unchanged) text; callers compare against the original to decide
    whether to write (Req 5.1/5.2).
    """
    new = text
    # Import form first: replace the `from cgi import escape` line with the shim.
    # The shim carries its own import, so the generic import_needed injection
    # below is gated on an actual call-site rewrite, not the shim.
    new = _FROM_CGI_IMPORT_ESCAPE_RE.sub(
        lambda m: m.group(1) + _ESCAPE_SHIM, new)

    # Call-site form: rewrite cgi.escape(...) calls.
    after_calls = _CGI_ESCAPE_QUOTE_TRUE_RE.sub(
        r"html.escape(\1, quote=True)", new)
    after_calls = _CGI_ESCAPE_NOQUOTE_RE.sub(
        r"html.escape(\1, quote=False)", after_calls)
    calls_rewritten = after_calls != new
    new = after_calls

    # Dead `import cgi` removal (Req 2.7): decide BEFORE injecting `import html`
    # so the two never tangle. `import cgi` is dropped only when every remaining
    # `cgi.<attr>` access is `cgi.escape` -- after the call-site rewrite above
    # the only accesses left on `cgi.` are shapes the rule could not rewrite
    # (e.g. `cgi.parse_qs`, or an ambiguous `cgi.escape` call), so if any such
    # access remains the module is still used and the import must stay (it then
    # falls to the backport path). The capture of _CGI_ESCAPE_* above has already
    # turned every rewritable `cgi.escape(...)` into `html.escape(...)`.
    if _IMPORT_CGI_RE.search(new):
        without_import = _drop_import_cgi_line(new)
        # The import is dead only when the `cgi` name no longer appears anywhere
        # once the import line is gone: no surviving `cgi.<attr>` access (an
        # unmapped API or an ambiguous `cgi.escape` shape the call-site rewrite
        # left behind) AND no bare `cgi` reference (e.g. `return cgi`). Every
        # rewritable `cgi.escape(...)` was already turned into `html.escape`
        # above, so a `cgi` token surviving here means the module is still used
        # and the import must stay (the module then falls to the backport path).
        if not _CGI_NAME_RE.search(without_import):
            new = without_import

    if new == text:
        return text
    # The replacement module import is injected only when a call-site rewrite
    # introduced an `html.escape(...)` call and the source lacks `import html`
    # (Req 2.4). The import-form shim does not need it (it imports html itself).
    import_stmt = entry.get("import_needed")
    if calls_rewritten and import_stmt and not _HTML_IMPORT_RE.search(new):
        new = import_stmt + "\n" + new
    return new


def _drop_import_cgi_line(text):
    """Remove the first bare `import cgi` line, including its trailing newline.

    Removes exactly the matched `import cgi` statement (one line) and the line
    break that follows it, so no blank gap is left where the import was. Every
    other line is preserved byte-for-byte.
    """
    match = _IMPORT_CGI_RE.search(text)
    if match is None:
        return text
    start, end = match.start(), match.end()
    # Swallow the single newline that terminates the import line, if present,
    # so removing the import does not leave an empty line behind.
    if end < len(text) and text[end] == "\n":
        end += 1
    elif end + 1 < len(text) and text[end:end + 2] == "\r\n":
        end += 2
    return text[:start] + text[end:]


# Build_Metadata files, in the order the backport path probes them. Only one
# requirement-bearing file is amended per backport entry: the first that exists
# and that the narrow per-format editor can amend unambiguously (Req 3.1, 6.2).
_METADATA_FILES = ("setup.py", "setup.cfg", "pyproject.toml")

# setup.py: match a `install_requires=[ ... ]` literal and capture the bracket
# body so a new requirement can be inserted. Kept deliberately narrow -- only an
# inline list literal is recognized; a name bound elsewhere, a call, or a
# non-list value is left for the refuse path (Req 4.2).
_SETUP_PY_INSTALL_REQUIRES_RE = re.compile(
    r"(install_requires\s*=\s*\[)(.*?)(\])", re.S)

# A single-quoted or double-quoted requirement string inside a list literal,
# used both to detect an already-present requirement and to copy the quote
# style when inserting a new one.
_PY_REQ_STRING_RE = re.compile(r"""(['"])\s*([^'"]+?)\s*\1""")

# setup.cfg / INI: the `install_requires` key inside `[options]`. Captures the
# key line and its indented continuation block (one requirement per line).
_SETUP_CFG_INSTALL_REQUIRES_RE = re.compile(
    r"(?m)^(install_requires\s*=)[ \t]*\n((?:[ \t]+\S.*\n?)*)")

# pyproject.toml: the `dependencies = [ ... ]` array under `[project]`. Narrow:
# only an inline/multiline array literal is recognized (Req 4.2 otherwise).
_PYPROJECT_DEPENDENCIES_RE = re.compile(
    r"(dependencies\s*=\s*\[)(.*?)(\])", re.S)


def _req_name(spec):
    """Return the bare distribution name from a requirement string.

    Strips any version/extra/marker specifier so `legacy-cgi>=3` and
    `legacy-cgi` compare equal. Comparison is case-insensitive and treats `-`
    and `_` as equivalent, matching PyPI name normalization.
    """
    name = re.split(r"[<>=!~;\[ ]", spec.strip(), 1)[0]
    return name.strip().lower().replace("_", "-")


def _add_req_setup_py(text, requirement):
    """Add `requirement` to a setup.py `install_requires=[...]` literal.

    Returns the amended text, or None when the file has no recognizable inline
    `install_requires` list literal to amend (refuse rather than guess).
    """
    match = _SETUP_PY_INSTALL_REQUIRES_RE.search(text)
    if match is None:
        return None
    open_br, body, close_br = match.group(1), match.group(2), match.group(3)
    existing = [m.group(2) for m in _PY_REQ_STRING_RE.finditer(body)]
    if any(_req_name(e) == _req_name(requirement) for e in existing):
        return text  # already present -> no-op (Req 3.5)
    quote = "'"
    first = _PY_REQ_STRING_RE.search(body)
    if first is not None:
        quote = first.group(1)
    stripped = body.strip()
    if stripped == "":
        new_body = f"{quote}{requirement}{quote}"
        new_body = open_br + new_body + close_br
    else:
        sep = "" if stripped.endswith(",") else ", "
        new_body = open_br + body.rstrip() + sep + f"{quote}{requirement}{quote}" + close_br
    return text[:match.start()] + new_body + text[match.end():]


def _add_req_setup_cfg(text, requirement):
    """Add `requirement` to a setup.cfg `[options] install_requires` block.

    Returns the amended text, or None when there is no `install_requires` key
    with an indented list block to amend unambiguously.
    """
    match = _SETUP_CFG_INSTALL_REQUIRES_RE.search(text)
    if match is None:
        return None
    key_line, block = match.group(1), match.group(2)
    existing = [ln.strip() for ln in block.splitlines() if ln.strip()]
    if any(_req_name(e) == _req_name(requirement) for e in existing):
        return text  # already present -> no-op (Req 3.5)
    # Reuse the block's own indentation; fall back to four spaces.
    indent = "    "
    for ln in block.splitlines():
        if ln.strip():
            indent = ln[: len(ln) - len(ln.lstrip())]
            break
    new_block = block
    if not new_block.endswith("\n"):
        new_block += "\n"
    new_block += f"{indent}{requirement}\n"
    return text[:match.start()] + key_line + "\n" + new_block + text[match.end():]


def _add_req_pyproject(text, requirement):
    """Add `requirement` to a pyproject `[project] dependencies = [...]` array.

    Returns the amended text, or None when there is no recognizable inline
    dependencies array literal to amend.
    """
    match = _PYPROJECT_DEPENDENCIES_RE.search(text)
    if match is None:
        return None
    open_br, body, close_br = match.group(1), match.group(2), match.group(3)
    existing = [m.group(2) for m in _PY_REQ_STRING_RE.finditer(body)]
    if any(_req_name(e) == _req_name(requirement) for e in existing):
        return text  # already present -> no-op (Req 3.5)
    quote = '"'
    first = _PY_REQ_STRING_RE.search(body)
    if first is not None:
        quote = first.group(1)
    stripped = body.strip()
    if stripped == "":
        new_body = open_br + f"{quote}{requirement}{quote}" + close_br
    else:
        sep = "" if stripped.endswith(",") else ", "
        new_body = open_br + body.rstrip() + sep + f"{quote}{requirement}{quote}" + close_br
    return text[:match.start()] + new_body + text[match.end():]


_METADATA_EDITORS = {
    "setup.py": _add_req_setup_py,
    "setup.cfg": _add_req_setup_cfg,
    "pyproject.toml": _add_req_pyproject,
}


def _imports_module(src_dir, module):
    """True when any non-test source .py imports the removed `module`.

    A Backport_Requirement is added only for a module the package actually
    uses; without this gate every backport entry would be added on every run
    regardless of which module was detected. Matches `import <module>` and
    `from <module> import ...` (word-bounded so `cgi` does not match `cgitb`).
    Test files are skipped so the acceptance oracle is never read for this
    decision (Req 6.1), mirroring the stdlib path's per-file skip.
    """
    import_re = re.compile(
        r"^\s*(?:import\s+%s\b|from\s+%s\b)" % (re.escape(module), re.escape(module)),
        re.M,
    )
    for rel in src_dir.relpaths(".py"):
        if src_dir.is_test(rel):
            continue
        if import_re.search(src_dir.read(rel)):
            return True
    return False


def _apply_backport(src_dir, requirement, changed):
    """Add `requirement` to the package's build metadata, metadata-only.

    Locate the first Build_Metadata file that exists (setup.py, setup.cfg,
    pyproject.toml) whose narrow per-format editor can amend it unambiguously,
    and add `requirement` to its install-requirements list through the guarded
    src_dir.write. If the requirement is already present, leave the file
    unchanged (no-op, Req 3.5). No source module is touched (Req 3.4); a format
    the editor cannot amend unambiguously falls through to no change (Req 4.2).
    """
    for rel in _METADATA_FILES:
        if not src_dir.exists(rel):
            continue
        editor = _METADATA_EDITORS[rel]
        text = src_dir.read(rel)
        new = editor(text, requirement)
        if new is None:
            # This file cannot be amended unambiguously; try the next one.
            continue
        if new != text:
            # Build_Metadata is non-test source, so the guarded write applies
            # (Req 6.2); record the metadata relpath as the only change (Req 3.4).
            src_dir.write(rel, new)
            changed.append(rel)
        # A located metadata file (whether amended or already-present no-op) is
        # the one the backport targets; stop probing further files.
        return


def apply(src_dir, ctx=None):
    """Apply the r006 migration over the package's own source.

    Dispatches per Mapping_Table entry kind:
    - Stdlib_Replacement: rewrite the mapped API in each non-test source file
      and write back only files whose text changed (task 1.3 / Req 2, 5, 6.1).
    - Backport_Requirement: metadata-only change -- add the maintained backport
      to build metadata, leaving every source module untouched (task 1.4 /
      Req 3, 6.2).

    Refuse to half-fix (task 1.5 / Req 4, 5.2). The refusal is structural rather
    than a separate branch:
    - A detected PEP594_MODULES member with no Mapping_Table entry -- or an entry
      tagged with neither STDLIB_REPLACEMENT nor BACKPORT_REQUIREMENT -- is never
      iterated by either dispatch loop, so no file is written and `changed` stays
      empty (Req 4.1). The two `kind != ...` guards below skip any
      unrecognized-kind entry explicitly rather than acting on it.
    - A mapped change the rule cannot apply unambiguously makes no change rather
      than guessing (Req 4.2): an unrecognized `cgi.escape` call shape leaves
      `_rewrite_stdlib` returning the text unchanged (so no write), and a metadata
      format the per-format editor cannot amend returns None from that editor (so
      `_apply_backport` records nothing). In every refuse case the corresponding
      file is left byte-for-byte unchanged and is reported unchanged (Req 5.2).

    Returns the accumulated list of changed relative paths (empty when nothing
    changed).
    """
    changed = []
    for rel in src_dir.relpaths(".py"):
        # Never read or rewrite a test file (Req 6.1); writes additionally go
        # only through the guarded src_dir.write below.
        if src_dir.is_test(rel):
            continue
        text = src_dir.read(rel)
        for key, entry in MAPPING_TABLE.items():
            # Only Stdlib_Replacement entries are handled in this loop. An entry
            # tagged with any other kind -- including an entry tagged with neither
            # recognized kind -- is skipped here, so it can never half-rewrite a
            # source file (Req 4.1).
            if entry.get("kind") != STDLIB_REPLACEMENT:
                continue
            # Key "cgi.escape" -> module prefix "cgi"; skip files that never
            # reference the removed module (Req 5.1). Three source forms are
            # cheap-screened here: the call-site form shows up as `cgi.`, the
            # import form as `from cgi`, and a bare dead import as `import cgi`
            # (removed by _rewrite_stdlib per Req 2.7). A file matching none is
            # skipped so unrelated files stay byte-for-byte unchanged.
            module = key.split(".", 1)[0]
            if ((module + ".") not in text
                    and ("from " + module) not in text
                    and ("import " + module) not in text):
                continue
            # _rewrite_stdlib returns the text unchanged for any call shape it
            # does not recognize, so an ambiguous shape is refused here (Req 4.2).
            new = _rewrite_stdlib(text, entry)
            if new != text:
                src_dir.write(rel, new)
                changed.append(rel)
                text = new

    # Backport_Requirement entries change only Build_Metadata, never source
    # modules (Req 3.4). A backport is added only for a removed module the
    # package actually imports, so a package using only `cgi` gets `legacy-cgi`
    # and not `standard-imghdr`. The table key of a backport entry is the bare
    # module name (e.g. `cgi`, `imghdr`), which also gates the presence check.
    for key, entry in MAPPING_TABLE.items():
        # As above, only Backport_Requirement entries are handled here; an entry
        # of any other (or no recognized) kind is skipped, never half-applied
        # (Req 4.1).
        if entry.get("kind") != BACKPORT_REQUIREMENT:
            continue
        requirement = entry.get("requirement")
        if not requirement:
            continue
        if not _imports_module(src_dir, key):
            continue
        # _apply_backport records nothing when no metadata file can be amended
        # unambiguously, so an unrecognized metadata format is refused (Req 4.2).
        _apply_backport(src_dir, requirement, changed)
    return changed
