/** The free-text question: streams the ghost's reply and shows where it came from. */
import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react'
import './ask-ghost.css'

type Source = { label: string; url: string }

const RESTING = 'The ghost needs a rest — try the questions above.'
const QUIET = 'The ghost is quiet — try the questions above.'

/** Turn site paths and https:// references inside a reply into links. */
function linkify(text: string): ReactNode[] {
  const parts: ReactNode[] = []
  let last = 0
  for (const match of text.matchAll(/https:\/\/[^\s)]+|(?<![\w/])\/(?:pkg\/[\w.-]+|kiro\b|ledger\b|versioneer\b)/g)) {
    const href = match[0].replace(/[.,;:]+$/, '')
    parts.push(text.slice(last, match.index), <a key={match.index} href={href}>{href}</a>)
    last = match.index + href.length
  }
  parts.push(text.slice(last))
  return parts
}

/** Read the server's event stream, handing each event to `on`. */
async function readEvents(body: ReadableStream<Uint8Array>, on: (event: string, data: any) => void) {
  const reader = body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  for (;;) {
    const { done, value } = await reader.read()
    if (done) return
    buffer += decoder.decode(value, { stream: true })
    const blocks = buffer.split('\n\n')
    buffer = blocks.pop() ?? ''
    for (const block of blocks) {
      const found = block.match(/^event: (\w+)\ndata: (.*)$/)
      if (found) on(found[1], JSON.parse(found[2]))
    }
  }
}

export default function AskGhost() {
  const [question, setQuestion] = useState('')
  const [answer, setAnswer] = useState('')
  const [sources, setSources] = useState<Source[]>([])
  const [pending, setPending] = useState(false)
  const requestRef = useRef<AbortController | null>(null)

  const sourcesRef = useRef<HTMLUListElement>(null)

  useEffect(() => () => requestRef.current?.abort(), [])
  // The panel scrolls: keep the finished reply's source chips on screen.
  useEffect(() => { sourcesRef.current?.scrollIntoView({ block: 'nearest' }) }, [sources])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (requestRef.current || !question.trim()) return
    const controller = new AbortController()
    requestRef.current = controller
    setPending(true)
    setAnswer('')
    setSources([])
    try {
      const response = await fetch('/api/ask', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question: question.trim() }),
        signal: AbortSignal.any([controller.signal, AbortSignal.timeout(30_000)]),
      })
      if (response.status === 429) {
        setAnswer(RESTING)
        return
      }
      if (!response.ok || !response.body) throw new Error('Answer unavailable')
      let text = ''
      let finished = false
      await readEvents(response.body, (name, data) => {
        if (name === 'delta') setAnswer(text += data.text)
        if (name === 'done') {
          finished = true
          setAnswer(data.answer)
          setSources(data.sources ?? [])
        }
      })
      if (!finished) throw new Error('Reply cut short')
    } catch {
      if (!controller.signal.aborted) setAnswer(QUIET)
    } finally {
      requestRef.current = null
      if (!controller.signal.aborted) setPending(false)
    }
  }

  return (
    <form className="narrator-ask" onSubmit={submit}>
      <div className="narrator-ask-row">
        <input aria-label="Ask the ghost" placeholder="Ask the ghost…" maxLength={500}
          enterKeyHint="send" value={question} onChange={(event) => setQuestion(event.target.value)} />
        <button className="narrator-chip" type="submit" disabled={pending || !question.trim()}>Ask</button>
      </div>
      <div aria-live="polite" aria-busy={pending}>
        {pending && !answer && <p className="ghost-thinking"><span className="ghost-lantern" aria-hidden="true" />thinking…</p>}
        {answer && <p className="narrator-answer">{linkify(answer)}</p>}
        {sources.length > 0 && (
          <ul ref={sourcesRef} className="ghost-sources" aria-label="Sources">
            {sources.map(({ label, url }) => <li key={url}><a href={url}>{label}</a></li>)}
          </ul>
        )}
      </div>
    </form>
  )
}
