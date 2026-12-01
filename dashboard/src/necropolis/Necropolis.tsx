/**
 * The public home page: a candle preloader with the real load percentage,
 * then a scroll-pinned 3D necropolis. Chapters 1 (ARRIVAL) and 5 (THE
 * RISING) carry copy; 2, 3, 4, 6, 7 are empty pinned sections. Reduced
 * motion gets static posters, no WebGL gets illustrated ones. The failure
 * tables stay off this page — they live in the ledger.
 */
import { lazy, Suspense, useEffect, useMemo, useRef, useState } from 'react'
import { Canvas } from '@react-three/fiber'
import { AdaptiveDpr, PerformanceMonitor } from '@react-three/drei'
import { Link } from 'react-router-dom'
import gsap from 'gsap'
import { preloadNecro, type NecroData } from './data'
import { BOUNDS, CH5, CHAPTER_IDS, CHAPTER_VH, EX, type ChapterId } from './chapters'
import { isSignedDistrict } from './labels'
import { EXPLAIN_LABELS } from './explain'
import { scrollState, startScroll } from './scroll'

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

const CH_LINE = 'Python upgrades buried thousands of packages. We raise them.'

const RISE_COUNT_SECONDS = 4.35

/**
 * The rising total. It counts up from the moment the Rising chapter enters and
 * holds the exact import total for as long as that chapter is on screen. It is
 * shown only while the chapter is, and restarts when the visitor scrolls back
 * above it. No digit is shown before the first non-zero step.
 */
function RiseCounter({ value }: { value: number | null }) {
  const textRef = useRef<HTMLSpanElement>(null)
  useEffect(() => {
    const el = textRef.current
    if (!el) return
    if (value === null) {
      el.textContent = notRecorded
      el.style.visibility = 'visible'
      return
    }
    el.style.visibility = 'hidden'
    const state = { v: 0 }
    let tween: gsap.core.Tween | null = null
    let landed = false
    // one clock: the GSAP ticker checks where the scroll is, as the rest of the page does
    const tick = () => {
      const p = scrollState.progress
      const inChapter = p >= CH5.start && p < CH5.end
      if (!inChapter) {
        if (tween) tween.kill()
        tween = null
        landed = false
        state.v = 0
        el.style.visibility = 'hidden'
        return
      }
      if (landed || tween) return
      state.v = 0
      tween = gsap.to(state, {
        v: value,
        duration: RISE_COUNT_SECONDS,
        ease: 'power2.out',
        onUpdate: () => {
          const shown = Math.round(state.v)
          if (shown <= 0) return
          el.textContent = format.format(shown)
          el.style.visibility = 'visible'
        },
        onComplete: () => {
          el.textContent = format.format(value)
          el.style.visibility = 'visible'
          landed = true
          tween = null
        },
      })
    }
    gsap.ticker.add(tick)
    return () => {
      gsap.ticker.remove(tick)
      if (tween) tween.kill()
    }
  }, [value])
  return <span ref={textRef} className="necro-counter" />
}

/** scroll distance over which a chapter's text fades out at its end and the next one fades in at its start */
const CHAPTER_FADE = 0.02

/**
 * A chapter's copy is on screen only inside its own span of scroll. The panel
 * fades out over the chapter's last CHAPTER_FADE and the next panel fades in
 * over its first, so two chapters' text never shows at once and the exit is
 * clean. The first chapter does not fade in and the last does not fade out, so
 * the opening and the closing frames stay at full strength.
 */
