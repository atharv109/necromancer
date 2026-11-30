/** The coroner's ledger of killers, shared by The Register and reused on the landing. */
import type { CSSProperties } from 'react'
import { useData } from '../catalog'

type KillerRow = { killer: string; release: string | null; died: number; broughtBack: number; saved: number }
type CausesData = { total: number; broughtBack: number; unknown: number; killers: KillerRow[] }
const format = new Intl.NumberFormat()

export function CausesSection() {
  const causes = useData<CausesData>('causes.json')
  const rows = (causes?.data?.killers ?? []).slice().sort((a, b) => b.saved - a.saved)
  const biggest = Math.max(1, rows[0]?.saved ?? 1)
  return (
    <section className="reveal">
      <h2>Why packages broke on Python 3.13</h2>
      <ul className="killers">
        {rows.map((row) => (
          <li key={row.killer}>
            <div className="bar-row">
              <span className="bar" style={{ '--width': `${Math.max(2, (100 * row.saved) / biggest)}%` } as CSSProperties} />
              <span className="bar-label">
                <span>Death by {row.killer}</span>
                <span className="bar-count">{format.format(row.saved)}</span>
              </span>
            </div>
            {row.broughtBack > 0 && <p className="saved-note">{format.format(row.broughtBack)} brought back</p>}
          </li>
        ))}
      </ul>
      {causes?.data && <p className="saved-note">And {format.format(causes.data.unknown)} more whose deaths no record explains.</p>}
    </section>
  )
}
