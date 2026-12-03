import { useEffect, useMemo, useState, type CSSProperties } from 'react'
import { Link } from 'react-router-dom'
import { packageKey, packageUrl, useData } from '../catalog'
import { SubPage } from './SubPage'
import { StatNumber } from '../components/StatNumber'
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
  'Worked on 3.8': 'Their own tests passed on Python 3.8 with dependencies available at release.',
  'Broke on 3.13': 'Packages needing a fix on Python 3.13, using the latest recorded run.',
  'Brought back': 'Packages revived, revived with modernized tests, or restored to their era.',
}

export default function Graveyard() {
  const index = useData<IndexData>('index.json')
  const causes = useData<CausesData>('causes.json')
  const data = index?.data
  const broughtBack = data?.stages.find(({ label }) => label === 'Brought back')?.count
  const broke = data?.stages.find(({ label }) => label === 'Broke on 3.13')?.count
  const provenance = data?.provenance
  const [verdict, setVerdict] = useState(BROUGHT_BACK)
  const [limit, setLimit] = useState(PAGE_SIZE)
  const filterEntries = (value: string) => { setVerdict(value); setLimit(PAGE_SIZE) }

  return (
    <SubPage grainId="pg-ledger" className="register-page">
      <header className="register-hero">
        {index && <h1 className="ledger-title">The Register</h1>}
        {broughtBack !== undefined && <p><StatNumber value={broughtBack} className="register-total" /> packages brought back</p>}
        {broke !== undefined && <p>Of <span className="mono">{format.format(broke)}</span> that broke on Python <span className="mono">3.13</span>.</p>}
      </header>
      {index?.error && <p role="alert">Could not load the register. {index.error}</p>}
      {!index && <p role="status">Loading register…</p>}
      {data && (
        <>
          <section className="register-panel sub-section parch-panel">
            <h2>From pool to revival</h2>
            <Funnel stages={data.stages} />
          </section>
          <section className="register-panel sub-section parch-panel">
            <h2>Where the broken went</h2>
            <VerdictSplit broughtBack={data.broughtBack} verdicts={data.verdicts} verdict={verdict} onVerdict={(tier) => {
              filterEntries(tier)
              document.getElementById('package-entries-title')?.focus()
            }} />
          </section>
        </>
      )}
      {index && <section className="register-panel sub-section parch-panel">
        <h2>What killed them</h2>
        {causes?.error && <p role="alert">Could not load causes. {causes.error}</p>}
        {!causes && <p role="status">Loading causes…</p>}
        {causes?.data && <Autopsy causes={causes.data} />}
      </section>}
      {provenance && (
        <p className="provenance-line parch-panel register-provenance">
          Engine tree <code>{provenance.engineTree.slice(0, 8)}</code>
          {' · '}report.py <code>{provenance.reportPy.slice(0, 10)}</code>
          {' · '}import-data.mjs <code>{provenance.importDataMjs.slice(0, 10)}</code>
        </p>
      )}
      {index && <section className="register-panel sub-section parch-panel">
        <h2 id="package-entries-title" tabIndex={-1}>Package entries</h2>
        {data && <PackageEntries verdict={verdict} onVerdict={filterEntries} broughtBack={data.broughtBack}
          limit={limit} setLimit={setLimit} />}
        <p className="provenance-line">
          The register also includes <a href="/pkg/ezodf">ezodf</a> and <a href="/pkg/phonetics">phonetics</a>.
          These packages were run before the funnel and are additional to its checked count.
        </p>
      </section>}
    </SubPage>
  )
}

function Funnel({ stages }: { stages: Stage[] }) {
  const pool = stages[0]?.count || 1

  return (
    <ol className="register" aria-label="Package funnel">
      {stages.map(({ label, count, definition }) => (
        <li key={label} className="register-stage" data-life={label === 'Brought back' ? 'true' : undefined}>
          <div className="stage-trigger" style={{ '--width': `${100 * Math.cbrt(count / pool)}%` } as CSSProperties}>
            <span className="register-fill" aria-hidden="true" />
            <span>{label}</span><strong className="mono">{format.format(count)}</strong>
          </div>
          <p className="stage-def">{stageDefinitions[label] ?? definition}</p>
        </li>
      ))}
    </ol>
  )
}

type FlowSegment = { tier: string; label: string; count: number; tone: string }

