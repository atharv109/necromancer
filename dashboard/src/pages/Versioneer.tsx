import { Link } from 'react-router-dom'
import { packageUrl, useData } from '../catalog'

type Rule = { id: string; title: string; url?: string }
type Result = { name: string; before?: number; after?: number; rules: Rule[] }

export default function Versioneer() {
  const result = useData<{ url?: string; rule: string; rows: Result[] }>('versioneer.json')
  return (
    <main className="ledger" id="content">
      <h1 className="ledger-title">Versioneer</h1>
      {result?.error && <p role="alert">Could not load Versioneer results. {result.error}</p>}
      {!result && <p role="status">Loading Versioneer results…</p>}
      {result?.data && <>
        <h2>{result.data.rows.length} packages brought back</h2>
        <p>Each package had a bundled <code>versioneer.py</code> changed by the <a href={result.data.url}>{result.data.rule}</a> rule.</p>
        <ul className="versioneer-list">{result.data.rows.map(({ name, before, after, rules }) => (
          <li key={name}>
            <Link to={packageUrl(name)}>{name}</Link>
            <strong>{before ?? '—'} → {after ?? '—'} passed</strong>
            <div className="file-links">{rules.map((rule) => rule.url
              ? <a className="chip" href={rule.url} key={rule.id}>{rule.title}</a>
              : <span className="chip" key={rule.id}>{rule.title}</span>)}</div>
          </li>
        ))}</ul>
      </>}
    </main>
  )
}
