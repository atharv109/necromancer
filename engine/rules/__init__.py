"""Migration rules loaded by filename (dashed filenames are not importable
directly, so each module is loaded via importlib.util in this registry)."""

import importlib.util
import inspect
from pathlib import Path

_DIR = Path(__file__).resolve().parent

RULE_FILES = ["r001-imp-to-importlib", "r002-open-u-mode", "r003-pep440-version",
                   "r005-collections-abc", "r004-author-2to3", "r007-flask-ext",
                   "r006-pep594-modules", "r009-distutils-setup",
                   "r010-missing-dependency", "r011-pkg-resources",
                   "r012-configparser"]


def _load(fname):
    spec = importlib.util.spec_from_file_location(
        "necro_rule_" + fname.replace("-", "_"), _DIR / f"{fname}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RULES = [_load(f) for f in RULE_FILES]


def _matcher_accepts_owner(matches):
    """Whether a rule's matches() takes a second argument (the owning file).

    File-aware matchers are declared as matches(error_text, owner_file); the
    seven single-arg rules keep matches(error_text). We introspect the
    signature so the extra argument is passed ONLY where it is accepted, which
    keeps the change additive and backward compatible."""
    try:
        sig = inspect.signature(matches)
    except (TypeError, ValueError):
        return False
    positional = 0
    for param in sig.parameters.values():
        if param.kind in (inspect.Parameter.VAR_POSITIONAL,
                          inspect.Parameter.VAR_KEYWORD):
            return True
        if param.kind in (inspect.Parameter.POSITIONAL_ONLY,
                          inspect.Parameter.POSITIONAL_OR_KEYWORD,
                          inspect.Parameter.KEYWORD_ONLY):
            positional += 1
    return positional >= 2


def first_matching_rule(error_text, owner_file=None):
    for rule in RULES:
        try:
            if _matcher_accepts_owner(rule.matches):
                matched = rule.matches(error_text, owner_file)
            else:
                matched = rule.matches(error_text)
            if matched:
                return rule
        except Exception:  # a broken rule never silently wins
            continue
    return None
