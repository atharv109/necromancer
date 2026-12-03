import LayerImage from '../../world/LayerImage'
import { useLayoutEffect, useMemo, useRef, useState } from 'react'
import gsap from 'gsap'
import { useData, packageKey, packageUrl } from '../../catalog'
import './ch7.css'

type SearchRow = [name: string, version: string, verdict: string]
type IndexData = { stages: { label: string; count: number }[] }

const REPO = 'https://github.com/atharv109/necromancer'
const MAX_RESULTS = 4
const TIERS: Record<string, string> = {
  revived: 'revived',
  'revived (tests modernized)': 'tests modernized',
  'restored to era': 'restored to era',
}
type Featured = { name: string; tier: string; before?: number; after?: number }
type NameIndex = { names: string[]; reasons: string[]; unshipped: Record<string, number> }

const poolCriteria = 'Latest final PyPI release (or latest release if there was no final) first uploaded from 2016 through 2021, with a source distribution, no platform-specific wheels, and a Python 3 classifier or Requires-Python admitting a sampled Python 3.0–3.13 version (patch 0 or 99). Previously run packages were excluded.'

function oneEdit(query: string, prefix: string) {
  let i = 0
  while (i < query.length && query[i] === prefix[i]) i++
  if (Math.abs(query.length - prefix.length) === 1) {
    const [short, long] = query.length < prefix.length ? [query, prefix] : [prefix, query]
    return short.slice(i) === long.slice(i + 1)
  }
  return query.slice(i + 1) === prefix.slice(i + 1)
    || (query[i] === prefix[i + 1] && query[i + 1] === prefix[i] && query.slice(i + 2) === prefix.slice(i + 2))
}

function matchRows(rows: { key: string; row: SearchRow }[], query: string) {
  const exact = rows.find(({ key }) => key === query)?.row
  const suggestions: SearchRow[] = []
  const fuzzy: SearchRow[] = []
  for (const { key, row } of rows) {
    if (key === query) continue
    if (key.startsWith(query)) {
      suggestions.push(row)
      if (suggestions.length === MAX_RESULTS) break
    } else if (query.length >= 3 && key.length >= query.length - 1 && fuzzy.length < MAX_RESULTS
      && [-1, 0, 1].some((offset) => oneEdit(query, key.slice(0, query.length + offset)))) {
      fuzzy.push(row)
    }
  }
  return { exact, suggestions: [...suggestions, ...fuzzy].slice(0, MAX_RESULTS - Number(Boolean(exact))) }
}

/**
 * Chapter 7 · EXPLORE + LINKS — pinned DAWN ending.
 * One question on the first screen: "Where can you chase this yourself?"
 * Search box over every package (lazy-loaded /data/search.json, links to
 * /pkg/<name>), buttons for the GitHub repo, the full ledger, and the video
 * (clearly marked placeholder — no video URL exists in the repo yet).
 */
