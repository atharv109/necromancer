import gsap from 'gsap'
import type { ScrollTrigger } from 'gsap/ScrollTrigger'
import type Lenis from 'lenis'

// Rest-and-snap. Each chapter registers a hold: a scroll interval (px) where its
// beat is fully formed and nothing scroll-linked moves. Stopping inside a hold
// does nothing; stopping between holds moves on to the next one in the
// direction of travel. Positions are read live, so refreshes cannot stale them.
// pinned: the beat is the same everywhere inside, so rest in the middle
export type Hold = [from: number, to: number, pinned?: boolean]
type Source = () => Hold | null

const sources = new Map<string, Source>()

export function addHold(id: string, source: Source) {
  sources.set(id, source)
  return () => {
    if (sources.get(id) === source) sources.delete(id)
  }
}

export const hold = (id: string) => sources.get(id)?.() ?? null

// [a, b] are fractions of a pinned trigger's scroll distance
export const pinHold = (trigger: () => ScrollTrigger | undefined, a: number, b: number): Source => () => {
  const st = trigger()
  return st ? [st.start + (st.end - st.start) * a, st.start + (st.end - st.start) * b, true] : null
}

// unpinned / sticky chapters: still while the section covers the viewport
export const sectionHold = (el: HTMLElement): Source => () => {
  const top = el.getBoundingClientRect().top + window.scrollY
  return [top, Math.max(top, top + el.offsetHeight - window.innerHeight)]
}

// where to come to rest inside a hold: the middle of a pinned beat (the scrub
// lag only has to clear its edge); the near edge of a reading section, so its
// heading is not scrolled off
export const aim = ([a, b, pinned]: Hold, dir: number) =>
  pinned ? (a + b) / 2 : dir > 0 ? Math.min(a + 2, b) : Math.max(b - 2, a)

function restTarget(y: number, dir: number) {
  const max = document.documentElement.scrollHeight - window.innerHeight
  const holds = [...sources.values()]
    .map((source) => source())
    .filter((h): h is Hold => h != null)
    .map(([a, b, pinned]): Hold => [Math.min(a, max), Math.min(b, max), pinned])
    .sort((x, z) => x[0] - z[0])
  if (holds.some(([a, b]) => y >= a - 2 && y <= b + 2)) return null
  const next = holds.find(([a]) => a > y)
  const prev = holds.filter(([, b]) => b < y).pop()
  const to = dir > 0 ? next ?? prev : prev ?? next
  return to ? aim(to, to === next ? 1 : -1) : null
}

// a phone keyboard opening scrolls the page; never snap under a typing user
const typing = () => document.activeElement?.matches('input, textarea') ?? false

const DELAY = 0.18
const MIN = 0.4
const MAX = 0.6
// touch has no Lenis head start on the scrub, so it moves a little sooner
const TOUCH_DELAY = 0.15
const TOUCH_MAX = 0.5

export function initSnap(lenis?: Lenis) {
  // debug hook for scripts/snap-check.mjs (harmless in prod)
  ;(window as unknown as { __holds?: unknown }).__holds = () => [...sources].map(([id, source]) => [id, source()])

  // Scrubs and reveals must follow the clock. By default gsap counts a frame
  // gap over 500ms as 33ms, so on a phone dropping frames a 0.6s scrub takes
  // many seconds and looks stopped half way. (Home25D does this with Lenis.)
  gsap.ticker.lagSmoothing(0)

  // Our own idle detector rather than ScrollTrigger's `snap`: in WebKit that
  // left the page stranded between holds and used a stale direction. Desktop
  // decides on input idle (Lenis keeps emitting scroll long after the wheel
  // stops); touch decides when the finger is up and momentum has ended.
  let timer: number | undefined
  let dir = 1
  let held = false
  let lastY = window.scrollY
  const ease = gsap.parseEase('sine.inOut')
  // touch glide frame; non-zero from the moment we move, so our own scroll
  // events never read as the visitor's
  let glide = 0
  const stop = () => {
    cancelAnimationFrame(glide)
    glide = 0
  }
  const decide = () => {
    if (held || typing()) return
    const from = lenis ? lenis.targetScroll : window.scrollY
    const to = restTarget(from, dir)
    if (to == null) return
    const duration = gsap.utils.clamp(MIN, lenis ? MAX : TOUCH_MAX, (Math.abs(to - from) / window.innerHeight) * 0.5)
    if (lenis) {
      lenis.scrollTo(to, { duration, easing: ease })
      return
    }
    // wall-clock, not a gsap tween: lag smoothing would stretch a 0.8s glide
    // into many seconds on a phone that is dropping frames
    stop()
    const t0 = performance.now()
    const step = () => {
      const k = Math.min(1, (performance.now() - t0) / (duration * 1000))
      window.scrollTo(0, from + (to - from) * ease(k))
      glide = k < 1 ? requestAnimationFrame(step) : 0
    }
    glide = requestAnimationFrame(step)
  }
  const arm = () => {
    window.clearTimeout(timer)
    timer = window.setTimeout(decide, (lenis ? DELAY : TOUCH_DELAY) * 1000)
  }
  const onWheel = (event: WheelEvent) => {
    if (!event.deltaY || event.ctrlKey) return
    stop()
    dir = Math.sign(event.deltaY)
    arm()
  }
  // touch momentum, keyboard and scrollbar arrive as native scroll events
  const onScroll = () => {
    const y = window.scrollY
    const ours = glide !== 0 || (lenis != null && lenis.isScrolling !== 'native')
    if (!ours && y !== lastY) {
      dir = Math.sign(y - lastY)
      arm()
    }
    lastY = y
  }
  let downY = 0
  const onDown = () => {
    held = true
    downY = window.scrollY
    stop()
    window.clearTimeout(timer)
  }
  const onUp = () => {
    held = false
    // desktop: only a release that ends a scrollbar drag counts. A plain click
    // (the rail) must not snap over the scroll it is about to start.
    if (lenis && window.scrollY === downY) return
    arm()
  }
  // a touch drag cancels its pointer, so touch is tracked with touch events
  const [down, up] = lenis ? ['pointerdown', ['pointerup']] : ['touchstart', ['touchend', 'touchcancel']]
  window.addEventListener('wheel', onWheel, { passive: true })
  window.addEventListener('scroll', onScroll, { passive: true })
  window.addEventListener(down as string, onDown, { passive: true })
  for (const type of up) window.addEventListener(type, onUp, { passive: true })
  return () => {
    window.clearTimeout(timer)
    stop()
    window.removeEventListener('wheel', onWheel)
    window.removeEventListener('scroll', onScroll)
    window.removeEventListener(down as string, onDown)
    for (const type of up) window.removeEventListener(type, onUp)
  }
}
