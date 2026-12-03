// Package-record wording and name rules, shared by the KB builder and the Pages Function.

export const packageKey = (name) => name.toLowerCase().replace(/[-_.]+/g, '-')

// Same hash as src/catalog.ts: which public/data/packages/N.json holds a key.
export const packageShard = (key) =>
  [...key].reduce((hash, char) => (Math.imul(hash, 31) + char.charCodeAt(0)) >>> 0, 0) % 64

/** Strip engine ids and banned wording before any text reaches the model or the visitor. */
export const sanitize = (text) => String(text)
  .replace(/MR-2026-0(\d\d)(?:-[a-z0-9]+)*/gi, 'r0$1')
  .replace(/MR-2026-/gi, '')
  .replace(/behavior-verified/gi, 'behavior-checked')
  .replace(/\bcould not prove\b/gi, 'could not show')
  .replace(/\bproven\b/gi, 'shown')
  .replace(/\bprov(e|es|ed|ing)\b/gi, (_, end) => (end === 'ing' ? 'showing' : `show${end.slice(1)}`))
  .replace(/\bguarantee/gi, 'ensure')
  .replace(/\buntouched\b/gi, 'unchanged')
  .replace(/\bnot recorded\b/gi, 'absent')
  .replace(/\bKenney\b/gi, 'an asset author')

const KILLERS = {
  'pkg_resources': 'it imported pkg_resources, which setuptools 82 removed',
  'distutils': 'it built on distutils, which Python 3.12 deleted',
  'imp': 'it called the imp module, which Python 3.12 removed',
  'configparser / versioneer.py': 'it relied on configparser spellings removed in Python 3.12, or carried a stale versioneer.py',
  'PEP 594 module': 'it imported a stdlib module struck by PEP 594, removed in Python 3.13',
  'undeclared dependency': 'a hard dependency it never declared was missing at runtime',
  'third-party change': 'a dependency changed its interface under it',
  'test-expectation drift': 'its tests hold onto Python 3.8 behaviours, and we never rewrite tests',
  'toolchain': 'our rig could not build or stage a run of it',
}

const TIERS = {
  revived: 'revived (plain: its own tests pass again on Python 3.13)',
  'revived (tests modernized)': 'revived with tests modernized (its own tests pass again after fixed old-idiom rewrites)',
  'restored to era': 'restored to era (it behaves on Python 3.13 as it did in its own era, including the same failures)',
  'alive (matches era)': 'alive, matches its era (it already behaves as it did in its era; not counted as brought back)',
  already_works: 'already works on Python 3.13 (it never died)',
}

export const isBroughtBack = (tier) => Boolean(tier) && (tier.startsWith('revived') || tier === 'restored to era')

/** One package's record as plain sentences. Every figure is read from the import. */
export function recordText(record) {
  const { name, runTier: tier, before, after, era, ruleChips = [], integrityClaim, killer, refusal, firstError } = record
  const lines = [`Package ${name}.`]
  lines.push(tier ? `Tier: ${TIERS[tier] ?? tier.replaceAll('_', ' ')}.`
    : `It was checked, but never reached a revival run.${record.checked?.has_tests ? '' : ' No usable test suite was found.'}`)
  if (before?.passed !== undefined && after?.passed !== undefined) {
    lines.push(`Tests passing on Python 3.13: before ${before.passed}, after ${after.passed}.`)
  }
  if (tier === 'restored to era' && era?.passed !== undefined) {
    lines.push(`In its era on Python 3.8: ${era.passed} passing, ${era.failed ?? 0} failing.`)
  }
  if (ruleChips.length) {
    const ids = ruleChips.map(({ id }) => sanitize(id)).join(', ')
    lines.push(`${isBroughtBack(tier) ? 'Rule applied' : 'Rule tried'}: ${ids}.`)
  }
  if (KILLERS[killer]) lines.push(`What broke: ${KILLERS[killer]}.`)
  if (firstError && !isBroughtBack(tier)) lines.push(`First error: ${firstError.replace(/^\s*E\s+/, '').slice(0, 160)}`)
  if (!isBroughtBack(tier) && refusal) lines.push(`Not saved because ${refusal}`)
  if (integrityClaim?.includes('checksum-verified unchanged')) lines.push('Integrity: test files checksum-verified unchanged.')
  else if (integrityClaim) lines.push(`Integrity: ${integrityClaim}.`)
  else if (tier === 'restored to era') lines.push('Integrity: the record carries no integrity evidence.')
  return sanitize(lines.join(' '))
}
