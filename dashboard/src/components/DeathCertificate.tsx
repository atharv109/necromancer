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
  return (
    <article className="certificate grain">
      <div className="doc-stamp">
        <div className="doc-title">
          <h2>Death certificate</h2>
          <WaxSeal kind="death" label="Dead on Python 3.13" />
        </div>
      </div>
      <dl>
        <div className="res-line"><dt>Package</dt><dd>{name}{version && <span className="pkg-version mono"> v{version}</span>}</dd></div>
        <div className="res-line"><dt>Last known alive</dt><dd>
          {eraVersion
            ? <span>Python 3.8, <span className="mono">v{eraVersion}</span>{eraYear ? `, ${eraYear}` : ' — release year not recorded'}</span>
            : 'not recorded'}
        </dd></div>
        <div className="res-line"><dt>Killed by</dt><dd>{killedBy ?? 'not recorded'}</dd></div>
        <div className="res-line"><dt>Release responsible</dt><dd>{release ?? 'not recorded'}</dd></div>
        <div className="res-line"><dt>Era tests</dt><dd>{eraLedger ?? <EraLedger counts={eraCounts} />}</dd></div>
      </dl>
      {runTier && <p className="package-meta">Tier: {runTier}</p>}
    </article>
  )
}
