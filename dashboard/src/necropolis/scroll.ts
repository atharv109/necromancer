/**
 * One clock: the GSAP ticker drives Lenis and the R3F frame loop.
 * ScrollTrigger reads Lenis's scroll position; the camera reads
 * scrollState.progress. Created for the animated mode only.
 */
import gsap from 'gsap'
import { ScrollTrigger } from 'gsap/ScrollTrigger'
import Lenis from 'lenis'
import { advance } from '@react-three/fiber'

export const scrollState = { progress: 0 }

export function startScroll(track: HTMLElement): () => void {
  gsap.registerPlugin(ScrollTrigger)
  const lenis = new Lenis({ autoRaf: false, smoothWheel: true })
  lenis.on('scroll', ScrollTrigger.update)
  gsap.ticker.lagSmoothing(0)
  const tick = (time: number) => {
    lenis.raf(time * 1000)
    advance(time * 1000)
  }
  gsap.ticker.add(tick)
  const trigger = ScrollTrigger.create({
    trigger: track,
    start: 'top top',
    end: 'bottom bottom',
    onUpdate: (self) => { scrollState.progress = self.progress },
  })
  scrollState.progress = 0
  return () => {
    trigger.kill()
    gsap.ticker.remove(tick)
    lenis.destroy()
    scrollState.progress = 0
    if (ScrollTrigger.getAll().length === 0) gsap.ticker.lagSmoothing(1000, 500)
  }
}
