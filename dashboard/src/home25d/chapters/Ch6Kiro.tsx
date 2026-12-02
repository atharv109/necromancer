import { useLayoutEffect, useRef } from 'react'
import gsap from 'gsap'
import { ScrollTrigger } from 'gsap/ScrollTrigger'
import { useData } from '../catalog'

type KiroData = {
  specs: { folder: string; shortId: string; url: string; tasks: number; completed: number }[]
  hooks: { name: string; url: string }[]
  steering: { name: string; url: string }[]
  totals: { specs: number; tasks: number }
}

const REPO = 'https://github.com/atharv109/necromancer'

/**
 * Chapter 6 · BUILT WITH KIRO — the grimoire alcove.
 * One question on the first screen: "Who actually wrote this?"
 * Three grimoire pages, each a real fact from .kiro/ (counts + URLs come
 * from /data/kiro.json — never hardcoded). No pin: a scrolled reveal with
 * transform/opacity only.
 */
export default function Ch6Kiro() {
  const rootRef = useRef<HTMLElement>(null)
  const kiroResult = useData<KiroData>('kiro.json')
  const kiro = kiroResult?.data

  const specCount = kiro?.totals?.specs ?? kiro?.specs?.length
  const taskCount = kiro?.totals?.tasks
  const steeringPolicy = kiro?.steering?.find((s) => s.name === 'migration-policy.md')?.url
  const hookBlock = kiro?.hooks?.find((h) => h.name === 'block-test-writes.json')?.url
  const hookScript = kiro?.hooks?.find((h) => h.name === 'block-test-writes.py')?.url

  useLayoutEffect(() => {
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const root = rootRef.current
    if (!root) return
    if (reduced) return // instant readable state

    const ctx = gsap.context(() => {
      // title answers first; the grimoire pages rise in as you reach them
      gsap.from('.kiro-head', {
        scrollTrigger: { trigger: root, start: 'top 70%', once: true },
        opacity: 0, y: 32, duration: 0.9, ease: 'power2.out', stagger: 0.12,
      })
      gsap.from('.grimoire-page', {
        scrollTrigger: { trigger: '.grimoire-row', start: 'top 82%', once: true },
        opacity: 0, y: 56, duration: 0.8, ease: 'power2.out', stagger: 0.16,
      })
      // ghost bobs while it reads the open spec
      gsap.to('.kiro-ghost', { y: -12, duration: 2.4, yoyo: true, repeat: -1, ease: 'sine.inOut' })
    }, rootRef)
    return () => ctx.revert()
  }, [])

  const pages = [
    {
      seal: 'S',
      title: 'Every rule began as a spec',
      big: specCount != null ? String(specCount) : '…',
      bigSub: taskCount != null ? `specs · ${taskCount} tasks` : 'specs',
      body: 'Kiro wrote each rule as requirements, design and tasks — checked off one by one — before it touched any code.',
      links: [
        { label: 'Open the grimoire', href: '/kiro', internal: true },
        { label: '.kiro/specs', href: `${REPO}/tree/main/.kiro/specs`, internal: false },
      ],
    },
    {
      seal: '§',
      title: 'Steering refused to edit a test',
      quote: '“Never modify a package’s tests.”',
      body: 'migration-policy.md, rule 1. A package only counts as revived when its original tests pass untouched.',
      links: [
        {
          label: 'Read migration-policy.md',
          href: steeringPolicy ?? `${REPO}/blob/main/.kiro/steering/migration-policy.md`,
          internal: false,
        },
      ],
    },
    {
      seal: '✦',
      title: 'A hook that stopped it cheating',
      body: 'Kiro’s own hook intercepts every write to a package’s test files and refuses it — the rule enforced at the tool-call boundary, not the honor system.',
      links: [
        {
          label: hookBlock ? fileNameOf(hookBlock) : 'block-test-writes.json',
          href: hookBlock ?? `${REPO}/blob/main/.kiro/hooks/block-test-writes.json`,
          internal: false,
        },
        {
          label: hookScript ? fileNameOf(hookScript) : 'block-test-writes.py',
          href: hookScript ?? `${REPO}/blob/main/.kiro/hooks/block-test-writes.py`,
          internal: false,
        },
      ],
    },
  ]

  return (
    <section className="ch ch-kiro" id="ch-kiro" data-chapter="kiro" ref={rootRef}>
      <div className="kiro-stage">
        {/* stone alcove backdrop, lit from below by the desk lantern */}
        <div className="kiro-backdrop" aria-hidden="true" />
        <div className="kiro-lanternlight" aria-hidden="true" />

        <header className="kiro-head kiro-kicker">Chapter six · Built with Kiro</header>
        <h2 className="kiro-head kiro-title">Built with Kiro</h2>
        <p className="kiro-head kiro-answer">
          Kiro actually wrote it — every rule, every fix — and also wrote the rules that stopped itself from cheating.
        </p>

        <div className="grimoire-row">
          {pages.map((p, i) => (
            <article key={i} className="grimoire-page">
              <span className="page-seal" aria-hidden="true">{p.seal}</span>
              <h3 className="page-title">{p.title}</h3>
              {p.big != null && <div className="page-big">{p.big}</div>}
              {p.bigSub && <div className="page-bigsub">{p.bigSub}</div>}
              {p.quote && <p className="page-quote">{p.quote}</p>}
              <p className="page-body">{p.body}</p>
              <div className="page-links">
                {p.links.map((l) =>
                  l.internal ? (
                    <a key={l.href} className="page-link" href={l.href}>{l.label} →</a>
                  ) : (
                    <a key={l.href} className="page-link" href={l.href} target="_blank" rel="noopener noreferrer">{l.label} ↗</a>
                  ),
                )}
              </div>
            </article>
          ))}
        </div>

        {/* the ghost sits at the edge of the alcove, reading the open spec */}
        <div className="kiro-ghost" aria-hidden="true">
          <img src="/art/ghost-sit.webp" alt="" width="168" height="192" loading="lazy" />
        </div>

        <svg className="grain" aria-hidden="true">
          <filter id="n25d-kiro">
            <feTurbulence type="fractalNoise" baseFrequency="0.8" numOctaves="2" stitchTiles="stitch" />
            <feColorMatrix type="saturate" values="0" />
          </filter>
          <rect width="100%" height="100%" filter="url(#n25d-kiro)" />
        </svg>
      </div>
    </section>
  )
}

// kiro.json stores the hook filename inside its url path; keep the chip short and real
function fileNameOf(url: string) {
  return url.split('/').pop() ?? url
}
