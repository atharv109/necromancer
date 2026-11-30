/** Tier → wax-seal mapping. Red is death, green is life, everywhere. */
export const SEAL_COLORS = {
  revived: '#4F7A6A',
  quill: '#4F7A6A',
  era: '#B08D57',
  death: '#7A1F1F',
  pending: '#8C8273',
} as const

export type SealKind = keyof typeof SEAL_COLORS

const DEATH_TIERS = ['failed', 'blocked', 'partial', 'version_mismatch', 'engine_abort']

/** Which seal a verdict tier stamps. */
export function sealOf(tier?: string): SealKind {
  if (!tier) return 'pending'
  if (tier === 'revived (tests modernized)') return 'quill'
  if (tier === 'restored to era') return 'era'
  if (tier.startsWith('revived')) return 'revived'
  if (DEATH_TIERS.includes(tier)) return 'death'
  return 'pending'
}

export const SEAL_GLYPH: Record<SealKind, string> = {
  revived: 'R',
  quill: 'Q',
  era: 'E',
  death: '†',
  pending: '•',
}

export const SEAL_STORY = {
  revived: 'its own tests passed on Python 3.13, unedited',
  quill: 'the same tests, rewritten in modern idiom, never weaker',
  era: 'returned to the dependencies of its own era',
  death: 'we could not save it; the refusal is on the record',
  pending: 'outside the engine’s verdicts',
} as const
