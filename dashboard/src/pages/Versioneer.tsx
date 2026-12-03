import { Link } from 'react-router-dom'
import { packageUrl, useData } from '../catalog'
import { WorldBackdrop } from '../components/WorldBackdrop'

type Rule = { id: string; title: string; url?: string }
type Result = { name: string; before?: number; after?: number; rules: Rule[] }

/** The Crypt — every package entombed by one stale versioneer.py, ranked by tests recovered. */
export default function Versioneer() {
  const result = useData<{ url?: string; rule: string; rows: Result[] }>('versioneer.json')
  const rows = (result?.data?.rows ?? [])
    .slice()
    .sort((a, b) => ((b.after ?? 0) - (b.before ?? 0)) - ((a.after ?? 0) - (a.before ?? 0)))
  return (
    <main className="ledger" id="content">
      <WorldBackdrop grainId="pg-crypt" />
      <h1 className="ledger-title">The Crypt</h1>
      <p className="saved-note">What one stale versioneer.py buried — and what we brought back.</p>
      {result?.error && <p role="alert">Could not load the crypt. {result.error}</p>}
      {!result && <p role="status">Opening the crypt…</p>}
      {result?.data && <>
        <p>
          <strong>{result.data.rows.length} packages brought back</strong>
          {' '}through this one stale file, by the rule <a href={result.data.url}>{result.data.rule}</a>.
        </p>
        <ul className="crypt-grid">{rows.map(({ name, before, after, rules }) => {
          const recovered = (after ?? 0) - (before ?? 0)
          return (
            <li className="crypt-card" key={name}>
              <Link className="crypt-name" to={packageUrl(name)}>{name}</Link>
              <strong className="crypt-tally">{before ?? '—'} → {after ?? '—'} passed</strong>
              {rules.map((rule) => rule.url
                ? <a className="chip" href={rule.url} key={rule.id} title={rule.title}>{rule.title}</a>
                : <span className="chip" key={rule.id} title={rule.title}>{rule.title}</span>)}
              <p className="crypt-note">{recovered > 0 ? `${recovered} tests recovered` : 'tests not recorded'}</p>
            </li>
          )
        })}</ul>
      </>}
    </main>
  )
}