function VerdictSplit({ broughtBack, verdicts, verdict, onVerdict }: {
  broughtBack: Record<string, number>
  verdicts: Record<string, number>
  verdict: string
  onVerdict: (tier: string) => void
}) {
  const segments: FlowSegment[] = [
    ...Object.entries(broughtBack).map(([tier, count], index) => ({
      tier,
      label: tier === 'revived (tests modernized)' ? 'tests modernized' : tier,
      count,
      tone: ['risen', 'modernized', 'era'][index],
    })),
    { tier: 'alive (matches era)', label: 'matches its era', count: verdicts['alive (matches era)'] ?? 0, tone: 'alive' },
    ...(['failed', 'blocked', 'partial'] as const)
      .map((label): FlowSegment => ({ tier: label, label, count: verdicts[label] ?? 0, tone: label })),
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
      <ul className="verdict-legend">
        {segments.map(({ tier, label, count, tone }) => (
          <li key={tier}>
            <button type="button" aria-pressed={verdict === tier} onClick={() => onVerdict(tier)}>
              <span className="verdict-swatch" data-tone={tone} aria-hidden="true" />
              <span>{label}</span>
              <span className="mono">{format.format(count)}</span>
            </button>
          </li>
        ))}
      </ul>
    </>
  )
}

const causeLabels: Record<string, string> = {
  'collections ABCs': 'Collections ABC aliases',
  'configparser / versioneer.py': 'configparser / stale versioneer.py',
  distutils: 'distutils removed',
  imp: 'imp removed',
  'PEP 594 module': 'PEP 594 modules',
  pkg_resources: 'pkg_resources removed',
  'undeclared dependency': 'Undeclared dependency',
  'third-party change': 'Dependency changed API',
  'test-expectation drift': 'Test expectations changed',
  toolchain: 'Build toolchain',
}

function Autopsy({ causes }: { causes: CausesData }) {
  const rows = causes.killers.filter(({ killer }) => killer !== 'unknown').sort((a, b) => b.saved - a.saved)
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
      <ul className="cause-key">
        <li><span aria-hidden="true" /> Brought back</li>
        <li><span aria-hidden="true" /> Still broken</li>
      </ul>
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
                      <span className="cause-text">{causeLabels[row.killer] ?? row.killer}</span>
                      <span className="bar-count">{format.format(row.saved)}</span>
                    </span>
                  </div>
                </li>
              ))}
            </ul>
          </li>
        ))}
      </ul>
      <p className="saved-note"><span className="mono">{format.format(causes.unknown)}</span> had no recorded cause.</p>
    </>
  )
}

type SearchRow = [name: string, version: string, tier: string]
type RunDetails = {
  before?: { passed?: number }
  after?: { passed?: number }
  ruleChips?: { id: string; title: string; url?: string }[]
}
type NameIndex = { reasons: string[]; unshipped: Record<string, number> }

const PAGE_SIZE = 50
const BROUGHT_BACK = 'brought back'
const pretty = (tier: string) => tier.replaceAll('_', ' ')
const jump = (run?: RunDetails) =>
  run?.before?.passed != null && run.after?.passed != null
    ? run.after.passed - run.before.passed : -Infinity

