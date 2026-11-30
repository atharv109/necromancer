/**
 * The public home page: a candle preloader with the real load percentage,
 * then a scroll-pinned 3D necropolis. Chapters 1 (ARRIVAL) and 5 (THE
 * RISING) carry copy; 2, 3, 4, 6, 7 are empty pinned sections. Reduced
 * motion gets static posters, no WebGL gets illustrated ones. The failure
 * tables stay off this page — they live in the ledger.
 */
import { lazy, Suspense, useEffect, useMemo, useRef, useState } from 'react'
import { Canvas } from '@react-three/fiber'
import { Link } from 'react-router-dom'
import gsap from 'gsap'
import { ScrollTrigger } from 'gsap/ScrollTrigger'
import { preloadNecro, type NecroData } from './data'
import { CHAPTER_VH, type ChapterId } from './chapters'
import { startScroll } from './scroll'

const World = lazy(() => import('./Scene'))

type Phase = 'loading' | 'theatre' | 'opening' | 'open'

const format = new Intl.NumberFormat()

const notRecorded = 'not recorded'

function detectCaps() {
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
  const width = window.innerWidth
  const memory = (navigator as { deviceMemory?: number }).deviceMemory
  const mobile = width < 800 || (typeof memory === 'number' && memory > 0 && memory <= 4)
  const webgl = (() => {
    try {
      const canvas = document.createElement('canvas')
      return Boolean(canvas.getContext('webgl2') || canvas.getContext('webgl'))
    } catch {
      return false
    }
  })()
  const measure = new URLSearchParams(window.location.search).get('measure') === '1'
  return { reduced, mobile: mobile && !reduced, webgl, measure }
}

const TITLE = 'Necromancer'.split('')

const CH_LINE = 'Python upgrades buried thousands of packages. We raise them.'

function RiseCounter({ value, animate }: { value: number | null; animate: boolean }) {
  const textRef = useRef<HTMLSpanElement>(null)
  useEffect(() => {
    if (!animate || value === null || !textRef.current) return
    const state = { v: 0 }
    const tween = gsap.to(state, {
      v: value,
      duration: 1.8,
      ease: 'power2.out',
      paused: true,
      onUpdate: () => {
        if (textRef.current) textRef.current.textContent = Math.round(state.v).toLocaleString()
      },
    })
    gsap.registerPlugin(ScrollTrigger)
    const trigger = ScrollTrigger.create({
      trigger: textRef.current,
      start: 'top 85%',
      onEnter: () => tween.play(),
      onLeaveBack: () => tween.pause(0),
    })
    return () => {
      trigger.kill()
      tween.kill()
    }
  }, [animate, value])
  return <span ref={textRef} className="necro-counter">{animate && value !== null ? '0' : (value === null ? notRecorded : format.format(value))}</span>
}

function ChapterPanel({ id, vh, children }: { id: ChapterId; vh: number; children?: React.ReactNode }) {
  return (
    <section className="necro-section" data-chapter={id} style={{ height: `${vh}vh` }}>
      {children ? <div className="necro-panel">{children}</div> : null}
    </section>
  )
}

