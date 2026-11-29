import { useLayoutEffect, useRef, type CSSProperties } from 'react'
import gsap from 'gsap'
import { useStillness } from '../machine/kit/react/live'
import { useData } from '../catalog'

type Funnel = {
  stages: { label: string; count: number; source: string; field: string; definition: string }[]
  broughtBack: Record<string, number>
  alive: Record<string, number>
}

export default function Scoreboard() {
  const funnel = useData<Funnel>('index.json')
  const diagram = useRef<HTMLOListElement>(null)
  const still = useStillness()
  const ready = Boolean(funnel?.data)
  useLayoutEffect(() => {
    if (!diagram.current || !ready || still) return
    const context = gsap.context(() => {
      gsap.from('.funnel-fill', { scaleX: 0.08, opacity: 0, duration: 0.55, stagger: 0.045, ease: 'power2.out' })
    }, diagram.current)
    return () => context.revert()
  }, [ready, still])
  const pool = funnel?.data?.stages[0]?.count || 1
  return (
    <main className="ledger" id="content">
      <h1 className="ledger-title">The Scoreboard</h1>
      {funnel?.error && <p role="alert">Could not load the funnel. {funnel.error}</p>}
      {!funnel && <p role="status">Loading funnel…</p>}
      {funnel?.data && (
        <>
          <ol ref={diagram} className="funnel" aria-label="Package funnel">
            {funnel.data.stages.map(({ label, count, source, field, definition }) => (
              <li key={label} className="funnel-stage" style={{
                '--width': `${Math.max(12, 100 * Math.cbrt(count / pool))}%`,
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
        <p>Causes will be recomputed after the final re-run.</p>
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
