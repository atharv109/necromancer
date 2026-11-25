"""r003-pep440-version: non-PEP440 setup version -> nearest valid version.

Scope: setup.py (or setup.cfg) with version=<non-string-expr>. Resolve the
nearest plain PEP 440 version literal: first one already present in the setup
file, else the package's own __version__ declared in a source __init__.py
(never from tests). Refuse when nothing valid exists.

Spec: .kiro/specs/r003-pep440-version.md
"""

import re

RULE_ID = "MR-2026-003-pep440-version"
TITLE = "non-PEP440 setup version -> nearest plain PEP 440 version"
SPEC_PATH = ".kiro/specs/r003-pep440-version.md"

_VER_LIT = r'([\'"])(\d+(?:\.\d+){1,3}(?:[._-]?[a-zA-Z0-9]+)*)\1'
_INITIALIZER_RE = r"__version__\s*="

def matches(error_text):
    return bool(re.search(r"Invalid version|InvalidVersion|metadata-generation-failed", error_text))

def _quoted_versions(text):
    return [m.group(2) for m in re.finditer(_VER_LIT, text)]


def apply(src_dir, ctx=None):
    for setup_rel in ("setup.py", "setup.cfg"):
        if not src_dir.exists(setup_rel):
            continue
        text = src_dir.read(setup_rel)
        m = re.search(r"version\s*=\s*([^,\n)]+)", text)
        if not m or not m.group(1).strip():
            continue
        value = m.group(1).strip()
        if value[0] in "'\"":
            continue  # already a literal; the failure is elsewhere
        cands = _quoted_versions(text)
        if not cands:
            # The closest valid PEP 440 version is the one the package itself
            # declares in source (module __init__), never from tests.
            for rel in src_dir.relpaths(".py"):
                if src_dir.is_test(rel) or not rel.endswith("__init__.py"):
                    continue
                body = src_dir.read(rel)
                im = _re.search if False else re.search(
                    r"__version__\s*=\s*[\'\"]([0-9](?:[0-9._+-]*[0-9])?)[\'\"]", body)
                if im:
                    cands = [im.group(1)]
                    break
        if not cands:
            continue
        best = cands[0]
        new = text[:m.start()] + 'version="%s"' % best + text[m.end():]
        src_dir.write(setup_rel, new)
        return [setup_rel]
    return []
