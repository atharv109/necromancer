/**
 * ResurrectionRecord — the tier-sealed record section for a saved package.
 * For refused cases the page renders an honest NOT SAVED note instead of this record.
 */
import { WaxSeal } from './WaxSeal'
import { SEAL_STORY, sealOf } from './tiers'
import type { ReactNode } from 'react'

export function ResurrectionRecord({
  name,
  tier,
  spellName,
  ruleId,
  specUrl,
  before,
  beforeTotal,
  after,
  diff,
  soulsNote,
  extra,
}: {
  name: string
  tier?: string
  spellName?: string
  ruleId?: string
  specUrl?: string
  before?: number
  beforeTotal?: number
  after?: number
  diff?: ReactNode
  soulsNote?: string
  extra?: ReactNode
}) {
  const seal = sealOf(tier)
  // Present-only rows: a row without evidence never renders, instead of reading “not recorded”.
  const rows = [
    tier ? { key: 'tier', dt: 'Tier', dd: SEAL_STORY[seal] } : null,
    (spellName || ruleId)
      ? {
          key: 'spell', dt: 'Spell',
          dd: <><span>{spellName}</span>{ruleId && <span className="mono"> ({ruleId})</span>}</>,
        }
      : null,
    specUrl ? { key: 'spec', dt: 'Kiro spec', dd: <a href={specUrl}>{ruleId ?? 'spec'}</a> } : null,
    (before !== undefined && after !== undefined)
      ? {
          key: 'tests', dt: 'Tests passed',
          dd: <strong className="mono" style={{ fontWeight: 600 }}>{before} → {after}</strong>,
        }
      : soulsNote ? { key: 'souls', dt: 'Packages raised', dd: <span>{soulsNote}</span> } : null,
    diff ? { key: 'amendment', dt: 'Amendment', dd: diff } : null,
  ].filter(Boolean) as { key: string; dt: string; dd: ReactNode }[]
  return (
    <article className="resurrection grain">
      <div className="doc-title">
        <h2>Resurrection record</h2>
        <WaxSeal kind={seal} label={tier ? `${name}: ${tier}` : name} size={72} />
      </div>
      <dl>
        {rows.map((row) => <div className="res-line" key={row.key}><dt>{row.dt}</dt><dd>{row.dd}</dd></div>)}
      </dl>
      {beforeTotal !== undefined && after !== undefined && (
        // beforeTotal is the final run's collected count, straight from the record; both numbers are the 3.13 run.
        <p className="package-meta">{beforeTotal} tests collected · {after} pass on Python 3.13</p>
      )}
      {extra}
    </article>
  )
}
