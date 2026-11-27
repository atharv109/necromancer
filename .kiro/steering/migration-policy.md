



---
inclusion: always
---
# Migration Policy (binding for all Necromancer work)

1. **Never modify a package's tests.** The package's original test suite is the
   acceptance oracle, frozen byte-for-byte.
2. **Fix only source.** All changes go to the package's own source (or its build
   metadata), never to test files, test fixtures copied into engine code, or new
   tests written to replace originals.
3. **One migration rule per change.** A single change applies exactly one migration
   rule (e.g. `imp → importlib`, `inspect.getargspec removed in 3.11 → inspect.getfullargspec`).
4. **Revived = original tests pass unchanged** on Python 3.13. A package whose tests
   were touched, skipped, or weakened is not revived, no matter how much of the suite
   passes.

Violations of rule 1 invalidate the run event for that package.


Exception: only when the package's ORIGINAL setup.py sets use_2to3=True, rule r004 may run the standard 2to3 converter over the whole source tree, tests included, because that is what the author's own install did. No hand edits to tests, ever. Such packages are reported as "revived (author's 2to3)".


Scope: these rules protect the tests of the PACKAGES being revived (their unpacked or cloned source in the engine's work folders). They do NOT apply to this repository's own tests/ folder. Necromancer's own tests are normal code: update them when rules are added or changed.


Test modernization tier: a package's tests may be changed ONLY by the fixed transforms listed in .kiro/specs/t001-test-modernizer/ (unittest alias renames, Python 2 syntax via named 2to3 fixers, moved-import renames, open 'U' mode). Never change an expected value, never remove, skip or loosen a test or assertion. A verifier re-applies the transforms to the pristine tests and must get byte-identical files, with the same count of tests and assertions. Such packages are reported as "revived (tests modernized)", never as plain "revived".
