# Design — r001-imp-to-importlib

## Overview

A single-file migration rule in `engine/rules/r001-imp-to-importlib.py`, loaded by
`engine/rules/__init__.py` and selected by the runner via `first_matching_rule`.
It exposes the standard rule interface: `RULE_ID`, `TITLE`, `SPEC_PATH`,
`matches(error_text)`, and `apply(src_dir, ctx=None)`.

## Interface

| Symbol | Value / behavior |
|---|---|
| `RULE_ID` | `MR-2026-001-imp-to-importlib` |
| `TITLE` | `imp.load_source -> importlib spec_from_file_location` |
| `SPEC_PATH` | `.kiro/specs/r001-imp-to-importlib.md` |
| `matches(error_text)` | regex `No module named 'imp'|module 'imp'` |
| `apply(src_dir, ctx)` | returns the list of changed relative paths |

## Matching

`matches` searches the error text for `No module named 'imp'` or `module 'imp'`.
This fires on both `ModuleNotFoundError: No module named 'imp'` and
`AttributeError: module 'imp' has no attribute …` style failures.

## Transformation (per source `.py`, skipping test files)

1. Skip the file unless it contains `imp.` or a bare `import imp` line.
2. If `imp.load_source(` appears:
   - replace every `imp.load_source(` with `_importlib_load_source(`;
   - prepend the `_HELPER` block (imports of `importlib`, `importlib.util`,
     `sys`, plus the `_importlib_load_source` function).
3. Remove any line matching `^import imp\s*$`.
4. Replace `imp.reload(` with `importlib.reload(`.
5. Compute "leftover" unsupported usages with `_supported_usages`: any
   non-comment line that still contains `imp.` and is not an `import ` line, a
   `load_source` line, or an `imp.reload` line. If any leftover exists, discard
   all edits for this file (refuse to half-fix).
6. If the resulting text differs from the original, write it back through the
   guarded `SourceTree.write` and record the path.

## Helper injected (`_HELPER`)

```python
import importlib
import importlib.util
import sys


def _importlib_load_source(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module
```

## Policy enforcement

The rule reads and writes only via `SourceTree`. `SourceTree.write` raises
`GuardViolation` on any test path, and the runner checksum-verifies all test
files before emitting a verdict. The rule additionally calls `src_dir.is_test`
to skip tests during iteration.

## Known behavioral edges (as implemented)

- The `_HELPER` block (which imports `importlib`) is injected **only** when
  `imp.load_source` is present. A file whose only `imp` usage is `imp.reload`
  gets rewritten to `importlib.reload(...)` but gains no `import importlib`.
- `_supported_usages` treats any line starting with `import ` as supported, so a
  leftover `import imp.foo` style line would not block the file.

These edges are recorded as gaps in `tasks.md`; this design documents current
behavior and does not change it.