export default function Necropolis() {
  const caps = useMemo(detectCaps, [])
  const [phase, setPhase] = useState<Phase>('loading')
  const [pct, setPct] = useState(0)
  const [data, setData] = useState<NecroData | null>(null)
  const [dataOk, setDataOk] = useState<boolean | null>(null)
  const [sceneReady, setSceneReady] = useState(false)
  const trackRef = useRef<HTMLDivElement>(null)
  const titleRef = useRef<HTMLHeadingElement>(null)
  const opened = useRef(false)

  useEffect(() => {
    let alive = true
    preloadNecro((fraction) => {
      if (alive) setPct(fraction)
    })
      .then((loaded) => {
        if (!alive) return
        setDataOk(true)
        setData(loaded)
      })
      .catch(() => {
        if (alive) {
          setDataOk(false)
          setData(null)
        }
      })
    return () => {
      alive = false
    }
  }, [])

  useEffect(() => {
    if (!data || !sceneReady || opened.current) return
    opened.current = true
    if (caps.reduced || !caps.webgl) {
      setPhase('open')
      return
    }
    setPhase('theatre')
    const first = window.setTimeout(() => setPhase('opening'), 1250)
    const second = window.setTimeout(() => setPhase('open'), 2650)
    return () => {
      window.clearTimeout(first)
      window.clearTimeout(second)
    }
  }, [caps.reduced, caps.webgl, data, sceneReady])

  useEffect(() => {
    if (phase !== 'opening' && phase !== 'open') return
    if (caps.reduced) return
    const stopTrack = trackRef.current ? startScroll(trackRef.current) : undefined
    if (titleRef.current) {
      const letters = titleRef.current.querySelectorAll('.lt')
      gsap.from(letters, { yPercent: 118, opacity: 0, stagger: 0.045, duration: 1.1, ease: 'power3.out', delay: 0.35 })
    }
    return () => {
      if (stopTrack) stopTrack()
    }
  }, [phase, caps.reduced])

  const broughtBack = data?.broughtBack ?? null
  const versioneerCount = data?.versioneerCount ?? null
  const ezodf = data?.ezodf
  const stories = (
    <>
      <div className="necro-story">
        <h3>The versioneer Crypt</h3>
        <p className="necro-story-line">
          one stale file raised{' '}
          <strong className="mono">{versioneerCount === null ? notRecorded : format.format(versioneerCount)}</strong>{' '}
          packages
        </p>
        <Link className="necro-quiet-link" to="/versioneer">into the Crypt</Link>
      </div>
      <div className="necro-story">
        <h3>ezodf</h3>
        <p className="necro-story-line">
          <strong className="mono">
            {ezodf?.before ?? 0} → {ezodf?.after ?? notRecorded}
          </strong>{' '}
          tests
        </p>
        <Link className="necro-quiet-link" to="/pkg/ezodf">the record</Link>
      </div>
    </>
  )

  const worldReady = Boolean(data) && caps.webgl && !caps.reduced
  const showGate = phase === 'loading' || phase === 'theatre' || phase === 'opening'
  const posterMode = caps.reduced || !caps.webgl
  const pctText = `${Math.round((sceneReady ? 1 : pct) * 100)}%`

  return (
    <main className="necro-page" id="content">
      {worldReady && (
        <div className="necro-canvas-wrap" aria-hidden="true">
          <Suspense fallback={null}>
            <Canvas
              frameloop="never"
              camera={{ fov: 55, near: 0.5, far: 1500, position: [0, 62, 330] }}
              dpr={[1, 1.75]}
              gl={{ antialias: true, powerPreference: 'high-performance' }}
              onCreated={() => setSceneReady(true)}
              className="necro-canvas"
            >
              <World data={data!} caps={{ mobile: caps.mobile, reduced: caps.reduced, measure: caps.measure }} />
            </Canvas>
          </Suspense>
        </div>
      )}
      {showGate && (
        <div className={`necro-gate${phase !== 'loading' ? ' lit' : ''}${phase === 'opening' ? ' open' : ''}`} role="status">
          <div className="necro-gate-panel left" aria-hidden="true" />
          <div className="necro-gate-panel right" aria-hidden="true" />
          <div className="necro-gate-copy">
            <svg className="necro-candle" viewBox="0 0 40 64" width="40" height="64" aria-hidden="true">
              <ellipse className="flame" cx="20" cy="16" rx="5" ry="9" />
              <rect x="12" y="26" width="16" height="30" rx="2" className="wax" />
              <rect x="10" y="54" width="20" height="6" rx="2" className="dish" />
            </svg>
            <p className="necro-summon">Summoning… <span className="mono">{pctText}</span></p>
          </div>
        </div>
      )}
      {!posterMode && (
        <div className="necro-track" ref={trackRef}>
          <ChapterPanel id="ch1" vh={CHAPTER_VH.ch1}>
            <h1 ref={titleRef} className="necro-title" aria-label="Necromancer">
              {TITLE.map((letter, i) => <span key={i} className="lt" aria-hidden="true">{letter}</span>)}
            </h1>
            <p className="necro-line">{CH_LINE}</p>
          </ChapterPanel>
          <ChapterPanel id="ch2" vh={CHAPTER_VH.ch2} />
          <ChapterPanel id="ch3" vh={CHAPTER_VH.ch3} />
          <ChapterPanel id="ch4" vh={CHAPTER_VH.ch4} />
          <ChapterPanel id="ch5" vh={CHAPTER_VH.ch5}>
            <div className="necro-rise">
              <p className="necro-eyebrow">The Rising</p>
              <RiseCounter value={broughtBack} animate={!caps.reduced} />
              <p className="necro-sub">raised and proven by their own tests</p>
            </div>
            {stories}
          </ChapterPanel>
          <ChapterPanel id="ch6" vh={CHAPTER_VH.ch6} />
          <ChapterPanel id="ch7" vh={CHAPTER_VH.ch7}>
            <Link className="necro-quiet-link" to="/ledger">the full ledger</Link>
          </ChapterPanel>
        </div>
      )}
      {posterMode && <PosterNecropolis data={data} dataOk={dataOk} />}
    </main>
  )
}

