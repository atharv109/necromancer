/**
 * Narrator — the ghost becomes the guide: fixed bottom-right, small, never over content.
 * Pose + one speech line per chapter; clicking him opens a panel of question chips whose
 * answers resolve every number from the data import (narrator-text.ts holds ALL wording).
 */
import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { packageKey, packageShard, useData } from '../catalog'
import LayerImage from '../world/LayerImage'
import { getActiveChapter, subscribeActiveChapter } from '../world/activeChapter'
import { POSE, QUESTIONS, resolveTemplate, type ChapterKey, type NarratorData } from './narrator-text'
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

function AskGhost() {
  const [question, setQuestion] = useState('')
  const [answer, setAnswer] = useState('')
  const [pending, setPending] = useState(false)
  const requestRef = useRef<AbortController | null>(null)

  useEffect(() => () => requestRef.current?.abort(), [])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (requestRef.current || !question.trim()) return
    const controller = new AbortController()
    requestRef.current = controller
    setPending(true)
    setAnswer('Thinking…')
    try {
      const response = await fetch('/api/ask', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question: question.trim() }),
        signal: AbortSignal.any([controller.signal, AbortSignal.timeout(25_000)]),
      })
      if (response.status === 429) {
        setAnswer('The ghost needs a rest — try the questions above.')
        return
      }
      if (!response.ok) throw new Error('Answer unavailable')
      const result: { answer?: unknown } = await response.json()
      if (typeof result.answer !== 'string' || !result.answer.trim()) throw new Error('Empty answer')
      setAnswer(result.answer)
    } catch {
      if (!controller.signal.aborted) setAnswer('The ghost is quiet — try the questions above.')
    } finally {
      requestRef.current = null
      if (!controller.signal.aborted) setPending(false)
    }
  }

  const record = 'https://github.com/atharv109/necromancer'
  return (
    <form className="narrator-ask" onSubmit={submit}>
      <div className="narrator-ask-row">
        <input aria-label="Ask the ghost" placeholder="Ask the ghost…" maxLength={300}
          enterKeyHint="send" value={question} onChange={(event) => setQuestion(event.target.value)} />
        <button className="narrator-chip" type="submit" disabled={pending || !question.trim()}>Ask</button>
      </div>
      <div className={answer ? 'narrator-answer' : undefined} aria-live="polite">
        {answer.endsWith(record) ? <>{answer.slice(0, -record.length)}<a href={record}>{record}</a></> : answer}
      </div>
    </form>
  )
}

export default function Narrator() {
  const [chapter, setChapter] = useState<ChapterKey>('hero')
  const [open, setOpen] = useState(false)
  const [selected, setSelected] = useState<number | null>(null)
  const [speechVisible, setSpeechVisible] = useState(true)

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

  // Which chapter is active: Home25D's rail ticker publishes the section under
  // screen centre to the shared activeChapter store (the rail is hidden on phone).
  useEffect(() => {
    const update = (id: string) => {
      if (!id) return
      setChapter((current) => {
        if (current !== id) setSpeechVisible(true)
        return id as ChapterKey
      })
    }
    update(getActiveChapter())
    const unsubscribe = subscribeActiveChapter(update)
    return () => { unsubscribe() }
  }, [])

  useEffect(() => {
    if (!speechVisible) return
    const timer = window.setTimeout(() => setSpeechVisible(false), 4000)
    return () => window.clearTimeout(timer)
  }, [chapter, speechVisible])

  const panelRef = useRef<HTMLDivElement>(null)
  const ghostRef = useRef<HTMLButtonElement>(null)

  // Esc closes the panel; focus returns to the ghost so keyboard users are not stranded.
  useEffect(() => {
    if (!open) return
    const panel = panelRef.current
    panel?.focus({ preventScroll: true })
    const viewport = window.visualViewport
    const fitViewport = () => {
      if (!viewport || viewport.scale !== 1) {
        panel?.style.removeProperty('--narrator-viewport-height')
        panel?.style.removeProperty('--narrator-viewport-top')
        return
      }
      panel?.style.setProperty('--narrator-viewport-height', `${viewport.height}px`)
      panel?.style.setProperty('--narrator-viewport-top', `${viewport.offsetTop}px`)
    }
    fitViewport()
    viewport?.addEventListener('resize', fitViewport)
    viewport?.addEventListener('scroll', fitViewport)
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape' && !event.isComposing) {
        setOpen(false)
        ghostRef.current?.focus({ preventScroll: true })
      }
    }
    window.addEventListener('keydown', onKey)
    return () => {
      viewport?.removeEventListener('resize', fitViewport)
      viewport?.removeEventListener('scroll', fitViewport)
      window.removeEventListener('keydown', onKey)
    }
  }, [open])

  // A dismissed ghost stays hidden for the browser view (session), best effort.
  const [dismissed, setDismissed] = useState(false)
  useEffect(() => {
    try { setDismissed(sessionStorage.getItem('narrator-hidden') === '1') } catch { /* private mode: show him */ }
  }, [])

  if (dismissed) return null

  return (
    <div className="narrator" data-chapter={chapter}>
      <div className={`narrator-speech${speechVisible ? ' is-visible' : ''}`} role="status" aria-hidden={!speechVisible}>Ask me anything.</div>
      <button
        ref={ghostRef}
        className="narrator-ghost"
        aria-expanded={open}
        aria-label="Ask the narrator"
        onClick={() => setOpen((v) => !v)}
      >
        <LayerImage art={`ghost-${POSE[chapter]}`} alt="" width="72" height="80" />
      </button>
      {open && (
        <div ref={panelRef} tabIndex={-1} className="narrator-panel" role="dialog" aria-label="Ask the narrator" data-lenis-prevent>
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
          <AskGhost />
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



