import { useLayoutEffect, useRef, useState } from 'react'
import gsap from 'gsap'
import { ScrollTrigger } from 'gsap/ScrollTrigger'
import { useData, packageKey, packageShard } from '../../catalog'
import { refreshAll } from '../Home25D'
import { addHold, sectionHold } from '../snap'
import LayerImage from '../../world/LayerImage'
import { useNear } from '../../world/defer'
import './ch3.css'

type EzPkg = {
  preFunnel?: {
    baseline?: { passed?: number; errors?: number; first_error?: string }
    after?: { passed?: number }
  }
  ruleChips?: { id: string }[]
}

gsap.registerPlugin(ScrollTrigger)

export default function Ch3Ezodf() {
  const section = useRef<HTMLElement>(null)
  const tally = useRef<HTMLSpanElement>(null)
  const raise = useRef<(() => void) | null>(null)
  const [activeBeat, setActiveBeat] = useState(0)
  const [raisedByTap, setRaisedByTap] = useState(false)
  const [raised, setRaised] = useState(false)

  const key = packageKey('ezodf')
  const near = useNear(section)
  const record = useData<Record<string, EzPkg>>(near ? `packages/${packageShard(key)}.json` : null)?.data?.[key]
  const baseline = record?.preFunnel?.baseline
  const before = baseline?.passed
  const after = record?.preFunnel?.after?.passed
  const module = baseline?.first_error?.match(/No module named '([^']+)'/)?.[1] ?? 'lxml'
  const rule = record?.ruleChips?.[0]?.id.match(/^MR-\d+-(\d+)-/)?.[1]
  const beats = [
    `${before ?? '…'} tests passing`,
    `ezodf used ${module} but never declared it`,
    `All ${baseline?.errors ?? '…'} test files crash before a single test runs`,
    `One rule declares it${rule ? ` (r${rule})` : ''}`,
    `${after ?? '…'} pass. Tests untouched.`,
  ]

  // the sticky stretch is the rest zone: captions switch instantly inside it
  useLayoutEffect(() => addHold('demo', sectionHold(section.current!)), [])

  useLayoutEffect(() => {
    if (!section.current || !tally.current || before == null || after == null) return
    const sec = section.current
    const counterText = tally.current
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    let played = false

    const ctx = gsap.context((context) => {
      if (!reduced) {
        gsap.fromTo('.demo-scene', { autoAlpha: 0 }, {
          autoAlpha: 1, ease: 'none',
          scrollTrigger: { trigger: sec, start: 'top 75%', end: 'top 25%', scrub: true },
        })
        gsap.to('.demo-scene', {
          autoAlpha: 0, ease: 'none',
          scrollTrigger: { trigger: sec, start: 'bottom bottom', end: 'bottom 84%', scrub: true },
        })
      }
      context.add('raise', () => {
        if (played) return
        played = true
        setRaised(true)
        if (reduced) {
          counterText.textContent = String(after)
          return
        }

        const counter = { value: before }
        gsap.timeline()
          .to('.demo-ring', { rotation: 360, duration: 0.8, ease: 'power2.inOut' }, 0)
          .to('.demo-crack', { opacity: 0, scale: 1.12, duration: 0.5 }, 0.1)
          .to(counter, {
            value: after, duration: 0.65, ease: 'power1.inOut',
            onUpdate: () => { counterText.textContent = String(Math.round(counter.value)) },
          }, 0.1)
          .fromTo('.demo-seal', { opacity: 0, scale: 1.5 }, { opacity: 1, scale: 1, duration: 0.3 }, 0.5)
      })
    }, sec)
    raise.current = () => ctx.raise()

    const update = ({ progress }: ScrollTrigger) => {
      const beat = Math.min(beats.length - 1, Math.floor(progress * beats.length))
      setActiveBeat(beat)
      if (beat === beats.length - 1) raise.current?.()
    }
    const trigger = ScrollTrigger.create({
      trigger: sec,
      start: 'top top',
      end: 'bottom bottom',
      onUpdate: update,
      onRefresh: update,
    })
    refreshAll()

    return () => {
      raise.current = null
      trigger.kill()
      ctx.revert()
    }
  }, [before, after, beats.length])

  return (
    <section className={`ch ch-demo${raised ? ' raised' : ''}`} id="ch-demo" ref={section}>
      <div className="demo-stage">
        <div className="demo-scene">
          <LayerImage className="demo-ring" art="rune-ring" alt="" loading="lazy" />
          <div className="demo-stone">
            <LayerImage className="demo-stone-bg" art="stone-gothic" alt="" loading="lazy" />
            <div className="demo-face">
              <p className="demo-label">ezodf · a Python package for OpenDocument files</p>
              <p className="demo-tally"><span className="demo-tally-num" aria-hidden="true" ref={tally}>{before ?? '…'}</span></p>
              <LayerImage className="demo-crack" art="crack" alt="" loading="lazy" />
              <LayerImage className="demo-seal" art="wax-seal" alt="" loading="lazy" />
              <button className="raise-btn" type="button" disabled={raised || after == null} onClick={() => {
                setRaisedByTap(true)
                raise.current?.()
              }}>Raise it</button>
            </div>
          </div>
          <p className="demo-why-beat" aria-live={raisedByTap ? 'polite' : 'off'}>
            {beats[raised ? beats.length - 1 : activeBeat]}
          </p>
        </div>
      </div>
    </section>
  )
}
