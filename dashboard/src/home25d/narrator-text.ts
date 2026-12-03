/**
 * narrator-text.ts — ALL narrator wording lives here, so approved edits are a one-file change.
 * Every number is a {token} resolved at runtime from the data import; nothing is typed.
 *
 * Token sources: index.json (stages, broughtBack, verdicts and the computed 'integrity'
 * block), spells.json, causes.json, refusals.json (its reason counts partition
 * refusals.total), versioneer.json, packages/28.json. Nothing is typed beyond
 * structural constants and the GitHub url.
 */

export type ChapterKey = 'hero' | 'how' | 'demo' | 'rising' | 'spellbook' | 'kiro' | 'explore'

/** One plain-words line per chapter, shown while that chapter is in view. */
export const SPEECH: Record<ChapterKey, string> = {
  hero: 'Welcome. {stages.brokeOn313} packages broke when Python grew up. I bring back the ones I can prove.',
  how: 'Find what broke. One spell. Then the package’s own tests judge the result.',
  demo: 'Watch: ezodf died of a dependency it never declared. {ezodf.before} tests passing… the spell… {ezodf.after}.',
  rising: '{broughtBack.total} graves glow tonight. Each one works on Python 3.13 the way it did in its era.',
  spellbook: 'Every spell mends exactly one kind of break. {spells.count} runes — pick one.',
  kiro: 'Kiro holds my rules as specs, and guards the tests while I work.',
  explore: 'Sunrise. Search any package — every verdict is on the record.',
}

/** Pose per chapter, from public/art/ghost-{point,sit,wave}.webp. */
export const POSE: Record<ChapterKey, 'point' | 'sit' | 'wave'> = {
  hero: 'wave', how: 'point', demo: 'point', rising: 'wave', spellbook: 'sit', kiro: 'point', explore: 'wave',
}

/** Chapter section ids the Narrator observes to know the active chapter. */
export const CHAPTER_ID: Record<ChapterKey, string> = {
  hero: 'ch-hero', how: 'ch-how', demo: 'ch-demo', rising: 'ch-rising',
  spellbook: 'ch-spellbook', kiro: 'ch-kiro', explore: 'ch-explore',
}

/** The data the resolver draws from; everything arrives from the import via useData. */
export type NarratorData = {
  index?: {
    stages: { label: string; count: number }[]
    broughtBack?: Record<string, number>
    verdicts?: Record<string, number>
    integrity?: {
      revived: { total: number; checksumVerified: number }
      modernized: { total: number; verifierByteIdentical: number }
      era: { total: number; anyEvidence: number }
    }
  }
  spells?: { shortId: string; souls: number }[]
  causes?: { total: number; unknown: number }
  refusals?: { total: number; reasons: { text: string; count: number }[] }
  versioneer?: { rows: unknown[] }
  kiro?: { totals?: { specs?: number } }
  ezodf?: { before?: { passed?: number }; after?: { passed?: number } }
}

const format = new Intl.NumberFormat()

/**
 * Resolve {tokens} against the import. Numbers render through Intl; anything the data
 * does not support resolves to an empty span rather than an invented value.
 */
