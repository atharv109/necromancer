# Tasks — r004-author-2to3

Only real gaps found by reading `engine/rules/r004-author-2to3.py` and the
runner-side verification against the spec and tests
(`tests/test_rules_sweep.py::test_r004_*`). No code is changed by this spec. All
fixes stay in rule/engine source; never hand-edit a package's tests.

- [ ] 1. **The verification/abort path (Requirement 4.2) is untested.**
  The in-code guardrails that are covered: refuse when `use_2to3` is absent,
  refuse when only a patched copy has it, accept when the pristine has it, and
  `matches()`. Not covered: `_expected_checksums` producing a map, and
  `r004_mismatches` / `verify` aborting with `GuardViolation` when a live file
  diverges from the expected 2to3 output. The sweep test file itself notes the
  container side is "exercised by the real runs". Add a test that builds an
  expected map and asserts a tampered live file is rejected (the mismatch logic
  in `engine/runner.py::r004_mismatches` is pure and testable without Docker).

- [ ] 2. **`author_2to3: true` on the verdict (Requirement 5) is untested.**
  The runner sets `author_2to3=used_r004`, but no test asserts a chain that used
  r004 emits `verdict.author_2to3 == true`. Add a contract/runner-level
  assertion (the existing contract fixtures already allow the additive field).

- [ ] 3. **`pristine_has_use_2to3` matches `use_2to3=True` anywhere in setup.py,
  not only inside the `setup(...)` call.**
  The spec says "passed `use_2to3=True` to `setup()`"; the regex
  `use_2to3\s*=\s*True` matches the token anywhere in a `setup.py` (e.g. a
  comment or an unrelated assignment). Low risk, but it widens the sanction
  beyond the stated wording. Consider scoping the match to the `setup(` call, and
  add a negative test for `use_2to3=True` appearing only in a comment.
