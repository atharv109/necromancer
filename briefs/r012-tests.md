# Brief: tests for r012-configparser (Codex worker)

Repo: C:/Users/athar/OneDrive/Desktop/kiroween (branch main). Do NOT commit, push, or touch git state.

## Task
Kiro wrote `engine/rules/r012-configparser.py` and its spec `.kiro/specs/r012-configparser/`
(requirements.md, design.md, tasks.md). There are no tests yet. Write them.

1. Read the spec (every requirement + acceptance criterion) and the rule module.
2. Read existing rule tests for the house style: `tests/rules/test_r009_distutils_setup.py`,
   `tests/rules/test_r007_flask_ext.py`, `tests/test_rules.py`, `tests/test_rules_sweep.py`
   (how rules are loaded/registered, how `apply`/`matches` are called, fixture style).
3. Create `tests/rules/test_r012_configparser.py` with one test (or parametrized case) per
   acceptance criterion: each supported rewrite (qualified `configparser.SafeConfigParser`,
   `from configparser import SafeConfigParser` bare / aliased / in a multi-name list in any
   position, `.readfp(` -> `.read_file(`), the error messages the rule must recognize, the
   negatives the spec lists (test files untouched, look-alike names not rewritten, already-modern
   code unchanged, whatever else the spec excludes), idempotency, setup.py covered, and the
   rule metadata (RULE_ID, TITLE, SPEC_PATH). If the engine has a rule registry / ordering test
   that should include r012, extend it.
4. `uv run pytest` from the repo root must pass in full.

## If a test exposes a real bug in the rule
Fix it with the smallest change that makes the rule match its spec, and list every such fix
(file:line, which requirement, before/after) in your final message. Do not weaken a test to
pass. Note: requirements.md says the spec path recorded in events is
`.kiro/specs/r012-configparser.md`; check what SPEC_PATH the other rules record
(e.g. r009/r010) and flag in your final message whether r012's is inconsistent (don't change
it silently).

Leave `_verify_r012.py` (Kiro's scratch script) alone.

## Done =
`uv run pytest` passes; final message lists: tests added (names), any rule fixes, the
SPEC_PATH finding, the pytest summary line.
