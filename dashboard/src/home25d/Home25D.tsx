import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import gsap from 'gsap'
import { ScrollTrigger } from 'gsap/ScrollTrigger'
import Lenis from 'lenis'
import { useData } from '../catalog'
import { GATE } from './geometry'
import './home25d.css' // before chapter imports: chapter css must be able to override shell primitives
import Ch2How from './chapters/Ch2How'
import Ch3Ezodf from './chapters/Ch3Ezodf'
import Ch4Rising from './chapters/Ch4Rising'
import Ch5Spellbook from './chapters/Ch5Spellbook'
import Ch6Kiro from './chapters/Ch6Kiro'
import Ch7Explore from './chapters/Ch7Explore'

type IndexData = {
  stages: { label: string; count: number }[]
  broughtBack?: Record<string, number>
}

gsap.registerPlugin(ScrollTrigger)

// sort must precede refresh: the triggers' cached order predates the
// pin-spacers, and refresh() only accumulates spacer heights in sort
// order — an unsorted pass leaves later starts short by the surpluses
const refreshAll = () => {
  ScrollTrigger.sort()
  ScrollTrigger.refresh()
}

const CHAPTERS = [
  { id: 'hero', name: 'The Gate' },
  { id: 'how', name: 'The Rite' },
  { id: 'demo', name: 'The Clearing' },
  { id: 'rising', name: 'The Rising' },
  { id: 'spellbook', name: 'The Spellbook' },
  { id: 'kiro', name: 'Built with Kiro' },
  { id: 'explore', name: 'Explore' },
]

// cursor ghost pose per chapter, keyed by the rail's chapter id
const GHOST_POSES: Record<string, string> = {
  hero: '/art/ghost.webp',
  how: '/art/ghost.webp',
  demo: '/art/ghost-point.webp',
  rising: '/art/ghost.webp',
  spellbook: '/art/ghost-sit.webp',
  kiro: '/art/ghost.webp',
  explore: '/art/ghost-wave.webp',
}

