import LayerImage from '../world/LayerImage'
import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import gsap from 'gsap'
import { ScrollTrigger } from 'gsap/ScrollTrigger'
import Lenis from 'lenis'
import { useData } from '../catalog'
import { GATE } from './geometry'
import WorldStage from '../world/WorldStage'
import Grain from '../world/Grain'
import { setActiveChapter } from '../world/activeChapter'
import './home25d.css' // before chapter imports: chapter css must be able to override shell primitives
import Ch2How from './chapters/Ch2How'
import Ch3Ezodf from './chapters/Ch3Ezodf'
import Ch4Rising from './chapters/Ch4Rising'
import Ch5Spellbook from './chapters/Ch5Spellbook'
import Ch6Kiro from './chapters/Ch6Kiro'
import Ch7Explore from './chapters/Ch7Explore'
import Narrator from './Narrator'
import { addHold, aim, hold, initSnap, pinHold } from './snap'

type IndexData = {
  stages: { label: string; count: number }[]
  broughtBack?: Record<string, number>
}

gsap.registerPlugin(ScrollTrigger)

// sort must precede refresh: the triggers' cached order predates the
// pin-spacers, and refresh() only accumulates spacer heights in sort
// order — an unsorted pass leaves later starts short by the surpluses.
// Exported: late-loading chapter art (ch3's lazy stone/ring) shifts the
// section's interior triggers after the last global refresh, and the
// chapter re-heals itself through this same tested path.
export const refreshAll = () => {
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

export default function Home25D() {
  const rootRef = useRef<HTMLElement | null>(null)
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
    const touch = window.matchMedia('(pointer: coarse)').matches
    const root = rootRef.current
    if (!root) return
    if (reduced) root.classList.add('reduced')

    let lenis: Lenis | undefined
    let lenisTick: ((time: number) => void) | undefined
    let railUpdate: (() => void) | undefined
    let railTimer: number | undefined
    let removeHold: (() => void) | undefined
    let stopSnap: (() => void) | undefined
    const queueRailUpdate = () => {
      if (railTimer != null) return
      railTimer = window.setTimeout(() => {
        railTimer = undefined
        railUpdate?.()
      }, 100)
    }
    const ctx = gsap.context(() => {
      if (!reduced && !touch) {
        lenis = new Lenis({ lerp: 0.11 })
        lenis.on('scroll', ScrollTrigger.update)
        lenisTick = (time) => lenis?.raf(time * 1000)
        gsap.ticker.add(lenisTick)
        gsap.ticker.lagSmoothing(0)
      }
      ;(root as HTMLDivElement & { _lenis?: Lenis })._lenis = lenis
      // debug hook for the integration probe scripts (harmless in prod)
      ;(window as unknown as { __ST?: unknown }).__ST = ScrollTrigger

      // rail: the active chapter follows the section under screen centre.
      // Driven from the gsap ticker, not a ScrollTrigger trigger — update
      // events proved unreliable here, and 42 viewport-rect reads per frame
      // is cheap insurance for a control that must never go dark.
      railUpdate = () => {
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
        if (activeId) setActiveChapter(activeId)
      }
      if (touch) {
        railUpdate()
        window.addEventListener('scroll', queueRailUpdate, { passive: true })
        ScrollTrigger.addEventListener('refresh', queueRailUpdate)
      } else {
        gsap.ticker.add(railUpdate)
      }

      if (reduced) {
        gsap.set('.door-l', { rotationY: -108 })
        gsap.set('.door-r', { rotationY: 108 })
        gsap.set('.gate-glow', { opacity: 0.5 })
        return
      }

      // ---------- HERO: pinned camera pass through the gate ----------
      // first the closed gate rests (the hero hold), then the pass
      const HOLD = 0.36 // of the pass's length 1
      const EDGE = 0.12
      const heroTl = gsap.timeline({
        scrollTrigger: {
          trigger: '.ch-hero',
          start: 'top top',
          end: '+=185%',
          pin: true,
          scrub: 0.6,
          invalidateOnRefresh: true,
        },
      })
      const gate = pinHold(() => heroTl.scrollTrigger, 0, HOLD / (HOLD + 1 + EDGE))
      // from the very top: the pin starts below the site nav, and nothing moves up there either
      removeHold = addHold('hero', () => {
        const h = gate()
        return h && [0, h[1], true]
      })
      const pass = gsap.timeline()
      pass
        .to('.door-l', { rotationY: -105, ease: 'power2.in', duration: 0.79 }, 0.04)
        .to('.door-r', { rotationY: 105, ease: 'power2.in', duration: 0.79 }, 0.04)
        .to('.gate-glow', { opacity: 0.55, ease: 'power1.in', duration: 0.9 }, 0.1)
        .fromTo('.gate-wrap', { scale: 1 }, { scale: 2.3, ease: 'power1.in', duration: 0.833 }, 0)
        // the sky, hills and ground live on the one fixed world stage now
        // (review round 2 A); the gate pass zooms the gate itself only
        // hero copy leaves within the first ~25% of the pass (t76 tweak)
        .to('.hero-text', { opacity: 0, yPercent: -14, ease: 'power2.out', duration: 0.25 }, 0)
        .to('.scroll-cue', { opacity: 0, ease: 'none', duration: 0.12 }, 0)
        .to('.hero-reveal', { autoAlpha: 1, duration: 0.24, ease: 'none' }, 0.12)
        .to('.hero-reveal, .gate-wrap', { autoAlpha: 0, duration: 0.2, ease: 'none' }, 0.8)
      heroTl.add(pass, HOLD)
      // still margin: the scrub catch-up leaves the last tween before the pin edge
      heroTl.set({}, {}, HOLD + 1 + EDGE)
    }, rootRef)
    // refresh once all chapter components have mounted their ScrollTriggers
    ScrollTrigger.refresh()
    if (!reduced) stopSnap = initSnap(lenis)
    return () => {
      stopSnap?.()
      removeHold?.()
      if (railUpdate) gsap.ticker.remove(railUpdate)
      window.removeEventListener('scroll', queueRailUpdate)
      ScrollTrigger.removeEventListener('refresh', queueRailUpdate)
      window.clearTimeout(railTimer)
      if (lenisTick) gsap.ticker.remove(lenisTick)
      lenis?.destroy()
      ctx.revert()
    }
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
    const touch = window.matchMedia('(pointer: coarse)').matches
    let viewportWidth = window.innerWidth
    if (touch) ScrollTrigger.config({ ignoreMobileResize: true })
    const refresh = () => {
      if (!cancelled) refreshAll()
    }
    const debounced = () => {
      if (touch && viewportWidth === window.innerWidth) return
      viewportWidth = window.innerWidth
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
      if (touch) ScrollTrigger.config({ ignoreMobileResize: false })
    }
  }, [])

  // Rising registers its pin after the import lands. Wait for it and the
  // hero and How pins before recomputing chapter positions.
  useEffect(() => {
    if (total == null || !chaptersIn) return
    let tries = 0
    let timer: number | undefined
    const check = () => {
      tries += 1
      const pins = ScrollTrigger.getAll().filter((t) => t.vars.pin).length
      if (pins >= 3 || tries >= 20) refreshAll()
      else timer = window.setTimeout(check, 150)
    }
    check()
    return () => window.clearTimeout(timer)
  }, [total, chaptersIn])

  const scrollTo = (id: string) => {
    const lenis = (rootRef.current as (HTMLDivElement & { _lenis?: Lenis }) | null)?._lenis
    const el = document.getElementById(`ch-${id}`)
    if (!el) return
    // land on the chapter's resting beat, not on a half-entered section top
    const rest = id === 'hero' ? null : hold(id) // the gate: the section top itself
    if (lenis) lenis.scrollTo(rest ? aim(rest, 1) : el)
    else if (rest) window.scrollTo(0, aim(rest, 1))
    else el.scrollIntoView()
  }

  return (
    <main className="home25d" id="content" ref={rootRef}>
      {/* ONE CONTINUOUS WORLD: the fixed painted stage every chapter plays
          against; the sky crossfades night-dawn on total scroll progress */}
      <WorldStage journey />

      {/* chapter rail */}
      <nav className="rail" aria-label="Chapters">
        {CHAPTERS.map((c) => (
          <button key={c.id} data-ch={c.id} onClick={() => scrollTo(c.id)} className={c.id === 'hero' ? 'active' : ''}>
            <i className="gem" aria-hidden="true" />
            <span>{c.name}</span>
          </button>
        ))}
      </nav>

      {/* 1 · HERO */}
      <section className="ch ch-hero" id="ch-hero">
        <div className="hero-pin">
          <div className="hero-stage">
            <div className="layer hero-reveal" aria-hidden="true">
              <LayerImage art="silhouettes" alt="" />
            </div>
            {/* sky + hills live on the fixed world stage now; the gate is this
                chapter's content inside the world */}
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
                <LayerImage art="gate-door-left" alt="" />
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
                <LayerImage art="gate-door-right" alt="" />
              </div>
              <div className="layer gate-frame" style={{ inset: 0 }}>
                <LayerImage art="gate-frame" alt="" />
              </div>
            </div>
            {/* foreground-branches placeholder hidden until the real art exists */}
            <div className="hero-text">
              <h1 className="hero-title">Necromancer</h1>
              <p className="hero-tag">Brings abandoned Python packages back to life.</p>
              <p className="hero-meta">
                Test results in the ledger · {total ?? '…'} raised · Built with Kiro
              </p>
            </div>
          </div>
        </div>
      </section>
      <p className="scroll-cue">Scroll to enter</p>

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

      <Narrator />

      <noscript>This page scrolls through a painted graveyard story. Enable JavaScript to enter.</noscript>

      {/* film grain over everything (shared world component) */}
      <Grain id="n25d" />
    </main>
  )
}
