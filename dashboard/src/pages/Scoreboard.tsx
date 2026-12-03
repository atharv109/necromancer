import { useLayoutEffect, useRef, type CSSProperties } from 'react'
import gsap from 'gsap'
import { useData } from '../catalog'
import { WorldBackdrop } from '../components/WorldBackdrop'
import { WaxSeal } from '../components/WaxSeal'
import { sealOf } from '../components/tiers'
import { useStillness } from '../machine/kit/react/live'
import { CausesSection } from '../components/CausesSection'

type Stage = { label: string; count: number; source: string; field: string; definition: string }
type Funnel = { stages: Stage[]; broughtBack: Record<string, number>; alive: Record<string, number> }

export default function Scoreboard() {
  const funnel = useData<Funnel>('index.json')
  const still = useStillness()
  const ready = Boolean(funnel?.data)
  const diagram = useRef<HTMLOListElement>(null)
  useLayoutEffect(() => {
    if (!diagram.current || !ready || still) return
    const context = gsap.context(() => {
      gsap.from('.register-fill', { scaleX: 0.08, opacity: 0, duration: 0.55, stagger: 0.045, ease: 'power2.out' })
    }, diagram.current)
    return () => context.revert()
  }, [ready, still])
  const pool = funnel?.data?.stages[0]?.count || 1
  return (
    <main className="ledger" id="content">
      <WorldBackdrop grainId="pg-score" />
      <h1 className="ledger-title">The Register</h1>
      <p>Every verdict was produced by engine tree <span className="mono">01d5171c</span>, with tiers assigned by report.py <span className="mono">31046ec954</span> and import-data.mjs <span className="mono">25cbb62035</span></p>
      {funnel?.error && <p role="alert">Could not load the register. {funnel.error}</p>}
      {!funnel && <p role="status">Loading register…</p>}
      {funnel?.data && (
        <>
          <ol ref={diagram} className="register" aria-label="Package funnel">
            {funnel.data.stages.map(({ label, count, source, field, definition }) => (
              <li key={label} className="register-stage" data-life={label === 'Brought back' ? 'true' : undefined}
                style={{ '--width': `${Math.max(12, 100 * Math.cbrt(count / pool))}%` } as CSSProperties}
                title={`${source} · ${field} · ${definition}`}>
                <span className="register-fill" aria-hidden="true" />
                <span>{label}</span><strong className="mono">{count.toLocaleString()}</strong>
              </li>
            ))}
          </ol>
          <section>
            <h2>Stamped by tier</h2>
            <div className="seal-row">
              {[...Object.entries(funnel.data.broughtBack), ...Object.entries(funnel.data.alive)].map(([tier, count]) => (
                <div className="seal-cell" key={tier}>
                  <WaxSeal kind={sealOf(tier)} label={tier} />
                  <p>{tier.replaceAll('_', ' ')}</p>
                  <p className="mono">{count.toLocaleString()}</p>
                </div>
              ))}
            </div>
          </section>
          <CausesSection />
        </>
      )}
    </main>
  )
}
