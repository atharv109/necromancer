# Brief: switch to the git source when the sdist is missing a file (Codex worker)

Repo: C:/Users/athar/OneDrive/Desktop/kiroween (branch main). Do NOT commit, push, or touch git state.
Another worker is writing tests/rules/test_r012_configparser.py at the same time; don't touch it.

## Problem
The #1 install-failure family in the funnel (13 packages; see probe/targets.md section 1):
`setup.py` reads a file the author forgot to ship in the sdist, e.g.
`FileNotFoundError: [Errno 2] No such file or directory: 'requirements.txt'`
(also './requirements.txt', '/work/src/pdfmap-0.2.1/VERSION',
'/work/src/pydatastructs-1.2.3/assets/long_description.md'). Examples: ELSPy, clicktypes,
jwkaas, medmij-oauth, neo4j-graphql-py, cafeteria-simulation, pdfmap, pydatastructs, vittles,
openstf-dbc, python-gh-template.

## Required behavior (user's words)
"for install-time FileNotFoundError on a file missing from the sdist, if the verified git
checkout at the release tag contains that file, switch that run to the git source (record why)."

## Design constraints
- Code lives in `engine/runner.py` `_revive_inner`. There is already a restart path:
  `try_git_restart` -> `source.resolve_git_source(...)` (tag matching the release) ->
  `sandbox.clone_tagged_source(...)` into `work/src_git` -> `_swap_and_rebaseline(...)`
  (writes a second `run_started` with `source`, swaps /work/src, re-baselines). Reuse it; do
  not duplicate the swap/re-baseline logic. Today it only fires when the sdist has no tests.
- Trigger only when ALL hold, at the sdist baseline (before any rule runs):
  1. baseline install failed (`code in INSTALL_FAIL_CODES`),
  2. the install output contains `FileNotFoundError: [Errno 2] No such file or directory: '<p>'`,
  3. `<p>` resolved against the sdist source root (strip a leading `./`; strip an absolute
     `/work/src/<root>/` prefix) does NOT exist in the sdist tree,
  4. a release-TAG checkout exists (`resolve_git_source` succeeds; the "verified against sdist"
     commit fallback does NOT count here), and the same relative path EXISTS in that checkout.
  Otherwise: behave exactly as today (no clone kept, no extra events; clean up `work/src_git`).
- Record why in the git `run_started.source.note` (already in the schema, no contract change):
  `"sdist missing <relpath>; present at tag <ref>"`. Also log it.
- Only once per run (`state["restarted"]`); a later no-tests restart must not fire twice.
- Everything else (rule loop, verdict, tiers) runs unchanged on the git tree afterwards.
- Add a line to CONTRACT.md under "Additive fields (sweep round)" next to the existing
  `source.note` bullet describing this second note.
- Keep it small: a helper to extract + normalize the path, a check, and a call into the
  existing restart machinery. No new config/flags.

## Tests (tests/test_runner_flow.py style, sandbox/source mocked like the existing git-restart tests there)
- missing file in sdist + present at tag -> second run_started with kind git, the note, re-baseline.
- missing in sdist but also missing at tag -> no switch, sdist run continues as today.
- no tag (resolve_git_source raises SandboxError) -> no switch.
- file actually present in sdist (error is about something else) -> no switch.
- path normalization unit tests ('requirements.txt', './requirements.txt', '/work/src/x-1.0/VERSION').
`uv run pytest` must pass in full.

## Real check (if docker is up: `docker info` works)
Run one real package end to end, e.g. `uv run necro revive clicktypes` (check `necro --help`
/ probe/funnel scripts for the exact invocation used by the funnel, incl. `--era`), and report
the run id, the run_started events and the verdict. If docker isn't available, say so.

## Done =
`uv run pytest` passes; final message lists files changed, tests added, the real-run result.