/** Reduced-motion and no-WebGL posters: same copy, final values, no camera. */
function PosterNecropolis({ data, dataOk }: { data: NecroData | null; dataOk: boolean | null }) {
  const broughtBack = data?.broughtBack ?? null
  const versioneerCount = data?.versioneerCount ?? null
  const ezodf = data?.ezodf
  return (
    <div className="necro-posters">
      <NecroPosterArt />
      <section className="necro-poster">
        <h1 className="necro-title">Necromancer</h1>
        <p className="necro-line">{CH_LINE}</p>
      </section>
      <section className="necro-poster">
        <p className="necro-eyebrow">The Rising</p>
        <span className="necro-counter">{broughtBack === null ? notRecorded : format.format(broughtBack)}</span>
        <p className="necro-sub">raised and proven by their own tests</p>
        {!(dataOk === false) && (
          <div className="necro-stories-poster">
            <div className="necro-story">
              <h3>The versioneer Crypt</h3>
              <p className="necro-story-line">one stale file raised <strong className="mono">{versioneerCount === null ? notRecorded : format.format(versioneerCount)}</strong> packages</p>
              <Link className="necro-quiet-link" to="/versioneer">into the Crypt</Link>
            </div>
            <div className="necro-story">
              <h3>ezodf</h3>
              <p className="necro-story-line"><strong className="mono">{ezodf?.before ?? 0} → {ezodf?.after ?? notRecorded}</strong> tests</p>
              <Link className="necro-quiet-link" to="/pkg/ezodf">the record</Link>
            </div>
          </div>
        )}
      </section>
      <section className="necro-poster">
        <Link className="necro-quiet-link" to="/ledger">the full ledger</Link>
      </section>
    </div>
  )
}

/** Illustrated skyline for the no-WebGL poster rows. */
function NecroPosterArt() {
  const tomb = (x: number, h: number) => {
    const w = Math.round(4 + h * 0.42)
    return (
      <g key={x} transform={`translate(${x} ${120 - h})`}>
        <path d={`M0 0 L0 ${h * 0.6} Q0 0 ${w / 2} ${-h * 0.4 + h * 0.6} Q${w} ${h * 0.6} ${w} ${h * 0.6} L${w} 0 Z`} fill="var(--stone)" stroke="var(--stone-edge)" strokeWidth="1.2" />
        <line x1={w * 0.28} y1={h * 0.25} x2={w * 0.72} y2={h * 0.25} stroke="var(--line)" strokeWidth="0.8" />
      </g>
    )
  }
  const row = (baseX: number, count: number, step: number, h: number) =>
    Array.from({ length: count }, (_, i) => tomb(baseX + i * step, h + ((i * 37) % 23) - 11))
  return (
    <svg className="necro-art" viewBox="0 0 800 220" aria-hidden="true">
      <circle cx="640" cy="46" r="30" fill="var(--bone)" opacity="0.9" />
      <circle cx="640" cy="46" r="52" fill="var(--bone)" opacity="0.08" />
      {row(40, 17, 13, 34)}
      {row(330, 17, 13, 44)}
      {row(180, 9, 22, 30)}
      <ellipse cx="400" cy="212" rx="420" ry="26" fill="var(--ash)" opacity="0.05" />
      {row(560, 13, 13, 38)}
    </svg>
  )
}