function PackageEntries({ verdict, onVerdict, broughtBack, limit, setLimit }: {
  verdict: string
  onVerdict: (verdict: string) => void
  broughtBack: Record<string, number>
  limit: number
  setLimit: (limit: number) => void
}) {
  const search = useData<SearchRow[]>('search.json')
  const [query, setQuery] = useState('')
  const name = query.trim()
  const key = packageKey(name)
  const pool = useData<NameIndex>(key ? 'name-index.json' : null)
  const rows = useMemo(() => search?.data?.map(([name, , tier]) => ({
    name, key: packageKey(name), tier,
  })), [search?.data])
  const counts = useMemo(() => {
    const counts = new Map<string, number>()
    for (const { tier } of rows ?? []) counts.set(tier, (counts.get(tier) ?? 0) + 1)
    return [...counts].sort(([a], [b]) => pretty(a).localeCompare(pretty(b)))
  }, [rows])
  const matches = useMemo(() => rows?.filter((row) => !key || row.key.includes(key)), [rows, key])
  const filtered = useMemo(() => matches?.filter(({ tier }) => !verdict ||
    (verdict === BROUGHT_BACK ? Object.hasOwn(broughtBack, tier) : tier === verdict)), [matches, verdict, broughtBack])

  const [runs, setRuns] = useState<Map<string, RunDetails>>()
  const [runError, setRunError] = useState(false)
  const [attempt, retry] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    Promise.all(Array.from({ length: 64 }, async (_, shard) => {
      const response = await fetch(`/data/packages/${shard}.json`, { signal: controller.signal })
      if (!response.ok) throw new Error(`HTTP ${response.status}`)
      const records: Record<string, RunDetails> = await response.json()
      return Object.entries(records).flatMap(([key, { before, after, ruleChips }]): [string, RunDetails][] =>
        before || after || ruleChips?.length
          ? [[key, { before: { passed: before?.passed }, after: { passed: after?.passed }, ruleChips }]]
          : [])
    })).then((shards) => {
      if (!controller.signal.aborted) setRuns(new Map(shards.flat()))
    }).catch(() => {
      if (!controller.signal.aborted) {
        setRunError(true)
        controller.abort()
      }
    })
    return () => controller.abort()
  }, [attempt])

  const sorted = useMemo(() => verdict === BROUGHT_BACK && runs && filtered
    ? [...filtered].sort((a, b) => jump(runs.get(b.key)) - jump(runs.get(a.key)) || a.key.localeCompare(b.key))
    : filtered, [filtered, runs, verdict])
  const visible = verdict === BROUGHT_BACK && !runs && !runError ? [] : sorted?.slice(0, limit) ?? []
  const reason = pool?.data && Object.hasOwn(pool.data.unshipped, key)
    ? pool.data.reasons[pool.data.unshipped[key]] : undefined

  return (
    <div className="pkg-finder">
      <div className="pkg-controls">
        <label>Search <input type="search" value={query} placeholder="Type a package name…"
          onChange={(event) => { setQuery(event.target.value); setLimit(PAGE_SIZE) }} /></label>
        <label>Verdict <select value={verdict}
          onChange={(event) => { onVerdict(event.target.value); setLimit(PAGE_SIZE) }}>
          <option value={BROUGHT_BACK}>Brought back ({format.format(Object.values(broughtBack).reduce((a, b) => a + b, 0))})</option>
          <option value="">All verdicts ({format.format(rows?.length ?? 0)})</option>
          {counts.map(([tier, count]) => <option key={tier} value={tier}>{pretty(tier)} ({format.format(count)})</option>)}
        </select></label>
      </div>
      {search?.error && <p role="alert">The register could not load.</p>}
      {runError && <p role="alert">The run details could not load. <button type="button"
        onClick={() => { setRunError(false); retry(attempt + 1) }}>Try again</button></p>}
      {!search?.error && (!rows || (!runs && verdict === BROUGHT_BACK && !runError)) &&
        <p role="status">Opening the register…</p>}
      {sorted && visible.length > 0 && <>
        <p className="pkg-count" role="status"><span className="mono">{format.format(sorted.length)}</span> {sorted.length === 1 ? 'entry' : 'entries'}</p>
        <table className="register-table" role="table" aria-labelledby="package-entries-title">
          <thead><tr>{['Name', 'Tier', 'Before → after', 'Rule'].map((label) => <th key={label} scope="col">{label}</th>)}</tr></thead>
          <tbody role="rowgroup">{visible.map(({ key, name, tier }) => {
            const run = runs?.get(key)
            return <tr key={key} role="row">
              <th scope="row" role="rowheader"><Link to={packageUrl(name)}>{name}</Link></th>
              <td role="cell" data-label="Tier"><span className="register-badge" data-brought-back={Object.hasOwn(broughtBack, tier)}>{pretty(tier)}</span></td>
              <td role="cell" data-label="Before → after"><span className="mono">{run?.before?.passed != null && run.after?.passed != null
                ? `${format.format(run.before.passed)} → ${format.format(run.after.passed)}` : '—'}</span></td>
              <td role="cell" data-label="Rule"><span>{run?.ruleChips?.length ? run.ruleChips.map(({ id, title, url }) => {
                const rule = url?.split('/').pop()?.replace(/^[rt]\d+-/, '').replaceAll('-', ' ') ?? title
                return <span className="register-rule" key={id}>{rule}</span>
              }) : '—'}</span></td>
            </tr>
          })}</tbody>
        </table>
        {sorted.length > limit && <button className="register-more" type="button"
          onClick={() => setLimit(limit + PAGE_SIZE)}>Show {PAGE_SIZE} more</button>}
      </>}
      {sorted?.length === 0 && <div role="status">
        {!name ? 'This verdict has no entries.'
          : matches?.length ? <>No matches for {name} under this verdict. <button type="button"
            onClick={() => { onVerdict(''); setLimit(PAGE_SIZE) }}>Search all verdicts</button></>
          : pool?.error ? 'The package index could not load.'
          : !pool?.data ? 'Loading package index…'
          : reason !== undefined ? <>{name} was in the pool, but its check didn’t finish ({reason}).</>
          : <>{name} is outside this package index. The pool covered pure-Python packages with a source archive and a latest release from 2016 through 2021.</>}
      </div>}
    </div>
  )
}
