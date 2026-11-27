# Revival targets (r008 unittest aliases + r006 PEP 594)

Packages whose FIRST failing error is (a) a removed unittest
alias AttributeError or (b) a PEP 594 module import.
Regenerate: uv run python -I probe/targets.py

## (a) removed unittest.TestCase alias AttributeError

| package | exact first failing error |
|---|---|
| metaphone | `E       AttributeError: 'MetaphoneTestCase' object has no attribute 'assertEquals'. Did you mean: 'assertEqual'?` |
| phonetics | `E       AttributeError: 'MetaphoneTestCase' object has no attribute 'assertEquals'. Did you mean: 'assertEqual'?` |

Count: 2 packages

## (b) PEP 594 module import

| package | exact first failing error |
|---|---|
| htmlmin | `ModuleNotFoundError: No module named 'cgi'` |

Count: 1 packages