function ChapterPanel({ id, vh, low, children }: { id: ChapterId; vh: number; low?: boolean; children?: React.ReactNode }) {
  const panelRef = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const panel = panelRef.current
    if (!panel) return
    const i = CHAPTER_IDS.indexOf(id)
    const start = BOUNDS[i]
    const end = i + 1 < CHAPTER_IDS.length ? BOUNDS[i + 1] : Infinity
    const clamp = (v: number) => Math.min(1, Math.max(0, v))
    const tick = () => {
      const p = scrollState.progress
      const fadeIn = i === 0 ? 1 : clamp((p - start) / CHAPTER_FADE)
      const fadeOut = end === Infinity ? 1 : clamp((end - p) / CHAPTER_FADE)
      panel.style.opacity = String(Math.min(fadeIn, fadeOut))
    }
    gsap.ticker.add(tick)
    return () => gsap.ticker.remove(tick)
  }, [id])
  return (
    <section className="necro-section" data-chapter={id} style={{ height: `${vh}vh` }}>
      {children ? <div ref={panelRef} className={low ? 'necro-panel necro-panel--low' : 'necro-panel'}>{children}</div> : null}
    </section>
  )
}

/**
 * Painted foreground frame (brief 2): branches and ivy overhead, grass and
 * stones at the feet, as a screen-space overlay with a slight scroll
 * parallax. Faded out over the gate hero and the explainer close-ups so the
 * stone and the captions keep their backdrop.
 */
function ForegroundFrame() {
  const ref = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const el = ref.current
    if (!el) return
    const clamp = (v: number) => Math.min(1, Math.max(0, v))
    const tick = () => {
      const p = scrollState.progress
      // hidden over the gate hero (before 0.055) and across the explainer band;
      // outside the band the larger of the two distances is positive and the
      // frame fades in over 0.006 of the walk (the earlier max(0, min(...))
      // form was never positive, so the overlay never showed at all)
      const gateIn = clamp((p - 0.055) / 0.03)
      const explainOut = clamp(Math.max(EX.start - p, p - EX.end) / 0.006)
      el.style.opacity = String(1 * gateIn * explainOut)
      // slight parallax: drifts up ~18px across the whole walk
      el.style.transform = `translateY(${((0.5 - p) * 18).toFixed(1)}px)`
    }
    gsap.ticker.add(tick)
    return () => gsap.ticker.remove(tick)
  }, [])
  return (
    <div ref={ref} className="necro-frame" aria-hidden="true">
      <img src={`${import.meta.env.BASE_URL}art/foreground.webp`} alt="" draggable={false} />
    </div>
  )
}

