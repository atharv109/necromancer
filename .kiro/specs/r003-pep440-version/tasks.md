# Tasks — r003-pep440-version

Only real gaps found by reading `engine/rules/r003-pep440-version.py` against its
spec and tests (`tests/test_rules.py::test_r003_*`). No code is changed by this
spec. All fixes stay in rule source; never edit a package's tests.

- [ ] 1. **`setup.cfg` with an unquoted version is not handled.**
  The spec lists `setup.cfg` as an input, and the loop iterates it, but cfg
  versions are written unquoted (`version = 1.2.3`). The skip test
  (`value[0] in "'\""`) only fires on a leading quote, and `_VER_LIT` only matches
  quoted literals, so an unquoted cfg version is treated as a non-literal with no
  candidate found → no change (or, worse, a mismatch if a quoted number appears
  elsewhere). Either recognize an unquoted PEP 440 cfg version as already valid,
  or drop cfg from the stated scope.

- [ ] 2. **No test exercises the `__version__` fallback (Requirement 3).**
  `tests/test_rules.py` covers the in-file literal, the refuse-when-none case, and
  the already-a-string no-op, but never the path where the literal comes from a
  package `__init__.py`. Add a rule-level test: `setup.py` with
  `version=version_obj()` and no literal, plus `pkg/__init__.py` with
  `__version__ = "1.2.3"`; assert the substitution uses `1.2.3`. Add a companion
  test asserting a `__version__` in a **test** file is ignored.

- [ ] 3. **Dead / confusing code around the fallback lookup.**
  `_INITIALIZER_RE` is defined but never used, and the fallback is written as
  `im = _re.search if False else re.search(...)` (a never-taken branch referring
  to a non-existent `_re`). It works, but it is a readability and
  fail-loudly hazard; simplify to a plain `re.search`. Behavior-preserving.

- [ ] 4. **`version=` capture assumes no comma inside the expression.**
  `version\s*=\s*([^,\n)]+)` stops at the first comma, so a call expression such
  as `version=make_version(1, 2, 3)` is captured as `make_version(1` and the
  rewrite would corrupt the line. Add a guard or a balanced-paren capture, and a
  test for a version expression that contains a comma.