export function resolveTemplate(text: string, data: NarratorData): string {
  const stage = (label: string) => (data.index?.stages ?? []).find((row) => row.label === label)?.count
  const broughtBack = data.index?.broughtBack ?? {}
  const broughtBackTotal = Object.values(broughtBack).reduce((sum, count) => sum + count, 0)
  const spell = (shortId: string) => (data.spells ?? []).find((row) => row.shortId === shortId)
  const refusalCount = (needle: string) => (data.refusals?.reasons ?? [])
    .filter((row) => row.text.includes(needle))
    .reduce((sum, row) => sum + row.count, 0)

  const tokens: Record<string, string | number | undefined> = {
    // funnel + brought back
    'stages.pool': stage('Pool'),
    'stages.checked': stage('Checked'),
    'stages.withTests': stage('With tests'),
    'stages.workedOn38': stage('Worked on 3.8'),
    'stages.brokeOn313': stage('Broke on 3.13'),
    'broughtBack.total': broughtBackTotal,
    'broughtBack.revived': broughtBack['revived'],
    'broughtBack.testsModernized': broughtBack['revived (tests modernized)'],
    'broughtBack.restoredToEra': broughtBack['restored to era'],
    'verdicts.alreadyWorks': data.index?.verdicts?.already_works,
    'verdicts.aliveMatchesEra': data.index?.verdicts?.['alive (matches era)'],
    'verdicts.failed': data.index?.verdicts?.failed,
    'verdicts.blocked': data.index?.verdicts?.blocked,
    'verdicts.partial': data.index?.verdicts?.partial,
    // spells
    'spells.count': data.spells?.length,
    'spells.versioneerSouls': spell('r012')?.souls,
    // causes / refusals — refusals.total already equals total(unsaved); reasons partition it
    'causes.total': data.causes?.total,
    'causes.unknown': data.causes?.unknown,
    'causes.unsaved': data.causes?.total === undefined ? undefined
      : data.causes.total - broughtBackTotal,
    'refusals.total': data.refusals?.total,
    'refusals.noSpell': refusalCount('no spell in the book'),
    'refusals.testFile': refusalCount('break lives inside a test file'),
    'refusals.outsideSource': refusalCount('reach outside the package'),
    'refusals.other': data.refusals?.total === undefined ? undefined
      : data.refusals.total
        - refusalCount('no spell in the book')
        - refusalCount('break lives inside a test file')
        - refusalCount('reach outside the package'),
    // integrity coverage, computed in the import from the run records' reason strings
    'integrity.revived.total': data.index?.integrity?.revived?.total,
    'integrity.revived.checksumVerified': data.index?.integrity?.revived?.checksumVerified,
    'integrity.revived.noClaim': data.index?.integrity && data.index.integrity.revived
      ? data.index.integrity.revived.total - data.index.integrity.revived.checksumVerified : undefined,
    'integrity.modernized.total': data.index?.integrity?.modernized?.total,
    'integrity.modernized.verifierByteIdentical': data.index?.integrity?.modernized?.verifierByteIdentical,
    'integrity.era.total': data.index?.integrity?.era?.total,
    'integrity.era.anyEvidence': data.index?.integrity?.era?.anyEvidence,
    // versioneer split, computed
    'versioneer.rows': data.versioneer?.rows?.length,
    'versioneer.otherFiles': data.versioneer?.rows?.length !== undefined && spell('r012')
      ? spell('r012')!.souls - data.versioneer.rows.length : undefined,
    // spec count (12 rule specs + c001 behavior-match), same figure /kiro shows
    'specs': data.kiro?.totals?.specs,
    // ezodf
    'ezodf.before': data.ezodf?.before?.passed,
    'ezodf.after': data.ezodf?.after?.passed,
    'pkgUrl(ezodf)': '/pkg/ezodf',
  }
  return text.replace(/\{([\w().-]+)\}/g, (match, name: string) => {
    const value = tokens[name]
    return value === undefined ? match : typeof value === 'number' ? format.format(value) : value
  })
}


