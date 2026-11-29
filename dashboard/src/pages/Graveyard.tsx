import { lazy, Suspense, useDeferredValue, useEffect, useMemo, useRef, useState } from 'react'
import { useWindowVirtualizer } from '@tanstack/react-virtual'
import { Link } from 'react-router-dom'
import { packageUrl, useData } from '../catalog'

type Package = [name: string, version: string, status: string]
type Row = { heading: string; count: number } | { items: Package[] }
const priorities = [
  'revived (behavior-matched)', 'revived (tests modernized)', 'revived', 'restored to era',
  'alive (matches era)', 'alive (behavior-verified)', 'alive (no rule applied)',
  'partial', 'failed', 'blocked', 'already_works',
]
const number = new Intl.NumberFormat()
const Machine = lazy(() => import('../machine/Machine'))
type Featured = { name: string; before?: number; after?: number; tier: string }

function groupRows(packages: Package[], query: string, columns: number): Row[] {
  const groups = new Map<string, Package[]>()
  for (const item of packages) {
    const name = item[0].toLowerCase()
    if (query && !name.includes(query)) continue
    const key = query ? (name.startsWith(query) ? 'Prefix matches' : 'Other matches') : item[2]
    const group = groups.get(key) ?? []
    group.push(item)
    groups.set(key, group)
  }
  const order = query ? ['Prefix matches', 'Other matches'] :
    [...priorities, ...[...groups.keys()].filter((key) => !priorities.includes(key)).sort()]
  const rows: Row[] = []
  for (const heading of order) {
    const items = groups.get(heading)
    if (!items?.length) continue
    rows.push({ heading, count: items.length })
    for (let start = 0; start < items.length; start += columns) {
      rows.push({ items: items.slice(start, start + columns) })
    }
  }
  return rows
}

export function Graveyard() {
  const funnel = useData<{ stages: { label: string; count: number }[]; broughtBack: Record<string, number> }>('index.json')
  const featured = useData<Featured[]>('featured.json')
  const [search, setSearch] = useState('')
  const query = useDeferredValue(search.trim().toLowerCase())
  const [loadSearch, setLoadSearch] = useState(false)
  const [near, setNear] = useState(false)
  const [columns, setColumns] = useState(4)
  const [offset, setOffset] = useState(0)
  const catalog = useRef<HTMLDivElement>(null)
  const local = useData<Package[]>(near ? 'graveyard.json' : null)
  const searchable = useData<Package[]>(loadSearch ? 'search.json' : null)
  const result = query ? searchable : local
  const rows = useMemo(() => groupRows(result?.data ?? [], query, columns), [result?.data, query, columns])
  useEffect(() => {
    const node = catalog.current
    if (!node) return
    const observer = new IntersectionObserver(([entry]) => {
      if (entry.isIntersecting) {
        setNear(true)
        observer.disconnect()
      }
    }, { rootMargin: '600px' })
    observer.observe(node)
    const measure = () => {
      setOffset(node.getBoundingClientRect().top + window.scrollY)
      setColumns(innerWidth < 600 ? 1 : innerWidth < 1000 ? 2 : 4)
    }
    const resize = new ResizeObserver(measure)
    resize.observe(node.parentElement!)
    window.addEventListener('resize', measure)
    measure()
    return () => {
      observer.disconnect()
      resize.disconnect()
      window.removeEventListener('resize', measure)
    }
  }, [])
  const virtual = useWindowVirtualizer({
    count: rows.length,
    scrollMargin: offset,
    estimateSize: (index) => 'heading' in rows[index] ? 64 : 148,
    overscan: 5,
  })
  const counts = Object.fromEntries(funnel?.data?.stages.map(({ label, count }) => [label, count]) ?? [])
  Object.assign(counts, funnel?.data?.broughtBack)
  return (
    <main className="ledger graveyard" id="content">
      <section className="home-hero" aria-label="Necromancer project results">
        <div className="hero-copy">
          <p className="eyebrow">Python 3.8 → 3.13</p>
          <h1><em>{counts['Brought back']?.toLocaleString() ?? '—'}</em> Python packages brought back from the dead</h1>
          <p>Necromancer finds packages that worked in their release era, applies compatibility rules and runs their own tests again on Python 3.13.</p>
          <Link className="primary-link" to="/score">Follow the full funnel →</Link>
        </div>
        <Suspense fallback={<div className="machine-placeholder" />}><Machine counts={counts} /></Suspense>
      </section>
      <section className="featured">
        <h2>Featured revivals</h2>
        <div className="feature-grid">{featured?.data?.map(({ name, before, after, tier }) => (
          <Link className="feature-card" key={name} to={packageUrl(name)}>
            <span>{tier}</span><strong>{name}</strong>
            <span>{before ?? '—'} → {after ?? '—'} tests passed</span>
          </Link>
        ))}</div>
      </section>
      <section className="graveyard-catalog" aria-labelledby="graveyard-heading">
      <h2 id="graveyard-heading">The graveyard</h2>
      <label className="catalog-search">
        Search packages
        <input type="search" value={search} onFocus={() => setLoadSearch(true)}
          onChange={(event) => { setLoadSearch(true); setSearch(event.target.value) }} placeholder="Package name" />
      </label>
      {result?.error ? <p role="alert">Could not load the ledger. {result.error}</p> : null}
      {(near || query) && !result ? <p role="status">Loading packages…</p> : null}
      {result?.data && !rows.length ? <p role="status">No matching packages.</p> : null}
      <div className="catalog-scroll" ref={catalog} role="region" aria-label="Package results">
        <div style={{ height: virtual.getTotalSize(), position: 'relative' }}>
          {virtual.getVirtualItems().map(({ index, start, size }) => {
            const row = rows[index]
            return (
              <div key={index} className="catalog-row" style={{ height: size, transform: `translateY(${start - offset}px)` }}>
                {'heading' in row ? (
                  <h2 className="gv-group-head" data-group={row.heading}>
                    {row.heading.replaceAll('_', ' ')} <span className="gv-count mono">{number.format(row.count)}</span>
                  </h2>
                ) : (
                  <div className="catalog-stones">
                    {row.items.map(([name, version, status]) => (
                      <Link className="alive-card catalog-stone" data-status={status} to={packageUrl(name)} key={name} title={name}>
                        <span className="grave-mark" aria-hidden="true" />
                        <span className="alive-name">{name}</span>
                        {version && <span className="alive-version mono">v{version}</span>}
                      </Link>
                    ))}
                  </div>
                )}
              </div>
            )
          })}
        </div>
      </div>
      </section>
    </main>
  )
}
