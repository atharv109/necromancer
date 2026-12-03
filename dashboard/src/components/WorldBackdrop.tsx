/**
 * WorldBackdrop — worker C's mount of the SHARED world components (src/world, not forked)
 * inside the sub-pages' .world-slot: the painted stage, dimmed by .world-slot::after
 * (styles.css) so text and cards read, plus the shared film grain.
 */
import { useEffect, useRef } from 'react'
import WorldStage from '../world/WorldStage'
import Grain from '../world/Grain'

/** Shared-world dim, measured for >= 4.5:1 (WCAG) under the real composite:
 *  the moon region of the night sky needs ~0.62 behind bone text; the dawn
 *  crossfade at scroll-bottom needs ~0.87 behind the dimmest text we ship.
 *  The ramp tracks total scroll progress inside WorldBackdrop, not src/world. */
const DIM_TOP = 0.62
const DIM_MAX = 0.87
const RAMP: [number, number] = [0.45, 0.85]

const band = (p: number, [a, b]: [number, number]) => Math.min(1, Math.max(0, (p - a) / (b - a)))

export function WorldBackdrop({ grainId }: { grainId: string }) {
  const slotRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    let raf = 0
    const apply = () => {
      raf = 0
      const doc = document.documentElement
      const range = doc.scrollHeight - window.innerHeight
      const p = range > 0 ? window.scrollY / range : 1
      slotRef.current?.style.setProperty('--world-dim', (DIM_TOP + (DIM_MAX - DIM_TOP) * band(p, RAMP)).toFixed(3))
    }
    const onScroll = () => { if (!raf) raf = requestAnimationFrame(apply) }
    window.addEventListener('scroll', onScroll, { passive: true })
    window.addEventListener('resize', onScroll)
    apply()
    return () => {
      window.removeEventListener('scroll', onScroll)
      window.removeEventListener('resize', onScroll)
      if (raf) cancelAnimationFrame(raf)
    }
  }, [])

  return (
    <div ref={slotRef} className="world-slot" aria-hidden="true">
      <WorldStage />
      <Grain id={grainId} />
    </div>
  )
}