export default function Ch7Explore() {
  const rootRef = useRef<HTMLElement>(null)
  const [searchOn, setSearchOn] = useState(false)
  const [query, setQuery] = useState('')
  const idx = useData<IndexData>('index.json')
  const searchResult = useData<SearchRow[]>(searchOn ? 'search.json' : null)
  const pool = useData<NameIndex>(searchOn ? 'name-index.json' : null)
  const featured = useData<Featured[]>('explore-featured.json')
  const checked = idx?.data?.stages.find((stage) => stage.label === 'Checked')?.count
  const rows = useMemo(() => (searchResult?.data ?? [])
    .map((row) => ({ key: packageKey(row[0]), row }))
    .sort((a, b) => Number(Object.hasOwn(TIERS, b.row[2])) - Number(Object.hasOwn(TIERS, a.row[2]))), [searchResult?.data])
  const names = useMemo(() => new Set(pool?.data?.names), [pool?.data])
  const name = query.trim()
  const key = packageKey(name)
  const { exact, suggestions } = useMemo(() => key && rows.length
    ? matchRows(rows, key) : { exact: undefined, suggestions: [] }, [rows, key])
  const reason = pool?.data && Object.hasOwn(pool.data.unshipped, key)
    ? pool.data.reasons[pool.data.unshipped[key]] : 'no completed check recorded'
  const showFeatured = !exact

  useLayoutEffect(() => {
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const root = rootRef.current
    if (!root) return
    const ctx = gsap.context(() => {
      if (reduced) return // instant dawn: everything visible, no pin
      if (window.matchMedia('(max-width: 720px)').matches) {
        gsap.fromTo('.explore-glow', { opacity: 0.25 }, {
          opacity: 0.6,
          scrollTrigger: { trigger: root, start: 'top bottom', end: 'top top', scrub: true },
        })
        return
      }

      const tl = gsap.timeline({
        scrollTrigger: {
          trigger: '.explore-pin',
          start: 'top top',
          end: '+=140%',
          pin: true,
          scrub: 0.6,
          invalidateOnRefresh: true,
        },
      })
      tl
        // the dawn light pools on the world's sun position as the sky opens
        .fromTo('.explore-glow', { opacity: 0.25, scale: 0.9 }, { opacity: 0.6, scale: 1, ease: 'power1.in' }, 0)
        // the end cards arrive with the light
        .from('.explore-head', { opacity: 0, y: 36, ease: 'power2.out', stagger: 0.1 }, 0.08)
        .from('.explore-plaque', { opacity: 0, y: 48, ease: 'power2.out' }, 0.3)
        .from('.explore-links a', { opacity: 0, y: 30, ease: 'power2.out', stagger: 0.08 }, 0.46)
    }, rootRef)
    return () => ctx.revert()
  }, [])
  return (
    <section className="ch ch-explore" id="ch-explore" data-chapter="explore" ref={rootRef}>
      <div className="pin-wrap explore-pin">
        <div className="explore-stage">
          {/* dawn sky + risen ground graves come from the world stage's
              progress crossfades; only the chapter's light remains here */}
          <div className="explore-glow" aria-hidden="true" />
          {/* warm scrim so the type stays readable at dawn */}
          <div className="explore-scrim" aria-hidden="true" />

          <header className="explore-head ch-heading on-dawn">Dawn. Everything is open.</header>
          <p className="explore-head explore-answer">
            Every package, every verdict, the full method — go and see for yourself.
          </p>

          {/* the ledger plaque: search every package */}
          <div className="explore-plaque">
            <LayerImage className="plaque-art" art="plaque-crypt" alt="" loading="lazy" aria-hidden="true" />
            <search className="plaque-inside" aria-label="Package lookup">
              <label className="plaque-label" htmlFor="explore-search">Look up any package</label>
              <input
                id="explore-search"
                className="explore-search"
                type="search"
                name="package"
                autoCapitalize="none"
                spellCheck={false}
                placeholder="Type a package name…"
                autoComplete="off"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                onFocus={() => setSearchOn(true)}
              />
              {name && !exact && (
                <p className="explore-message" role="status">
                  {searchResult?.error || pool?.error ? 'The package index could not load.'
                    : !searchResult?.data || !pool?.data ? 'Loading package index…'
                    : names.has(key) ? <>{name} was in our pool but couldn’t be checked ({reason}).</>
                    : <>{name} isn’t in the necropolis. {poolCriteria}</>}
                </p>
              )}
              {(exact || suggestions.length > 0) && (
                <ul className="explore-results" aria-label="Matching packages">
                  {[...(exact ? [exact] : []), ...suggestions].map(([resultName, , verdict]) => (
                    <li key={resultName}>
                      <a className="explore-hit" href={packageUrl(resultName)}>
                        <span className="hit-name">{resultName}</span>
                        <span className="hit-meta" data-revived={Object.hasOwn(TIERS, verdict)}>
                          {TIERS[verdict] ?? verdict.replaceAll('_', ' ')}
                        </span>
                      </a>
                    </li>
                  ))}
                </ul>
              )}
              {showFeatured && featured?.data && (
                <div className="explore-featured">
                  <p>Try one that rose:</p>
                  <ul>
                    {featured.data.map(({ name, before, after }) => (
                      <li key={name}>
                        <a href={packageUrl(name)}>
                          {name}{before != null && after != null && <> <span>{before} → {after}</span></>}
                        </a>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
              <a className="explore-command" href={REPO}>
                Run it yourself: <code>uv run necro revive {/^[a-z0-9][a-z0-9-]*$/i.test(key) ? key : '<package>'}</code>
              </a>
            </search>
          </div>

          {/* the three doors out of the story */}
          <nav className="explore-links" aria-label="Explore further">
            <a className="explore-door" href={REPO} target="_blank" rel="noopener noreferrer">
              <span className="door-title">GitHub repo</span>
              <span className="door-sub">Every rule, hook and run</span>
            </a>
            <a className="explore-door" href="/ledger">
              <span className="door-title">The full ledger</span>
              <span className="door-sub">
                {checked != null ? `${checked.toLocaleString()} packages, one by one` : 'Packages, one by one'}
              </span>
            </a>
            <a className="explore-door" href="https://example.org/necromancer-video-placeholder" data-placeholder="true" onClick={(e) => e.preventDefault()}>
              <span className="door-title">The video</span>
              <span className="door-sub">Placeholder — the real link arrives Dec 3</span>
            </a>
          </nav>
        </div>
      </div>
    </section>
  )
}
