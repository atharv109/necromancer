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


def matches(error_text):
    """Placeholder for task 1.2: parse the quoted module and test membership.

    Returns false for now so the module imports cleanly and never fires until
    matching is implemented.
    """
    return False


def apply(src_dir, ctx=None):
    """Placeholder for tasks 1.3-1.5: data-driven rewrite / backport / refuse.

    Returns the empty changed-files list (the refuse result) until the
    transformation is implemented.
    """
    return []
