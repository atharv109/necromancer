/**
 * Narrator — the ghost becomes the guide: fixed bottom-right, small, never over content.
 * Pose + one speech line per chapter; clicking him opens a panel of question chips whose
 * answers resolve every number from the data import (narrator-text.ts holds ALL wording).
 */
import { useEffect, useRef, useState, type ReactNode } from 'react'
import { packageKey, packageShard, useData } from '../catalog'
import { POSE, QUESTIONS, SPEECH, resolveTemplate, type ChapterKey, type NarratorData } from './narrator-text'
import './narrator.css'

type Shard = Record<string, NarratorData['ezodf']>

/** Turn /pkg/ and https:// references inside an answer into real links. */
function linkify(text: string): ReactNode[] {
  const parts: ReactNode[] = []
  const re = /(https:\/\/[^\s]+|\/pkg\/[\w.-]+)/g
  let last = 0
  for (const match of text.matchAll(re)) {
    const url = match[0]
    if (match.index > last) parts.push(text.slice(last, match.index))
    const href = url.replace(/[.,]$/, '')
    parts.push(<a key={href} href={href}>{href}</a>)
    last = match.index + href.length // trailing punctuation belongs to the next text slice
  }
  if (last < text.length) parts.push(text.slice(last))
  return parts
}

export default function Narrator() {
  const [chapter, setChapter] = useState<ChapterKey>('hero')
  const [open, setOpen] = useState(false)
  const [selected, setSelected] = useState<number | null>(null)

  const index = useData<NarratorData['index']>('index.json')
  const spells = useData<NarratorData['spells']>('spells.json')
  const causes = useData<NarratorData['causes']>('causes.json')
  const refusals = useData<NarratorData['refusals']>('refusals.json')
  const versioneer = useData<NarratorData['versioneer']>('versioneer.json')
  const kiro = useData<NarratorData['kiro']>('kiro.json')

  // The ezodf shard (~1 MB) loads on first need: entering the demo chapter or opening the panel.
  const [ezodfPath, setEzodfPath] = useState<string | null>(null)
  const ezodfShard = useData<Shard>(ezodfPath)
  useEffect(() => {
    if (open || chapter === 'demo') setEzodfPath((path) => path ?? `packages/${packageShard(packageKey('ezodf'))}.json`)
  }, [open, chapter])

  const data: NarratorData = {
    index: index?.data, spells: spells?.data, causes: causes?.data,
    refusals: refusals?.data, versioneer: versioneer?.data, kiro: kiro?.data,
    ezodf: ezodfShard?.data?.[packageKey('ezodf')],
  }

  // Which chapter is active: the page's rail already computes this pin-aware from the gsap
  // ticker (section under screen centre) — read its state instead of re-deriving it.
  useEffect(() => {
    let raf = 0
    let last = ''
    const tick = () => {
      const dataCh = document.querySelector('.home25d .rail button.active')?.getAttribute('data-ch')
      if (dataCh && dataCh !== last) { last = dataCh; setChapter(dataCh as ChapterKey) }
      raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [])

  const panelRef = useRef<HTMLDivElement>(null)
  const ghostRef = useRef<HTMLButtonElement>(null)

  // Esc closes the panel; focus returns to the ghost so keyboard users are not stranded.
  useEffect(() => {
    if (!open) return
    panelRef.current?.focus()
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') { setOpen(false); ghostRef.current?.focus() }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open])

  // A dismissed ghost stays hidden for the browser view (session), best effort.
  const [dismissed, setDismissed] = useState(false)
  useEffect(() => {
    try { setDismissed(sessionStorage.getItem('narrator-hidden') === '1') } catch { /* private mode: show him */ }
  }, [])

  if (dismissed) return null

  const speech = resolveTemplate(SPEECH[chapter], data)
  return (
    <div className="narrator" data-chapter={chapter}>
      <div className="narrator-speech" role="status">{speech}</div>
      <button
        ref={ghostRef}
        className="narrator-ghost"
        aria-expanded={open}
        aria-label="Ask the narrator"
        onClick={() => setOpen((v) => !v)}
      >
        <img src={`/art/ghost-${POSE[chapter]}.webp`} alt="" width="72" height="80" />
      </button>
      {open && (
        <div ref={panelRef} tabIndex={-1} className="narrator-panel" role="dialog" aria-label="Ask the narrator">
          <button className="narrator-close" aria-label="Close the panel" onClick={() => { setOpen(false); ghostRef.current?.focus() }}>×</button>
          <h2>Ask the narrator</h2>
          <ul className="narrator-chips">
            {QUESTIONS.map(({ q, a }, i) => (
              <li key={q.slice(0, 24)}>
                <button
                  className="narrator-chip"
                  aria-expanded={selected === i}
                  onClick={() => setSelected((sel) => (sel === i ? null : i))}
                >{resolveTemplate(q, data)}</button>
                {selected === i && <p className="narrator-answer">{linkify(resolveTemplate(a, data))}</p>}
              </li>
            ))}
          </ul>
          <button className="narrator-dismiss" onClick={() => {
            setOpen(false)
            try { sessionStorage.setItem('narrator-hidden', '1') } catch { /* private mode */ }
            setDismissed(true)
          }}>Hide the ghost</button>
        </div>
      )}
    </div>
  )
}



