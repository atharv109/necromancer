# Brief: cap step-2 transient retries (Codex worker)

Worktree: C:/Users/athar/OneDrive/Desktop/necromancer-vultr, branch funnel-vultr. Do NOT commit/push.
No changes under engine/. Only probe/funnel/has_tests.py (+ tests).

Problem: has_tests.main retries every name in has-tests-transient.jsonl that has no result yet, in pool
order, before reaching new rows. On the VM ~1,900 such rows have built up (mostly permanent:
`InvalidURL("URL can't contain control characters ...")` for sdist filenames with spaces, deleted
spam packages, 404s); each batch now spends ~30+ min retrying them before checking a single new row.

Change: skip a name once it has >= 3 rows in has-tests-transient.jsonl (any error). It stays without a
result and is still listed by report.py as transient (never counted as a result). Log at start how many
names were skipped by the cap. Nothing else changes (offset guard, order, output format).
Tests: tests/test_funnel_portability.py or a new test: a name with 3 transients is not retried, one with
2 is. `uv run pytest` must pass in full. Final message: diff summary + pytest line.
