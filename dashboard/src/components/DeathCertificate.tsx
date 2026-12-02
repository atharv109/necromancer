/**
 * DeathCertificate — the oxblood-stamped certificate section of a package page.
 * Every field is fed from the import; anything the data does not support renders “not recorded”.
 */
import { WaxSeal } from './WaxSeal'
import type { ReactNode } from 'react'

export type EraCounts = { passed?: number; failed?: number; errors?: number; collected?: number }

function EraLedger({ counts }: { counts?: EraCounts }) {
  if (!counts) return <span>not recorded</span>
  const fields: [string, number | undefined][] = [
    ['passed', counts.passed],
    ['failed', counts.failed],
    ['errors', counts.errors],
    ['collected', counts.collected],
  ]
  const known = fields.filter(([, value]) => value !== undefined)
  if (known.length === 0) return <span>not recorded</span>
  return <span className="mono">{known.map(([field, value]) => `${field} ${value}`).join(' · ')}</span>
}

export function DeathCertificate({
  name,
  version,
  eraVersion,
  eraYear,
  eraCounts,
  eraLedger,
  killedBy,
  release,
  runTier,
}: {
  name: string
  version?: string
  eraVersion?: string
  eraYear?: string
  eraCounts?: EraCounts
  eraLedger?: ReactNode
  killedBy?: string
  release?: string | null
  runTier?: string
}) {
  const eraCountsKnown = Boolean(eraCounts && Object.values(eraCounts).some((value) => value !== undefined))
  // Present-only rows: a row the record cannot support never renders, instead of reading “not recorded”.
  const rows = [
    { key: 'package', dt: 'Package', dd: <>{name}{version && <span className="pkg-version mono"> v{version}</span>}</> },
    eraVersion
      ? {
          key: 'era', dt: 'Last known alive',
          dd: <span>Python 3.8, <span className="mono">v{eraVersion}</span>{eraYear ? `, ${eraYear}` : null}</span>,
        }
      : null,
    killedBy ? { key: 'killer', dt: 'Killed by', dd: killedBy } : null,
    release ? { key: 'release', dt: 'Release responsible', dd: release } : null,
    (eraLedger || eraCountsKnown)
      ? { key: 'eraTests', dt: 'Era tests', dd: eraLedger ?? <EraLedger counts={eraCounts} /> }
      : null,
  ].filter(Boolean) as { key: string; dt: string; dd: ReactNode }[]
  return (
    <article className="certificate grain">
      <div className="doc-stamp">
        <div className="doc-title">
          <h2>Death certificate</h2>
          <WaxSeal kind="death" label="Dead on Python 3.13" />
        </div>
      </div>
      <dl>
        {rows.map((row) => <div className="res-line" key={row.key}><dt>{row.dt}</dt><dd>{row.dd}</dd></div>)}
      </dl>
      {runTier && <p className="package-meta">Tier: {runTier}</p>}
    </article>
  )
}
