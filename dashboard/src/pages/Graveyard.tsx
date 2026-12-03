import { useState, type CSSProperties } from 'react'
import { useData } from '../catalog'
import { SubPage } from './SubPage'
import { StatNumber } from '../components/StatNumber'
import { killerText } from '../components/killerText'
import { PackageSearch } from '../components/PackageSearch'
import './ledger.css'

const format = new Intl.NumberFormat()

type Stage = { label: string; count: number; definition: string }
type Provenance = { engineTree: string; reportPy: string; importDataMjs: string }
type IndexData = {
  stages: Stage[]
  broughtBack: Record<string, number>
  verdicts: Record<string, number>
  provenance?: Provenance
}
type KillerRow = { killer: string; release: string | null; broughtBack: number; saved: number }
type CausesData = { unknown: number; killers: KillerRow[] }

const stageDefinitions: Record<string, string> = {
  Pool: 'All packages in the starting pool.',
  Checked: 'Packages checked for a test suite.',
  'With tests': 'Packages with tests in their source distribution or repository.',
  'Worked on 3.8': 'Packages whose tests ran successfully in their original Python 3.8 era.',
  'Broke on 3.13': 'Packages needing a fix on Python 3.13, using the latest recorded run.',
  'Brought back': 'Packages revived, revived with modernized tests, or restored to their era.',
}

export default function Graveyard() {
  const index = useData<IndexData>('index.json')
  const causes = useData<CausesData>('causes.json')
  const data = index?.data
  const broughtBack = data?.stages.find(({ label }) => label === 'Brought back')?.count
  const provenance = data?.provenance

  return (
    <SubPage grainId="pg-ledger" className="register-page">
      <header className="register-hero stone-panel">
        <h1 className="ledger-title">The Register</h1>
        {broughtBack !== undefined && <p><StatNumber value={broughtBack} className="register-total" /> packages brought back.</p>}
      </header>
      {index?.error && <p role="alert">Could not load the register. {index.error}</p>}
      {!index && <p role="status">Loading register…</p>}
      {data && (
        <>
          <section className="register-panel sub-section stone-panel">
            <h2>From pool to revival</h2>
            <Funnel stages={data.stages} />
          </section>
          <section className="register-panel sub-section parch-panel">
            <h2>Where the broken went</h2>
            <VerdictSplit broughtBack={data.broughtBack} verdicts={data.verdicts} />
          </section>
        </>
      )}
      <section className="register-panel sub-section stone-panel">
        <h2>What killed them</h2>
        {causes?.error && <p role="alert">Could not load causes. {causes.error}</p>}
        {!causes && <p role="status">Loading causes…</p>}
        {causes?.data && <Autopsy causes={causes.data} />}
      </section>
      {provenance && (
        <p className="provenance-line">
          Engine tree <code>{provenance.engineTree.slice(0, 8)}</code>
          {' · '}report.py <code>{provenance.reportPy.slice(0, 10)}</code>
          {' · '}import-data.mjs <code>{provenance.importDataMjs.slice(0, 10)}</code>
        </p>
      )}
      <section className="register-panel sub-section parch-panel">
        <h2>Package entries</h2>
        <PackageSearch />
        <p className="provenance-line">
          The register also includes <a href="/pkg/ezodf">ezodf</a> and <a href="/pkg/phonetics">phonetics</a>.
          These packages were run before the funnel and are additional to its checked count.
        </p>
      </section>
    </SubPage>
  )
}

function Funnel({ stages }: { stages: Stage[] }) {
  const [expanded, setExpanded] = useState<string>()
  const pool = stages[0]?.count || 1

  return (
    <ol className="register" aria-label="Package funnel">
      {stages.map(({ label, count, definition }, index) => (
        <li key={label} className="register-stage" data-life={label === 'Brought back' ? 'true' : undefined}>
          <button type="button" className="stage-trigger" aria-expanded={expanded === label} aria-controls={`stage-definition-${index}`} aria-describedby={`stage-definition-${index}`}
            style={{ '--width': `${100 * Math.cbrt(count / pool)}%` } as CSSProperties}
            onClick={() => setExpanded(expanded === label ? undefined : label)}>
            <span className="register-fill" aria-hidden="true" />
            <span>{label}</span><strong className="mono">{format.format(count)}</strong>
          </button>
          <p className="stage-def" id={`stage-definition-${index}`} data-expanded={expanded === label}>
            {stageDefinitions[label] ?? definition}
          </p>
        </li>
      ))}
    </ol>
  )
}

