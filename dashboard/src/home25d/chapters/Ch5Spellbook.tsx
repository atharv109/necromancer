import { useLayoutEffect, useRef, useState } from 'react'
import gsap from 'gsap'
import { useData } from '../../catalog'
import { addHold, sectionHold } from '../snap'
import { refreshAll } from '../Home25D'
import LayerImage from '../../world/LayerImage'
import './ch5.css'

type Spell = {
  shortId: string
  name: string
  fixes: string
  souls: number
  ruleId: string
  url: string
}

// decorative rune diamond order matches spells.json order (biggest souls first)
export const GLYPHS = ['ᚠ', 'ᚢ', 'ᚦ', 'ᚨ', 'ᚱ', 'ᚲ', 'ᚷ', 'ᚹ', 'ᚺ', 'ᚾ', 'ᛁ', 'ᛃ']

// "what broke" from the imported rule registry id ("MR-2026-012-configparser"
// -> "configparser"); the tests-modernizing spell is not an MR rule, so it gets
// the plain-words description.
function whatBroke(ruleId: string) {
  return ruleId.startsWith('MR-')
    ? ruleId.replace(/^MR-\d+-\d+-/, '').replace(/-/g, ' ')
    : 'the tests ran on old Python idioms'
}

// count as a number word for prose ("Twelve spells"); falls back to digits
const WORDS = ['Zero', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine', 'Ten', 'Eleven', 'Twelve', 'Thirteen', 'Fourteen', 'Fifteen', 'Sixteen', 'Seventeen', 'Eighteen', 'Nineteen', 'Twenty']
function numWord(n: number) {
  return WORDS[n] ?? String(n)
}

type Versioneer = {
  rule: string
  url: string
  rows: { name: string }[]
}

export default function Ch5Spellbook() {
  const section = useRef<HTMLElement>(null)

  useLayoutEffect(() => addHold('spellbook', sectionHold(section.current!)), [])

  // picking a rune can change the card's height (phone), which moves every
  // trigger below: re-measure, or the later fades come to rest half done
  useLayoutEffect(() => {
    const el = section.current!
    let height = el.offsetHeight
    const observer = new ResizeObserver(() => {
      if (el.offsetHeight === height) return
      height = el.offsetHeight
      refreshAll()
    })
    observer.observe(el)
    return () => observer.disconnect()
  }, [])

  useLayoutEffect(() => {
    const root = section.current
    if (!root) return
    const media = gsap.matchMedia()
    media.add('(min-width: 721px) and (prefers-reduced-motion: no-preference)', () => {
      gsap.to('.sb-grid', {
        autoAlpha: 0, ease: 'none',
        scrollTrigger: { trigger: root, start: 'bottom 92%', end: 'bottom 73%', scrub: true },
      })
    }, root)
    return () => media.revert()
  }, [])

  const spells = useData<Spell[]>('spells.json')?.data ?? []
  // the versioneer plaque counts rows of versioneer.json = packages whose fix
  // touched versioneer.py; it shows only while the versioneer rune is selected
  const versioneer = useData<Versioneer>('versioneer.json')?.data
  const [active, setActive] = useState(0)
  const [hover, setHover] = useState<number | null>(null)
  const current = spells[active]
  // superlative stays honest: computed, only rendered if r012 really is the max
  const r012 = spells.find((s) => s.shortId === 'r012')
  const biggest = !!r012 && spells.length > 0 && spells.every((s) => s.souls <= r012.souls)
  // the hover tally lives on one small tag outside the ring — never a number
  // resting on the wheel itself
  const step = 360 / Math.max(spells.length, 1)
  const tagRune = hover != null ? spells[hover] : null

  return (
    <section className="ch ch-spellbook" id="ch-spellbook" data-chapter="spellbook" ref={section}>
      <div className="pin-wrap sb-stage">
        {/* the world stage is the backdrop; the wheel + stone cards are content */}

        {/* intro above, wheel left, card right — nothing overlaps (review D) */}
        <div className="sb-grid">
          <header className="sb-head">
            <h2 className="ch-heading">The Spellbook</h2>
            <p className="sb-q">Which spells raised them?</p>
            <p className="sb-a">{spells.length ? numWord(spells.length) : '…'} spells — each one fixes exactly one kind of break, and the packages raised run on Python 3.13 the way they did in their era.</p>
          </header>

          {/* the rune wheel: like the TreeHacks tracks wheel, ghost at the centre */}
          <div className="sb-wheel">
            <div className="sb-ring">
              <LayerImage className="sb-ring-art" art="rune-ring" alt="" aria-hidden="true" loading="lazy" />
              {spells.map((s, i) => (
                <button
                  key={s.shortId}
                  type="button"
                  className={`sb-rune${i === active ? ' active' : ''}`}
                  style={{ ['--a' as string]: `${i * step - 90}deg` }}
                  aria-label={`${s.name} — ${s.souls} packages raised`}
                  title={s.name}
                  onPointerEnter={(event) => {
                    if (event.pointerType !== 'touch') { setActive(i); setHover(i) }
                  }}
                  onPointerLeave={(event) => {
                    if (event.pointerType !== 'touch') setHover(null)
                  }}
                  onFocus={(event) => {
                    if (event.currentTarget.matches(':focus-visible')) { setActive(i); setHover(i) }
                  }}
                  onBlur={() => setHover(null)}
                  onClick={() => { setActive(i); setHover(null) }}
                  aria-pressed={i === active}
                  data-active={i === active}
                >
                  <span className="sb-rune-glyph" aria-hidden="true">{GLYPHS[i] ?? '᚛'}</span>
                </button>
              ))}
            </div>
            {tagRune && (
              <span key={tagRune.shortId} className="sb-rune-tag" aria-hidden="true">
                {tagRune.souls} raised
              </span>
            )}
          </div>

          {/* the spell card: what broke -> the fix -> packages raised */}
          <aside className="sb-aside">
            <div className="sb-card" key={current?.shortId ?? 'empty'}>
              <div className="sb-card-inner">
                <h3 className="sb-card-name">{current?.name ?? '…'}</h3>
                <p className="sb-label">What broke</p>
                <p className="sb-card-row">{current ? whatBroke(current.ruleId) : '…'}</p>
                <p className="sb-label">The fix</p>
                <p className="sb-card-row">{current?.fixes ?? '…'}</p>
                <p className="sb-card-souls">{current ? `Raised ${current.souls} packages` : '…'}</p>
                {current?.shortId === 'r012' && versioneer && (
                  <p className="sb-card-sub">
                    {versioneer.rows.length} in versioneer.py, {current.souls - versioneer.rows.length} in other files
                  </p>
                )}
                <a className="sb-card-link" href={current?.url ?? '#'} onClick={(e) => !current && e.preventDefault()}>
                  read the spell's spec
                </a>
              </div>
            </div>
            {/* versioneer highlight only while its own rune is selected (review D) */}
            {current?.shortId === 'r012' && versioneer && (
              <p className="sb-plaque">
                One stale versioneer.py file broke <strong>{versioneer.rows.length}</strong> packages
                {biggest ? ' — the biggest spell in the book' : ''}.
              </p>
            )}
          </aside>
        </div>
      </div>
    </section>
  )
}
