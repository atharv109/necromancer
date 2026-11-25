"""r001-imp-to-importlib: imp.load_source / plain `import imp` -> importlib.

Narrow scope (do not widen to force a pass):
- removes a top-level `import imp`
- rewrites imp.load_source(NAME, PATH) calls to a local importlib-based helper
- rewrites imp.reload(X) to importlib.reload(X)
Anything else imp.* (find_module, load_module, get_suffixes...) is NOT
handled: apply() rewrites nothing in that file.

Spec: .kiro/specs/r001-imp-to-importlib.md
"""
RULE_ID = "MR-2026-001-imp-to-importlib"
TITLE = "imp.load_source -> importlib spec_from_file_location"
SPEC_PATH = ".kiro/specs/r001-imp-to-importlib.md"


_HELPER = '''import importlib
import importlib.util
import sys


def _importlib_load_source(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module

'''

_IMPORT_RE = r"^import imp\s*$"
_LOAD_SOURCE_RE = r"\bimp\.load_source\s*\("
_RELOAD_RE = r"\bimp\.reload\s*\("


def _supported_usages(text):
    others = []
    for ln in text.splitlines():
        if ln.strip().startswith("#"):
            continue
        if "imp." in ln and not (ln.strip().startswith("import ") or "load_source" in ln or "imp.reload" in ln):
            others.append(ln)
    return others


def matches(error_text):
    return bool(__import__("re").search(
        r"No module named 'imp'|module 'imp'", error_text))


def apply(src_dir, ctx=None):
    changed = []
    for rel in src_dir.relpaths(".py"):
        if src_dir.is_test(rel):
            continue
        text = src_dir.read(rel)
        if "imp." not in text and not __import__("re").search(_IMPORT_RE, text, __import__("re").M):
            continue
        new = text
        if __import__("re").search(_LOAD_SOURCE_RE, new):
            new = __import__("re").sub(_LOAD_SOURCE_RE, "_importlib_load_source(", new)
            new = _HELPER + new
        new = __import__("re").sub(_IMPORT_RE, "", new, flags=__import__("re").M)
        new = __import__("re").sub(r"\bimp\.reload\s*\(", "importlib.reload(", new)
        leftovers = _supported_usages(new)
        if leftovers:
            continue  # unsupported imp usage: refuse to half-fix the file
        if new != text:
            src_dir.write(rel, new)
            changed.append(rel)
    return changed