type FlowSegment = { label: string; count: number; tone: string }

function VerdictSplit({ broughtBack, verdicts }: {
  broughtBack: Record<string, number>
  verdicts: Record<string, number>
}) {
  const segments: FlowSegment[] = [
    ...Object.entries(broughtBack).map(([tier, count], index) => ({
      label: tier === 'revived (tests modernized)' ? 'tests modernized' : tier,
      count,
      tone: ['risen', 'modernized', 'era'][index],
    })),
    { label: 'matches its era', count: verdicts['alive (matches era)'] ?? 0, tone: 'alive' },
    ...(['failed', 'blocked', 'partial'] as const)
      .map((label): FlowSegment => ({ label, count: verdicts[label] ?? 0, tone: label })),
  ].filter((segment) => segment.count > 0)
  const total = segments.reduce((sum, segment) => sum + segment.count, 0)
  return (
    <>
      <p className="verdict-total">
        <strong className="mono">{format.format(total)}</strong> broke on Python 3.13.
      </p>
      <div className="verdict-bar" role="img"
        aria-label={segments.map(({ label, count }) => `${label} ${format.format(count)}`).join(', ')}>
        {segments.map(({ label, count, tone }) => (
          <span key={label} data-tone={tone} className="verdict-seg"
            style={{ '--share': `${100 * count / total}%` } as CSSProperties} />
        ))}
      </div>
      <ul className="verdict-legend mono">
        {segments.map(({ label, count, tone }) => (
          <li key={label}>
            <span className="verdict-swatch" data-tone={tone} aria-hidden="true" />
            <span>{label.replaceAll('_', ' ')}</span>
            <span>{format.format(count)}</span>
          </li>
        ))}
      </ul>
    </>
  )
}

/** (d) horizontal bars by cause, grouped by the release that removed each thing
 *  (causes.json killers[].release); release null means no single remover. */
function Autopsy({ causes }: { causes: CausesData }) {
  const rows = causes.killers.slice().sort((a, b) => b.saved - a.saved)
  const biggest = Math.max(1, rows[0]?.saved ?? 1)
  const groups = new Map<string | null, KillerRow[]>()
  for (const row of rows) {
    const key = row.release ?? null
    const list = groups.get(key) ?? []
    list.push(row)
    groups.set(key, list)
  }
  const ordered = [...groups.keys()].sort((a, b) => a === null ? 1 : b === null ? -1 : a.localeCompare(b, undefined, { numeric: true }))
  return (
    <>
      <ul className="cause-groups">
        {ordered.map((key) => (
          <li key={key ?? 'plain'}>
            <h3 className="cause-release">{key === null ? 'No single remover' : `Removed in ${key}`}</h3>
            <ul className="killers">
              {(groups.get(key) ?? []).map((row) => (
                <li key={row.killer}>
                  <div className="bar-row">
                    <span className="bar" style={{ '--width': `${100 * row.saved / biggest}%` } as CSSProperties}>
                      {row.broughtBack > 0 && (
                        <span className="bar-risen" aria-hidden="true"
                          style={{ '--risen': `${(100 * row.broughtBack) / row.saved}%` } as CSSProperties} />
                      )}
                    </span>
                    <span className="bar-label">
                      <span className="cause-text">{killerText(row.killer) ?? `Death by ${row.killer}`}</span>
                      <span className="bar-count">{format.format(row.saved)}</span>
                    </span>
                  </div>
                </li>
              ))}
            </ul>
          </li>
        ))}
      </ul>
      <p className="saved-note">Gold marks packages brought back. {format.format(causes.unknown)} deaths had no recorded cause.</p>
    </>
  )
}
