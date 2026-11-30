# Necropolis redesign, Phase 1 brief

You are the worker. Work ONLY in `C:/Users/athar/OneDrive/Desktop/necromancer-dashboard` on branch
`dashboard` (repo github.com/atharv109/necromancer, PRIVATE). The app is `dashboard/` (React 18 +
Vite + TypeScript). Do not edit anything outside `dashboard/`. Only Phase 1 is in scope. Phases 2
and 3 come later, after the lead reviews this one.

## Hard constraints

- NEVER push `main`. Commit and `git push origin dashboard` only.
- Do not touch the VM, the `funnel-vultr` branch, or the kiroween worktree
  (`C:/Users/athar/OneDrive/Desktop/kiroween`). Read data only through `git show <ref>:<path>`.
  Never checkout or merge funnel-vultr.
- No subagents. No `git stash`. Do not deploy; the lead deploys after review.
- Record every judgment call in `dashboard/NECROPOLIS-PHASE1-REPORT.md`.
- Do not invent data. A number that the data does not support is shown as "not recorded", never
  typed in.

## Step 0: base

1. `git status` must be clean except this brief (`dashboard/NECROPOLIS-PHASE1-BRIEF.md`, untracked).
   If not, STOP and report the status. Do not discard anything.
2. `git fetch origin`, then `git merge --ff-only origin/dashboard` (it is at `c7b9a45a`).
3. `cd dashboard && npm ci`.
4. Use `/modern-web-guidance` for web-platform questions: `npx modern-web-guidance@latest search
   "<topic>"`, then `retrieve <id>`. Record each lookup.

## Concept and voice

VICTORIAN NECROPOLIS. Playful-spooky voice in headings and story text. Sober numbers: every
number is exact and comes from the data. Nothing is hard-coded.

## Skills

- `/awwwards` for the visual design. Write a concept card into `dashboard/DESIGN.md` (replace the
  previous one). Single clock, reduced-motion path, 390px phone layout, WCAG AA for all text.
- `/anatomy` for the Act III machine. Restyle the existing machine in `dashboard/src/machine/` to
  this palette rather than rebuilding it. Keep its audit passing (`node build.mjs --audit` with zero
  problems; if the build script is elsewhere, find it and report where).

## 1. Design system (define as CSS variables on `:root` in `src/styles.css`; use nothing else)

Colors:
- `--ink: #0E0C0B` (background)
- `--soot: #1A1714` (cards)
- `--bone: #E8DFC9` (text, headstones)
- `--ash: #8C8273` (secondary text, ledger lines)
- `--oxblood: #7A1F1F` (DEATH only: killers, failures, seals). Fills, seals and bars only, never
  body text.
- `--verdigris: #4F7A6A` (LIFE only: revived, passing tests)
- `--brass: #B08D57` (links, highlights, spell glow)

Red means death, green means life, everywhere. All text meets WCAG AA. Check every text/background
pair and record the contrast ratios in the report. Where a pair fails AA, change the text colour to a
token that passes, and say so in the report.

Type:
- Fraktur for headlines and big numbers only: `UnifrakturMaguntia` (Google Fonts).
- `EB Garamond` for all reading text.
- `JetBrains Mono` for code, versions and test counts.
- Define a type scale and a spacing scale as variables and use only them.

Motifs:
- Engraved-stone headstones with chiselled text.
- Ruled ledger lines for data.
- Wax-seal badges per tier: revived = verdigris seal; tests modernized = quill seal; restored to
  era = brass seal; failed/blocked = oxblood seal.
- Subtle paper grain on panels (SVG noise, low opacity, no layout cost).

Reusable components, built first in `src/components/`:
`Headstone`, `WaxSeal`, `LedgerTable`, `DeathCertificate`, `ResurrectionRecord`, `SpellCard`,
`StatNumber`, `ActHeader`.

## 2. Data

Add to the import (`scripts/import-data.mjs`, deterministic, single script):

a) A `killer` for every broken package, derived from the first error and the rules applied. Killer
   categories: `pkg_resources`, `distutils`, `imp`, `collections ABCs`, `configparser / versioneer.py`,
   `PEP 594 module`, `undeclared dependency`, `third-party change`, `test-expectation drift`,
   `toolchain`, `unknown`. Each killer also carries the Python or setuptools release that removed the
   thing it depends on (for example `distutils` -> Python 3.12; `imp` -> 3.12; `pkg_resources` ->
   setuptools 82; collections ABCs -> 3.10; PEP 594 modules -> 3.13). Write the mapping table in the
   report with evidence (the error pattern that matched). Recompute causes over ALL broken packages
   (the funnel's `broke on 3.13` set). Report the killer counts and the brought-back count per killer.
   Unclassified rows go to `unknown`, and their count is reported.

b) Spells. Every rule gets a spell name, shown with its technical id in mono beneath:
   - r012 "The Unbinding of versioneer"
   - r011 "The pkg_resources Rite"
   - r010 "Summoning the Forgotten Dependency"
   - r005 "The ABC Translocation"
   - r006 "The PEP 594 Exhumation"
   - r009 "The distutils Rebirth"
   - r001 "The imp Exorcism"
   - r002 "The Open-U Unsealing"
   - r003 "The Version Consecration"
   - r004 "The Author's 2to3"
   - r007 "The flask.ext Severance"
   - t001 "The Modernizing Quill"
   Count "souls returned" per spell (packages brought back where that rule applied). A package with
   several rules counts once for each rule; the report states that.

