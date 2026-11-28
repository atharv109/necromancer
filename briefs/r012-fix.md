# Brief: fix r012 call-site bug found in review (Codex worker)

Repo: C:/Users/athar/OneDrive/Desktop/kiroween (main). Do NOT commit/push. Another worker is editing
engine/runner.py, tests/test_runner_flow.py and CONTRACT.md; don't touch those.

Review of engine/rules/r012-configparser.py found (reproduce with engine.guard.SourceTree on a temp dir):

1. BUG (introduces a NameError): source
   `from configparser import NoOptionError, SafeConfigParser\np = SafeConfigParser()\n`
   becomes `from configparser import NoOptionError, ConfigParser\np = SafeConfigParser()\n`.
   The call-site rename only fires for the single-name import (`_BARE_IMPORT_RE`). It must fire
   whenever the ORIGINAL file imported `SafeConfigParser` from configparser WITHOUT an alias, in any
   position of a name list (first, middle, last, with or without `as` on OTHER names).
   If it was imported `as X`, keep current behavior (no call-site rename).
2. Parenthesized / multi-line import lists, e.g.
   `from configparser import (\n    SafeConfigParser,\n    NoOptionError,\n)\n` are currently left
   untouched (refused). Handle them the same way as one-line lists (rewrite the name, preserve
   every other byte, then the same call-site rule as in 1). If that can't be done safely, the whole
   file must stay byte-for-byte unchanged (never rewrite the import without its call sites).
3. Invariant to add as a test over every case in tests/rules/test_r012_configparser.py and the
   new ones: after apply(), a file that still contains a bare (not dot-preceded) `SafeConfigParser`
   name must NOT also have had its import rewritten to `ConfigParser` unless that name is bound
   some other way. Simplest form: for each rewritten file, `compile()` it and check with `ast` that
   every bare Name `SafeConfigParser` load is bound by an import/assignment in that file.

Add tests for 1 and 2 (bare call sites after single, multi first/middle/last, parenthesized lists,
aliased stays untouched). `uv run pytest` must pass in full. Final message: what changed, tests
added, pytest summary line.
