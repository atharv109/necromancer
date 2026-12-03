# Final QA audit

https://site-25d.necromancer-dashboard.pages.dev

2026-12-03T21:42:44.632Z

## Deployed recheck at 76ca0cb5

The deployed HTML loaded `index-Ciq3e17S.js`. The rendered scan found no banned wording. All 13 narrator answers matched after checking the new provenance. The home skip link resolved, the unknown route returned HTTP 404 with a themed panel, and all sampled phone targets measured at least 44 × 44 px. The ezodf evidence URL returned HTTP 200.

### Remaining failures and verification gaps

| Item | Evidence and cause | Proposed fix |
| --- | --- | --- |
| Register hero contrast | At 1440 × 900, the pixel probe measured 2.92:1 for the large total, 4.26:1 for the Python version, and 4.01:1 for the sentence punctuation. The light inner plaque reduces contrast behind the labels. | Darken the plaque behind the text while preserving the carved frame. Retest at desktop and phone widths. |
| Home LCP | The deployed mobile run measured 3.6 s against the 3 s target, with 1,820 ms total blocking time. This run does not isolate the blocking task. | Profile the gate's render delay on the current build, then defer the highest-cost work that the initial gate does not need. |
| Native iPhone swipe | The iPhone 13 Playwright profile used stepped programmatic scrolling. Native touch behavior was unavailable in this environment. | Run the swipe-to-footer acceptance test on a physical iPhone. |
| QA checker provenance | The raw runner flagged answer 12 and three appearances of the token `28610`. It used the older local import to audit the deployed importer hash. Answer 12 matched exactly after substituting the deployed provenance from `/data/index.json`. | Use the audited origin's data import as the reference for numbers and provenance. |

The pixel audit sampled 151 selectors across six deployed routes. All three failures were on the Register hero.

## Numbers — PASS after provenance verification

