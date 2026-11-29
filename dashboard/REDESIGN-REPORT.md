# Dashboard redesign report

## Source and decisions

- Fetched `origin/funnel-vultr` at `e0beb550d30356a69be85f692aec797e62b0e8e7`. The fetch advanced the ref from `417bac46`. The brief's 15,000-era-row and 23-Versioneer-package snapshot predates the new batch. Imported counts are authoritative for the displayed snapshot.
- Used the existing Vite, React, Router and TanStack installation. The checked-in app resolves React 19, although the brief says 18. `npm ci` passed. TanStack React Virtual remains pinned to 3.13.12, published 2025-06-27 at 12:47:07 UTC according to `npm view`.
- The repair-line design exchanges the fixed frame for a responsive document. The graveyard browses recorded revival and failure tiers. The full 60,629-name search loads on interaction and ranks case-insensitive prefixes first. The window virtualizer groups stones into rows and lets the document scroll.
- The brief lists four required examples and asks for six cards total. Added atdict and yail because they show the same repair with independently recorded 13- and 11-test suites, alongside jinjalint's 20-test suite. The six imported passing counts are ezodf 0 → 730, Flask-Seeder 0 → 85, phonetics 1 → 19, jinjalint 0 → 20, atdict 0 → 13 and yail 0 → 11.
- Both pre-funnel packages have their run histories linked. Latest run IDs `2026-11-27-055104-ezodf` and `2026-11-27-060350-phonetics` supply their displayed verdicts. Python 3.8 figures are absent for these trial runs. The machine presents the broader result and the original funnel-style stages, while the score identifies the two pre-funnel additions in the stage provenance.
- The funnel bars use cube-root scaling and a minimum visual width to keep narrow stages distinct. Counts are printed beside every bar. Already-working and era-matched packages are listed with their counts.
- The import copies recorded event diffs and copies standalone modernizer diffs where the fetched ref actually has them. This ref contains 208 standalone modernizer diffs. For a run without either kind, the package page shows “no recorded diff for this run”. A missing statistic renders as a dash.
- Rule link lookup checks the exact mapped slug in the local main spec tree. No observed rule lacked a spec. Some r010 test-dependency events have no title, so their chip uses “Install missing test dependency”. The phonetics chip links the test modernizer spec.
- Kiro has 14 specs, 227 task checklist entries, three hook files and five steering files. The r001–r005 checklist entries are labelled as audit findings and r008 is marked superseded. DEVLOG lines 5–6 provide the hook context.
- Causes are pending as requested. The 576-package main snapshot is omitted. Grouping the imported broken rows by their first error would be cheap, but it would not reproduce the full cause analysis, which also used rule-match evidence. No cause taxonomy was recomputed.

## Imported evidence

| Metric | Count |
| --- | ---: |
| Pool | 131,160 |
| Checked | 60,627 |
| With tests | 18,000 |
| Worked on 3.8 | 4,228 |
| Engine runs with a result, including two pre-funnel latest runs | 3,889 |
| Broke on 3.13 | 1,637 |
| Brought back | 123 |
| Revived | 81 |
| Revived with tests modernized | 31 |
| Restored to era | 11 |
| Already worked | 2,252 |
| Alive, matches era | 178 |
| Failed | 1,196 |
| Blocked | 139 |
| Partial | 1 |

Discovery has 12,988 sdist, 5,012 repo, 42,368 none and 259 skipped rows. The new ref has 18,000 era rows and 4,013 revive rows (2,245 already works, 1,367 failed, 151 version mismatch, 139 blocked, 103 revived, 7 abort, 1 partial). The 312 rerun rows remain at 253 failed, 30 blocked, 22 revived and 7 already works. On retry logs the importer follows report.py's unresolved rule and keeps transient rows out of the result counts. Discovery has 2,173 transient events and 592 unresolved names. Era has 16 events and zero unresolved. Revive has 37,736 events and 215 unresolved. Behavior has zero transient rows.

Versioneer matching counts rule-applied events whose file basename is exactly `versioneer.py` and applies the package's final tier after rerun supersession. The newer ref yields 60 events, 49 packages and 27 brought back. All 23 named in the brief remain in the set and preserve their counts. The additions are dataq-di-2008 (0 → 1), deprecation-factory (0 → 25), ktpl (0 → 3) and marmot-agents (0 → 36).

