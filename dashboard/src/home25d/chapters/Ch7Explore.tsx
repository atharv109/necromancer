import LayerImage from '../../world/LayerImage'
import { useLayoutEffect, useRef, useState } from 'react'
import gsap from 'gsap'
import { useData, packageUrl } from '../../catalog'
import './ch7.css'

type SearchRow = [name: string, version: string, verdict: string]
type IndexData = { stages: { label: string; count: number }[] }

const REPO = 'https://github.com/atharv109/necromancer'
const MAX_RESULTS = 8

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
  // search.json is ~4.8 MB; only fetch it once the chapter is actually entered
  const searchResult = useData<SearchRow[]>(searchOn ? 'search.json' : null)
  const rows = searchResult?.data
  const checked = idx?.data?.stages?.find((s) => s.label === 'Checked')?.count

  useLayoutEffect(() => {
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const root = rootRef.current
    if (!root) return
    const observer = new IntersectionObserver(([entry]) => {
      if (entry.isIntersecting) {
        setSearchOn(true)
        observer.disconnect()
      }
    }, { rootMargin: '50% 0px' })
    observer.observe(root)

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
    return () => {
      observer.disconnect()
      ctx.revert()
    }
  }, [])
  // reveal/pin starts are recomputed by Home25D's single deferred refresh
  const results = rows && query.trim().length > 0
    ? rows.filter((r) => r[0].toLowerCase().includes(query.trim().toLowerCase())).slice(0, MAX_RESULTS)
    : []
  const foundCount = rows && query.trim().length > 0
    ? rows.reduce((n, r) => n + (r[0].toLowerCase().includes(query.trim().toLowerCase()) ? 1 : 0), 0)
    : 0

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
            <div className="plaque-inside">
              <label className="plaque-label" htmlFor="explore-search">Look up any package</label>
              <input
                id="explore-search"
                className="explore-search"
                type="search"
                placeholder="Type a package name…"
                autoComplete="off"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                onFocus={() => setSearchOn(true)}
              />
              {rows ? (
                <div className="explore-results" role="list">
                  {results.map(([name, version, verdict]) => (
                    <a key={name} className="explore-hit" role="listitem" href={packageUrl(name)}>
                      <span className="hit-name">{name}</span>
                      <span className="hit-meta">{version} · {verdict}</span>
                    </a>
                  ))}
                  {query.trim() && (
                    <p className="explore-count">
                      {foundCount === 0
                        ? 'No package by that name in the ledger.'
                        : `${foundCount} package${foundCount === 1 ? '' : 's'} in the ledger${foundCount > MAX_RESULTS ? ` — showing ${MAX_RESULTS}` : ''}`}
                    </p>
                  )}
                </div>
              ) : (
                <p className="explore-count">{searchResult?.error ? 'The ledger could not load.' : 'The ledger is walking over…'}</p>
              )}
            </div>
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
                {rows && checked != null
                  ? `${rows.length.toLocaleString()} packages: the ${checked.toLocaleString()} the funnel checked, plus ${(rows.length - checked).toLocaleString()} revived before it`
                  : 'Every package, one by one'}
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
