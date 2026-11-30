/** A wax seal of office: an irregular disc stamped with one glyph. */
import { SEAL_COLORS, SEAL_GLYPH, type SealKind } from './tiers'

export function WaxSeal({ kind, label, size = 64 }: { kind: SealKind; label?: string; size?: number }) {
  const fill = SEAL_COLORS[kind]
  return (
    <svg className="wax-seal" viewBox="0 0 100 100" width={size} height={size} role="img"
      aria-label={label ?? `${kind} seal`}>
      <path
        d="M50 4c9-3 21 1 29 8 8 7 13 15 13 25 0 10 3 20-2 30-5 10-11 18-21 24-10 6-22 7-33 4C25 92 16 85 11 75 6 65 7 54 9 44c2-10 8-19 16-26 8-7 16-11 25-14Z"
        fill={fill}
      />
      <path
        d="M50 11c7-2 16 1 23 6 7 6 11 13 11 21 0 9 1 17-2 25-3 8-9 15-17 19-8 4-18 5-26 3-9-3-16-8-20-16-4-8-4-16-2-24 2-8 7-15 13-20 7-5 13-8 20-10Z"
        fill="none" stroke="rgba(14,12,11,.35)" strokeWidth="2.5"
      />
      <path
        d="M50 4c9-3 21 1 29 8 8 7 13 15 13 25 0 10 3 20-2 30-5 10-11 18-21 24-10 6-22 7-33 4C25 92 16 85 11 75 6 65 7 54 9 44c2-10 8-19 16-26 8-7 16-11 25-14Z"
        fill="none" stroke="rgba(232,223,201,.25)" strokeWidth="1.5"
      />
      <text x="50" y="62" textAnchor="middle" fontSize="34" fill="rgba(14,12,11,.6)"
        dy="0" style={{ fontFamily: 'var(--fraktur)' }}>{SEAL_GLYPH[kind]}</text>
      <text x="49" y="60" textAnchor="middle" fontSize="34" fill="#E8DFC9"
        style={{ fontFamily: 'var(--fraktur)' }}>{SEAL_GLYPH[kind]}</text>
    </svg>
  )
}
