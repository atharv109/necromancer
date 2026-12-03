import { useEffect, useMemo, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { packageKey, packageShard, packageUrl, useData } from '../catalog'

type Row = [name: string, version: string, tier: string]

const PAGE_ROWS = 24
const pretty = (tier: string) => tier.replaceAll('_', ' ')
const isLife = (tier: string) => tier === 'revived' || tier === 'restored to era' || tier === 'alive (matches era)' || tier.startsWith('revived (tests')
const isDeath = (tier: string) => tier === 'failed' || tier === 'blocked' || tier === 'engine_abort' || tier === 'partial'

type RunTally = { before?: { passed?: number }; after?: { passed?: number } }

function PackageEntry({ name, tier }: { name: string; tier: string }) {
  const entry = useRef<HTMLLIElement>(null)
  const [visible, setVisible] = useState(false)
  const hasRun = isLife(tier) || isDeath(tier) || tier === 'already_works'
  const key = packageKey(name)
  const shard = useData<Record<string, RunTally>>(hasRun && visible ? `packages/${packageShard(key)}.json` : null)
  const tally = shard?.data?.[key]

  useEffect(() => {
    if (!entry.current || !hasRun) return
    const observer = new IntersectionObserver(([row]) => {
      if (row.isIntersecting) {
        setVisible(true)
        observer.disconnect()
      }
    }, { rootMargin: '150px' })
    observer.observe(entry.current)
    return () => observer.disconnect()
  }, [hasRun])

  return (
    <li ref={entry} className="pkg-entry">
      <Link to={packageUrl(name)}>{name}</Link>
      <span>{pretty(tier)}</span>
      <span className="mono pkg-tally">
        {hasRun && !shard
          ? '…'
          : tally?.before?.passed !== undefined && tally.after?.passed !== undefined
            && <>{tally.before.passed} → {tally.after.passed} passed</>}
      </span>
    </li>
  )
}

export function PackageSearch() {
  const result = useData<Row[]>('search.json')
  const [query, setQuery] = useState('')
  const [tier, setTier] = useState('')
  const [page, setPage] = useState(0)
  const rows = result?.data

  // Verdict options in the order the import first shows them — no typed list.
  const tiers = useMemo(() => {
    if (!rows) return []
    const seen: string[] = []
    for (const row of rows) if (!seen.includes(row[2])) seen.push(row[2])
    return seen
  }, [rows])

  const filtered = useMemo(() => {
    if (!rows) return []
    const q = query.trim().toLowerCase()
    return rows.filter((row) => (!tier || row[2] === tier) && (!q || row[0].toLowerCase().includes(q)))
  }, [rows, query, tier])

  const pages = Math.max(1, Math.ceil(filtered.length / PAGE_ROWS))
  const safePage = Math.min(page, pages - 1)
  const view = filtered.slice(safePage * PAGE_ROWS, safePage * PAGE_ROWS + PAGE_ROWS)

  return (
    <section className="pkg-finder grain" aria-label="The register, entry by entry">
      <div className="pkg-controls">
        <label>
          <span>Search</span>
          <input type="search" value={query}
            placeholder="type a package name…"
            onChange={(event) => { setQuery(event.target.value); setPage(0) }} />
        </label>
        <label>
          <span>Verdict</span>
          <select value={tier} onChange={(event) => { setTier(event.target.value); setPage(0) }}>
            <option value="">all</option>
            {tiers.map((entry) => <option key={entry} value={entry}>{pretty(entry)}</option>)}
          </select>
        </label>
      </div>
      {result?.error && <p role="alert">The register could not load. {result.error}</p>}
      {rows && (
        <p className="pkg-count mono" role="status">
          {filtered.length.toLocaleString()} match{filtered.length === 1 ? '' : 'es'}
          {query || tier ? <> &middot; page {safePage + 1} of {pages.toLocaleString()}</> : null}
        </p>
      )}
      {!rows && !result?.error && <p role="status">Opening the register…</p>}
      <ol className="pkg-list">
        {view.map(([name, version, rowTier]) => (
          <PackageEntry key={name + version} name={name} tier={rowTier} />
        ))}
      </ol>
      {pages > 1 && (
        <nav className="pkg-pager" aria-label="Register pages">
          <button type="button" disabled={safePage === 0} onClick={() => setPage(safePage - 1)}>&larr; Previous</button>
          <span className="mono">page {safePage + 1} of {pages.toLocaleString()}</span>
          <button type="button" disabled={safePage >= pages - 1} onClick={() => setPage(safePage + 1)}>Next &rarr;</button>
        </nav>
      )}
    </section>
  )
}
