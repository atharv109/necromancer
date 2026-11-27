# Tasks — r005-collections-abc

Only real gaps found by reading `engine/rules/r005-collections-abc.py` against its
spec and tests (`tests/test_rules_sweep.py::test_r005_*`). No code is changed by
this spec. All fixes stay in rule source; never edit a package's tests.

- [ ] 1. **Parenthesized / multiline `from collections import (...)` is not matched.**
  `import_re` = `^from collections import ([A-Za-z_, ]+)$` only matches a single
  physical line of bare, comma-separated names. A common legacy form
  `from collections import (Mapping,\n    Sequence)` is left unconverted, so the
  package still fails on 3.13. Extend the import handling to the parenthesized
  form (still rewriting only when every name moved), and add a test.

- [ ] 2. **`as` aliases and trailing comments on an import line are not handled.**
  `from collections import Mapping as M` and `from collections import Mapping  #
  note` fall outside `[A-Za-z_, ]+$`, so they are skipped. Decide whether these
  are in scope; if so, widen the matcher and test both; if not, document the
  exclusion in the spec. Currently it is a silent miss.

- [ ] 3. **No test for the "attribute + import in the same file" / idempotence
  case.** Existing tests cover attribute uses, moved vs mixed imports, abc-prefix
  preservation, other-module safety, and test-file skipping — thorough. Missing:
  a file combining an attribute rewrite and a moved import line (assert both in
  one pass), and a second apply over already-fixed output returning `[]`
  (idempotence / Requirement 4.2).
