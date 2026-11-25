# r001-imp-to-importlib

**Rule ID:** MR-2026-001-imp-to-importlib
**Error trigger:** `No module named 'imp'` / other `module 'imp'` failures
(imp was removed in Python 3.12).

## What it may do (source only, never tests)
1. Remove a top-level `import imp` line.
2. Rewrite `imp.load_source(name, path)` -> a local `_importlib_load_source`
   helper built on `importlib.util.spec_from_file_location` +
   `module_from_spec` + `loader.exec_module` (helper injected once per file).
3. Rewrite `imp.reload(x)` -> `importlib.reload(x)`.

## What it must not do
- Touch anything in tests/ or test_*.py / *_test.py / conftest.py.
- Half-fix a file: if unsupported `imp.*` usages remain (find_module,
  load_module, get_suffixes...), the file is left untouched.
- One migration rule per change: this rule applies and reports exactly one
  transformation family (imp -> importlib) per file.