export default function Necropolis() {
  const caps = useMemo(detectCaps, [])
  const [phase, setPhase] = useState<Phase>('loading')
  const [pct, setPct] = useState(0)
  const [data, setData] = useState<NecroData | null>(null)
  const [dataOk, setDataOk] = useState<boolean | null>(null)
  const [sceneReady, setSceneReady] = useState(false)
  // perf tiers for the PerformanceMonitor: 1.5 is the cap (perf brief 2);
  // the monitor steps it down under sustained load, never above 1.25 on incline
  // ?tier=low forces the lowest tier for deterministic low-tier measurements
  const [dprTier, setDprTier] = useState<1.5 | 1.25 | 1 | 0.75>(
    new URLSearchParams(window.location.search).get('tier') === 'low' ? 0.75 : 1.5,
  )
  // webgl can die after detection (context lost) — the poster takes over
  const [webglOk, setWebglOk] = useState(true)
  // canvas wrap ref for the context-lost listener
  const wrapRef = useRef<HTMLDivElement>(null)
  // measure-mode overrides for deterministic perf measurements: ?dpr=N pins
  // the surface resolution, ?low=1 forces the low tier (N8AO off)
  const measureParams = caps.measure
    ? new URLSearchParams(window.location.search)
    : null
  const trackRef = useRef<HTMLDivElement>(null)
  const labelsRef = useRef<HTMLDivElement>(null)
  const explainRef = useRef<HTMLDivElement>(null)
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
    if (!data || opened.current) return
    // no-renderer paths (reduced motion, WebGL blocked, context gone) must not
    // wait for sceneReady — that never fires without a canvas, and the gate
    // would hang at "Summoning... 100%" (the laptop failure); open on data
    if (caps.reduced || !caps.webgl || !webglOk) {
      opened.current = true
      setPhase('open')
      return
    }
    if (!sceneReady) return
    opened.current = true
    setPhase('theatre')
    const first = window.setTimeout(() => setPhase('opening'), 1250)
    const second = window.setTimeout(() => setPhase('open'), 2650)
    return () => {
      window.clearTimeout(first)
      window.clearTimeout(second)
    }
  }, [caps.reduced, caps.webgl, data, sceneReady, webglOk])

  useEffect(() => {
    if (phase !== 'opening' && phase !== 'open') return
    if (caps.reduced) return
    const stopTrack = trackRef.current ? startScroll(trackRef.current) : undefined
    return () => {
      if (stopTrack) stopTrack()
    }
  }, [phase, caps.reduced])

  const worldReady = Boolean(data) && caps.webgl && !caps.reduced && webglOk

  // perf brief 6: a lost WebGL context (or a renderer that never becomes
  // ready) must land on the poster instantly — never a white page, never a
  // hung preloader. The listener fires on the canvas element itself.
  useEffect(() => {
    if (!worldReady) return
    const canvas = wrapRef.current?.querySelector('canvas')
    if (!canvas) return
    const onLost = (event: Event) => {
      event.preventDefault()
      setWebglOk(false)
    }
    canvas.addEventListener('webglcontextlost', onLost)
    return () => canvas.removeEventListener('webglcontextlost', onLost)
  }, [worldReady])

  // preloader watchdog: if the renderer never reports ready after the data
  // is in (context dies during creation, driver stall), drop to the poster
  useEffect(() => {
    if (dataOk !== true || sceneReady) return
    const bail = window.setTimeout(() => setWebglOk(false), 12000)
    return () => window.clearTimeout(bail)
  }, [dataOk, sceneReady])

  // context lost mid-session: detach the gate and settle into the poster
  useEffect(() => {
    if (!webglOk) setPhase('open')
  }, [webglOk])

  const broughtBack = data?.broughtBack ?? null
  const versioneerCount = data?.versioneerCount ?? null
  // the ezodf beat exists only when the import row does; without it the beat is not shown
  const ezodfBeat = data?.ezodf && data.ezodf.before !== undefined && data.ezodf.after !== undefined ? data.ezodf : null
  // district names drawn as DOM labels; same filter and order as the World's regions
  const signedDistricts = data?.districts.filter((district) => isSignedDistrict(district.killer, district.label)) ?? []
  // one chapter, one story: each sits in its own pinned section so only one is on screen at a time
  const versioneerStory = (
    <div className="necro-story">
      <h3>The versioneer Crypt</h3>
      <p className="necro-story-line">
        one stale file raised{' '}
        <strong className="mono">{versioneerCount === null ? notRecorded : format.format(versioneerCount)}</strong>{' '}
        packages
      </p>
      <Link className="necro-quiet-link" to="/versioneer">into the Crypt</Link>
    </div>
  )
  const ezodfStory = ezodfBeat ? (
    <div className="necro-story">
      <h3>ezodf</h3>
      <p className="necro-story-line">
        <strong className="mono">{ezodfBeat.before} → {ezodfBeat.after}</strong>{' '}
        tests
      </p>
      <Link className="necro-quiet-link" to="/pkg/ezodf">the record</Link>
    </div>
  ) : null

  const showGate = phase === 'loading' || phase === 'theatre' || phase === 'opening'
  const posterMode = caps.reduced || !caps.webgl || !webglOk
  const pctText = `${Math.round((sceneReady ? 1 : pct) * 100)}%`

  return (
    <main className="necro-page" id="content">
      {worldReady && (
        <div className="necro-canvas-wrap" aria-hidden="true" ref={wrapRef}>
          <Suspense fallback={null}>
            <Canvas
              frameloop="never"
              camera={{ fov: 55, near: 0.5, far: 1500, position: [0, 1.75, 172] }}
              // measure mode = verification captures: CSS-resolution surface
              dpr={caps.measure
                ? (measureParams && Number(measureParams.get('dpr')) ? Number(measureParams.get('dpr')) : 1)
                : dprTier}
              gl={{ antialias: true, powerPreference: 'high-performance' }}
              performance={{ min: 0.35 }}
              // PCF (brief 3: PCFSoft removed); one small 1024 map via Moonlight
              shadows
              onCreated={({ gl }) => {
                // hook for the WEBGL_lose_context verification probe
                ;(window as unknown as { __necroRenderer?: unknown }).__necroRenderer = gl
                setSceneReady(true)
              }}
              className="necro-canvas"
            >
              <PerformanceMonitor
                // step the resolution tier down under sustained load; the
                // lowest tier flips the low flag (N8AO off in World)
                onIncline={() => setDprTier((tier) => (tier >= 1.5 ? 1.5 : tier === 0.75 ? 1 : tier === 1 ? 1.25 : 1.5))}
                onDecline={() => setDprTier((tier) => (tier <= 0.75 ? 0.75 : tier === 1.5 ? 1.25 : tier === 1.25 ? 1 : 0.75))}
                // a flip (sustained decline) pins the low tier at 0.75
                onFallback={() => setDprTier(0.75)}
              />
              <AdaptiveDpr />
              <World
                data={data!}
                caps={{
                  mobile: caps.mobile,
                  reduced: caps.reduced,
                  measure: caps.measure,
                  low: dprTier <= 1 || (Boolean(measureParams) && measureParams!.has('low')),
                }}
                labelsRef={labelsRef}
                explainRef={explainRef}
              />
            </Canvas>
          </Suspense>
        </div>
      )}
      {worldReady && !posterMode && !caps.mobile && <ForegroundFrame />}
      {worldReady && (
        <div className="necro-district-labels" ref={labelsRef}>
          {signedDistricts.map((district, i) => (
            <span key={`${district.label}-${i}`} className="necro-district-label">{district.label}</span>
          ))}
        </div>
      )}
      {worldReady && (
        <div className="necro-explain-labels" ref={explainRef}>
          {EXPLAIN_LABELS.map((label) => (
            <span key={label.id} className="necro-explain-label">{label.text}</span>
          ))}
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
            <h1 className="necro-title" aria-label="Necromancer">Necromancer</h1>
            <p className="necro-line">{CH_LINE}</p>
          </ChapterPanel>
          <ChapterPanel id="ex" vh={CHAPTER_VH.ex} />
          <ChapterPanel id="ch2" vh={CHAPTER_VH.ch2} />
          <ChapterPanel id="ch3" vh={CHAPTER_VH.ch3} />
          <ChapterPanel id="ch4" vh={CHAPTER_VH.ch4} />
          <ChapterPanel id="ch5" vh={CHAPTER_VH.ch5} low>
            <div className="necro-rise">
              <p className="necro-eyebrow">The Rising</p>
              <RiseCounter value={broughtBack} />
              <p className="necro-sub">raised and proven by their own tests</p>
            </div>
          </ChapterPanel>
          <ChapterPanel id="ch6" vh={CHAPTER_VH.ch6}>
            <div className="necro-stories">{versioneerStory}</div>
          </ChapterPanel>
          <ChapterPanel id="ch7" vh={CHAPTER_VH.ch7}>
            {ezodfStory && <div className="necro-stories">{ezodfStory}</div>}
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
  const ezodfBeat = data?.ezodf && data.ezodf.before !== undefined && data.ezodf.after !== undefined ? data.ezodf : null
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
            {ezodfBeat && (
              <div className="necro-story">
                <h3>ezodf</h3>
                <p className="necro-story-line"><strong className="mono">{ezodfBeat.before} → {ezodfBeat.after}</strong> tests</p>
                <Link className="necro-quiet-link" to="/pkg/ezodf">the record</Link>
              </div>
            )}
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
      {row(560, 13, 13, 38)}
    </svg>
  )
}
