import LayerImage from '../../world/LayerImage'
import { useLayoutEffect, useRef } from 'react'
import gsap from 'gsap'
import { useData } from '../../catalog'
import { addHold, pinHold } from '../snap'
import './ch4.css'

type IndexData = {
  stages: { label: string; count: number }[]
  broughtBack?: Record<string, number>
}
export default function Ch4Rising() {
  const sectionRef = useRef<HTMLElement>(null)
  const countRef = useRef<HTMLParagraphElement>(null)

  const idx = useData<IndexData>('index.json')
  const data = idx?.data
  // the one number this chapter climbs to; never hardcoded, always the import
  const total = data?.stages?.find((s) => s.label === 'Brought back')?.count
  const bb = data?.broughtBack
  const chips = [
    { label: 'revived', count: bb?.['revived'] },
    { label: 'revived with tests modernized', count: bb?.['revived (tests modernized)'] },
    { label: 'restored to how they ran in their era', count: bb?.['restored to era'] },
  ]

  useLayoutEffect(() => {
    const section = sectionRef.current
    const countEl = countRef.current
    if (!section || !countEl || !total) return // final painted state until the import arrives
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const rowEls = Array.from(section.querySelectorAll<HTMLElement>('.grave-row'))
    const glowEls = rowEls.map((r) => r.querySelector<HTMLElement>('.glow'))
    const countObj = { v: 0 }
    let displayedCount = countEl.textContent

    if (reduced) {
      // instant states: all risen and glowing, counter already shows the total
      gsap.set(rowEls, { yPercent: 0, opacity: 1 })
      gsap.set(glowEls, { opacity: 1 })
      rowEls.forEach((row) => row.classList.add('risen', 'shown'))
      countEl.textContent = String(total)
      return
    }

    let removeHold: (() => void) | undefined
    const ctx = gsap.context(() => {
      rowEls.forEach((row) => row.classList.remove('risen', 'shown'))
      gsap.set(rowEls, { yPercent: 72, opacity: 0 })
      gsap.set(glowEls, { opacity: 0 })
      gsap.set('.rising-chip', { opacity: 0, y: 14 })

      const tl = gsap.timeline({
        scrollTrigger: {
          trigger: section,
          start: 'top top',
          end: '+=227%',
          pin: true,
          scrub: 0.6,
          invalidateOnRefresh: true,
        },
      })
      // wave order: far rows rise first, front rows last. One wave per quarter
      // of the pin, so every 25% of the counter shows a new row rising and
      // swapping dark -> risen (review item 6: verified in frames at
      // 25/50/75/100%). Each row crossfades to its glowing version as it
      // settles, and the `.risen` class follows the glow so the hover
      // brighten (review-WORLD B) shows the art the row is actually showing
      rowEls.forEach((row, i) => {
        const glowEl = glowEls[i]
        const at = i * 0.95
        // `.shown` gates the hover hotspots: no tooltip over ground that hasn't
        // risen yet (t76 follow-up); `.risen` routes the hover to the risen art
        tl.to(row, {
          yPercent: 0, opacity: 1, ease: 'power2.out', duration: 1.1,
          onUpdate: () => row.classList.toggle('shown', Number(gsap.getProperty(row, 'opacity')) > 0.15),
        }, at)
        if (glowEl) {
          tl.to(
            glowEl,
            {
              opacity: 1,
              ease: 'power1.inOut',
              duration: 0.75,
              onUpdate: () => row.classList.toggle('risen', parseFloat(glowEl.style.opacity) > 0.5),
            },
            at + 0.45,
          )
        }
      })
      // the counter is tied to the same scroll progress as the waves
      tl.to(
        countObj,
        {
          v: total,
          ease: 'none',
          duration: 4,
          onUpdate: () => {
            const nextCount = String(Math.round(countObj.v))
            if (nextCount === displayedCount) return
            countEl.textContent = nextCount
            displayedCount = nextCount
          },
        },
        0,
      )
      tl.to('.rising-chip', { opacity: 1, y: 0, stagger: 0.18, ease: 'power2.out', duration: 0.6 }, 3.2)
      // hold the finished field from 4.2 to 5.9, then leave
      tl.to('.rising-field', { autoAlpha: 0, duration: 1.2, ease: 'none' }, 5.9)
      // still margins at both pin edges, so the scrub catch-up never rests on a tween
      tl.shiftChildren(0.4)
      tl.set({}, {}, 7.9)
      removeHold = addHold('rising', pinHold(() => tl.scrollTrigger, 4.6 / 7.9, 6.3 / 7.9))
      // the pin start is recomputed by Home25D's deferred refresh (sort + refresh)
    }, section)
    return () => {
      removeHold?.()
      ctx.revert()
    }
  }, [total])

  return (
    <section className="ch ch-rising" id="ch-rising" data-chapter="rising" ref={sectionRef}>
      <div className="pin-wrap rising-stage">
        {/* the night sky is the world stage's backdrop; the grave waves are
            this chapter's content inside the world */}

        <div className="rising-field">
          <div className="grave-row row-4 flip">
            <LayerImage art="graves-dark-1" alt="" loading="lazy" />
            <LayerImage className="glow" art="graves-risen" alt="" loading="lazy" />
          </div>
          <div className="grave-row row-3">
            <LayerImage art="graves-dark-1" alt="" loading="lazy" />
            <LayerImage className="glow" art="graves-risen" alt="" loading="lazy" />
          </div>
          <div className="grave-row row-2 flip">
            <LayerImage art="graves-dark-1" alt="" loading="lazy" />
            <LayerImage className="glow" art="graves-risen" alt="" loading="lazy" />
          </div>
          <div className="grave-row row-1">
            <LayerImage art="graves-dark-1" alt="" loading="lazy" />
            <LayerImage className="glow" art="graves-risen" alt="" loading="lazy" />
          </div>
        </div>

        <header className="rising-head">
          <h2 className="ch-heading">The Rising</h2>
          <p className="rising-q">How many came back?</p>
          <p className="rising-count"><span ref={countRef}>{total ?? 'â€¦'}</span></p>
          <p className="rising-sub">packages rose. Each one works on Python 3.13 the way it did in its era.</p>
          <ul className="rising-chips">
            {chips.map((c) => (
              <li key={c.label} className="rising-chip">
                <strong>{c.count ?? 'â€¦'}</strong> {c.label}
              </li>
            ))}
          </ul>
        </header>

        {/* per review F the narrator is the ONLY ghost on the page: the gravestone
            sprite (ghost-wave) is gone from this chapter */}

      </div>
    </section>
  )
}

