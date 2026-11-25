# r003-pep440-version

**Rule ID:** MR-2026-003-pep440-version
**Error trigger:** `Invalid version:` / `InvalidVersion` /
`metadata-generation-failed` from modern setuptools.

## What it may do (source only, never tests)
- Find `version=<expr>` in setup.py (or setup.cfg) where <expr> is not a
  string literal (legacy setuptools tolerated version objects).
- Resolve the nearest plain PEP 440 version literal already present in the
  file and substitute it, e.g. `version=late_version()` ->
  `version="1.1.0"`.

## What it must not do
- Invent a version number that is nowhere in the file.
- Claim a change if setup.py already uses a string version (then the failure
  has another cause; that is a different rule's job).
- If no PEP 440 literal exists in setup.py/setup.cfg, resolve the version from the package's own source module declaring __version__ (never from tests). Still refuse when nothing valid exists.
