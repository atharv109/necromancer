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


def matches(error_text):
    return bool(_ERROR.search(error_text))


def apply(src_dir, ctx=None):
    # Implemented in task 1.2.
    return []
