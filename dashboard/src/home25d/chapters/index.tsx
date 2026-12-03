// Chapters 2-7 ship as one chunk, imported after the hero's first paint.
// One module so they still mount together, in page order (their pins depend on it).
import Ch2How from './Ch2How'
import Ch3Ezodf from './Ch3Ezodf'
import Ch4Rising from './Ch4Rising'
import Ch5Spellbook from './Ch5Spellbook'
import Ch6Kiro from './Ch6Kiro'
import Ch7Explore from './Ch7Explore'

export default function Chapters() {
  return (
    <>
      {/* 2 · THE RITE */}
      <Ch2How />
      {/* 3 · THE CLEARING */}
      <Ch3Ezodf />
      {/* 4 · THE RISING */}
      <Ch4Rising />
      {/* 5 · SPELLBOOK */}
      <Ch5Spellbook />
      {/* 6 · BUILT WITH KIRO */}
      <Ch6Kiro />
      {/* 7 · EXPLORE + LINKS (dawn ending) */}
      <Ch7Explore />
    </>
  )
}
