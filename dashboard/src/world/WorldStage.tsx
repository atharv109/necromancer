import { useEffect, useRef } from 'react'
import './world.css'

/*
 * ONE CONTINUOUS WORLD (review round 2, item A): a single fixed painted stage
 * that the whole scroll plays against. The sky crossfades night -> dawn on
 * TOTAL scroll progress (never per chapter), the ground's graves rise over the
 * rising chapter's region, and the hills drift a few px with scroll for camera
 * feel. Nothing here is per-section: there is no point where the backdrop cuts.
 */
const DAWN_BAND: [number, number] = [0.6, 0.88]
const RISEN_BAND: [number, number] = [0.5, 0.62]

const band = (p: number, [a, b]: [number, number]) =>
  Math.min(1, Math.max(0, (p - a) / (b - a)))

export default function WorldStage() {
  const dawnRef = useRef<HTMLDivElement>(null)
  const risenRef = useRef<HTMLDivElement>(null)
  const hillsRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    let raf = 0
    const apply = () => {
      raf = 0
      const doc = document.documentElement
      const range = doc.scrollHeight - window.innerHeight
      const p = range > 0 ? window.scrollY / range : 1
      if (dawnRef.current) dawnRef.current.style.opacity = band(p, DAWN_BAND).toFixed(3)
      if (risenRef.current) risenRef.current.style.opacity = band(p, RISEN_BAND).toFixed(3)
      if (hillsRef.current)
        hillsRef.current.style.transform = `translate3d(0, ${(Math.min(0, -window.scrollY * 0.018)).toFixed(1)}px, 0)`
    }
    const onScroll = () => {
      if (!raf) raf = requestAnimationFrame(apply)
    }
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
    <div className="world-stage" aria-hidden="true">
      <div className="world-layer world-sky"><img src="/art/sky-hero.webp" alt="" fetchPriority="high" /></div>
      <div className="world-layer world-dawn" ref={dawnRef}><img src="/art/sky-dawn.webp" alt="" /></div>
      <div className="world-layer world-hills" ref={hillsRef}><img src="/art/silhouettes.webp" alt="" /></div>
      <div className="world-layer world-ground"><img src="/art/graves-dark-1.webp" alt="" /></div>
      <div className="world-layer world-ground-risen" ref={risenRef}><img src="/art/graves-risen.webp" alt="" /></div>
    </div>
  )
}
