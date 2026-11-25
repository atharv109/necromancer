# Rule requests from the error census (for Kiro to turn into specs)

Source: probe/census.md (probe/results*.jsonl + runs/*/events.jsonl, 147 packages).
The engine ships r001-r005; below are the families with NO adequate rule yet.
Rules proposed by census evidence only - Kiro writes the actual specs.

## 1. Removed API attributes / namespaces (7 packages - largest rule-fixable family)

Observed error messages:
```
E   ModuleNotFoundError: No module named 'flask.ext'
E   ModuleNotFoundError: No module named 'pkg_resources'
E       AttributeError: 'MetaphoneTestCase' object has no attribute 'assertEquals'. Did you mean: 'assertEqual'?
E       AttributeError: 'LogCaptureFixture' object has no attribute 'setLevel'. Did you mean: 'set_level'?
```
Example packages:
- source-side fix (rule-writable): Flask-Cache + flask-basicauth (`flask.ext.X` -> modern
  `flask_X` packages), sqlalchemy-migrate + gcloud (`pkg_resources` -> `importlib.metadata`).
- test-file-owned (NOT rule-writable; migration policy blocks test edits): metaphone and
  phonetics call the removed `assertEquals` inside their own tests; pytest-catchlog's tests
  call the removed `LogCaptureFixture.setLevel`. A new rule must refuse test-path writes
  exactly like the existing guard, i.e. it can only fix the source-side half of this family.

## 2. No tests in sdist (95 packages - largest family overall; engine-level, not a rule)

Observed error message: (none - pytest "no tests ran", exit 5, for the whole sdist)
Example packages: Unipath, pyinotify, flask-script, ratelimit, fpdf (95 total, see census).
Fix shape: not a code rule. Source fallback in the engine: PyPI JSON repo URL -> exact
release tag; when no tag matches, the newest commit at/before the release date whose
non-test files match the sdist byte-for-byte (CRLF->LF normalized; setup.cfg compared as
parsed INI with the auto-stamped [egg_info] section dropped; ref = the sha, note
"verified against sdist"). Implemented this round in engine/source.py + engine/sandbox.py;
verified live: nose-parameterized 0.6.0 -> commit bb0d4c31952f...; pathtools 0.1.2 has no
matching commit anywhere in history (the release-time version bump was never committed).

## 3. PEP 594 removed stdlib modules beyond `imp` (known: pathtools, htmlmin)

Observed error messages:
```
ModuleNotFoundError: No module named 'imp'      (pathtools)
ModuleNotFoundError: No module named 'cgi'      (htmlmin)
```
r001 covers `imp` specifically; no rule covers the rest of the PEP 594 removals (cgi,
pipes, telnetlib, asyncore, ...). Fix shape: a data-driven import rewriter keyed on the
PEP 594 removal table (module -> modern replacement), refusing half-fixes like r001 does.
