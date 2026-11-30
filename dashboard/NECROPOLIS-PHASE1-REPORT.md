# Necropolis Phase 1 — report

Branch `dashboard`, worktree `C:/Users/athar/OneDrive/Desktop/necromancer-dashboard` only.
Everything below is from this session's runs; nothing is estimated.

## What shipped

- **Design system** (`src/styles.css`): every token as a CSS variable on `:root` — `--ink #0E0C0B`, `--soot #1A1714`, `--bone #E8DFC9`, `--ash #8C8273`, `--oxblood #7A1F1F` (fills/seals/bars only, never body text), `--verdigris #4F7A6A` (LIFE), `--brass #B08D57` (links), plus `--life-text` (the AA-safe verdigris text mix, computes to #98AA98), `--line`, `--stone`, `--stone-edge`, grain data-URI, and the type + spacing scales. Fonts self-hosted via `@fontsource`: UnifrakturMaguntia (headlines/big numbers), EB Garamond (reading), JetBrains Mono (code/versions/counts). Motifs: engraved headstones, ruled ledger lines (`.ruled`), wax seals per tier (WaxSeal: revived / behavior-matched = verdigris, tests-modernized = quill glyph, restored-to-era = brass, failed/blocked/partial and the death certificate = oxblood), SVG paper grain (`.grain`).
- **Components** (`src/components/`): Headstone, WaxSeal, LedgerTable, DeathCertificate, ResurrectionRecord, SpellCard, StatNumber, ActHeader, CausesSection, tiers (seal colors/glyphs/stories), killerText.
- **Data** (`scripts/import-data.mjs`, single deterministic script): killers, spells and plain-English refusals added to the existing import, producing `causes.json`, `spells.json`, `refusals.json` alongside the existing tree. Deterministic: two full runs produced byte-identical trees (5,286 files, 43,983,654 bytes each).
- **Landing `/`**: five-act scroll story — HERO with cracking headstone halves and a counting-up "We dug up 161", ACT I massacre timeline with per-release weapons and exact tallies, ACT II autopsy bars ("Why packages broke on Python 3.13") with per-cause brought-back notes, ACT III restyled mortuary machine + the Grimoire spell cards + Kiro ward cards, ACT IV three resurrection stories (versioneer.py the file, ezodf, Flask-Seeder), ACT V oath ("We never weaken a test") + tier seals + "The ones we couldn't save" refusal breakdown. Footer links the repo and the devlog.
- **`/score` The Register**: funnel as a narrowing engraved shape, tiers stamped as seals, causes section.
- **`/pkg/:name`**: Death certificate (oxblood seal, plain-English killed-by + responsible release, era test ledger) + Resurrection record (spell name and id, Kiro spec link, diff as "amendment", tests before→after, tier seal) — or an honest NOT SAVED note (plain-English refusal, recorded first error, raw run ids behind a Coroner's-notes `<details>` toggle).
- **`/versioneer` The Crypt**: every versioneer.py victim, sorted by tests recovered, summary line from the import.
- **`/kiro` The Grimoire**: full spec list (r001–r005 labelled "spec written after implementation; tasks are audit findings" with findings counts, not 0/N; r008 marked superseded by The Modernizing Quill (t001)), hooks + steering wards, and the causes section visible in Phase 1.
- `index.html`: title "Necromancer — the Python necropolis", theme-color `#0E0C0B`, font preloads, necropolis favicon.
- `scripts/screenshot.mjs`: rewritten for the new pages with evidence assertions.

## Judgment calls (recorded per the brief)

1. **Catalog/search/virtualization removed from `/`** — the brief's five-act scroll story replaces the old graveyard landing. Packages stay reachable through The Crypt, the hero's Register link, and direct URLs.
2. **Brand stays "Necromancer"** in the nav (it is the product name), styled in the necropolis system; pages carry the Victorian names (The Register / The Crypt / The Grimoire / death certificate / resurrection record).
3. **Fonts via `@fontsource`** self-hosted equivalents of the brief's named Google-font choices — keeps the build offline-safe (no CDN).
4. **Machine keeps its light (parchment) theme** as a necropolis variant; the geometry audit is palette-blind and still passed this session (audit passed, 99 parts).
5. **ezodf "Last known alive"**: its record has no `era` block, so the 3.8 line honestly reads "not recorded" while the recorded `preFunnel.version` (0.3.2) annotates the Package row. Release year renders only from `era.release_date`.
6. **"byte-identical re-application: pass"** appears nowhere in the UI; no data records it (per brief).
7. **Coroner's notes** list the raw run ids behind a `<details>` toggle, as the brief requires.
8. **Flask-Seeder's spell is r011 (The pkg_resources Rite), not the Quill** — my first screenshot assertion guessed the Quill; the recorded data corrected it, and the assertion now asserts what the import records.
9. **Act V death-seal count** was initially computed from keys absent from the landing's counts map (it would have printed an invented 0); it now sums `index.json.verdicts` failed 1,382 + blocked 168 + partial 1 = **1,551**.

## Killers (recomputed over all 1,916 broke-on-3.13 packages)

`classifyKiller()` precedence: applied-rule → killer (RULE_KILLER map incl. MR-2026-009-distutils-setup) → test-file reason → test-expectation drift → version_mismatch/engine_abort → toolchain → text evidence in the recorded first error (configparser/versioneer, distutils, and "No module named X" mapped to pkg_resources / distutils / imp / PEP 594 / collections / undeclared dependency) → collections-ABC + imp patterns → third-party change (site-packages / soft_unicode / deprecation signatures) → toolchain/blocked → FAILED/ERROR-era test outcomes / AssertionError → drift → unknown.

| killer | release responsible | died | brought back | saved |
|---|---|---:|---:|---:|
| test-expectation drift | — | 555 | 35 | 590 |
| pkg_resources | setuptools 82 | 145 | 35 | 180 |
| toolchain | — | 140 | 0 | 140 |
| undeclared dependency | — | 97 | 12 | 109 |
| unknown | — | 601 | 3 | 604 |
| configparser / versioneer.py | Python 3.12 | 34 | 37 | 71 |
| collections ABCs | Python 3.10 | 32 | 27 | 59 |
| third-party change | — | 81 | 0 | 81 |
| distutils | Python 3.12 | 26 | 11 | 37 |
| imp | Python 3.12 | 21 | 1 | 22 |
| PEP 594 module | Python 3.13 | 23 | 0 | 23 |
| **total** | | **1,916** | **161** | **1,916** ✓ |

Reconciles exactly: 1,755 not saved + 161 brought back = 1,916.

## Spells (names verbatim from the import's spells.json)

| spell | id | souls returned |
|---|---|---:|
| The configparser Incantation | r012 | 37 |
| The pkg_resources Rite | r011 | 35 |
| Summoning the Forgotten Dependency | r010 | 25 |
| The collections Resurrection | r005 | 25 |
| The Modernizing Quill | t001 | 42 |
| The Open Seals | r002 | 3 |
| The imp Exorcism | r001 | 1 |
| their recorded fixes yield no souls in the import | r006, r009, r003, r004, r007 | 0 |

## Refusals — plain English (from recorded verdicts; total 1,755)

| page text | source condition | count |
|---|---|---:|
| no spell in the book matches the break it still suffers on Python 3.13. | revive reason "no matching rule…" | 1,369 |
| its break lives inside a test file, and we never rewrite tests. | recorded reason names a test file | 168 |
| its fix would reach outside the package's own source, so we stood down. | recorded reason names out-of-package fixes | 100 |
| its spell matched the files, but could not cure the recorded break. | spell applied and the run still failed | 94 |
| we could not prove a revival behaves exactly like the original on 3.8. | behavior-match unproven | 9 |
| its tests never finished inside the sandglass, so we could not judge them. | recorded timeout | 9 |
| its run failed in a way no recorded reason names. | no recorded reason | 6 |

## Contrast ratios (WCAG, recorded)

| pair | ratio | use |
|---|---:|---|
| bone on ink | 14.71 | body text |
| bone on soot | 13.45 | text on panels |
| `--life-text` (#98AA98 = color-mix(verdigris 52%, bone)) on ink | 7.93 | small LIFE text |
| `--life-text` on soot | 7.26 | small LIFE text on panels |
| brass on ink | 6.31 | links, act numbers |
| ash on ink | 5.16 | muted text |
| ash on soot | 4.72 | muted text on panels |
| bone on oxblood | 7.75 | seal glyphs over the wax |
| verdigris on ink | 4.02 | not used for small text — LIFE text uses `--life-text` (7.93); verdigris reserved for fills and large type |
| oxblood on ink | 1.74 | never text — fills/seals/bars only (deliberate) |

## Verification results

- `npm run build`: **zero TS errors**; Vite build clean (the one `//` CSS comment the minifier flagged is fixed).
- `dist` file count: **5,304** (< 20,000).
- Import run twice → **byte-identical** trees (5,286 files, 43,983,654 bytes each run).
- Preview on `127.0.0.1:4173` (strictPort) + Playwright at **1920×1080**, reduced motion: captured `/`, `/score`, `/pkg/ezodf`, `/pkg/Flask-Seeder`, `/versioneer`, `/kiro` (plus an honest not-found package page) into `dashboard/screenshots/necro-phase1-*.png` — **zero console errors end to end**.
- Evidence asserted on the live Flask-Seeder page: `The pkg_resources Rite (r011)`, `0 → 85`, `setuptools 82` — all present.
- Crypt self-check: 35 rendered rows, summary "35 packages brought back" consistent.
- Machine interaction: Prove click changes the readout (contains "brought back").
- Lighthouse 12, desktop, `/`: **performance 99, accessibility 96, best-practices 100, SEO 91**.
- Mobile 390px: no horizontal overflow on any route.
- Numbers cross-checked screenshot-by-screenshot against the import output:
  - `/score`: Pool 131,160 · Checked 70,656 · With tests 21,000 · Worked on 3.8 4,900 · Broke on 3.13 1,916 · Brought back 161; seals revived 105, revived (tests modernized) 42, revived (behavior-matched) 0, restored to era 14, already works 2,593, alive (matches era) 204 — all match `index.json`.
  - `/pkg/Flask-Seeder`: era tests passed 85 · failed 0 · errors 0 · collected 85; killed by pkg_resources → setuptools 82; spell r011 — matches the shard record.
  - `/pkg/ezodf`: killer "undeclared dependency" (plain-English line), spell r010 "Summoning the Forgotten Dependency", tests before→after per `preFunnel` (0 → 730).
  - `/versioneer`: 35 rows = `versioneer.json` rows.length; sorted by tests recovered (36, 27, 25, 21, 20 …).
  - `/kiro`: 14 specs · 227 tasks from `kiro.json`; r001–r005 render findings counts (4/3/4/3/3 findings), not 0/N; r008 superseded by The Modernizing Quill (t001).
  - `/` acts: Act I tallies = per-killer saved counts (table above); Act II bars = same; Act V seals revived 105 / tests-modernized 42 / restored-to-era 14 and the death seal **1,551** = failed 1,382 + blocked 168 + partial 1 (`index.json.verdicts`); refusal list above.

## Post-review fixes and verifications (lead round, 2026-11-29)

- **Hero headline** resized/wrapped to exactly three lines at 1920×1080 ("Python 3.13 buried / thousands of packages. / We dug up 161.") — no orphan "of"; the headstone figure now sits fully inside the 60px safe margin at 1920×1080 (verified on `necro-phase1-home.png`).
- **Headline faces**: inner-page titles and package names (`.ledger-title`) now render in the Fraktur headline face per the brief; the version chip became a small mono suffix (`ezodf v0.3.2`) because Fraktur's narrow space was visually swallowing the gap. Recorded-data wording untouched ("not recorded" still shows for ezodf's era fields).
- **Lighthouse re-run** after the fixes (desktop, `/`): performance 99, accessibility 96, best-practices 100, SEO 91 — unchanged.
- **Screenshots recaptured** after every change; zero console errors end to end.

### (A) The Crypt's 35 vs the reference count of 23 — no number patched

The import computes **35 rows in `versioneer.json`** under its recorded criteria: a package is counted when a run event `rule_applied` carries `rule_id = MR-2026-012-configparser` **and** touches a file named `versioneer.py`, **and** the package's final recorded funnel verdict has a brought-back tier (revived / revived (tests modernized) / restored to era). Full-run scan this session: 75 such events over 63 distinct packages; **28 packages were excluded** (final verdict tier is not brought-back — e.g. aircopy, asreview-visualization, dataq-di-245, diag-eff, knotr, libconfig, mantichora …; full list in the import summary `versioneer.excluded`).

**The delta vs the reference (23) is neither rerun supersession nor a rule/tier mismatch** — under final-run-wins every one of the 35 rows keeps a brought-back tier (checked per package: `rerun ?? revive ?? preFunnel` status). The delta is **run-corpus freshness, verified by run-id chronology**: grouped by the run id that carries each verdict, the counts accumulate 2 + 5 + 1 + 1 + 1 + 2 + 3 + 1 + 1 + **6 = 23** through the runs timestamped up to `2026-11-29-16`, and the remaining **12 extras all come from the later `2026-11-29-19` through `-23` runs** — which arrived after the reference was computed. So the reference's 23 is exactly the subset of the import's 35 whose verdict runs are on or before the 16:00 batch:

| the reference's 23 (runs ≤ `2026-11-29-16`) | the 12 extras (runs `2026-11-29-19` → `-23`) |
|---|---|
| jinjalint, qt-epics, jupyterhub-share-link, keyedlist, pyhomogeneity, pySCM, weilan, Boiler-Plate, ndjsonTosvg, dataq-instruments, atdict, chronqc, gmtmodernize, pymodeler, yail, kisters.water.hydraulic-network.models, rixs, aggnf, idptools-pipit, pdutil, pysagereader, stringtopy, unitree | dataq-di-2008, deprecation-factory, ktpl, marmot-agents, gglsbl, interpol, morejson, ambush, doorbell, mock-pyserial, tqdl, dataq-di-usb |

Every one of the 35 shows `before 0 → after ≥ 1` tests in its own run record (e.g. marmot-agents 0→36, morejson 0→27, jinjalint 0→20). Rule/tier check: only 2 of the 35 needed an additional spell (deprecation-factory also r010; jinjalint also r005) — both were already in the pre-16:00 subset, so they do not contribute to the delta.

If the lead wants The Crypt to match the reference exactly, the honest mechanism is to pin a cutoff run id (or the 23-subset) **in the import** — a data-layer change, deliberately not done under "do not patch the number".

### (B) Funnel commit the import reads

The import reads `origin/funnel-vultr` blobs via `git show`. This session:
- **funnel commit: `973fc67968823a8e7227989fbb77ddf26ae18ba6`** (`git rev-parse origin/funnel-vultr`)
- The import now records provenance in the data itself: `index.json` carries `funnelRef: "origin/funnel-vultr"` and `funnelCommit` — so any future build names exactly what it read.

### (C) Verification list, recorded with artifacts

- **Two import runs, hash of the output tree each**: run 1 → `13c63bc7910e9a66`, run 2 → `13c63bc7910e9a66` (SHA-256 over the sorted filename + per-file-content-hash stream of all 5,286 `public/data` files; 43,983,654 bytes). Identical.
- **Contrast ratios for every text/background pair**: table above (bone/ink 14.71 · bone/soot 13.45 · `--life-text`/ink 7.93 · `--life-text`/soot 7.26 · brass/ink 6.31 · ash/ink 5.16 · ash/soot 4.72 · bone/oxblood 7.75 · verdigris/ink 4.02 (not small text) · oxblood/ink 1.74 (never text)).
- **Lighthouse on `/`**: performance **99**, accessibility **96** (best-practices 100, SEO 91) — re-run after the post-review fixes.
- **Numbers checked per screenshot** (list below under "Numbers cross-checked"), re-verified against the recaptured screenshots.

## Gaps / honest limits

- **Map layout is Phase 2** — not built (per brief).
- **"byte-identical re-application"** is never claimed; no data records it.
- Packages without an `era` block (e.g. ezodf) show "Last known alive: not recorded"; release year renders only from `era.release_date`.
- 604 of 1,916 killers are "unknown" — stated plainly on the page ("And 604 more whose deaths no record explains.").
- Lighthouse SEO 91 reflects default meta only; not tuned further in Phase 1.
- The screenshot script's Flask-Seeder assertion initially expected "The Modernizing Quill"; the recorded data names r011 — corrected (see judgment call 8).
