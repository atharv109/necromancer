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
