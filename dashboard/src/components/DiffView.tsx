import { useMemo } from 'react'
import Prism from 'prismjs'
import 'prismjs/components/prism-python'

interface Row {
  kind: 'head' | 'hunk' | 'add' | 'del' | 'ctx'
  glyph: string
  html: string
}

const esc = (s: string): string =>
  s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')

function highlight(body: string): string {
  if (body.trim().length === 0) return esc(body)
  try {
    return Prism.highlight(body, Prism.languages.python, 'python') as string
  } catch {
    return esc(body)
  }
}

function parseDiff(diff: string): Row[] {
  const rows: Row[] = []
  for (const raw of diff.split('\n')) {
    const line = raw.replace(/\r$/, '')
    if (line.length === 0) continue
    if (line.startsWith('@@')) {
      rows.push({ kind: 'hunk', glyph: '@@', html: esc(line) })
    } else if (line.startsWith('--- ') || line.startsWith('+++ ')) {
      rows.push({ kind: 'head', glyph: ' ', html: esc(line) })
    } else if (line.startsWith('-')) {
      rows.push({ kind: 'del', glyph: '-', html: highlight(line.slice(1)) })
    } else if (line.startsWith('+')) {
      rows.push({ kind: 'add', glyph: '+', html: highlight(line.slice(1)) })
    } else {
      rows.push({ kind: 'ctx', glyph: ' ', html: highlight(line.startsWith(' ') ? line.slice(1) : line) })
    }
  }
  return rows
}

export function DiffView({ diff }: { diff: string }) {
  const rows = useMemo(() => parseDiff(diff), [diff])
  return (
    <div className="diff" aria-label="unified diff of the applied rule">
      {rows.map((r, i) => (
        <div key={i} className={`dl dl-${r.kind}`}>
          <span className="dl-g">{r.glyph}</span>
          <code className="dl-t" dangerouslySetInnerHTML={{ __html: r.html }} />
        </div>
      ))}
    </div>
  )
}



