import { useEffect, useLayoutEffect, useRef } from 'react'
import gsap from 'gsap'
import { ScrollTrigger } from 'gsap/ScrollTrigger'
import Lenis from 'lenis'
import { useData } from '../catalog'
import { GATE } from './geometry'
import './home25d.css'
import Ch6Kiro from './chapters/Ch6Kiro'
import Ch7Explore from './chapters/Ch7Explore'

type IndexData = {
  stages: { label: string; count: number }[]
  broughtBack?: Record<string, number>
}

gsap.registerPlugin(ScrollTrigger)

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
  const rootRef = useRef<HTMLDivElement>(null)
  const useDataResult = useData<IndexData>('index.json')
  const data = useDataResult?.data
  const ghostRef = useRef<HTMLDivElement>(null)
  const lightRef = useRef<HTMLDivElement>(null)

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

      if (reduced) {
        // instant states: doors open, text visible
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
        // doors swing open on their pillar hinges
        .to('.door-l', { rotationY: -105, ease: 'power2.in' }, 0.04)
        .to('.door-r', { rotationY: 105, ease: 'power2.in' }, 0.04)
        .to('.gate-glow', { opacity: 0.55, ease: 'power1.in' }, 0.1)
        // different layers move at different rates: the pass-through
        .fromTo('.gate-wrap', { scale: 1 }, { scale: 2.3, ease: 'power1.in' }, 0)
        .fromTo('.layer-silh', { scale: 1, yPercent: 0 }, { scale: 1.28, yPercent: 8, ease: 'power1.in' }, 0)
        .fromTo('.layer-sky', { scale: 1.02 }, { scale: 1.14, ease: 'none' }, 0)
        // text leaves before the threshold
        .to('.hero-text', { opacity: 0, yPercent: -14, ease: 'power2.out' }, 0.05)
        .to('.scroll-cue', { opacity: 0, ease: 'none' }, 0.02)
    }, rootRef)
    return () => ctx.revert()
  }, [])

  // ---------- cursor ghost + lantern ----------
  useEffect(() => {
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const touch = !window.matchMedia('(hover: hover)').matches
    const ghost = ghostRef.current
    const light = lightRef.current
    if (!ghost || !light || reduced) return
    if (touch) {
      gsap.set([ghost, light], { left: 'auto', right: '4vw', bottom: '12vh', top: 'auto', opacity: 1 })
      gsap.to(ghost, { y: '-=14', duration: 2.4, yoyo: true, repeat: -1, ease: 'sine.inOut' })
      gsap.to(light, { y: '-=14', duration: 2.4, yoyo: true, repeat: -1, ease: 'sine.inOut' })
      return
    }
    const pos = { x: window.innerWidth * 0.5, y: window.innerHeight * 0.58 }
    const target = { x: pos.x, y: pos.y }
    // visible near the gate from first paint; from then on it follows the mouse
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

      {/* cursor ghost + lantern light */}
      <div className="lantern-light" ref={lightRef} aria-hidden="true" />
      <div className="ghost" ref={ghostRef} aria-hidden="true">
        <img src="/art/ghost.webp" alt="" width="84" height="96" />
      </div>

      {/* 1 · HERO */}
      <section className="ch ch-hero" id="ch-hero">
        <div className="hero-pin">
          <div className="hero-stage">
            <div className="layer layer-sky"><img src="/art/sky-hero.webp" alt="" fetchPriority="high" /></div>
            <div className="layer layer-silh"><img src="/art/silhouettes.webp" alt="" /></div>
            <div className="gate-wrap">
              <div className="gate-glow" aria-hidden="true" />
              {/* doors first: the gate-frame layer draws above them and hides the top corners */}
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
            <svg className="grain" aria-hidden="true">
              <filter id="n25d">
                <feTurbulence type="fractalNoise" baseFrequency="0.8" numOctaves="2" stitchTiles="stitch" />
                <feColorMatrix type="saturate" values="0" />
              </filter>
              <rect width="100%" height="100%" filter="url(#n25d)" />
            </svg>
          </div>
        </div>
      </section>

      {/* 6 · BUILT WITH KIRO */}
      <Ch6Kiro />

      {/* 7 · EXPLORE + LINKS (dawn ending) */}
      <Ch7Explore />

      <noscript>This page scrolls through a painted graveyard story. Enable JavaScript to enter.</noscript>
    </div>
  )
}
