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
  return (
    <article className="resurrection grain">
      <div className="doc-title">
        <h2>Resurrection record</h2>
        <WaxSeal kind={seal} label={`${name}: ${tier ?? 'not recorded'}`} size={72} />
      </div>
      <dl>
        <div className="res-line"><dt>Tier</dt><dd>{tier ? SEAL_STORY[seal] : 'not recorded'}</dd></div>
        <div className="res-line"><dt>Spell</dt><dd>
          {spellName ? <><span>{spellName}</span>{ruleId && <span className="mono"> ({ruleId})</span>}</> : 'not recorded'}
        </dd></div>
        <div className="res-line"><dt>Kiro spec</dt><dd>
          {specUrl ? <a href={specUrl}>{ruleId ?? 'spec'}</a> : 'not recorded'}
        </dd></div>
        <div className="res-line"><dt>Tests passed</dt><dd>
          {before !== undefined && after !== undefined
            ? <strong className="mono" style={{ fontWeight: 600 }}>{before} → {after}</strong>
            : soulsNote ? <span>{soulsNote}</span> : 'not recorded'}
        </dd></div>
        <div className="res-line"><dt>Amendment</dt><dd>{diff ?? 'not recorded'}</dd></div>
      </dl>
      {beforeTotal !== undefined && after !== undefined && (
        <p className="package-meta">{beforeTotal} collected on 3.8 · {after} pass on 3.13</p>
      )}
      {extra}
    </article>
  )
}
