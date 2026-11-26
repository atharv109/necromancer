"""r007-flask-ext: flask.ext.X imports -> flask_X.

Scope (Flask 1.0 removed the flask.ext compatibility namespace): the two
supported import forms only -- `from flask.ext.X import Y` and
`import flask.ext.X` (including the `as Z` alias), where X is a single
identifier segment. Claims only the `flask.ext` removal failure, rewrites
nothing else, and never touches tests.

Spec: .kiro/specs/r007-flask-ext/
"""

import re

RULE_ID = "MR-2026-007-flask-ext"
TITLE = "flask.ext.X imports -> flask_X"
SPEC_PATH = ".kiro/specs/r007-flask-ext/"

_ERROR = re.compile(r"No module named 'flask\.ext'")

# `from flask.ext.X import Y` -> `from flask_X import Y`; the imported-names
# list Y and any trailing content on the line are left untouched.
_FROM = re.compile(r"\bfrom flask\.ext\.([A-Za-z_]\w*) import\b")

# `import flask.ext.X` -> `import flask_X`; an optional `as Z` alias is not
# consumed by the pattern, so it survives intact.
_IMPORT = re.compile(r"\bimport flask\.ext\.([A-Za-z_]\w*)\b")


def matches(error_text):
    return bool(_ERROR.search(error_text))


def apply(src_dir, ctx=None):
    changed = []
    for rel in src_dir.relpaths(".py"):
        if src_dir.is_test(rel):
            continue
        text = src_dir.read(rel)
        new_text = _FROM.sub(r"from flask_\1 import", text)
        new_text = _IMPORT.sub(r"import flask_\1", new_text)
        if new_text != text:
            src_dir.write(rel, new_text)
            changed.append(rel)
    return changed
