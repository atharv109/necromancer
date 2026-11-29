import type { CSSProperties } from 'react'
import { useData } from '../catalog'

type Funnel = {
  stages: { label: string; count: number; source: string; field: string; definition: string }[]
  broughtBack: Record<string, number>
  alive: Record<string, number>
}

export default function Scoreboard() {
  const funnel = useData<Funnel>('index.json')
  const causes = useData<{ headings: string[]; rows: string[][] }>('causes.json')
  const pool = funnel?.data?.stages[0]?.count || 1
  return (
    <main className="ledger">
      <h1 className="ledger-title">The Scoreboard</h1>
      {funnel?.error && <p role="alert">Could not load the funnel. {funnel.error}</p>}
      {!funnel && <p role="status">Loading funnel…</p>}
      {funnel?.data && (
        <>
          <ol className="funnel" aria-label="Package funnel">
            {funnel.data.stages.map(({ label, count, source, field, definition }, index) => (
              <li key={label} className="funnel-stage sc-bar-row" style={{
                '--step': index,
                '--width': `${100 * Math.sqrt(count / pool)}%`,
              } as CSSProperties} title={`${source} · ${field} · ${definition}`}>
                <span className="funnel-fill" aria-hidden="true" />
                <span>{label}</span><strong className="mono">{count.toLocaleString()}</strong>
              </li>
            ))}
          </ol>
          <section className="tier-grid">
            <TierCounts heading="Brought back by tier" counts={funnel.data.broughtBack} />
            <TierCounts heading="Alive by tier" counts={funnel.data.alive} />
          </section>
        </>
      )}
      <section>
        <h2>Why packages broke on Python 3.13</h2>
        <p>Cause analysis from the recorded main-branch snapshot.</p>
        {causes?.error && <p role="alert">Could not load causes. {causes.error}</p>}
        {causes?.data && (
          <table className="ledger-table">
            <thead><tr>{causes.data.headings.map((heading) => <th key={heading} scope="col">{heading}</th>)}</tr></thead>
            <tbody>{causes.data.rows.map((row) => <tr key={row[0]}>{row.map((value, index) => <td key={index}>{value}</td>)}</tr>)}</tbody>
          </table>
        )}
      </section>
    </main>
  )
}

function TierCounts({ heading, counts }: { heading: string; counts: Record<string, number> }) {
  return (
    <section>
      <h2>{heading}</h2>
      <dl className="ledger-stats">{Object.entries(counts).map(([tier, count]) => (
        <div key={tier}><dt>{tier.replaceAll('_', ' ')}</dt><dd className="mono">{count.toLocaleString()}</dd></div>
      ))}</dl>
    </section>
  )
}
