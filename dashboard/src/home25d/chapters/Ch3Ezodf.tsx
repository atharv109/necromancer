import { useLayoutEffect, useRef } from 'react'
import gsap from 'gsap'
import { ScrollTrigger } from 'gsap/ScrollTrigger'
import { useData, packageKey, packageShard } from '../../catalog'

import './ch3.css'

type Counts = { passed?: number; failed?: number; errors?: number }
type EzPkg = {
  name: string
  preFunnel?: {
    baseline?: { passed?: number; errors?: number; first_error?: string }
    after?: Counts
  }
  ruleChips?: { id: string; title: string; url: string }[]
}

gsap.registerPlugin(ScrollTrigger)

// 3 · THE CLEARING — ezodf: one real fix, only the package's own tests judge it.
export default function Ch3Ezodf() {
  const section = useRef<HTMLElement | null>(null)
  const revealedRef = useRef(false)
  const revealRef = useRef<(() => void) | null>(null)
  const revealRetry = useRef(0)

  const ezKey = packageKey('ezodf')
  const data = useData<Record<string, EzPkg>>(`packages/${packageShard(ezKey)}.json`)
  const record = data?.data && Object.hasOwn(data.data, ezKey) ? data.data[ezKey] : undefined
  const before = record?.preFunnel?.baseline?.passed ?? 0
  const after = record?.preFunnel?.after?.passed ?? 0
  // WHY beats (review item 5): every value from the record — the crashing test
  // file count, the missing module name derived from first_error, the rule id.
  const errCount = record?.preFunnel?.baseline?.errors
  const whyModule = record?.preFunnel?.baseline?.first_error?.match(/No module named '([^']+)'/)?.[1]
  const rule = record?.ruleChips?.[0]?.id

  const reveal = () => {
    const sec = section.current
    if (!sec || revealedRef.current) return
    // the import may still be loading when the visitor arrives: wait for it,
    // otherwise the tally would count to a stale `after`
    if (after === 0) {
      revealRetry.current += 1
      if (revealRetry.current < 30) setTimeout(() => revealRef.current?.(), 300)
      return
    }
    revealedRef.current = true
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const tally = sec.querySelector('.demo-tally-num')
    if (reduced) {
      sec.classList.add('raised')
      const crack = sec.querySelector('.demo-crack')
      if (crack) gsap.set(crack, { opacity: 0 })
      if (tally) tally.textContent = String(after)
      sec.querySelectorAll('.demo-why-beat').forEach((b) => b.classList.add('shown'))
      const btn = sec.querySelector('.raise-btn') as HTMLButtonElement | null
      if (btn) btn.disabled = true
      return
    }
    const counter = { n: before }
    sec.classList.add('raised')
    gsap
      .timeline()
      .to(sec.querySelector('.demo-ring'), { opacity: 0.5, rotation: 640, duration: 1.7, ease: 'power2.inOut' }, 0)
      .to(sec.querySelector('.demo-crack'), { opacity: 0, scale: 1.25, duration: 1.2, ease: 'power1.inOut' }, 0.2)
      .to(counter, {
        n: after, duration: 1.5, ease: 'power1.inOut',
        onUpdate: () => {
          if (tally) tally.textContent = String(Math.round(counter.n))
        },
      }, 0.4)
      .to(tally, { color: 'var(--h-lantern)', duration: 1.2, ease: 'power1.inOut' }, 0.5)
      .fromTo(
        sec.querySelector('.demo-seal'),
        { opacity: 0, scale: 2.3, rotation: -14 },
        { opacity: 1, scale: 1, rotation: 0, duration: 0.65, ease: 'back.out(2.4)' }, 1.25,
      )
      .to(sec.querySelector('.demo-caption'), { opacity: 1, duration: 0.5 }, 1.5)
      .call(() => {
        const btn = sec.querySelector('.raise-btn') as HTMLButtonElement | null
        if (btn) btn.disabled = true
      })
  }
  revealRef.current = reveal

  useLayoutEffect(() => {
    const sec = section.current
    if (!sec) return
    const ctx = gsap.context(() => {
      ScrollTrigger.create({ trigger: sec, start: 'top 65%', once: true, onEnter: () => reveal() })
      // the WHY is staged as scroll beats, one per threshold (review item 5)
      sec.querySelectorAll<HTMLElement>('.demo-why-beat').forEach((beat, i) => {
        ScrollTrigger.create({
          trigger: sec,
          start: `top ${62 - i * 9}%`,
          once: true,
          onEnter: () => beat.classList.add('shown'),
        })
      })
    }, sec)
    return () => ctx.revert()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  return (
    <section className="ch ch-demo" id="ch-demo" ref={section}>
      <div className="demo-scene">
        <img className="demo-ring" src="/art/rune-ring.webp" alt="" aria-hidden="true" loading="lazy" />
        <div className="demo-stone">
          <img className="demo-stone-bg" src="/art/stone-gothic.webp" alt="" aria-hidden="true" loading="lazy" />
          <div className="demo-face">
            <p className="demo-label">ezodf · a Python package for OpenDocument files</p>
            <p className="demo-tally">
              <span className="demo-tally-num">{before}</span>
              <span className="demo-tally-cap">tests passing</span>
            </p>
            <img className="demo-crack" src="/art/crack.webp" alt="" aria-hidden="true" loading="lazy" />
            <img className="demo-seal" src="/art/wax-seal.webp" alt="" aria-hidden="true" loading="lazy" />
            <button className="raise-btn" type="button" onClick={() => reveal()}>Raise it</button>
          </div>
        </div>
        <p className="demo-caption">
          The fix: ezodf used lxml but never declared it. One rule declared it. Its {after} tests, untouched, now pass.
        </p>
        {/* the WHY, in plain words, staged as scroll beats (review item 5);
            every number comes from the ezodf record in the import */}
        <div className="demo-why">
          {whyModule && <p className="demo-why-beat">{whyModule} was never declared.</p>}
          <p className="demo-why-beat">
            All {errCount != null ? errCount : '…'} test files crash before a single test runs.
          </p>
          <p className="demo-why-beat">
            One rule declares it{rule ? <> — <span className="demo-rule-chip">{rule}</span></> : '.'}
          </p>
          <p className="demo-why-beat">{after} pass. Tests untouched.</p>
        </div>
      </div>
    </section>
  )
}