- 280 ← index.json stages[Brought back].count = 280. Seen in: / “TEST RESULTS IN THE LEDGER · 280 RAISED · BUILT WITH KIRO” | / “280” | Narrator answer 1 “It finds Python packages that worked in an older Python era and still carry their own test suite, then fixes their source (only a fixed” | Narrator answer 6 “Why only 280? Isn’t that ~8%?” | Narrator answer 6 “The funnel: 131,160 packages pooled → 129,874 checked → 38,631 ship tests at all → 8,888 worked on Python 3.8 → 3,438 of those break on” | Narrator answer 9 “The verdicts partition the 3,438 packages that broke on Python 3.13. 280 were brought back — 181 plainly revived, 78 with their tests m” | Narrator answer 12 “Each stage narrows the pool: of 131,160 packages, 129,874 were checked, 38,631 ship tests at all (most don’t), 8,888 ran in the 3.8 era” | /ledger “280” | /ledger “280” | /ledger “Brought back (280)” | /ledger “280 entries” | /score “280”
- 181 ← index.json broughtBack.revived = 181. Seen in: / “181 REVIVED” | Narrator answer 2 “Its original tests failed on Python 3.13, spells fixed the package’s source only, and the same tests pass again on Python 3.13. 181 pac” | Narrator answer 5 “Here is exactly what the run records show — no more. Of 78 modernized packages, 78 carry the verifier clause: “a verifier re-applied th” | Narrator answer 9 “The verdicts partition the 3,438 packages that broke on Python 3.13. 280 were brought back — 181 plainly revived, 78 with their tests m” | /ledger “181” | /ledger “revived (181)” | /score “181” | /score “revived (181)”
- 78 ← index.json broughtBack["revived (tests modernized)"] = 78. Seen in: / “78 REVIVED WITH TESTS MODERNIZED” | Narrator answer 3 “Its tests failed only because they were written in old Python idiom (for example assertEquals). A short, fixed list of old-idiom rewrit” | Narrator answer 5 “Here is exactly what the run records show — no more. Of 78 modernized packages, 78 carry the verifier clause: “a verifier re-applied th” | Narrator answer 9 “The verdicts partition the 3,438 packages that broke on Python 3.13. 280 were brought back — 181 plainly revived, 78 with their tests m” | /ledger “78” | /ledger “revived (tests modernized) (78)” | /kiro “35 tasks · 78 raised” | /score “78” | /score “revived (tests modernized) (78)”
- 21 ← index.json broughtBack["restored to era"] = 21. Seen in: / “21 RESTORED TO HOW THEY RAN IN THEIR ERA” | Narrator answer 4 “Some packages had a few failing tests even back in their own era. After the fix, they fail exactly the same tests on Python 3.13 that t” | Narrator answer 5 “Here is exactly what the run records show — no more. Of 78 modernized packages, 78 carry the verifier clause: “a verifier re-applied th” | Narrator answer 9 “The verdicts partition the 3,438 packages that broke on Python 3.13. 280 were brought back — 181 plainly revived, 78 with their tests m” | /ledger “21” | /ledger “restored to era (21)” | /versioneer “0 → 21” | /score “21” | /score “restored to era (21)”
- 3,438 ← index.json stages[Broke on 3.13].count = 3438. Seen in: Narrator answer 6 “The funnel: 131,160 packages pooled → 129,874 checked → 38,631 ship tests at all → 8,888 worked on Python 3.8 → 3,438 of those break on” | Narrator answer 9 “The verdicts partition the 3,438 packages that broke on Python 3.13. 280 were brought back — 181 plainly revived, 78 with their tests m” | Narrator answer 12 “Each stage narrows the pool: of 131,160 packages, 129,874 were checked, 38,631 ship tests at all (most don’t), 8,888 ran in the 3.8 era” | /ledger “Of 3,438 that broke on Python 3.13.” | /ledger “3,438” | /ledger “3,438 broke on Python 3.13.” | /score “Of 3,438 that broke on Python 3.13.” | /score “3,438” | /score “3,438 broke on Python 3.13.”
- 355 ← index.json alive["alive (matches era)"] = 355. Seen in: Narrator answer 9 “The verdicts partition the 3,438 packages that broke on Python 3.13. 280 were brought back — 181 plainly revived, 78 with their tests m” | /ledger “355” | /ledger “alive (matches era) (355)” | /score “355” | /score “alive (matches era) (355)”
- 61 ← versioneer.json rows.length = 61. Seen in: / “61 in versioneer.py, 2 in other files” | / “One stale versioneer.py file broke 61 packages.” | Narrator answer 8 “12 closed rules, each rule has a written spec in .kiro/specs. The heavy lifters: the versioneer spell — one stale versioneer.py file br” | /versioneer “One stale versioneer.py file broke 61 packages” | /versioneer “One rule rewrites those two calls. 61 packages rose; 2 more had the same fix in other files.”
- 63 ← spells.json [shortId=r012].souls = 63. Seen in: / “Raised 63 packages” | Narrator answer 8 “12 closed rules, each rule has a written spec in .kiro/specs. The heavy lifters: the versioneer spell — one stale versioneer.py file br” | /ledger “63” | /kiro “27 tasks · 63 raised” | /score “63”
- 730 ← packages/28.json ezodf.after.passed = 730. Seen in: / “0 → 730” | Narrator answer 7 “ezodf imported lxml but never declared it, so its tests couldn’t even collect: 0 passed. One spell — Summoning the Forgotten Dependency” | /ledger “ezodf	revived	0 → 730” | /score “ezodf	revived	0 → 730” | /pkg/ezodf “0 → 730”
- Limit: token matching can flag unfamiliar numbers but does not establish the source of every other rendered number.

## Banned text — PASS

- Scanned 41 rendered page and narrator text snapshots, including 20 tier-stratified package samples.
- Local build inventory found proven in 2 files, including assets/design-4i3ASXNt.md, assets/PackagePage-D1DYQrMF.js. The rendered checks above determine the UI verdict.
- Local build inventory found prove in 13 files, including data/refusals.json, data/packages/15.json, data/packages/20.json, data/packages/27.json. The rendered checks above determine the UI verdict.
- Local build inventory found behavior-verified in 1 files, including assets/PackagePage-D1DYQrMF.js. The rendered checks above determine the UI verdict.
- Local build inventory found untouched in 21 files, including assets/chapters-CJtl7OrX.js, assets/design-4i3ASXNt.md, assets/design-B4NSVgmy.md, assets/design-Bl6jka-d.md. The rendered checks above determine the UI verdict.
- Local build inventory found MR-2026- in 652 files, including data/kiro.json, data/spells.json, data/versioneer.json, data/runs/2026-11-30-105435-qwif/events.jsonl. The rendered checks above determine the UI verdict.

## Narrator — PASS after provenance verification

- All 13 answers matched after checking answer 12 against the deployed import. Escape and dismiss passed.

## Search — PASS

- requests → requests isn't in the necropolis. We only searched packages whose latest release came out between 2016 and 2021, pure-Python with a source archive, and requests doesn't match that.
- numpy → numpy isn't in the necropolis. We only searched packages whose latest release came out between 2016 and 2021, pure-Python with a source archive, and numpy doesn't match that.
- ezodf → /pkg/ezodf (REVIVED)
- Flask_Seeder → /pkg/Flask-Seeder (REVIVED)

## Links — PASS

- /pkg/ezodf HTTP 200, heading ezodf
- /pkg/Flask-Seeder HTTP 200, heading Flask-Seeder
- 211 distinct HTTP URLs checked from mounted links, including narrator answers and search results. Intentional video placeholder excluded.

## Themed 404 — PASS

- Unknown URL returned HTTP 404 with heading “Nothing is buried here” and 1 themed panels.

## Viewports — FAIL

- **Failed or unverified** — iPhone 13 WebKit used stepped programmatic scroll. Native touch swipes remain unverified.
- / desktop reduced-motion console: 0 unexpected errors
- /ledger desktop reduced-motion console: 0 unexpected errors
- /versioneer desktop reduced-motion console: 0 unexpected errors
- /kiro desktop reduced-motion console: 0 unexpected errors
- /score desktop reduced-motion console: 0 unexpected errors
- /pkg/0.0.1 desktop reduced-motion console: 0 unexpected errors
- /pkg/0x-contract-wrappers desktop reduced-motion console: 0 unexpected errors
- /pkg/0x-json-schemas desktop reduced-motion console: 0 unexpected errors
- /pkg/2vyper desktop reduced-motion console: 0 unexpected errors
- /pkg/a-python-package desktop reduced-motion console: 0 unexpected errors
- /pkg/a-world-of-countries desktop reduced-motion console: 0 unexpected errors
- /pkg/abagen desktop reduced-motion console: 0 unexpected errors
- /pkg/abl.util desktop reduced-motion console: 0 unexpected errors
- /pkg/accordion desktop reduced-motion console: 0 unexpected errors
- /pkg/aceso desktop reduced-motion console: 0 unexpected errors
- /pkg/adafruit-ampy desktop reduced-motion console: 0 unexpected errors
- /pkg/bluesky-live desktop reduced-motion console: 0 unexpected errors
- /pkg/bumper-lib desktop reduced-motion console: 0 unexpected errors
- /pkg/nf1 desktop reduced-motion console: 0 unexpected errors
- /pkg/007 desktop reduced-motion console: 0 unexpected errors
- /pkg/0x-middlewares desktop reduced-motion console: 0 unexpected errors
- /pkg/abhealer desktop reduced-motion console: 0 unexpected errors
- /pkg/51degrees-mobile-detector-v3-trie-wrapper desktop reduced-motion console: 0 unexpected errors
- /pkg/aabbtree desktop reduced-motion console: 0 unexpected errors
- /pkg/abc-test-reader desktop reduced-motion console: 0 unexpected errors
- /pkg/ezodf desktop reduced-motion console: 0 unexpected errors
- /pkg/Flask-Seeder desktop reduced-motion console: 0 unexpected errors
- /qa-unknown-route-987654321 desktop reduced-motion console: 0 unexpected errors
- 1440x900 /: {"width":1440,"viewport":1440,"minimum":{"label":"The Register","w":98.4,"h":32},"overlap":[]}, console: 0 errors
- 1440x900 /ledger: {"width":1440,"viewport":1440,"minimum":{"label":"Necromancer","w":256.5,"h":44},"overlap":[]}, console: 0 errors
- 1440x900 /versioneer: {"width":1440,"viewport":1440,"minimum":{"label":"Necromancer","w":256.5,"h":44},"overlap":[]}, console: 0 errors
- 1440x900 /kiro: {"width":1440,"viewport":1440,"minimum":{"label":"Necromancer","w":256.5,"h":44},"overlap":[]}, console: 0 errors
- 1440x900 /pkg/ezodf: {"width":1440,"viewport":1440,"minimum":{"label":"Necromancer","w":256.5,"h":44},"overlap":[]}, console: 0 errors
- 1383x743 /: {"width":1383,"viewport":1383,"minimum":{"label":"The Register","w":98.4,"h":32},"overlap":[]}, console: 0 errors
- 1383x743 hero → hero: settled, width 1383/1383
- 1383x743 how-0 → how-0: settled, width 1383/1383
- 1383x743 how-1 → how-1: settled, width 1383/1383
- 1383x743 how-2 → how-2: settled, width 1383/1383
- 1383x743 how → how-0: settled, width 1383/1383
- 1383x743 demo → demo: settled, width 1383/1383
- 1383x743 spellbook → spellbook: settled, width 1383/1383
- 1383x743 kiro → kiro: settled, width 1383/1383
- 1383x743 explore → explore: settled, width 1383/1383
- 1383x743 rising → rising: settled, width 1383/1383
- 1920x1080 /: {"width":1920,"viewport":1920,"minimum":{"label":"The Register","w":98.4,"h":32},"overlap":[]}, console: 0 errors
- 1920x1080 hero → hero: settled, width 1920/1920
- 1920x1080 how-0 → how-0: settled, width 1920/1920
- 1920x1080 how-1 → how-1: settled, width 1920/1920
- 1920x1080 how-2 → how-2: settled, width 1920/1920
- 1920x1080 how → how-0: settled, width 1920/1920
- 1920x1080 demo → demo: settled, width 1920/1920
- 1920x1080 spellbook → spellbook: settled, width 1920/1920
- 1920x1080 kiro → kiro: settled, width 1920/1920
- 1920x1080 explore → explore: settled, width 1920/1920
- 1920x1080 rising → rising: settled, width 1920/1920
- 2560x1440 /: {"width":2560,"viewport":2560,"minimum":{"label":"The Register","w":98.4,"h":32},"overlap":null}, console: 0 errors
- 2560x1440 hero → hero: settled, width 2560/2560
- iphone13 /: {"width":390,"viewport":390,"minimum":{"label":"Necromancer","w":44,"h":44},"overlap":null}, console: 0 errors
- iphone13 hero → hero: settled, width 390/390
- iphone13 /ledger: {"width":390,"viewport":390,"minimum":{"label":"Necromancer","w":350,"h":44},"overlap":[]}, console: 0 errors
- iphone13 /versioneer: {"width":390,"viewport":390,"minimum":{"label":"Necromancer","w":350,"h":44},"overlap":[]}, console: 0 errors
- iphone13 /kiro: {"width":390,"viewport":390,"minimum":{"label":"Necromancer","w":350,"h":44},"overlap":[]}, console: 0 errors
- iphone13 /pkg/ezodf: {"width":390,"viewport":390,"minimum":{"label":"Necromancer","w":350,"h":44},"overlap":[]}, console: 0 errors
- pixel7 /: {"width":412,"viewport":412,"minimum":{"label":"Necromancer","w":44,"h":44},"overlap":[]}, console: 0 errors
- pixel7 hero → hero: settled, width 412/412
- pixel7 how-0 → how-0: settled, width 412/412
- pixel7 how-1 → how-1: settled, width 412/412
- pixel7 how-2 → how-2: settled, width 412/412
- pixel7 how → hero: settled, width 412/412
- pixel7 demo → demo: settled, width 412/412
- pixel7 spellbook → spellbook: settled, width 412/412
- pixel7 kiro → kiro: settled, width 412/412
- pixel7 explore → explore: settled, width 412/412
- pixel7 rising → demo: settled, width 412/412
- pixel7 /ledger: {"width":412,"viewport":412,"minimum":{"label":"Necromancer","w":372,"h":44},"overlap":[]}, console: 0 errors
- pixel7 /versioneer: {"width":412,"viewport":412,"minimum":{"label":"Necromancer","w":372,"h":44},"overlap":[]}, console: 0 errors
- pixel7 /kiro: {"width":412,"viewport":412,"minimum":{"label":"Necromancer","w":372,"h":44},"overlap":[]}, console: 0 errors
- pixel7 /pkg/ezodf: {"width":412,"viewport":412,"minimum":{"label":"Necromancer","w":372,"h":44},"overlap":[]}, console: 0 errors

## Reduced motion — PASS

- / {"running":0,"blank":[]}
- /ledger {"running":0,"blank":[]}
- /versioneer {"running":0,"blank":[]}
- /kiro {"running":0,"blank":[]}

## Performance — FAIL against the home LCP target

- First-load image response bodies: 2,493,407 bytes. image/webp 2,477,679, image/png 15,728
- Lighthouse mobile score 55/100, largest-contentful-paint 3.6 s, cumulative-layout-shift 0.002, total-blocking-time 1,820 ms

## Accessibility — FAIL

- Axe could not determine contrast over the artwork. See deployed pixel measurements below.
- Axe could not determine contrast over the artwork. See deployed pixel measurements below.
- Axe could not determine contrast over the artwork. See deployed pixel measurements below.
- Axe could not determine contrast over the artwork. See deployed pixel measurements below.
- Nav keyboard traversal: 5/5
- Narrator keyboard activation and focus return
- Tab from search to /pkg/Flask-Seeder
- Enter opens search result

## Video placeholder — PASS

- The videoPlaceholder — the real link arrives Dec 3

## Sub-pages — PASS

- 1440x900 nav to Ledger fog element count: 1
- iphone13 / smallest target: {"label":"Necromancer","w":44,"h":44}
- iphone13 /ledger smallest target: {"label":"Necromancer","w":350,"h":44}
- iphone13 /ledger responsive containers: [{"class":"register-table","display":"block","columns":"none","width":300}]
- iphone13 /versioneer smallest target: {"label":"Necromancer","w":350,"h":44}
- iphone13 /versioneer responsive containers: [{"class":"crypt-stones","display":"grid","columns":"167px 167px","width":350}]
- iphone13 /kiro smallest target: {"label":"Necromancer","w":350,"h":44}
- iphone13 /kiro responsive containers: [{"class":"spec-cards","display":"grid","columns":"350px","width":350}]
- iphone13 /pkg/ezodf smallest target: {"label":"Necromancer","w":350,"h":44}
- iphone13 /pkg/ezodf responsive containers: [{"class":"record-stone","display":"block","columns":"none","width":350}]
- iphone13 nav to Ledger fog element count: 1
- pixel7 / smallest target: {"label":"Necromancer","w":44,"h":44}
- pixel7 /ledger smallest target: {"label":"Necromancer","w":372,"h":44}
- pixel7 /ledger responsive containers: [{"class":"register-table","display":"block","columns":"none","width":322}]
- pixel7 /versioneer smallest target: {"label":"Necromancer","w":372,"h":44}
- pixel7 /versioneer responsive containers: [{"class":"crypt-stones","display":"grid","columns":"178px 178px","width":372}]
- pixel7 /kiro smallest target: {"label":"Necromancer","w":372,"h":44}
- pixel7 /kiro responsive containers: [{"class":"spec-cards","display":"grid","columns":"372px","width":372}]
- pixel7 /pkg/ezodf smallest target: {"label":"Necromancer","w":372,"h":44}
- pixel7 /pkg/ezodf responsive containers: [{"class":"record-stone","display":"block","columns":"none","width":372}]
- pixel7 nav to Ledger fog element count: 1

## GitHub 404s pending repository publication

- https://github.com/atharv109/necromancer from /, Narrator answer 1, Narrator answer 2, Narrator answer 3, Narrator answer 4, Narrator answer 5, Narrator answer 6, Narrator answer 7, Narrator answer 8, Narrator answer 9, Narrator answer 10, Narrator answer 11, Narrator answer 12, Narrator answer 13, Search: ezodf, Search: Flask_Seeder, /ledger, /versioneer, /kiro, /score, /pkg/0.0.1, /pkg/0x-contract-wrappers, /pkg/0x-json-schemas, /pkg/2vyper, /pkg/a-python-package, /pkg/a-world-of-countries, /pkg/abagen, /pkg/abl.util, /pkg/accordion, /pkg/aceso, /pkg/adafruit-ampy, /pkg/bluesky-live, /pkg/bumper-lib, /pkg/nf1, /pkg/007, /pkg/0x-middlewares, /pkg/abhealer, /pkg/51degrees-mobile-detector-v3-trie-wrapper, /pkg/aabbtree, /pkg/abc-test-reader, /pkg/ezodf, /pkg/Flask-Seeder, /qa-unknown-route-987654321
- https://github.com/atharv109/necromancer/blob/main/.kiro/hooks/block-test-writes.json from /, Narrator answer 1, Narrator answer 2, Narrator answer 3, Narrator answer 4, Narrator answer 5, Narrator answer 6, Narrator answer 7, Narrator answer 8, Narrator answer 9, Narrator answer 10, Narrator answer 11, Narrator answer 12, Narrator answer 13, Search: ezodf, Search: Flask_Seeder
- https://github.com/atharv109/necromancer/blob/main/.kiro/hooks/block-test-writes.py from /, Narrator answer 1, Narrator answer 2, Narrator answer 3, Narrator answer 4, Narrator answer 5, Narrator answer 6, Narrator answer 7, Narrator answer 8, Narrator answer 9, Narrator answer 10, Narrator answer 11, Narrator answer 12, Narrator answer 13, Search: ezodf, Search: Flask_Seeder
- https://github.com/atharv109/necromancer/blob/main/.kiro/steering/migration-policy.md from /, Narrator answer 1, Narrator answer 2, Narrator answer 3, Narrator answer 4, Narrator answer 5, Narrator answer 6, Narrator answer 7, Narrator answer 8, Narrator answer 9, Narrator answer 10, Narrator answer 11, Narrator answer 12, Narrator answer 13, Search: ezodf, Search: Flask_Seeder
- https://github.com/atharv109/necromancer/blob/main/DEVLOG.md from /, Narrator answer 1, Narrator answer 2, Narrator answer 3, Narrator answer 4, Narrator answer 5, Narrator answer 6, Narrator answer 7, Narrator answer 8, Narrator answer 9, Narrator answer 10, Narrator answer 11, Narrator answer 12, Narrator answer 13, Search: ezodf, Search: Flask_Seeder, /ledger, /versioneer, /kiro, /score, /pkg/0.0.1, /pkg/0x-contract-wrappers, /pkg/0x-json-schemas, /pkg/2vyper, /pkg/a-python-package, /pkg/a-world-of-countries, /pkg/abagen, /pkg/abl.util, /pkg/accordion, /pkg/aceso, /pkg/adafruit-ampy, /pkg/bluesky-live, /pkg/bumper-lib, /pkg/nf1, /pkg/007, /pkg/0x-middlewares, /pkg/abhealer, /pkg/51degrees-mobile-detector-v3-trie-wrapper, /pkg/aabbtree, /pkg/abc-test-reader, /pkg/ezodf, /pkg/Flask-Seeder, /qa-unknown-route-987654321
- https://github.com/atharv109/necromancer/blob/site-25d/dashboard/public/data/packages/22.json from /pkg/0x-contract-wrappers
- https://github.com/atharv109/necromancer/blob/site-25d/dashboard/public/data/packages/27.json from /pkg/bumper-lib
- https://github.com/atharv109/necromancer/blob/site-25d/dashboard/public/data/packages/28.json from /pkg/0x-middlewares
- https://github.com/atharv109/necromancer/blob/site-25d/dashboard/public/data/packages/48.json from /pkg/abagen
- https://github.com/atharv109/necromancer/blob/site-25d/dashboard/public/data/packages/5.json from /pkg/a-world-of-countries
- https://github.com/atharv109/necromancer/blob/site-25d/dashboard/public/data/packages/50.json from /pkg/51degrees-mobile-detector-v3-trie-wrapper
- https://github.com/atharv109/necromancer/blob/site-25d/dashboard/public/data/packages/51.json from /pkg/abc-test-reader
- https://github.com/atharv109/necromancer/blob/site-25d/dashboard/public/data/packages/55.json from /pkg/0.0.1, /pkg/007
- https://github.com/atharv109/necromancer/blob/site-25d/dashboard/public/data/packages/8.json from /pkg/2vyper
- https://github.com/atharv109/necromancer/blob/site-25d/dashboard/public/data/runs/2026-11-28-211207-flask-seeder/events.jsonl from /pkg/Flask-Seeder
- https://github.com/atharv109/necromancer/blob/site-25d/dashboard/public/data/runs/2026-11-29-045202-nf1/events.jsonl from /pkg/nf1
- https://github.com/atharv109/necromancer/blob/site-25d/dashboard/public/data/runs/2026-11-29-162856-0x-json-schemas/events.jsonl from /pkg/0x-json-schemas
- https://github.com/atharv109/necromancer/blob/site-25d/dashboard/public/data/runs/2026-11-29-191709-aabbtree/events.jsonl from /pkg/aabbtree
- https://github.com/atharv109/necromancer/blob/site-25d/dashboard/public/data/runs/2026-11-29-220622-aceso/events.jsonl from /pkg/aceso
- https://github.com/atharv109/necromancer/blob/site-25d/dashboard/public/data/runs/2026-11-30-100250-accordion/events.jsonl from /pkg/accordion
- https://github.com/atharv109/necromancer/blob/site-25d/dashboard/public/data/runs/2026-11-30-104936-adafruit-ampy/events.jsonl from /pkg/adafruit-ampy
- https://github.com/atharv109/necromancer/blob/site-25d/dashboard/public/data/runs/2026-11-30-152321-bluesky-live/events.jsonl from /pkg/bluesky-live
- https://github.com/atharv109/necromancer/blob/site-25d/dashboard/public/data/runs/2026-11-30-212108-abl-util/events.jsonl from /pkg/abl.util
- https://github.com/atharv109/necromancer/blob/site-25d/dashboard/public/data/runs/2026-12-01-023449-abhealer/events.jsonl from /pkg/abhealer
- https://github.com/atharv109/necromancer/blob/site-25d/dashboard/public/data/runs/2026-12-02-044217-ezodf/events.jsonl from /pkg/ezodf
- https://github.com/atharv109/necromancer/blob/site-25d/dashboard/public/data/runs/2026-12-02-044454-a-python-package/events.jsonl from /pkg/a-python-package
- https://github.com/atharv109/necromancer/tree/main/.kiro/specs from /, Narrator answer 1, Narrator answer 2, Narrator answer 3, Narrator answer 4, Narrator answer 5, Narrator answer 6, Narrator answer 7, Narrator answer 8, Narrator answer 9, Narrator answer 10, Narrator answer 11, Narrator answer 12, Narrator answer 13, Search: ezodf, Search: Flask_Seeder
- https://github.com/atharv109/necromancer/tree/main/.kiro/specs/r004-author-2to3 from /pkg/nf1
- https://github.com/atharv109/necromancer/tree/main/.kiro/specs/r005-collections-abc from /pkg/accordion
- https://github.com/atharv109/necromancer/tree/main/.kiro/specs/r010-missing-dependency from /pkg/abhealer, /pkg/ezodf
- https://github.com/atharv109/necromancer/tree/main/.kiro/specs/r011-pkg-resources from /pkg/Flask-Seeder
- https://github.com/atharv109/necromancer/tree/main/.kiro/specs/r012-configparser from /, Narrator answer 1, Narrator answer 2, Narrator answer 3, Narrator answer 4, Narrator answer 5, Narrator answer 6, Narrator answer 7, Narrator answer 8, Narrator answer 9, Narrator answer 10, Narrator answer 11, Narrator answer 12, Narrator answer 13, Search: ezodf, Search: Flask_Seeder, /pkg/bluesky-live
- https://github.com/atharv109/necromancer/tree/main/.kiro/specs/t001-test-modernizer from /pkg/abl.util

## Screenshots

- screenshots/final/home/1440x900.png
- screenshots/final/ledger/1440x900.png
- screenshots/final/versioneer/1440x900.png
- screenshots/final/kiro/1440x900.png
- screenshots/final/pkg-ezodf/1440x900.png
- screenshots/final/home/iphone13.png
- screenshots/final/ledger/iphone13.png
- screenshots/final/versioneer/iphone13.png
- screenshots/final/kiro/iphone13.png
- screenshots/final/pkg-ezodf/iphone13.png
- screenshots/final/home/pixel7.png
- screenshots/final/ledger/pixel7.png
- screenshots/final/versioneer/pixel7.png
- screenshots/final/kiro/pixel7.png
- screenshots/final/pkg-ezodf/pixel7.png
