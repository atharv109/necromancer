import LayerImage from './LayerImage'
import { useAfterLoad } from './defer'
import { useEffect, useRef } from 'react'
import gsap from 'gsap'
import { ScrollTrigger } from 'gsap/ScrollTrigger'
import './world.css'
import { hold } from '../home25d/snap'

/*
 * ONE CONTINUOUS WORLD (review round 2, item A): a single fixed painted stage
 * that the whole scroll plays against. The sky crossfades night -> dawn on
 * TOTAL scroll progress (never per chapter), the ground's graves rise over the
 * rising chapter's region, and the hills drift a few px with scroll for camera
 * feel. Nothing here is per-section: there is no point where the backdrop cuts.
 *
 * Review B: a soft warm cursor light INSIDE the stage (it can never cover
 * text), eased mouse parallax on the hills, and â€” on touch â€” the light follows
 * scroll instead. Reduced motion: no parallax, no moving light, static vignette.
 */
const DAWN_BAND: [number, number] = [0.6, 0.88]
const RISEN_BAND: [number, number] = [0.5, 0.62]

const band = (p: number, [a, b]: [number, number]) =>
  Math.min(1, Math.max(0, (p - a) / (b - a)))

export default function WorldStage({ journey = false }: { journey?: boolean }) {
  const skyRef = useRef<HTMLDivElement>(null)
  const moonRef = useRef<HTMLDivElement>(null)
  const dawnRef = useRef<HTMLDivElement>(null)
  const risenRef = useRef<HTMLDivElement>(null)
  const gravesRef = useRef<HTMLDivElement>(null)
  const hillsRef = useRef<HTMLDivElement>(null)
  const lightRef = useRef<HTMLDivElement>(null)

  // on the journey the dawn and risen layers start transparent: fetch them later
  const later = useAfterLoad()
  const wait = journey && !later

  useEffect(() => {
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const hoverFine = window.matchMedia('(hover: hover) and (pointer: fine)').matches
    const parallaxLayer = journey ? skyRef.current : hillsRef.current
    const doc = document.documentElement
    const scrollRange = () => doc.scrollHeight - window.innerHeight
    let range = scrollRange()
    // eased parallax state: current vs target mouse position, -0.5..0.5
    const st = { mx: 0, my: 0, tx: 0, ty: 0, drift: 0 }
    if (reduced) dawnRef.current?.closest('.world-stage')?.classList.add('reduced')

    // crossfade endpoints, read from layout only when it changes: a touch scroll
    // must not read layout every frame
    const bands: Record<string, [number, number] | null> = {}
    const measure = () => {
      for (const [name, from, to] of [['dawn', 'kiro', 'explore'], ['risen', 'demo', 'rising'], ['graves', 'spellbook', 'kiro']]) {
        const a = journey ? hold(from) : null
        const b = journey ? hold(to) : null
        bands[name] = a && b ? [a[1], Math.max(a[1] + 1, b[0])] : null
      }
    }
    const apply = () => {
      raf = 0
      const scrollY = window.scrollY
      const p = range > 0 ? scrollY / range : 1
      // on the journey the crossfades run only BETWEEN chapter holds, so a
      // resting page never shows a half-risen dawn
      const between = (name: string, fallback: number) => {
        const edges = bands[name]
        return edges ? band(scrollY, edges) : fallback
      }
      if (dawnRef.current)
        dawnRef.current.style.opacity = between('dawn', band(p, DAWN_BAND)).toFixed(3)
      if (risenRef.current)
        risenRef.current.style.opacity = between('risen', band(p, RISEN_BAND)).toFixed(3)
      if (journey && gravesRef.current) {
        gravesRef.current.style.opacity = (1 - between('graves', band(p, [0.72, 0.83]))).toFixed(3)
      }
      st.drift = Math.min(0, -scrollY * 0.018)
      if (!reduced && moonRef.current)
        moonRef.current.style.transform = `translateY(${Math.max(-36, st.drift)}px)`
      // the composed hills transform has two writers (parallax ticker + this);
      // on reduced devices the ticker is off, so this one composes the final
      if (reduced && hillsRef.current)
        hillsRef.current.style.transform = ''
      if (!reduced && !hoverFine && hillsRef.current)
        hillsRef.current.style.transform = `translate3d(0, ${st.drift.toFixed(1)}px, 0)`
      // touch devices: the light follows the scroll position instead of the
      // pointer â€” it drifts along the horizon as the story moves
      if (!journey && !reduced && !hoverFine && lightRef.current) {
        lightRef.current.style.setProperty('--lx', `${(20 + 60 * p).toFixed(1)}%`)
        lightRef.current.style.setProperty('--ly', `${(62 + 6 * Math.sin(p * Math.PI * 2)).toFixed(1)}%`)
      }
    }
    const onScroll = () => {
      if (!raf) raf = requestAnimationFrame(apply)
    }
    let raf = 0
    const onResize = () => {
      range = scrollRange()
      measure()
      onScroll()
    }
    // pins move holds without resizing anything
    ScrollTrigger.addEventListener('refresh', onResize)
    // Pin spacers and chapter content can change the journey length without a viewport resize.
    const observer = new ResizeObserver(onResize)
    observer.observe(document.body)
    window.addEventListener('scroll', onScroll, { passive: true })
    window.addEventListener('resize', onResize)
    apply()

    let tick: (() => void) | undefined
    const onMove = (event: PointerEvent) => {
      if (event.pointerType === 'touch') return
      st.tx = event.clientX / window.innerWidth - 0.5
      st.ty = event.clientY / window.innerHeight - 0.5
    }
    if (!reduced && hoverFine) {
      window.addEventListener('pointermove', onMove, { passive: true })
      // parallax is eased here, the light tracks at once: a few px on the
      // backdrop layers, light position as plain CSS vars (cheap repaint)
      tick = () => {
        st.mx += (st.tx - st.mx) * 0.06
        st.my += (st.ty - st.my) * 0.06
        if (parallaxLayer) {
          const y = (journey ? 0 : st.drift) + st.my * 6
          parallaxLayer.style.transform = `translate3d(${(st.mx * 12).toFixed(1)}px, ${y.toFixed(1)}px, 0)`
        }
        if (hoverFine && lightRef.current) {
          lightRef.current.style.setProperty('--lx', `${((st.tx + 0.5) * 100).toFixed(1)}%`)
          lightRef.current.style.setProperty('--ly', `${((st.ty + 0.5) * 100).toFixed(1)}%`)
        }
      }
      gsap.ticker.add(tick)
    }

    return () => {
      window.removeEventListener('scroll', onScroll)
      window.removeEventListener('resize', onResize)
      ScrollTrigger.removeEventListener('refresh', onResize)
      observer.disconnect()
      window.removeEventListener('pointermove', onMove)
      if (tick) gsap.ticker.remove(tick)
      if (raf) cancelAnimationFrame(raf)
    }
  }, [journey])

  return (
    <div className="world-stage" aria-hidden="true">
      <div className="world-layer world-sky" ref={skyRef}><LayerImage art="sky-hero" avif alt="" fetchPriority="high" /></div>
      <div className="world-moon" ref={moonRef}><LayerImage art="moon-hero" alt="" fetchPriority="low" /></div>
      <div className="world-layer world-dawn" ref={dawnRef}><LayerImage art="sky-dawn" alt="" hold={wait} /></div>
      {!journey && <div className="world-layer world-hills" ref={hillsRef}><LayerImage art="silhouettes" alt="" /></div>}
      <div className="world-graves" ref={gravesRef}>
        <div className="world-layer world-ground"><LayerImage art="graves-dark-1" feathered={journey} alt="" fetchPriority="low" /></div>
        <div className="world-layer world-ground-risen" ref={risenRef}><LayerImage art="graves-risen" feathered={journey} alt="" hold={wait} /></div>
      </div>
      {/* review B: light under the content (stage is z 0, .ch is z 1) */}
      {!journey && <div className="world-light" ref={lightRef} />}
      <div className="world-vignette" />
    </div>
  )
}