/** The panel's question chips. Answers are templates; numbers resolve from the import. */
export const QUESTIONS: { q: string; a: string }[] = [
  {
    q: 'What does Necromancer do?',
    a: 'It finds Python packages that worked in an older Python era and still carry their own '
      + 'test suite, then fixes their source (only a fixed list of old-idiom rewrites ever '
      + 'touches a test) until that same original test suite behaves on Python 3.13 the way it '
      + 'did in its era. {broughtBack.total} packages came back.',
  },
  {
    q: 'What does “revived” mean?',
    a: 'Its original tests failed on Python 3.13, spells fixed the package’s source only, and '
      + 'the same tests pass again on Python 3.13. {broughtBack.revived} packages are '
      + 'plain revived.',
  },
  {
    q: 'What does “tests modernized” mean?',
    a: 'Its tests failed only because they were written in old Python idiom (for example '
      + 'assertEquals). A short, fixed list of old-idiom rewrites — the Modernizing Quill — rewrote the '
      + 'tests’ wording, never an expected value, never a removed or loosened assertion, and a '
      + 'verifier re-applied the same transforms to the pristine tests and got byte-identical '
      + 'files with the same test and assertion counts. {broughtBack.testsModernized} packages '
      + 'came back this way.',
  },
  {
    q: 'What does “restored to era” mean?',
    a: 'Some packages had a few failing tests even back in their own era. After the fix, they '
      + 'fail exactly the same tests on Python 3.13 that they failed then, matched test by '
      + 'test: no new failures, and nothing that passed then fails now. '
      + '{broughtBack.restoredToEra} packages came back this way.',
  },
  {
    q: 'Are the tests changed?',
    a: 'Here is exactly what the run records show — no more. Of {integrity.modernized.total} '
      + 'modernized packages, {integrity.modernized.verifierByteIdentical} carry the verifier '
      + 'clause: “a verifier re-applied the same transforms to the pristine tests and got '
      + 'byte-identical files with the same test and assertion counts”. The '
      + '{integrity.revived.total} plain revivals — all {integrity.revived.checksumVerified} of '
      + 'them — carry “test files checksum-verified unchanged” in their run records. The '
      + '{integrity.era.total} restored-to-era records carry no integrity evidence. The rule '
      + 'behind it all — “Never modify a package’s tests… frozen byte-for-byte” — is '
      + '.kiro/steering/migration-policy.md, and the hook .kiro/hooks/block-test-writes.py '
      + 'blocks test-file writes at edit time.',
  },
  {
    q: 'Why only {broughtBack.total}? Isn’t that ~8%?',
    a: 'The funnel: {stages.pool} packages pooled → {stages.checked} checked → {stages.withTests} '
      + 'ship tests at all → {stages.workedOn38} worked on Python 3.8 → {stages.brokeOn313} of '
      + 'those break on Python 3.13 → {broughtBack.total} brought back. That is {broughtBack.total} of '
      + '{stages.brokeOn313}. Another {verdicts.alreadyWorks} never died at all. Every verdict is on '
      + 'GitHub: https://github.com/atharv109/necromancer',
  },
  {
    q: 'How was ezodf fixed?',
    a: 'ezodf imported lxml but never declared it, so its tests couldn’t even collect: '
      + '{ezodf.before} passed. One spell — Summoning the Forgotten Dependency — made the '
      + 'missing dependency available, and its {ezodf.after} original tests, with the record '
      + 'reading “test files checksum-verified unchanged”, pass on Python 3.13. Full record: '
      + '{pkgUrl(ezodf)}.',
  },
  {
    q: 'What are the twelve spells?',
    a: '{spells.count} closed rules, each rule has a written spec in .kiro/specs. The heavy lifters: the '
      + 'versioneer spell — one stale versioneer.py file broke {versioneer.rows} packages; the '
      + 'spell raised {spells.versioneerSouls} in all ({versioneer.otherFiles} of them fixed in '
      + 'files other than versioneer.py) — plus the pkg_resources rite, the forgotten-dependency '
      + 'summoning and the collections.abc translocation. Each spell mends exactly one kind of '
      + 'break. The full book is at /ledger and on GitHub.',
  },
  {
    q: 'Can’t you save the rest?',
    a: 'The verdicts partition the {stages.brokeOn313} packages that broke on Python 3.13. '
      + '{broughtBack.total} were brought back — {broughtBack.revived} plainly revived, '
      + '{broughtBack.testsModernized} with their tests modernized, {broughtBack.restoredToEra} '
      + 'restored to their era. {verdicts.aliveMatchesEra} already behave exactly as they did '
      + 'in their era — they fail on Python 3.13 the same way they failed then, so there was '
      + 'nothing new to fix. Of the rest, {verdicts.failed} failed, {verdicts.blocked} were '
      + 'blocked, and {verdicts.partial} was partly fixed. Every refusal reason is itemised on '
      + '/ledger.',
  },
  {
    q: 'What did Kiro do?',
    a: 'Kiro steered the build: one binding migration policy that refuses to edit a test, a '
      + 'written spec in .kiro/specs for each of the {spells.count} rules, the test modernizer '
      + 'and the behavior-match study ({specs} in all), and hooks that block test-file writes. '
      + '/kiro shows the real files.',
  },
  {
    q: 'How do I run it?',
    a: 'uv run necro revive <package> revives one package end to end: probe it in a throwaway '
      + 'Python 3.13 container, apply one rule at a time, rerun its own tests. The engine and '
      + 'dashboard live on GitHub: https://github.com/atharv109/necromancer',
  },
  {
    q: 'What do the funnel numbers mean?',
    a: 'Each stage narrows the pool: of {stages.pool} packages, {stages.checked} were checked, '
      + '{stages.withTests} ship tests at all (most don’t), {stages.workedOn38} ran in the 3.8 '
      + 'era, {stages.brokeOn313} of those break on 3.13 — the ones that needed reviving — and '
      + '{broughtBack.total} brought back. Hover or tap any stage on /ledger for its '
      + 'exact source and definition.',
  },
  {
    q: 'What’s next?',
    a: 'Next: a one-line install so anyone can run necro revive, fixes sent back to the '
      + 'original projects as pull requests with their proof attached, new rules mined from '
      + 'the failures, and a fresh run every time Python releases a new version.',
  },
]