import { useDeferredValue, useMemo, useRef, useState } from 'react'
import { useVirtualizer } from '@tanstack/react-virtual'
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
const columns = 4

function groupRows(packages: Package[], query: string): Row[] {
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
  const result = useData<Package[]>('search.json')
  const [search, setSearch] = useState('')
  const query = useDeferredValue(search.trim().toLowerCase())
  const scroll = useRef<HTMLDivElement>(null)
  const rows = useMemo(() => groupRows(result?.data ?? [], query), [result?.data, query])
  const virtual = useVirtualizer({
    count: rows.length,
    getScrollElement: () => scroll.current,
    estimateSize: (index) => 'heading' in rows[index] ? 48 : 92,
    overscan: 5,
  })
  return (
    <main className="stage graveyard ledger">
      <div className="moon" aria-hidden="true" />
      <div className="hill" aria-hidden="true" />
      <header className="gv-header">
        <h1 className="gv-title">Necromancer</h1>
        <p className="gv-sub">The graveyard of Python packages</p>
      </header>
      <label className="catalog-search">
        Search packages
        <input type="search" value={search} onChange={(event) => {
          setSearch(event.target.value)
          scroll.current?.scrollTo(0, 0)
        }} placeholder="Package name" />
      </label>
      {result?.error ? <p role="alert">Could not load the ledger. {result.error}</p> : null}
      {!result ? <p role="status">Consulting the ledger…</p> : null}
      {result?.data && !rows.length ? <p role="status">No matching packages.</p> : null}
      <div className="catalog-scroll" ref={scroll} tabIndex={0} aria-label="Package results">
        <div style={{ height: virtual.getTotalSize(), position: 'relative' }}>
          {virtual.getVirtualItems().map(({ index, start, size }) => {
            const row = rows[index]
            return (
              <div key={index} className="catalog-row" style={{ height: size, transform: `translateY(${start}px)` }}>
                {'heading' in row ? (
                  <h2 className="gv-group-head" data-group={row.heading}>
                    {row.heading.replaceAll('_', ' ')} <span className="gv-count mono">{number.format(row.count)}</span>
                  </h2>
                ) : (
                  <div className="catalog-stones">
                    {row.items.map(([name, version, status]) => (
                      <Link className="alive-card catalog-stone" data-status={status} to={packageUrl(name)} key={name} title={name}>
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
    </main>
  )
}