The 22 Versioneer packages outside the brought-back set are asreview-visualization, dataq-di-245, diag-eff, knotr, mantichora, matrix-decomposition, mciutil, metanetx-post, metawrap, mixpanel-jql, mosydbschema, mullet, openscm-twolayermodel, pandas-compat, pyGeoPressure, pyHMSA-matlab, satnogsdecoders, skfdiff, stationarizer, tag, Theano-PyMC and vittles.

## Guidance and machine

- Used `npx modern-web-guidance@latest search "reduced motion animations"` and retrieved `motion`. The final states are static under reduced motion and the animated states use compositor properties.
- Searched `responsive data table` and retrieved `responsive-table`. Kiro keeps semantic headers in the wide layout and stacks by available table width.
- Searched `lazy load content` and retrieved `defer-rendering-heavy-content`. The graveyard uses explicit window virtualization and proximity loading. Applying content containment to measured rows would interfere with virtual offsets.
- The machine uses the Anatomy React renderer and reduced-motion hook. Its fabricated mounting bed carries an intake hopper, era test cabinet, press and verification console. Choosing a station illuminates it and updates the visible evidence. The light variant changes the figure and its control surface. Both show the same evidence. GSAP animates station selection on demand.
- `node dashboard/src/machine/build.mjs --audit` passed. It reported 99 solids and items, 458 overlaps and 458 resolved order rules. Clearance, clearance apart, terminals, loose ends, screen folds, support, depth order, through in mid-flight, self-overlap, wobble, saddles, stand-in coverage and crowding all reported zero.

## Verification

1. `npm run build` passed with zero TypeScript errors. `ls -R dist | wc -l` returned 17,689 lines. The import emitted 4,624 files and 37,967,421 bytes across 64 package shards, including only run artifacts linked from package records.
2. Two runs of `node scripts/import-data.mjs --ref origin/funnel-vultr` produced identical JSON summaries and identical paths and SHA-256 hashes for all 4,624 files. The optimized importer batches Git show reads, falls back to individual reads for incompatible log boundaries, and scans all run directories for the Versioneer rule. A separate sweep of the 283 additional directories found no matching events outside the linked runs in this snapshot.
3. Production Vite preview on 127.0.0.1:4173 served all screenshots. The browser reported zero console and page errors. All six routes passed a 390px horizontal overflow check. The search check exercised case-insensitive prefix ordering and virtual row rendering. Preview was stopped after screenshots.
4. Flask-Seeder rendered the 3.8 era run, 3.13 before and 3.13 after columns. In passed/failed/errors/collected order they showed 85/0/0/85, 0/0/13/13 and 85/0/0/85. The story names the missing import and links the recorded r011 rule title. The browser also confirmed ezodf showed 0 to 730.
5. The Versioneer route rendered 27 rows and the matching heading. The 23 baseline names and four new names are accounted for above.
6. Lighthouse 12.8.2 mobile simulation on production preview measured performance 97, accessibility 100, LCP 2.3 s and CLS 0. The first measurement was performance 79 and CLS 0.354. Preloading the two critical local fonts, preventing late font swapping and stabilizing the phone navigation height removed that shift. Naming the results region with an explicit ARIA role fixed the accessibility audit finding.

The Anatomy line inspection returned `line ends: 0 of 0 ends on 0 lines float` and `console: clean`. The model is made of closed solid edges. The 4x captured surfaces in both themes and the final desktop frames were inspected after widening the camera angle and fixing arrow glyph encoding. Self-review scores are design 8, usability 8, creativity 8 and content 9. The score reflects the machine interaction, consistent hierarchy, responsive checks and package-level provenance.

### Screenshots

- `screenshots/redesign-home.png`
- `screenshots/redesign-scoreboard.png`
- `screenshots/redesign-ezodf.png`
- `screenshots/redesign-flask-seeder.png`
- `screenshots/redesign-versioneer.png`
- `screenshots/redesign-kiro.png`
- `screenshots/redesign-machine-dark-4x.png`
- `screenshots/redesign-machine-light-4x.png`

### Upstream report comparison

Ran the fetched ref's `probe/funnel/report.py` in an isolated directory under dashboard/node_modules with the matching source files, result rows, run events and behavior recordings. Its combined view returned pool 131,160, checked 60,627, with tests 18,000, era rows 18,000, worked 4,228, engine 3,887, broke 1,635 and brought back 121 (80 revived, 30 tests modernized, 11 restored). The dashboard adds the two required pre-funnel packages, so engine and broke each increase by two, revived by one and tests modernized by one. All other verdict counts agree. The report also had 151 version mismatches and seven engine aborts without verdicts, and its separate behavior tally showed zero brought back and 115 alive (behavior verified).
