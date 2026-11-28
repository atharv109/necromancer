# Brief: missing tests for r011-pkg-resources (Codex worker)

Repo: C:/Users/athar/OneDrive/Desktop/kiroween (main). Do NOT commit/push. A long re-run
(probe/funnel/rerun.py) is running in another terminal: do NOT touch probe/funnel/, runs/, or docker.

Kiro wrote engine/rules/r011-pkg-resources.py, its spec .kiro/specs/r011-pkg-resources/
(requirements.md, design.md, tasks.md) and tests/rules/test_r011_pkg_resources.py (60 tests).

1. Map every acceptance criterion in requirements.md (and every correctness property in design.md)
   to the test(s) that cover it. Write that table in your final message.
2. Add tests for every criterion/property with no test. Also cover these forms (reviewer probe):
   - `import pkg_resources; pkg_resources.get_distribution('foo').version` -> importlib.metadata.version
   - `from pkg_resources import get_distribution` + `get_distribution(__name__).version`
   - try/except `DistributionNotFound` around get_distribution -> must NOT be half-rewritten
     (currently Tier 2 pin; assert whatever the spec requires, and that the file is never left
     with importlib.metadata calls but a pkg_resources exception name, or vice versa)
   - resource_filename / resource_string / resource_stream, iter_entry_points(group[, name]),
     parse_version, `__import__('pkg_resources').declare_namespace(__name__)`
   - Tier 2 pin text is exactly `setuptools<82` (verified: setuptools 81.0.0 ships pkg_resources,
     82.0.0 does not), added once, not duplicated on re-apply; setup.py vs setup.cfg vs pyproject
     forms the spec covers; an existing setuptools requirement in install_requires.
   - test files never modified; idempotency (second apply returns [] and changes nothing);
     every Tier-1-rewritten file still compiles (`compile()`), and has no leftover `pkg_resources`.
3. If a test exposes a real bug, fix it minimally in the rule, and list each fix (file:line,
   requirement, before/after) in your final message. Never weaken a test.
4. `uv run pytest` must pass in full.