c) For packages not saved, a plain-English refusal reason, derived from the recorded verdict: map each
   failed or blocked reason to a sentence. Example: "its tests expect Python 3.8's exact error text;
   we don't rewrite tests." Keep the mapping table in the report.

d) The map layout is Phase 2. Do not build it now.

## 3. Landing `/` (five-act scroll story)

Keep the palette and components above. Every number is from the import.

- HERO: "Python 3.13 buried thousands of packages. We dug up <N>." A headstone cracks open on scroll;
  N counts up. The count-up runs once and respects reduced motion (the final value is shown).
- ACT I, THE MASSACRE: release timeline 3.10 -> 3.11 -> 3.12 -> 3.13 (+ setuptools 82). Each release
  drops its weapon (collections ABCs, imp, distutils, asyncore, configparser aliases, PEP 594 modules,
  pkg_resources) with a casualty tally from the data.
- ACT II, THE AUTOPSY: a coroner's ledger of causes of death. Engraved oxblood bars with counts, plus
  the brought-back count per cause in verdigris. Playful labels ("Death by pkg_resources"), exact
  numbers.
- ACT III, THE RITUAL: the machine restyled. Find -> worked in its era on 3.8 -> fix with a spell ->
  prove with its own tests on 3.13. Live readout from real funnel numbers. Then THE GRIMOIRE: a
  SpellCard for every rule (spell name, what it fixes in one line, souls returned, link to its Kiro
  spec on GitHub). The Kiro wards (hooks) and steering files as cards, e.g. "Ward: blocked Kiro's own
  attempt to edit a package's test."
- ACT IV, THE RESURRECTIONS: three stories, each a DeathCertificate followed by a ResurrectionRecord:
  versioneer.py (the brought-back count from one stale file; use the count from the import), ezodf
  (0 -> 730), Flask-Seeder (0 -> 85). The ezodf and Flask-Seeder numbers must match the import; if they
  do not, show the import's number and say so in the report.
- ACT V, THE OATH: "We never weaken a test." Tiers explained as wax seals, then "The ones we couldn't
  save": the honest breakdown of refusals with counts.
- Footer: GitHub repo and devlog links.

## 4. Other pages (Phase 1 restyle only, no new features)

- `/pkg/:name`: DEATH CERTIFICATE (name, version, last known alive Python 3.8 and release year, killed
  by in plain English plus the release responsible, era test results as a ledger, oxblood seal), then
  RESURRECTION RECORD (spell name, rule id, Kiro spec link, the diff styled as an "amendment", tests
  before -> after, tier wax seal). If tests were modernized, show the test diff and "byte-identical
  re-application: pass" only when the data records that. Otherwise an honest NOT SAVED note instead of
  the record. Raw run IDs go behind a "Coroner's notes" toggle.
- `/score` THE REGISTER: the funnel as a narrowing engraved shape; tiers as seals.
- `/versioneer` THE CRYPT: sorted by tests recovered, with a summary line using the count from the import.
- `/kiro` THE GRIMOIRE: full spec list. r001-r005 labelled "written after implementation, tasks are
  audit findings" (show the findings count, not 0/N). r008 "superseded by The Modernizing Quill".
- Causes section is visible in Phase 1, using the recomputed killers.

## 5. Motion

Restrained: scroll-triggered reveals, the headstone crack, counting numbers. No endless loops. One
clock. `prefers-reduced-motion`: final states, no animation.

## Recording rules

Every page at 1920x1080. Text 20px and above. Nothing important within 60px of the edges.

## Verification (record results in the report)

1. `npm run build`, zero TypeScript errors. `find dist -type f | wc -l`, under 20,000.
2. `node scripts/import-data.mjs` run twice, identical output (hash the output tree both times).
3. Contrast: every text/background pair checked, ratios recorded.
4. Production preview: `npx vite preview --host 127.0.0.1 --port 4173 --strictPort`. Screenshot at
   1920x1080 into `dashboard/screenshots/necro-phase1-*.png`: `/`, `/score`, `/pkg/ezodf`,
   `/pkg/Flask-Seeder`, `/versioneer`, `/kiro`. Zero console errors. Stop the preview after.
5. Lighthouse performance 85 or higher on `/` (`npx lighthouse@12`); record the performance and
   accessibility scores.
6. Confirm the numbers on each screenshot against the import output. List every number checked.

## Commit and push

- `git add dashboard/` (node_modules and dist are gitignored; the brief and report are committed).
- Commit message: "necropolis phase 1: design system, components, five-act landing, killers and spells, restyled pages"
- `git push origin dashboard`. Never `main`.

## Report

Write `dashboard/NECROPOLIS-PHASE1-REPORT.md` with the judgment calls, the killer mapping and evidence,
the refusal-reason mapping, counts, contrast ratios, verification results, and anything missing or
blocked. Then send the lead a one-paragraph summary with the report path:

`hc send t76 "<summary and report path>"`
