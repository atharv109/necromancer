# Tasks — r002-open-u-mode

Only real gaps found by reading `engine/rules/r002-open-u-mode.py` against its
spec and tests (`tests/test_rules.py::test_r002_*`). No code is changed by this
spec. All fixes stay in rule source; never edit a package's tests.

- [ ] 1. **`io.open` / `codecs.open` paths are untested.**
  The spec (Requirement 2.1) and the code both name `open(`, `io.open(`, and
  `codecs.open(`, but `tests/test_rules.py` only exercises bare `open(`. Add
  rule-level tests covering `io.open('x', 'U')` and `codecs.open('x', 'rU')` to
  lock in the full candidate set. (The module docstring also typos this as
  "codecc.open" — a doc-only nit worth fixing in the same pass.)

- [ ] 2. **Candidate detection matches any `*open(` substring.**
  A line is treated as an open-call line whenever it contains the substring
  `open(`, so `reopen(f, 'U')` or a user function `myopen(... 'U' ...)` on the
  same line would also be rewritten. This is narrow in practice (only a quoted
  standalone `U`/`rU` token is substituted) but widens scope beyond "an open()
  call". Consider a word-boundary check (`\b(?:open|io\.open|codecs\.open)\(`).

- [ ] 3. **No test for the "no change ⇒ no report" guarantee.**
  Requirement 3.2 (report no change when nothing is rewritten) is implied by the
  implementation but not asserted. Add a test with a tree containing only
  non-open `'U'` strings and assert `apply()` returns `[]`.
