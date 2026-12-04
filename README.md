# Necromancer

[![Watch the Necromancer demo](https://img.youtube.com/vi/UU-1Hm796Kk/maxresdefault.jpg)](https://youtu.be/UU-1Hm796Kk)

**[▶ Watch the 2:41 demo video on YouTube](https://youtu.be/UU-1Hm796Kk)**

**Brings abandoned Python packages back to life on Python 3.13, judged only by their own original tests.**

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.13](https://img.shields.io/badge/python-3.13-3776AB.svg)](https://docs.python.org/3.13/whatsnew/3.13.html)
[![Live site](https://img.shields.io/badge/live%20site-necromancer--dashboard.pages.dev-6b4fbb.svg)](https://necromancer-dashboard.pages.dev)

**Live site:** https://necromancer-dashboard.pages.dev · **Video:** https://youtu.be/UU-1Hm796Kk · **Devpost:** https://devpost.com/software/necromancer-efd84o

Kiroween 2026 hackathon project, built solo by Atharv Mittal.

## What it does

Necromancer finds PyPI packages whose own test suites passed in their era (Python 3.8, with dependencies as of their release date) and fail on Python 3.13. It fixes the package's source one rule at a time, inside throwaway Docker containers, and reruns the package's own tests after each fix. A package counts only when its original tests behave on 3.13 the way they did in its era, and every verdict is recorded as a schema-checked event log you can inspect.

**The one rule:** a package only counts if its own original tests pass, and tests are never edited. The single, labeled exception is the tests-modernized tier, which allows only a closed list of mechanical idiom rewrites, checked byte for byte (below). The policy lives in [`.kiro/steering/migration-policy.md`](.kiro/steering/migration-policy.md), and a Kiro hook blocks writes to package test files.

## Results

| Stage | Packages |
|---|---:|
| PyPI packages pooled | 131,160 |
| Checked for test files | 129,874 |
| Ship tests (in the sdist or in the repo at the release tag) | 38,631 |
| Their own tests worked on Python 3.8 with release-date dependencies | 8,888 |
| Of those, broke on Python 3.13 | 3,438 |
| **Brought back** | **280** |

The 280 brought back, by tier:

- **181 revived.** The package's original tests failed on 3.13. Rules changed only the package's source or metadata, and the same tests, checksum-verified unchanged, now pass on 3.13.
- **78 revived (tests modernized).** The tests failed only because they were written in old Python idiom (for example `assertEquals`). The test modernizer (t001) applied a closed list of deterministic rewrites. A verifier re-applies the same rewrites to the pristine tests and requires byte-identical files, the same test and assertion counts, and unchanged expected values.
- **21 restored to era.** These packages already had failing tests in their own era. On 3.13 they had new failures, and after the fix they fail exactly the same tests on 3.13 that they failed on 3.8, matched by test ID: no test vanishes, and nothing that passed in the era fails now.

Every tier requires at least one applied rule or transform, and a 3.13 baseline that was worse than the era run. Another 355 packages broke on 3.13 only in ways that already existed in their era; they count as "alive (matches era)", not as brought back. The tier logic is in [`engine/tiers.py`](engine/tiers.py).

## Quickstart

Needs [uv](https://docs.astral.sh/uv/) and Docker running. Package code runs only inside containers, never on the host.

```sh
git clone https://github.com/atharv109/necromancer
cd necromancer
uv sync
uv run necro revive ezodf
```

Expected output, from the real run `2026-12-03-202335-ezodf` (38 seconds once the Docker images are built; the first run builds them):

```
2026-12-03-202335-ezodf: REVIVED - all 730 original tests pass on Python 3.13 (test files checksum-verified unchanged)
rules applied: 1; before {'passed': 0, 'failed': 0, 'errors': 34} -> after {'passed': 730, 'failed': 0, 'errors': 0}
```

ezodf imports lxml but never declared it, so all 34 test files crashed at import. r010 added the missing dependency, and its 730 original tests pass. The run ID in your output will differ. Run the engine's own tests with `uv run pytest`.

## How it works

1. **Era baseline.** Run the package's unchanged tests on Python 3.8 with dependencies resolved as of its release date. Packages that didn't work then are out of scope.
2. **Run on 3.13.** Run the same tests on Python 3.13 in a throwaway container.
3. **Classify.** Read the failure (the error, and the file it came from) and find the one rule that matches it. If no rule matches, refuse rather than guess.
4. **Apply a rule.** Change the package's source or metadata, never its tests.
5. **Re-run.** Rerun the original tests and compare them with the era baseline. Repeat until it's revived, or no rule applies.

Rules (each one has a spec in [`.kiro/specs/`](.kiro/specs) and code in [`engine/rules/`](engine/rules)):

| Rule | What it fixes |
|---|---|
| r001 | `imp.load_source` and friends (removed in 3.12) → `importlib` |
| r002 | `open(..., 'U')` / `'rU'` file modes → plain read modes |
| r003 | non-PEP 440 version strings in `setup.py` → the nearest valid version |
| r004 | runs the author's own `use_2to3` conversion, only when the author sanctioned it |
| r005 | ABC aliases removed from `collections` in 3.10 → `collections.abc` |
| r006 | standard-library modules removed by PEP 594 in 3.13 → stdlib replacement or a maintained backport |
| r007 | `flask.ext.X` imports → `flask_X` |
| r009 | `distutils` (removed in 3.12, PEP 632) in `setup.py` → setuptools equivalents |
| r010 | undeclared third-party dependencies → declares the right PyPI distribution (or a test-only install) |
| r011 | `pkg_resources` (gone from current setuptools) → standard-library rewrites |
| r012 | `SafeConfigParser` / `readfp` (removed in 3.12), mostly in bundled `versioneer.py` files → `ConfigParser` / `read_file` |
| t001 | the test modernizer: a closed list of idiom rewrites in tests, verified byte for byte |

There is no r008: the planned unittest-alias rule was folded into t001. Its spec stays in `.kiro/specs/r008-unittest-aliases`.

## How Kiro was used

- **Specs** ([`.kiro/specs/`](.kiro/specs)): requirements, design and tasks for every rule. Kiro wrote and built r006, r007, r009, r010 and t001 from its own specs. r011 and r012 were spec'd in Kiro and coded by other agents (Codex workers, reviewed by Claude Code). The r001–r005 specs came afterward: Kiro turned flat notes into full spec folders after those rules were written, and found real gaps doing it.
- **Steering** ([`.kiro/steering/`](.kiro/steering)): `migration-policy.md` (never edit a package's tests, always included), plus `product.md`, `tech.md`, `structure.md` and `rule-authoring.md`. When asked to edit a package's test assertion, Kiro refused and cited the migration policy.
- **Hooks** ([`.kiro/hooks/`](.kiro/hooks)): [`block-test-writes`](.kiro/hooks/block-test-writes.py) blocks writes to package test files at edit time. `rules-tests-on-save` runs the test suite whenever a rule file is saved.

The full story, including what went wrong, is in [`DEVLOG.md`](DEVLOG.md).

## Reproducibility

Every verdict was produced by engine tree `01d5171c`, with tiers assigned by `report.py` `31046ec954`. The importer's version is recorded in the provenance block of [`/data/index.json`](https://necromancer-dashboard.pages.dev/data/index.json). These are git object hashes: check the engine with `git rev-parse HEAD:engine`.

- **Run records:** the funnel's results are on the [`funnel-vultr`](https://github.com/atharv109/necromancer/tree/funnel-vultr/probe/funnel) branch in `probe/funnel/` (`revive.jsonl`, `rerun.jsonl`, `final-rerun.jsonl`). Every commit that wrote them has engine tree `01d5171c`.
- **Published data:** the site serves the imported data at [`/data/index.json`](https://necromancer-dashboard.pages.dev/data/index.json) (including the provenance above), and each run's full event log at `/data/runs/<run-id>/events.jsonl`. Every package page links to its own.
- **Importer:** [`dashboard/scripts/import-data.mjs`](https://github.com/atharv109/necromancer/blob/site-25d/dashboard/scripts/import-data.mjs) on the `site-25d` branch, which holds the live site's source.
- **Event contract:** [`CONTRACT.md`](CONTRACT.md) and the JSON Schema in [`contract/`](contract). Every event is validated, and a mismatch crashes the run.

## Limitations

- **1,106 broken packages have no recorded cause.** Their first error didn't match any known family (1,003 failed, 97 match their era, 5 were brought back, 1 partial).
- **Most broken packages stay broken.** 280 of 3,438 is about 8%. 2,474 failed (no rule fits their remaining break) and 328 were blocked by policy, usually because the break is inside a test file.
- **c001 (behavior-match) is a study.** It covers packages without tests: recorded calls on 3.8 serve as the oracle for 3.13. Its results aren't in the published numbers, because its re-run on the final engine errored. The spec is in [`.kiro/specs/c001-behavior-match`](.kiro/specs/c001-behavior-match).
- **The evidence for one engine is commit-level.** Individual result rows carry no engine stamp. The one-engine claim rests on the engine tree of every commit that wrote results, plus a 20-package re-run sample that matched.
- **The live site's "Ask the ghost" box** answers from approved answers and the package records, not from a language model.

## Repo layout

```
engine/          the revive engine: runner, sandbox, tiers, CLI (necro)
engine/rules/    migration rules r001-r012
engine/modernize/ t001 test modernizer and its verifier
probe/           candidate probing; probe/funnel/ is the PyPI funnel driver
contract/        JSON Schema for run events (see CONTRACT.md)
tests/           the engine's own tests (pytest, hypothesis)
.kiro/           specs, steering and hooks
dashboard/       an early dashboard; the live site's source is on the site-25d branch
runs/            run records from development
briefs/          working notes and worker briefs
docs/            README assets
```

## Tech stack

- **Engine:** Python 3.12+, managed with uv; pytest, hypothesis and jsonschema.
- **Sandbox:** Docker. `python:3.13-slim` for 3.13 runs, and a Python 3.8 image for era baselines.
- **Kiro:** specs, steering and hooks in `.kiro/`.
- **Site:** React 19, TypeScript, Vite, GSAP and Lenis, on Cloudflare Pages with Pages Functions.

## Contributing and security

See [CONTRIBUTING.md](CONTRIBUTING.md) for how to add a rule, and [SECURITY.md](SECURITY.md) for how package code is isolated and how to report a vulnerability.

## License

[MIT](LICENSE)
