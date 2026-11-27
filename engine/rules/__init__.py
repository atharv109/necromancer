"""Migration rules loaded by filename (dashed filenames are not importable
directly, so each module is loaded via importlib.util in this registry)."""

import importlib.util
from pathlib import Path

_DIR = Path(__file__).resolve().parent

RULE_FILES = ["r001-imp-to-importlib", "r002-open-u-mode", "r003-pep440-version",
                   "r005-collections-abc", "r004-author-2to3", "r007-flask-ext",
                   "r006-pep594-modules", "r009-distutils-setup",
                   "r010-missing-dependency"]


def _load(fname):
    spec = importlib.util.spec_from_file_location(
        "necro_rule_" + fname.replace("-", "_"), _DIR / f"{fname}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RULES = [_load(f) for f in RULE_FILES]


def first_matching_rule(error_text):
    for rule in RULES:
        try:
            if rule.matches(error_text):
                return rule
        except Exception:  # a broken rule never silently wins
            continue
    return None