export default function Home25D() {
  const rootRef = useRef<HTMLDivElement | null>(null)
  const ghostRef = useRef<HTMLDivElement | null>(null)
  const lightRef = useRef<HTMLDivElement | null>(null)
  // children first create their ScrollTriggers, then this component inserts the
  // hero pin-spacer — measured that way round, every chapter start lands short
  // by the spacer heights above it and ScrollTrigger.refresh() does not repair
  // them. Gate the chapters behind a double-rAF instead: this component's
  // layout effect (hero pin-spacer + rail) runs first, then chapters mount with
  // the final layout already in place and their starts are born correct.
  const [chaptersIn, setChaptersIn] = useState(
    () => typeof window === 'undefined' || window.matchMedia('(prefers-reduced-motion: reduce)').matches,
  )

  const data = useData<IndexData>('index.json')?.data
  const total = data?.stages?.find((s) => s.label === 'Brought back')?.count

  useLayoutEffect(() => {
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const root = rootRef.current
    if (!root) return
    if (reduced) root.classList.add('reduced')

    const ctx = gsap.context(() => {
      let lenis: Lenis | undefined
      if (!reduced) {
        lenis = new Lenis({ lerp: 0.11 })
        lenis.on('scroll', ScrollTrigger.update)
        gsap.ticker.add((time) => lenis?.raf(time * 1000))
        gsap.ticker.lagSmoothing(0)
      }
      ;(root as HTMLDivElement & { _lenis?: Lenis })._lenis = lenis
      // debug hook for the integration probe scripts (harmless in prod)
      ;(window as unknown as { __ST?: unknown }).__ST = ScrollTrigger

      // rail: the active chapter follows the section under screen centre.
      // Driven from the gsap ticker, not a ScrollTrigger trigger — update
      // events proved unreliable here, and 42 viewport-rect reads per frame
      // is cheap insurance for a control that must never go dark.
      let ghostSlot = 0
      const poseGhost = (chapter: string) => {
        const g = ghostRef.current
        if (!g) return
        // one-ghost rule: every chapter stages its own ghost sprite, so the
        // cursor ghost only stays on during the hero and retires elsewhere
        g.classList.toggle('solo-hidden', chapter !== 'hero')
        const next = GHOST_POSES[chapter] ?? GHOST_POSES.hero
        if (g.dataset.pose === next) return
        g.dataset.pose = next
        const imgs = g.querySelectorAll('img')
        const hide = imgs[ghostSlot]
        ghostSlot = 1 - ghostSlot
        const show = imgs[ghostSlot]
        hide.style.opacity = '0'
        show.setAttribute('src', next)
        show.style.opacity = '1'
      }
      const railUpdate = () => {
        const mid = window.innerHeight * 0.5
        let activeId = ''
        document.querySelectorAll<HTMLElement>('.home25d .ch').forEach((section) => {
          const r = section.getBoundingClientRect()
          // viewport-space test: correct for pinned (fixed) and unpinned sections alike,
          // offsetTop breaks for pinned sections (relative to the pin-spacer)
          if (r.top <= mid && r.bottom > mid) activeId = section.id.replace('ch-', '')
        })
        document.querySelectorAll<HTMLButtonElement>('.home25d .rail button').forEach((b) => {
          b.classList.toggle('active', b.dataset.ch === activeId)
        })
        poseGhost(activeId)
      }
      gsap.ticker.add(railUpdate)

      if (reduced) {
        gsap.set('.door-l', { rotationY: -108 })
        gsap.set('.door-r', { rotationY: 108 })
        gsap.set('.gate-glow', { opacity: 0.5 })
        return
      }

      // ---------- HERO: pinned camera pass through the gate ----------
      const heroTl = gsap.timeline({
        scrollTrigger: {
          trigger: '.ch-hero',
          start: 'top top',
          end: '+=260%',
          pin: true,
          scrub: 0.6,
          invalidateOnRefresh: true,
        },
      })
      heroTl
        .to('.door-l', { rotationY: -105, ease: 'power2.in', duration: 0.79 }, 0.04)
        .to('.door-r', { rotationY: 105, ease: 'power2.in', duration: 0.79 }, 0.04)
        .to('.gate-glow', { opacity: 0.55, ease: 'power1.in', duration: 0.9 }, 0.1)
        .fromTo('.gate-wrap', { scale: 1 }, { scale: 2.3, ease: 'power1.in', duration: 0.833 }, 0)
        .fromTo('.layer-silh', { scale: 1, yPercent: 0 }, { scale: 1.28, yPercent: 8, ease: 'power1.in', duration: 0.833 }, 0)
        .fromTo('.layer-sky', { scale: 1.02 }, { scale: 1.14, ease: 'none', duration: 0.833 }, 0)
        // hero copy leaves within the first ~25% of the pass (t76 tweak)
        .to('.hero-text', { opacity: 0, yPercent: -14, ease: 'power2.out', duration: 0.25 }, 0)
        .to('.scroll-cue', { opacity: 0, ease: 'none', duration: 0.12 }, 0)
        // the exit bridge: night rises over the gate's bottom edge just before release
        .to('.hero-bridge', { opacity: 1, ease: 'power1.in', duration: 0.06 }, 0.93)
    }, rootRef)
    // refresh once all chapter components have mounted their ScrollTriggers
    ScrollTrigger.refresh()
    return () => ctx.revert()
    // deps intentionally empty: reverting/recreating this context when index.json
    // lands (total changes undefined -> 280) rips the hero pin-spacer out and
    // reinserts it, which desyncs every chapter trigger's stored start; `total`
    // is only read during render for the hero meta line
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  useEffect(() => {
    if (chaptersIn) return
    const raf = requestAnimationFrame(() => requestAnimationFrame(() => setChaptersIn(true)))
    return () => cancelAnimationFrame(raf)
  }, [chaptersIn])

  useEffect(() => {
    let cancelled = false
    let timer: number | undefined
    const refresh = () => {
      if (!cancelled) refreshAll()
    }
    const debounced = () => {
      window.clearTimeout(timer)
      timer = window.setTimeout(refresh, 250)
    }
    // child-first mount: chapter triggers compute their starts before this
    // component's hero pin-spacer lands, so recompute everything once layout
    // has settled — one double-rAF tick, then fonts, full load, and resizes
    requestAnimationFrame(() => requestAnimationFrame(refresh))
    document.fonts?.ready?.then(refresh)
    window.addEventListener('load', refresh)
    window.addEventListener('resize', debounced)
    return () => {
      cancelled = true
      window.clearTimeout(timer)
      window.removeEventListener('load', refresh)
      window.removeEventListener('resize', debounced)
    }
  }, [])

  // when an import lands (ch4's pin is created then), recompute once — but only
  // once the chapters are mounted: index.json can resolve during the double-rAF
  // mount-gate window, while ch4's pin doesn't exist yet, and a refresh fired
  // then leaves everything below the rising pin short by its 3456px spacer
  // surplus for the whole session (verified by scripts/walk-bug.mjs)
  useEffect(() => {
    if (total == null || !chaptersIn) return
    const t = setTimeout(refreshAll, 80)
    return () => clearTimeout(t)
  }, [total, chaptersIn])

  // ---------- cursor ghost + lantern (hero + everywhere) ----------
  useEffect(() => {
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const touch = !window.matchMedia('(hover: hover)').matches
    const ghost = ghostRef.current
    const light = lightRef.current
    if (!ghost || !light || reduced) return
    // warm every pose sprite so the first crossfade never pops on a slow load
    Object.values(GHOST_POSES).forEach((src) => {
      const img = new Image()
      img.src = src
    })
    if (touch) {
      gsap.set([ghost, light], { left: 'auto', right: '4vw', bottom: '12vh', top: 'auto', opacity: 1 })
      gsap.to(ghost, { y: '-=14', duration: 2.4, yoyo: true, repeat: -1, ease: 'sine.inOut' })
      gsap.to(light, { y: '-=14', duration: 2.4, yoyo: true, repeat: -1, ease: 'sine.inOut' })
      return
    }
    const pos = { x: window.innerWidth * 0.5, y: window.innerHeight * 0.58 }
    const target = { x: pos.x, y: pos.y }
    gsap.set([ghost, light], { opacity: 1 })
    const onMove = (e: MouseEvent) => {
      target.x = e.clientX
      target.y = e.clientY
    }
    window.addEventListener('mousemove', onMove, { passive: true })
    const tick = () => {
      pos.x += (target.x - pos.x) * 0.12
      pos.y += (target.y - pos.y) * 0.12
      gsap.set(ghost, { x: pos.x - 42 + 40, y: pos.y - 96 })
      gsap.set(light, { x: pos.x - 260 + 40, y: pos.y - 260 })
    }
    gsap.ticker.add(tick)
    return () => {
      window.removeEventListener('mousemove', onMove)
      gsap.ticker.remove(tick)
    }
  }, [])

  const scrollTo = (id: string) => {
    const lenis = (rootRef.current as (HTMLDivElement & { _lenis?: Lenis }) | null)?._lenis
    const el = document.getElementById(`ch-${id}`)
    if (!el) return
    if (lenis) lenis.scrollTo(el)
    else el.scrollIntoView()
  }

  return (
    <div className="home25d" ref={rootRef}>
      {/* chapter rail */}
      <nav className="rail" aria-label="Chapters">
        {CHAPTERS.map((c) => (
          <button key={c.id} data-ch={c.id} onClick={() => scrollTo(c.id)} className={c.id === 'hero' ? 'active' : ''}>
            <i className="gem" aria-hidden="true" />
            <span>{c.name}</span>
          </button>
        ))}
      </nav>

      {/* cursor ghost + lantern light; two stacked sprites so the pose
          crossfades per chapter instead of popping */}
      <div className="lantern-light" ref={lightRef} aria-hidden="true" />
      <div className="ghost" ref={ghostRef} aria-hidden="true">
        <img src="/art/ghost.webp" alt="" width="84" height="96" />
        <img alt="" width="84" height="96" aria-hidden="true" />
      </div>

      {/* 1 · HERO */}
      <section className="ch ch-hero" id="ch-hero">
        <div className="hero-pin">
          <div className="hero-stage">
            <div className="layer layer-sky"><img src="/art/sky-hero.webp" alt="" fetchPriority="high" /></div>
            <div className="layer layer-silh"><img src="/art/silhouettes.webp" alt="" /></div>
            <div className="gate-wrap">
              <div className="gate-glow" aria-hidden="true" />
              <div
                className="door door-l"
                style={{
                  left: `${GATE.open.left}%`,
                  width: `${GATE.door.widthPct}%`,
                  bottom: `${GATE.door.bottomPct}%`,
                  height: `${GATE.door.heightPct}%`,
                }}
              >
                <img src="/art/gate-door-left.webp" alt="" />
              </div>
              <div
                className="door door-r"
                style={{
                  right: `${100 - GATE.open.right}%`,
                  width: `${GATE.door.widthPct}%`,
                  bottom: `${GATE.door.bottomPct}%`,
                  height: `${GATE.door.heightPct}%`,
                }}
              >
                <img src="/art/gate-door-right.webp" alt="" />
              </div>
              <div className="layer gate-frame" style={{ inset: 0 }}>
                <img src="/art/gate-frame.webp" alt="" />
              </div>
            </div>
            {/* foreground-branches placeholder hidden until the real art exists */}
            <div className="hero-text">
              <h1 className="hero-title">Necromancer</h1>
              <p className="hero-tag">Brings abandoned Python packages back to life.</p>
              <p className="hero-meta">
                Proven by their own tests · {total ?? '…'} raised · Built with Kiro
              </p>
            </div>
            <p className="scroll-cue">Scroll to enter</p>
            <div className="hero-bridge" aria-hidden="true" />
          </div>
        </div>
      </section>

      {/* 2 · THE RITE */}
      {chaptersIn && <Ch2How />}
      {/* 3 · THE CLEARING */}
      {chaptersIn && <Ch3Ezodf />}
      {/* 4 · THE RISING */}
      {chaptersIn && <Ch4Rising />}
      {/* 5 · SPELLBOOK */}
      {chaptersIn && <Ch5Spellbook />}
      {/* 6 · BUILT WITH KIRO */}
      {chaptersIn && <Ch6Kiro />}

      {/* 7 · EXPLORE + LINKS (dawn ending) */}
      {chaptersIn && <Ch7Explore />}

      <noscript>This page scrolls through a painted graveyard story. Enable JavaScript to enter.</noscript>

      {/* grain over everything */}
      <svg className="grain" aria-hidden="true">
        <filter id="n25d">
          <feTurbulence type="fractalNoise" baseFrequency="0.8" numOctaves="2" stitchTiles="stitch" />
          <feColorMatrix type="saturate" values="0" />
        </filter>
        <rect width="100%" height="100%" filter="url(#n25d)" />
      </svg>
    </div>
  )
}
