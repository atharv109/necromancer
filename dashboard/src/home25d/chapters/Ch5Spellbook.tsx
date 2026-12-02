import { useState } from 'react'
import { useData } from '../../catalog'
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
const GLYPHS = ['ᚠ', 'ᚢ', 'ᚦ', 'ᚨ', 'ᚱ', 'ᚲ', 'ᚷ', 'ᚹ', 'ᚺ', 'ᚾ', 'ᛁ', 'ᛃ']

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
  const spells = useData<Spell[]>('spells.json')?.data ?? []
  // two counts on purpose (both from the import): a rune card's "packages
  // raised" is the rule's souls from spells.json; the versioneer plaque counts
  // rows of versioneer.json = packages whose fix touched versioneer.py
  const versioneer = useData<Versioneer>('versioneer.json')?.data
  const [active, setActive] = useState(0)
  const current = spells[active]
  const versioneerCount = versioneer?.rows.length
  // superlative stays honest: computed, only rendered if r012 really is the max
  const r012 = spells.find((s) => s.shortId === 'r012')
  const biggest = !!r012 && spells.length > 0 && spells.every((s) => s.souls <= r012.souls)

  return (
    <section className="ch ch-spellbook" id="ch-spellbook" data-chapter="spellbook">
      <div className="pin-wrap sb-stage">
        <div className="layer sb-sky"><img src="/art/stone-gothic.webp" alt="" /></div>

        <header className="sb-head">
          <h2 className="ch-heading">The Spellbook</h2>
          <p className="sb-q">Which spells raised them?</p>
          <p className="sb-a">{spells.length ? numWord(spells.length) : '…'} spells — each one fixes exactly one kind of break, proven by the packages' own tests.</p>
        </header>

        {/* the rune wheel: like the TreeHacks tracks wheel, ghost at the centre */}
        <div className="sb-wheel">
          <div className="sb-ring">
            <img className="sb-ring-art" src="/art/rune-ring.webp" alt="" aria-hidden="true" />
            {spells.map((s, i) => (
              <button
                key={s.shortId}
                type="button"
                className={`sb-rune${i === active ? ' active' : ''}`}
                style={{ ['--a' as string]: `${i * (360 / Math.max(spells.length, 1)) - 90}deg` }}
                aria-label={`${s.name} — ${s.souls} packages raised`}
                title={s.name}
                onMouseEnter={() => setActive(i)}
                onFocus={() => setActive(i)}
                onClick={() => setActive(i)}
                data-active={i === active}
              >
                <span className="sb-rune-glyph" aria-hidden="true">{GLYPHS[i] ?? '᚛'}</span>
                <span className="sb-rune-count" aria-hidden="true">{s.souls}</span>
                <span className="sb-rune-name" aria-hidden="true">{s.name}</span>
              </button>
            ))}
          </div>
          <img className="mascot sb-mascot" src="/art/ghost-sit.webp" alt="" width="96" />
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
          <p className="sb-plaque">
            One stale versioneer.py file broke <strong>{versioneerCount ?? '…'}</strong> packages
            {biggest ? ' — the biggest spell in the book' : ''}.
          </p>
        </aside>
      </div>
    </section>
  )
}
