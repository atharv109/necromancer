# NARRATOR-ANSWERS.md — DRAFT for user review (t7s worker, 2026-12-02)

Draft answers for the narrator ghost's question panel (REVIEW-WORLD.md round 3, section F).
Every number is a template resolved from the data import at run time — never typed into the
component. Template vocabulary maps to `useData` sources like this:

| Template | Source (import) | Resolved today |
|---|---|---|
| `{broughtBack.total}` | index.json — sum of `broughtBack` tiers | 280 |
| `{broughtBack.revived}` | index.json `broughtBack["revived"]` | 181 |
| `{broughtBack.testsModernized}` | index.json `broughtBack["revived (tests modernized)"]` | 78 |
| `{broughtBack.restoredToEra}` | index.json `broughtBack["restored to era"]` | 21 |
| `{stages.pool}` | index.json `stages` label "Pool" | 131,160 |
| `{stages.checked}` | index.json `stages` label "Checked" | 129,874 |
| `{stages.withTests}` | index.json `stages` label "With tests" | 38,631 |
| `{stages.workedOn38}` | index.json `stages` label "Worked on 3.8" | 8,888 |
| `{stages.brokeOn313}` | index.json `stages` label "Broke on 3.13" | 3,438 |
| `{verdicts.alreadyWorks}` | index.json `verdicts["already_works"]` | 4,715 |
| `{spells.count}` | spells.json `length` | 12 |
| `{spells.versioneerSouls}` | spells.json `r012.souls` | 63 |
| `{causes.total}` | causes.json `total` | 3,438 |
| `{causes.unknown}` | causes.json `unknown` | 1,106 |
| `{refusals.noSpell}` | refusals.json "no spell in the book…" count | 2,450 |
| `{refusals.testFile}` | refusals.json "break lives inside a test file…" count | 327 |
| `{refusals.outsideSource}` | refusals.json "would reach outside…" count | 176 |
| ` Integrity coverage — computed by the import (added as index.json `integrity`) | | |
| `{integrity.revived.total}` | index.json `integrity.revived.total` | 181 |
| `{integrity.revived.checksumVerified}` | … `.checksumVerified` | 172 |
| `{integrity.modernized.total}` / `.verifierByteIdentical` | … | 78 / 78 |
| `{integrity.era.total}` / `.anyEvidence` | … | 21 / 0 |
| `{causes.unsaved}` | causes.total − broughtBack.total (computed) | 3,158 |
| `{ezodf.before}` / `{ezodf.after}` | packages/28.json `before.passed` / `after.passed` | 0 / 730 |
| `{pkgUrl(name)}` | link helper | `/pkg/<name>` |

GitHub repo link: https://github.com/atharv109/necromancer

*The `{integrity.*}` block is computed by `dashboard/scripts/import-data.mjs` from the run
records' own reason strings (checksum phrase / byte-identical verifier clause); regeneration
on 2026-12-02 produced exactly the values in the last column. Nothing above is typed.*

---

## 1. What does Necromancer do?

**Template:** It finds Python packages that worked in an older Python era and still carry
their own test suite, then fixes their source — never their tests — until that same original
test suite passes on Python 3.13. For {broughtBack.total} packages, their own tests pass again.

**Resolved:** … For 280 packages, their own tests pass again.

## 2. What does "revived" mean?

**Template:** Its original tests failed on Python 3.13, spells fixed the package's source
only, and the same untouched tests pass again on Python 3.13. {broughtBack.revived} packages
are plain revived.

**Resolved:** … 181 packages are plain revived.

## 3. What does "tests modernized" mean?

**Template:** Its tests failed only because they were written in old Python idiom (for
example `assertEquals`). A short, fixed list of renames — the Modernizing Quill — rewrote the
tests' wording, never an expected value, never a removed or loosened assertion, and a
verifier re-applied the same transforms to the pristine tests and got byte-identical files
with the same test and assertion counts. {broughtBack.testsModernized} packages came back
this way.

**Resolved:** … 78 packages came back this way.

## 4. What does "restored to era" mean?

**Template:** The fix was to give the package the runtime of its own era (the dependency set
it was written against). Its original tests then pass on Python 3.13 in that restored era.
{broughtBack.restoredToEra} packages were restored this way.

**Resolved:** … 21 packages were restored this way.

## 5. Are the tests changed?

**Template:** No — as far as the run records can prove it, and here is the exact coverage.
Of {integrity.modernized.total} modernized packages, all {integrity.modernized.verifierByteIdentical}
carry the verifier clause: "a verifier re-applied the same transforms to the pristine tests
and got byte-identical files with the same test and assertion counts". Of
{integrity.revived.total} plain revivals, {integrity.revived.checksumVerified} records carry
"test files checksum-verified unchanged"; the remaining
{integrity.revived.total - integrity.revived.checksumVerified} revived records do not state
an integrity claim in the import. The {integrity.era.total} restored-to-era records carry no
integrity evidence either. The standing rule behind it all — "Never modify a package's tests…
frozen byte-for-byte" — is `.kiro/steering/migration-policy.md`, and a Kiro hook
(`.kiro/hooks/block-test-writes.py`) blocks test-file writes at edit time. Nothing else is
claimed.

**Resolved:** Of 78 modernized packages, all 78 carry the verifier clause; of 181 plain
revivals, 172 records carry "checksum-verified unchanged", the remaining 9 do not state an
integrity claim; the 21 restored-to-era records carry no integrity evidence either.

## 6. Why only 280? Isn't that ~8%?

**Template:** The funnel: {stages.pool} packages pooled → {stages.checked} checked →
{stages.withTests} ship tests at all → {stages.workedOn38} worked on Python 3.8 →
{stages.brokeOn313} of those break on Python 3.13 → {broughtBack.total} brought back, their
own tests pass again. That is {broughtBack.total} of {stages.brokeOn313} — the only
packages that were ever sick. Another {verdicts.alreadyWorks} never died at all. Every
verdict is on GitHub.

**Resolved:** 131,160 pooled → 129,874 checked → 38,631 with tests → 8,888 worked on 3.8 →
3,438 broke → 280 brought back; 4,715 never died.

## 7. How was ezodf fixed?

**Template:** ezodf imported lxml but never declared it, so its tests couldn't even collect:
{ezodf.before} passed. One spell — Summoning the Forgotten Dependency — made the
missing dependency available, and its {ezodf.after} original tests, with the record
reading "test files checksum-verified unchanged", pass on Python 3.13. Full record: {pkgUrl(ezodf)}.

**Resolved:** 0 → 730.

## 8. What are the twelve spells?

**Template:** {spells.count} closed rules, each spec'd before it was cast. The heavy lifters:
the versioneer spell — one stale versioneer.py file broke {versioneer.rows} packages; the
spell raised {spells.versioneerSouls} in all ({versioneer.otherFiles} of them fixed in files
other than versioneer.py) — plus the pkg_resources rite, the forgotten-dependency summoning
and the collections.abc translocation. Each spell mends exactly one kind of break. The full
book is at /score and on GitHub.

**Resolved:** 12 rules; one stale versioneer.py file broke 61 packages; the spell raised 63
in all (2 of them fixed in files other than versioneer.py).

## 9. Can't you save the rest?

**Template:** The verdicts partition the {stages.brokeOn313} packages that broke on Python
3.13. {broughtBack.total} were brought back — {broughtBack.revived} plainly revived,
{broughtBack.testsModernized} with their tests modernized, {broughtBack.restoredToEra}
restored to their era. {verdicts.aliveMatchesEra} already behave exactly as they did in their
era — they fail on Python 3.13 the same way they failed then, so there was nothing new to
fix. Of the rest, {verdicts.failed} failed, {verdicts.blocked} were blocked, and
{verdicts.partial} was partly fixed. Every refusal reason is itemised on /ledger.

**Resolved:** The verdicts partition the 3,438 packages that broke on Python 3.13. 280 were
brought back — 181 plainly revived, 78 with their tests modernized, 21 restored to their era.
355 already behave exactly as they did in their era — they fail on Python 3.13 the same way
they failed then, so there was nothing new to fix. Of the rest, 2,474 failed, 328 were
blocked, and 1 was partly fixed. Every refusal reason is itemised on /ledger.

*(Per the user's decision, the {causes.unsaved} framing is dropped and the 355 are not
unsaved. A requested sub-claim — "unknown causes are part of the failed count" — did NOT
verify: computing across the package shards, records with `killer === 'unknown'` split
1,003 failed / 97 alive (matches era) / 5 brought back / 1 partial. Reported to t76; the
clause is omitted rather than written.)*

## 10. What did Kiro do?

**Template:** Kiro steered the build: one binding migration policy that refuses to edit a
test, a written spec for every spell before casting ({spells.count} rule specs plus the
behavior-match study), and hooks that block test-file writes. /kiro shows the real files.

**Resolved:** 12 rule specs + c001.

## 11. How do I run it?

**Template:** `uv run necro revive <package>` revives one package end to end: probe it in a
throwaway Python 3.13 container, apply one rule at a time, rerun its own tests. The engine
and dashboard live on GitHub (link above).

**Resolved:** no numbers.

## 12. What do the funnel numbers mean?

**Template:** Each stage narrows the pool: of {stages.pool} packages, {stages.checked} were
checked, {stages.withTests} ship tests at all (most don't), {stages.workedOn38} ran in the
3.8 era, {stages.brokeOn313} of those break on 3.13 — the only ones that can ever be revived —
and for {broughtBack.total}, their own tests pass again. Hover any stage on /score for its exact source and
definition.

**Resolved:** same numbers as Q6.

## 13. What's next?

**Template (verbatim per the user):** Next: a one-line install so anyone can run necro
revive, fixes sent back to the original projects as pull requests with their proof attached,
new rules mined from the failures, and a fresh run every time Python releases a new version.

**Resolved:** same (no numbers).

---

**Per-chapter speech lines (one per chapter, plain words, templated numbers; the ghost is
bottom-right and never over content):**

- **Hero:** "Welcome. {stages.brokeOn313} packages broke when Python grew up. I bring them back."
- **HOW:** "Find what broke. One spell. Then the package's own tests judge the result."
- **ezodf demo:** "Watch: ezodf died of a dependency it never declared. {ezodf.before} tests passing… the spell… {ezodf.after}."
- **THE RISING:** "{broughtBack.total} graves glow tonight. Each one's own tests pass again on Python 3.13."
- **SPELLBOOK:** "Every spell mends exactly one kind of break. {spells.count} runes — pick one."
- **BUILT WITH KIRO:** "Kiro wrote my rules before I cast them, and guards the tests while I work."
- **EXPLORE / DAWN:** "Sunrise. Search any package — every verdict is on the record."

*(The earlier "open question" about a what's-next chip is resolved: the user supplied
verbatim text; it ships as chip 13.)*
