import { useLayoutEffect, useRef, useState } from 'react'
import gsap from 'gsap'
import { ScrollTrigger } from 'gsap/ScrollTrigger'
import { useData, packageUrl } from '../../catalog'
import './ch7.css'

type SearchRow = [name: string, version: string, verdict: string]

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
  const stRef = useRef<ScrollTrigger | null>(null)
  const [searchOn, setSearchOn] = useState(false)
  const [query, setQuery] = useState('')
  // search.json is ~4.8 MB; only fetch it once the chapter is actually entered
  const searchResult = useData<SearchRow[]>(searchOn ? 'search.json' : null)
  const rows = searchResult?.data

  useLayoutEffect(() => {
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const root = rootRef.current
    if (!root) return
    if (!reduced) {
      // arm the dawn search the first time the chapter nears the viewport
      const io = new IntersectionObserver(
        (entries) => {
          if (entries.some((e) => e.isIntersecting)) {
            setSearchOn(true)
            io.disconnect()
          }
        },
        { rootMargin: '50% 0px' },
      )
      io.observe(root)
    }

    const ctx = gsap.context(() => {
      if (reduced) return // instant dawn: everything visible, no pin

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
      stRef.current = tl.scrollTrigger ?? null
      tl
        // the sun climbs: the plate drifts into place until the horizon sits
        .fromTo('.explore-sky', { yPercent: 6, scale: 1.08 }, { yPercent: 0, scale: 1, ease: 'none' }, 0)
        .fromTo('.explore-glow', { opacity: 0.25, scale: 0.9 }, { opacity: 0.6, scale: 1, ease: 'power1.in' }, 0)
        // the end cards arrive with the light
        .from('.explore-head', { opacity: 0, y: 36, ease: 'power2.out', stagger: 0.1 }, 0.08)
        .from('.explore-plaque', { opacity: 0, y: 48, ease: 'power2.out' }, 0.3)
        .from('.explore-links a', { opacity: 0, y: 30, ease: 'power2.out', stagger: 0.08 }, 0.46)
        .from('.explore-ghost', { opacity: 0, x: 60, ease: 'power2.out' }, 0.4)
    }, rootRef)
    return () => ctx.revert()
  }, [])

  // This chapter's effects run BEFORE Home25D's (child-first), so the hero's
  // pin-spacer lands after our trigger computed its start, and every late
  // layout shift (fonts, sibling data) moves it again. A global
  // ScrollTrigger.refresh() left our start stale in dev; recompute our own
  // instances: one tick after mount, then once fonts and the full load are in.
  useLayoutEffect(() => {
    let cancelled = false
    let timer: number | undefined
    const refresh = () => {
      if (!cancelled) stRef.current?.refresh()
    }
    const debounced = () => {
      window.clearTimeout(timer)
      timer = window.setTimeout(refresh, 250)
    }
    const raf = requestAnimationFrame(() => requestAnimationFrame(refresh))
    document.fonts?.ready?.then(refresh)
    window.addEventListener('load', refresh)
    window.addEventListener('resize', debounced)
    return () => {
      cancelled = true
      cancelAnimationFrame(raf)
      window.clearTimeout(timer)
      window.removeEventListener('load', refresh)
      window.removeEventListener('resize', debounced)
    }
  }, [])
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
          {/* the dawn plate: sun rising on the left horizon, chapel on the hill */}
          <div className="layer explore-sky">
            <img src="/art/sky-dawn.webp" alt="" fetchPriority="high" />
          </div>
          <div className="explore-glow" aria-hidden="true" />
          {/* the risen graves, already standing in the light */}
          <div className="layer explore-graves">
            <img src="/art/graves-risen.webp" alt="" loading="lazy" />
          </div>
          {/* warm scrim so the type stays readable at dawn */}
          <div className="explore-scrim" aria-hidden="true" />

          <header className="explore-head ch-heading on-dawn">Dawn. Everything is open.</header>
          <p className="explore-head explore-answer">
            Every package, every verdict, the full method — go and see for yourself.
          </p>

          {/* the ledger plaque: search every package */}
          <div className="explore-plaque">
            <img className="plaque-art" src="/art/plaque-crypt.webp" alt="" loading="lazy" aria-hidden="true" />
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
                <p className="explore-count">The ledger is walking over…</p>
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
              <span className="door-sub">All {rows ? rows.length.toLocaleString() : '…'} packages, one by one</span>
            </a>
            <a className="explore-door" href="https://example.org/necromancer-video-placeholder" data-placeholder="true" onClick={(e) => e.preventDefault()}>
              <span className="door-title">The video</span>
              <span className="door-sub">Placeholder — the real link arrives Dec 3</span>
            </a>
          </nav>

          {/* the ghost waves goodbye at dawn */}
          <div className="mascot explore-ghost" aria-hidden="true">
            <img src="/art/ghost-wave.webp" alt="" width="168" height="192" loading="lazy" />
          </div>
        </div>
      </div>
    </section>
  )
}
