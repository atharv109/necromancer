# Brief: root-cause classification of every "broke on 3.13" package (Codex worker)

Repo: C:/Users/athar/OneDrive/Desktop/kiroween (main). Do NOT commit/push. Another worker is editing
C:/Users/athar/OneDrive/Desktop/necromancer-vultr (separate worktree): don't touch it.
HARD RULE: no changes under engine/. Output/report code + dashboard + tests only.
User's words: "Base it on the evidence only; don't guess. Ambiguous goes to 'unclassified'."

## Population
Every package that broke on 3.13, all batches, latest result per package: exactly the "Broke on 3.13"
set of probe/funnel/report.py's combined view (report.latest_results over revive.jsonl + rerun.jsonl;
status != already_works, has run_id). Print the count; it must equal the combined "Broke on 3.13"
number in probe/funnel-report.md (576). Evidence per package: its first error = the 3.13 BASELINE
error (last `baseline` event's first_error in runs/<run_id>/events.jsonl, i.e. before any rule ran),
falling back to the row's `error` only if the baseline has none; plus the rules the engine applied
(`rule_applied` rule_id, r010 `test_dependency`, t001 `modernize_transforms`) and whether the
baseline install failed (`install_ok`). Record which evidence decided each package.

## Causes (exactly these 5)
(a) stdlib: Python removed/changed a stdlib API. (b) third-party: a dependency changed or can't build
on 3.13. (c) toolchain: setuptools / pip / build backend. (d) test: the test itself (stale
expectations, conftest, test environment). unclassified: anything else or ambiguous.

## Decision order (first match wins; every rule must be backed by the evidence, never by the name)
1. An applied rule, mapped by what it fixes:
   r001 imp, r002 open-U, r005 collections ABCs, r006 PEP 594 modules, r009 distutils (PEP 632),
   r012 configparser -> (a); r007 flask.ext -> (b); r003 PEP 440 version, r004 use_2to3,
   r011 pkg_resources -> (c); r010 undeclared test-only dependency, t001 test modernizer -> (d).
   If the applied rules map to MORE THAN ONE cause -> unclassified (list them).
2. Else a rule's matcher claims the baseline error: call each rule's
   `matches(error_text, owner_file)` (engine/rules RULES; owner_file from the error's file:line if
   present) and map as in 1. Several matching rules with different causes -> unclassified.
3. Else the baseline error text, only these explicit patterns:
   (a) `No module named '<m>'` where <m> (top-level) is in a hard-coded list of stdlib modules removed
       in 3.12/3.13 (asynchat asyncore distutils imp smtpd + PEP 594: aifc audioop cgi cgitb chunk
       crypt imghdr mailcap msilib nis nntplib ossaudiodev pipes sndhdr spwd sunau telnetlib uu
       xdrlib lib2to3); `module '<stdlib m>' has no attribute`, `cannot import name X from '<stdlib m>'`
       where <stdlib m> is in sys.stdlib_module_names.
   (c) `pkg_resources`, `setuptools`, `build_meta`, `metadata-generation-failed` with a
       setuptools/backend frame, `invalid version` / `InvalidVersion`, `use_2to3`, `No module named
       'setuptools'`, `error in ... setup command`.
   (b) install failure whose error names a third-party distribution (pip/uv "Failed to build <dist>",
       "No solution found when resolving", a compiler failure while building a dependency that is
       not the package itself), `No module named '<m>'`/`cannot import name ... from '<m>'` where <m>
       is NOT stdlib and NOT the package's own top-level module.
   (d) `ImportError while loading conftest`, pytest collection errors in test files caused by test
       code, `fixture '...' not found`, assertion failures / `no exception line (assertions ...)`
       where the package installed and imported fine.
   Nothing matches, or two causes match -> unclassified.
Be strict: when the evidence doesn't single out one cause, use unclassified.

## Output
- probe/funnel/causes.py (CLI `uv run --no-sync python probe/funnel/causes.py`), writes:
- probe/causes.md: the cause table (packages, brought back, brought-back rate = brought-back tiers
  from engine/tiers.BROUGHT_BACK / packages), per cause: the rule/pattern mapping used, counts by
  evidence kind (applied rule / matcher / text pattern), the brought-back names, and every package
  (name, tier, deciding evidence, the first error line). Unclassified: every package with its line.
  A short "method" section stating the population, the evidence, and the decision order above.
- runs/causes.json: {cause: {packages, brought_back, rate, names_brought_back}} for the dashboard.
## Scoreboard
dashboard/: add a "why they broke" section to src/pages/Scoreboard.tsx (one row per cause: packages,
brought back, rate) reading runs/causes.json through a loader in src/data.ts (missing file -> section
hidden); copy runs/causes.json into dist/runs/ in vite.config.ts the way tiers.json is copied.
`npm run build` (in dashboard/) must pass.
## Tests
tests/test_funnel_causes.py: each decision step, conflict -> unclassified, rule mapping, rate math.
`uv run pytest` must pass in full. Final message: the cause table, the count check, files changed,
pytest + build lines.
