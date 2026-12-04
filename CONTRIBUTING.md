# Contributing

Necromancer grows one migration rule at a time. A rule fixes one specific way old Python breaks on 3.13, in a package's source or metadata, never in its tests.

## The policy

Read [`.kiro/steering/migration-policy.md`](.kiro/steering/migration-policy.md) first. In short:

- **Never edit a package's tests.** Not by hand, and not from a rule. The only exception is the t001 test modernizer's closed, verified list of idiom rewrites, which gets its own tier.
- **Fix only source.** One rule per change.
- **Refuse rather than guess.** If a rule can't tell exactly what to change, or which file owns the error, it doesn't match.

The [`block-test-writes`](.kiro/hooks/block-test-writes.py) hook blocks test-file writes at edit time. The engine also checksums the tests before and after every run.

## Adding a rule

1. **Spec first.** Create `.kiro/specs/rNNN-short-name/` with `requirements.md`, `design.md` and `tasks.md`. The existing folders show the format. Name the exact error the rule matches, what it changes, and what it must refuse.
2. **Write the rule** as `engine/rules/rNNN-short-name.py`, with `RULE_ID`, `TITLE`, `SPEC_PATH`, `matches(error_text)` (or `matches(error_text, owner_file)` when the owning file matters) and `apply(src_dir, ctx=None)`. Register it in `RULE_FILES` in [`engine/rules/__init__.py`](engine/rules/__init__.py).
3. **Test it.** Add tests under `tests/`: positive matches, near-misses it must refuse, and the exact edit it makes. Run the whole suite:

   ```sh
   uv sync
   uv run pytest
   ```

   The `rules-tests-on-save` Kiro hook runs the suite each time a rule file is saved.
4. **Try it on a real package** with `uv run necro revive <package>` (Docker must be running). Then check the run's `events.jsonl` under `runs/<run-id>/`.

## How a verdict gets counted

A package counts as brought back only when all of these hold (see [`engine/tiers.py`](engine/tiers.py)):

- Its own tests worked in its era (Python 3.8, with dependencies as of its release date).
- Its 3.13 baseline had failures the era run didn't.
- At least one rule or t001 transform was applied.
- Afterwards, either its original, checksum-verified tests pass on 3.13 (**revived**); or they pass after only verified t001 rewrites (**revived, tests modernized**); or it fails exactly the same tests it failed in its era, matched by test ID (**restored to era**).

Anything else is reported as it is: already works, alive (matches era), failed, blocked or partial. A rule is never widened to turn a failure into a pass.

Published numbers come from one frozen engine (tree `01d5171c`). A new rule produces new verdicts, and those need a new run before they can be published.
