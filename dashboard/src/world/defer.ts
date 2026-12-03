// Loading gates: art and code that the first paint does not need.
import { useEffect, useState, type RefObject } from 'react'

/**
 * True once the page has loaded and the hero art is on screen (or the visitor
 * has already started scrolling or pressing).
 */
export function useAfterLoad() {
  const [ready, setReady] = useState(false)
  useEffect(() => {
    let cancelled = false
    let timer: number | undefined
    const done = () => { if (!cancelled) setReady(true) }
    const painted = async () => {
      const hero = [...document.querySelectorAll<HTMLImageElement>('.ch-hero img[fetchpriority="high"]')]
      await Promise.allSettled(hero.map((img) => img.decode()))
      // two frames put the decoded art on screen; the timer then yields to it
      requestAnimationFrame(() => requestAnimationFrame(() => { timer = window.setTimeout(done, 200) }))
    }
    const events = ['scroll', 'pointerdown', 'keydown'] as const
    events.forEach((name) => window.addEventListener(name, done, { once: true, passive: true }))
    if (document.readyState === 'complete') void painted()
    else window.addEventListener('load', painted, { once: true })
    return () => {
      cancelled = true
      window.removeEventListener('load', painted)
      events.forEach((name) => window.removeEventListener(name, done))
      window.clearTimeout(timer)
    }
  }, [])
  return ready
}

/** True once the element's chapter (or itself) is within one screen of the viewport. */
export function useNear(ref: RefObject<Element | null>, on = true) {
  const [near, setNear] = useState(false)
  useEffect(() => {
    const el = ref.current
    if (!on || near || !el) return
    const observer = new IntersectionObserver((entries) => {
      if (entries.some((e) => e.isIntersecting)) setNear(true)
    }, { rootMargin: '100% 0px' })
    observer.observe(el.closest('.ch') ?? el)
    return () => observer.disconnect()
  }, [ref, on, near])
  return near
}
