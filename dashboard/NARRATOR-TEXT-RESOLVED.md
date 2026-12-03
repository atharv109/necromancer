# NARRATOR-TEXT-RESOLVED.md — the approved narrator text with every number filled in.

Generated from `src/home25d/narrator-text.ts` + the data import (2026-12-02, after user review 1).
Chapter speech lines (one per chapter):

- **hero:** Welcome. 3,438 packages broke when Python grew up. I bring back the ones I can prove.
- **how:** Find what broke. One spell. Then the package’s own tests judge the result.
- **demo:** Watch: ezodf died of a dependency it never declared. 0 tests passing… the spell… 730.
- **rising:** 280 graves glow tonight. Each one works on Python 3.13 the way it did in its era.
- **spellbook:** Every spell mends exactly one kind of break. 12 runes — pick one.
- **kiro:** Kiro holds my rules as specs, and guards the tests while I work.
- **explore:** Sunrise. Search any package — every verdict is on the record.

Question chips:

### 1. What does Necromancer do?

It finds Python packages that worked in an older Python era and still carry their own test suite, then fixes their source (only a fixed list of old-idiom rewrites ever touches a test) until that same original test suite behaves on Python 3.13 the way it did in its era. 280 packages came back.

### 2. What does “revived” mean?

Its original tests failed on Python 3.13, spells fixed the package’s source only, and the same tests pass again on Python 3.13. 181 packages are plain revived.

### 3. What does “tests modernized” mean?

Its tests failed only because they were written in old Python idiom (for example assertEquals). A short, fixed list of old-idiom rewrites — the Modernizing Quill — rewrote the tests’ wording, never an expected value, never a removed or loosened assertion, and a verifier re-applied the same transforms to the pristine tests and got byte-identical files with the same test and assertion counts. 78 packages came back this way.

### 4. What does “restored to era” mean?

Some packages had a few failing tests even back in their own era. After the fix, they fail exactly the same tests on Python 3.13 that they failed then, matched test by test: no new failures, and nothing that passed then fails now. 21 packages came back this way.

### 5. Are the tests changed?

Here is exactly what the run records show — no more. Of 78 modernized packages, 78 carry the verifier clause: “a verifier re-applied the same transforms to the pristine tests and got byte-identical files with the same test and assertion counts”. The 181 plain revivals — all 181 of them — carry “test files checksum-verified unchanged” in their run records. The 21 restored-to-era records carry no integrity evidence. The rule behind it all — “Never modify a package’s tests… frozen byte-for-byte” — is .kiro/steering/migration-policy.md, and the hook .kiro/hooks/block-test-writes.py blocks test-file writes at edit time.

### 6. Why only 280? Isn’t that ~8%?

The funnel: 131,160 packages pooled → 129,874 checked → 38,631 ship tests at all → 8,888 worked on Python 3.8 → 3,438 of those break on Python 3.13 → 280 brought back. That is 280 of 3,438. Another 4,715 never died at all. Every verdict is on GitHub: https://github.com/atharv109/necromancer

### 7. How was ezodf fixed?

ezodf imported lxml but never declared it, so its tests couldn’t even collect: 0 passed. One spell — Summoning the Forgotten Dependency — made the missing dependency available, and its 730 original tests, with the record reading “test files checksum-verified unchanged”, pass on Python 3.13. Full record: /pkg/ezodf.

### 8. What are the twelve spells?

12 closed rules, each rule has a written spec in .kiro/specs. The heavy lifters: the versioneer spell — one stale versioneer.py file broke 61 packages; the spell raised 63 in all (2 of them fixed in files other than versioneer.py) — plus the pkg_resources rite, the forgotten-dependency summoning and the collections.abc translocation. Each spell mends exactly one kind of break. The full book is at /score and on GitHub.

### 9. Can’t you save the rest?

The verdicts partition the 3,438 packages that broke on Python 3.13. 280 were brought back — 181 plainly revived, 78 with their tests modernized, 21 restored to their era. 355 already behave exactly as they did in their era — they fail on Python 3.13 the same way they failed then, so there was nothing new to fix. Of the rest, 2,474 failed, 328 were blocked, and 1 was partly fixed. Every refusal reason is itemised on /ledger.

### 10. What did Kiro do?

Kiro steered the build: one binding migration policy that refuses to edit a test, a written spec in .kiro/specs for each of the 12 rules, the test modernizer and the behavior-match study (14 in all), and hooks that block test-file writes. /kiro shows the real files.

### 11. How do I run it?

uv run necro revive <package> revives one package end to end: probe it in a throwaway Python 3.13 container, apply one rule at a time, rerun its own tests. The engine and dashboard live on GitHub: https://github.com/atharv109/necromancer

### 12. What do the funnel numbers mean?

Each stage narrows the pool: of 131,160 packages, 129,874 were checked, 38,631 ship tests at all (most don’t), 8,888 ran in the 3.8 era, 3,438 of those break on 3.13 — the ones that needed reviving — and 280 brought back. Hover any stage on /score for its exact source and definition.

### 13. What’s next?

Next: a one-line install so anyone can run necro revive, fixes sent back to the original projects as pull requests with their proof attached, new rules mined from the failures, and a fresh run every time Python releases a new version.

