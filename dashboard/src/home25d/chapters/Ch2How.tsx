import { useLayoutEffect, useRef } from 'react'
import gsap from 'gsap'

import './ch2.css'

// 2 · THE RITE — why packages break and what the fix is.
// Pinned; three beats on the stone tablet, first screen answers in plain words.
export default function Ch2How() {
  const section = useRef<HTMLElement | null>(null)

  useLayoutEffect(() => {
    const sec = section.current
    if (!sec) return
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const ctx = gsap.context(() => {
      if (reduced) {
        sec.classList.add('reduced')
        return
      }
      const tl = gsap.timeline({
        scrollTrigger: {
          trigger: sec,
          start: 'top top',
          end: '+=240%',
          pin: true,
          scrub: 0.6,
          invalidateOnRefresh: true,
        },
      })
      tl
        .fromTo('.how-beat-1', { opacity: 0, y: 46 }, { opacity: 1, y: 0, duration: 0.07, ease: 'power2.out' }, 0.01)
        // the stones crack as the first sentence lands
        .fromTo('.how-crack', { opacity: 0, scale: 0.8 }, { opacity: 0.85, scale: 1, duration: 0.08, ease: 'power1.in' }, 0.12)
        .to('.how-beat-1', { opacity: 0, y: -30, duration: 0.06, ease: 'power2.in' }, 0.3)
        .to('.how-crack', { opacity: 0, duration: 0.06 }, 0.3)
        // beat 2: the lantern beam finds exactly what broke; the rune ring turns
        .fromTo('.how-beat-2', { opacity: 0, y: 46 }, { opacity: 1, y: 0, duration: 0.07, ease: 'power2.out' }, 0.38)
        .fromTo('.how-medium', { opacity: 0, x: -60 }, { opacity: 1, x: 0, duration: 0.08, ease: 'power2.out' }, 0.38)
        .fromTo('.how-beam', { opacity: 0 }, { opacity: 0.75, duration: 0.08 }, 0.42)
        .fromTo('.how-rune', { opacity: 0 }, { opacity: 0.8, duration: 0.06 }, 0.4)
        .to('.how-rune', { rotation: 210, transformOrigin: '50% 50%', duration: 0.24, ease: 'none' }, 0.42)
        .to('.how-beat-2', { opacity: 0, y: -30, duration: 0.06, ease: 'power2.in' }, 0.64)
        .to('.how-medium', { opacity: 0, x: 40, duration: 0.06 }, 0.64)
        .to('.how-beam', { opacity: 0, duration: 0.06 }, 0.64)
        .to('.how-rune', { opacity: 0, duration: 0.06 }, 0.64)
        // beat 3: only the package's own original tests count — the wax seal stamps
        .fromTo('.how-beat-3', { opacity: 0, y: 46 }, { opacity: 1, y: 0, duration: 0.07, ease: 'power2.out' }, 0.72)
        .fromTo('.how-seal', { opacity: 0, scale: 2.3, rotation: -12 }, { opacity: 1, scale: 1, rotation: 0, duration: 0.08, ease: 'back.out(2.2)' }, 0.78)
        .to({}, { duration: 0.05 }) // hold the last beat before the pin releases
      // fog drifts across the whole rite
      tl.fromTo('.how-fog', { xPercent: -16 }, { xPercent: 10, duration: 1, ease: 'none' }, 0)
    }, sec)
    return () => ctx.revert()
  }, [])

  return (
    <section className="ch ch-how" id="ch-how" ref={section}>
      <div className="pin-wrap">
        <div className="how-stage">
          <div className="layer how-sky"><img src="/art/sky-hero.webp" alt="" loading="lazy" /></div>
          <div className="layer how-ground"><img src="/art/graves-dark-1.webp" alt="" loading="lazy" /></div>
          <div className="how-fog" aria-hidden="true" />
          <img className="how-rune" src="/art/rune-ring.webp" alt="" aria-hidden="true" loading="lazy" />
          <div className="how-medium" aria-hidden="true">
            <img className="how-ghost" src="/art/ghost-point.webp" alt="" />
            <div className="how-beam" />
          </div>
          <img className="how-crack" src="/art/crack.webp" alt="" aria-hidden="true" loading="lazy" />
          <img className="how-seal" src="/art/wax-seal.webp" alt="" aria-hidden="true" loading="lazy" />
          <div className="how-beats">
            <div className="how-beat how-beat-1">
              <img className="beat-stone" src="/art/stone-gothic.webp" alt="" aria-hidden="true" loading="lazy" />
              <p className="beat-line">Python keeps changing. Packages that worked start to break.</p>
            </div>
            <div className="how-beat how-beat-2">
              <img className="beat-stone" src="/art/stone-gothic.webp" alt="" aria-hidden="true" loading="lazy" />
              <p className="beat-line">Necromancer finds exactly what broke and applies one small, known fix.</p>
            </div>
            <div className="how-beat how-beat-3">
              <img className="beat-stone" src="/art/stone-gothic.webp" alt="" aria-hidden="true" loading="lazy" />
              <p className="beat-line">It only counts if the package&rsquo;s own original tests pass.</p>
            </div>
          </div>
        </div>
      </div>
    </section>
  )
}
