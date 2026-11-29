import { Link } from 'react-router-dom'
import { packageUrl, useData } from '../catalog'

export default function Versioneer() {
  const result = useData<{ url?: string; rule: string; rows: { name: string; status: string; run_id: string }[] }>('versioneer.json')
  return (
    <main className="ledger">
      <h1 className="ledger-title">Versioneer</h1>
      <p>Package results where the ConfigParser rule fired and the same result row mentions Versioneer.</p>
      {result?.error && <p role="alert">Could not load Versioneer results. {result.error}</p>}
      {!result && <p role="status">Loading Versioneer results…</p>}
      {result?.data && (
        <>
          {result.data.url && <a href={result.data.url}>{result.data.rule}</a>}
          {result.data.rows.length ? (
            <ul>{result.data.rows.map(({ name, status, run_id }) => (
              <li key={run_id}><Link to={packageUrl(name)}>{name}</Link> · {status.replaceAll('_', ' ')}</li>
            ))}</ul>
          ) : <p>No result row records both the rule firing and a Versioneer mention.</p>}
          <p>A revival attributable to a bundled <code>versioneer.py</code> remains unverified.</p>
        </>
      )}
    </main>
  )
}
