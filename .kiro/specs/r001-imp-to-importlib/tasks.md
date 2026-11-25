# Tasks — r001-imp-to-importlib

Only real gaps found by reading the rule code
(`engine/rules/r001-imp-to-importlib.py`) against its spec and tests
(`tests/test_rules.py`). No code is changed by this spec; these are proposed
follow-ups. Do not edit any package's tests; all fixes stay in rule source.

- [ ] 1. **`imp.reload` rewrite can leave `importlib` undefined.**
  Requirement 3.2 says `imp.reload(x)` becomes `importlib.reload(x)`. The
  `_HELPER` block (the only place `import importlib` is added) is injected only
  when `imp.load_source` is present. A file whose sole `imp` usage is
  `imp.reload` is rewritten to call `importlib.reload` with no `import importlib`
  in scope → `NameError` at runtime. Fix: ensure `import importlib` is present
  whenever a `imp.reload` rewrite happens (independent of `load_source`).

- [ ] 2. **No test covers the `imp.reload` → `importlib.reload` path.**
  `tests/test_rules.py` covers matching, `load_source`, and the refuse-to-half-fix
  case, but never exercises `imp.reload`. Add a rule-level test (new test file,
  not a package's tests) that feeds a source snippet using `imp.reload` and
  asserts both the rewrite and that `importlib` is importable in the result.

- [ ] 3. **`_supported_usages` misclassifies `import ` lines as supported.**
  The leftover check returns a line as unsupported only if it contains `imp.` and
  does not start with `import `. A line such as `import imp, os` or
  `import imp.something` is treated as supported and does not block the file, even
  though the bare `import imp` removal regex (`^import imp\s*$`) only strips the
  exact single-module form. Result: a multi-name or dotted `imp` import can
  survive a "successful" rewrite. Narrow the leftover rule so only genuinely
  handled forms are exempt.

- [ ] 4. **No test for the multi-call / multi-file case.**
  Requirement 2.2 ("every `imp.load_source(` call in that file") and the
  per-file helper-injected-once behavior are untested. Add a rule-level test with
  two `load_source` calls in one file (assert one helper, two rewrites) and a
  second source file (assert both are reported changed).
