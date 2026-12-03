import LayerImage from '../../world/LayerImage'
import { useLayoutEffect, useRef } from 'react'
import gsap from 'gsap'

import { addHold, pinHold } from '../snap'
import './ch2.css'

// 2 · THE RITE — why packages break and what the fix is.
// Pinned; three beats on the stone tablet, first screen answers in plain words.
export default function Ch2How() {
  const section = useRef<HTMLElement | null>(null)

  useLayoutEffect(() => {
    const sec = section.current
    if (!sec) return
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const removers: (() => void)[] = []
    const ctx = gsap.context(() => {
      if (reduced) {
        sec.classList.add('reduced')
        return
      }
      // timeline units are viewport heights of scroll: 0.4 in, then three
      // 0.5 holds (nothing tweens) joined by 0.5 transitions, then 0.4 out
      const tl = gsap.timeline({
        scrollTrigger: {
          trigger: sec,
          start: 'top top',
          end: '+=354%',
          pin: true,
          scrub: 0.6,
          invalidateOnRefresh: true,
        },
      })
      tl
        .fromTo('.how-stage', { autoAlpha: 0 }, { autoAlpha: 1, duration: 0.15 }, 0)
        .fromTo('.how-fog', { xPercent: -16 }, { xPercent: -7, duration: 0.4, ease: 'none' }, 0)
        .fromTo('.how-beat-1', { opacity: 0, y: 46 }, { opacity: 1, y: 0, duration: 0.3, ease: 'power2.out' }, 0.05)
        // the stones crack as the first sentence lands
        .fromTo('.how-crack', { opacity: 0, scale: 0.8 }, { opacity: 0.85, scale: 1, duration: 0.25, ease: 'power1.in' }, 0.15)
        // beat 2: the lantern beam finds exactly what broke; the rune ring turns
        .to('.how-beat-1', { opacity: 0, y: -30, duration: 0.2, ease: 'power2.in' }, 0.9)
        .to('.how-crack', { opacity: 0, duration: 0.2 }, 0.9)
        .to('.how-fog', { xPercent: 2, duration: 0.5, ease: 'none' }, 0.9)
        .to('.how-rune', { rotation: 210, transformOrigin: '50% 50%', duration: 0.5, ease: 'none' }, 0.9)
        .fromTo('.how-beat-2', { opacity: 0, y: 46 }, { opacity: 1, y: 0, duration: 0.3, ease: 'power2.out' }, 1.1)
        .fromTo('.how-medium', { opacity: 0, x: -60 }, { opacity: 1, x: 0, duration: 0.3, ease: 'power2.out' }, 1.1)
        .fromTo('.how-beam', { opacity: 0 }, { opacity: 0.75, duration: 0.25 }, 1.15)
        .fromTo('.how-rune', { opacity: 0 }, { opacity: 0.8, duration: 0.25 }, 1.1)
        // beat 3: only the package's own original tests count — the wax seal stamps
        .to('.how-beat-2', { opacity: 0, y: -30, duration: 0.2, ease: 'power2.in' }, 1.9)
        .to('.how-medium', { opacity: 0, x: 40, duration: 0.2 }, 1.9)
        .to(['.how-beam', '.how-rune'], { opacity: 0, duration: 0.2 }, 1.9)
        .to('.how-fog', { xPercent: 10, duration: 0.5, ease: 'none' }, 1.9)
        .fromTo('.how-beat-3', { opacity: 0, y: 46 }, { opacity: 1, y: 0, duration: 0.25, ease: 'power2.out' }, 2.1)
        .fromTo('.how-seal', { opacity: 0, scale: 2.3, rotation: -12 }, { opacity: 1, scale: 1, rotation: 0, duration: 0.25, ease: 'back.out(2.2)' }, 2.15)
        .to('.how-stage', { autoAlpha: 0, duration: 0.4 }, 2.9)
      // still margins at both pin edges, so the scrub catch-up never rests on a tween
      tl.shiftChildren(0.12)
      tl.set({}, {}, 3.54)
      const beat = (at: number) => pinHold(() => tl.scrollTrigger, (at + 0.12) / 3.54, (at + 0.62) / 3.54)
      ;[0.4, 1.4, 2.4].forEach((at, i) => removers.push(addHold(`how-${i}`, beat(at))))
      removers.push(addHold('how', beat(0.4)))
    }, sec)
    return () => {
      removers.forEach((remove) => remove())
      ctx.revert()
    }
  }, [])

  return (
    <section className="ch ch-how" id="ch-how" ref={section}>
      <div className="pin-wrap">
        <div className="how-stage">
          {/* sky + ground live on the fixed world stage; no chapter backdrops */}
          <div className="how-fog" aria-hidden="true" />
          <LayerImage className="how-rune" art="rune-ring" alt="" aria-hidden="true" loading="lazy" />
          <div className="how-medium" aria-hidden="true">
            <div className="how-beam" />
          </div>
          <LayerImage className="how-crack" art="crack" alt="" aria-hidden="true" loading="lazy" />
          <LayerImage className="how-seal" art="wax-seal" alt="" aria-hidden="true" loading="lazy" />
          <div className="how-beats">
            <div className="how-beat how-beat-1">
              <LayerImage className="beat-stone" art="stone-gothic" alt="" aria-hidden="true" loading="lazy" />
              <p className="beat-line">Python keeps changing. Packages that worked start to break.</p>
            </div>
            <div className="how-beat how-beat-2">
              <LayerImage className="beat-stone" art="stone-gothic" alt="" aria-hidden="true" loading="lazy" />
              <p className="beat-line">Necromancer finds exactly what broke and applies one small, known fix.</p>
            </div>
            <div className="how-beat how-beat-3">
              <LayerImage className="beat-stone" art="stone-gothic" alt="" aria-hidden="true" loading="lazy" />
              <p className="beat-line">It only counts if the package&rsquo;s own original tests pass.</p>
            </div>
          </div>
        </div>
      </div>
    </section>
  )
}
