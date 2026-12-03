import { Link } from 'react-router-dom'
import { packageUrl, useData } from '../catalog'
import { SubPage } from './SubPage'
import './crypt.css'

type Result = { name: string; before?: number; after?: number }

/** The Crypt — every package entombed by one stale versioneer.py, ranked by tests recovered. */
export default function Versioneer() {
  const result = useData<{ url?: string; rule: string; rows: Result[] }>('versioneer.json')
  const data = result?.data
  const rows = (data?.rows ?? [])
    .slice()
    .sort((a, b) => ((b.after ?? 0) - (b.before ?? 0)) - ((a.after ?? 0) - (a.before ?? 0)))
  return (
    <SubPage grainId="pg-crypt" className="crypt-page">
      <header className="crypt-plaque">
        <h1>{data ? `One stale versioneer.py file broke ${data.rows.length} packages` : 'The Crypt'}</h1>
      </header>
      {result?.error && <p role="alert">Could not load the crypt. {result.error}</p>}
      {!result && <p role="status">Opening the crypt…</p>}
      {data && <>
        <p className="crypt-lede">
          Each stone shows tests passing before → after.
          {data.url && <> <a className="tap" href={data.url} title={data.rule}>Read the rule’s spec</a></>}
        </p>
        <ul className="crypt-stones sub-section">
          {rows.map(({ name, before, after }) => (
            <li key={name}>
              <Link className="crypt-stone" to={packageUrl(name)}>
                <span className="crypt-stone-name">{name}</span>
                {before !== undefined && after !== undefined && (
                  <span className="crypt-stone-tally" aria-label={`${before} tests passing before, ${after} after`}>
                    {before} → <b>{after}</b>
                  </span>
                )}
              </Link>
            </li>
          ))}
        </ul>
      </>}
    </SubPage>
  )
}
