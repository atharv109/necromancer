/**
 * Reconstruct the test-modernizer diff the engine never persisted.
 *
 * The engine (CONTRACT.md) verifies its modernized tests by re-applying the
 * same transforms to the pristine tests and comparing byte-for-byte, but it
 * never writes the resulting diff. We rebuild it here by comparing:
 *
 *   pristine tree  runs/<run_id>/work/pristine_src   (untouched sdist tests)
 *   modern tree    runs/<run_id>/work/src            (post-transform)
 *
 * When the engine's work/ trees did not survive (they are gitignored), the
 * dashboard keeps reconstructed copies under data/modernize/<run_id>/ —
 * pristine tests re-extracted from the PyPI sdist named in the run's
 * run_started.source.url, modernized tests copied from the surviving engine
 * work dir. See DASH-WORKER-REPORT.md for provenance.
 *
 * Test files only: a relative path counts as a test file when it contains
 * "test" or sits under a tests/ directory (same heuristic the engine uses).
 * Output is unified-diff text capped at DIFF_MAX_LINES lines.
 */
import fs from 'node:fs'
import path from 'node:path'

const DIFF_MAX_LINES = 400
const CONTEXT = 3

/** rel posix path -> absolute file path, test .py files only */
function listTree(root) {
  const out = new Map()
  const walk = (dir, prefix) => {
    let entries
    try {
      entries = fs.readdirSync(dir, { withFileTypes: true })
    } catch {
      return
    }
    for (const e of entries) {
      const rel = prefix === '' ? e.name : `${prefix}/${e.name}`
      const full = path.join(dir, e.name)
      if (e.isDirectory()) walk(full, rel)
      else if (e.isFile() && isTestPath(rel)) out.set(posix(rel), full)
    }
  }
  walk(root, '')
  return out
}

const posix = (p) => (path.sep === '\\' ? p.split(path.sep).join('/') : p)

function isTestPath(rel) {
  if (!rel.endsWith('.py')) return false
  const parts = posix(rel).split('/')
  if (parts.includes('build')) return false // stale build artifacts, not source
  return parts.includes('tests') || rel.includes('test')
}

const splitLines = (text) => {
  const lines = text.split('\n')
  if (lines.at(-1) === '') lines.pop() // trailing newline is not a line
  return lines
}

/** a real LCS; test files are small so O(n*m) is fine */
function lcsTable(a, b) {
  const t = new Uint32Array((a.length + 1) * (b.length + 1))
  const w = b.length + 1
  for (let i = a.length - 1; i >= 0; i--) {
    for (let j = b.length - 1; j >= 0; j--) {
      t[i * w + j] =
        a[i] === b[j]
          ? t[(i + 1) * w + (j + 1)] + 1
          : Math.max(t[(i + 1) * w + j], t[i * w + (j + 1)])
    }
  }
  return (i, j) => t[i * w + j]
}

function unifiedFileDiff(rel, oldLines, newLines) {
  const lcs = lcsTable(oldLines, newLines)
  const chunks = []
  let i = 0, j = 0
  while (i < oldLines.length && j < newLines.length) {
    if (oldLines[i] === newLines[j]) { i++; j++; continue }
    const del = []
    const add = []
    let di = i, dj = j
    while (di < oldLines.length && lcs(di, dj) === lcs(di + 1, dj)) del.push(oldLines[di++])
    while (dj < newLines.length && lcs(di, dj) === lcs(di, dj + 1)) add.push(newLines[dj++])
    chunks.push({ delStart: i, del, addStart: j, add })
    i = di; j = dj
  }
  if (i < oldLines.length) chunks.push({ delStart: i, del: oldLines.slice(i), addStart: j, add: [] })
  if (j < newLines.length) chunks.push({ delStart: i, del: [], addStart: j, add: newLines.slice(j) })
  if (chunks.length === 0) return ''

  // group chunks separated by <= 2*CONTEXT unchanged lines into one hunk,
  // the way diff(1) does, so context is never printed overlapping
  const groups = []
  for (const c of chunks) {
    const last = groups.at(-1)
    if (last !== undefined && c.delStart - (last.toOld) <= 2 * CONTEXT) {
      last.toOld = c.delStart + c.del.length
      last.toNew = c.addStart + c.add.length
      last.chunks.push(c)
    } else {
      groups.push({
        from: c.delStart,
        toOld: c.delStart + c.del.length,
        toNew: c.addStart + c.add.length,
        chunks: [c],
      })
    }
  }

  const lines = []
  for (const g of groups) {
    const from = Math.max(0, g.from - CONTEXT)
    const oldEnd = Math.min(oldLines.length, g.toOld + CONTEXT)
    const newFrom = Math.max(0, g.chunks[0].addStart - (g.from - from))
    const newEnd = Math.min(newLines.length, g.toNew + CONTEXT)
    lines.push(`@@ -${from + 1},${oldEnd - from} +${newFrom + 1},${newEnd - newFrom} @@`)
    let ci = 0
    for (let k = from; k < oldEnd; k++) {
      if (ci < g.chunks.length && k === g.chunks[ci].delStart) {
        const c = g.chunks[ci++]
        for (const l of c.del) lines.push('-' + l)
        for (const l of c.add) lines.push('+' + l)
        k += c.del.length - 1
      } else {
        lines.push(' ' + oldLines[k])
        if (ci < g.chunks.length && k >= g.chunks[ci].delStart) ci++
      }
    }
  }
  return [`--- a/${rel}`, `+++ b/${rel}`, ...lines].join('\n')
}

function diffTrees(pristineRoot, modernRoot) {
  const pristine = listTree(pristineRoot)
  const modern = listTree(modernRoot)
  const rels = [...new Set([...pristine.keys(), ...modern.keys()])].sort()
  const parts = []
  for (const rel of rels) {
    const read = (p) => {
      try { return fs.readFileSync(p, 'utf8').replace(/\r\n/g, '\n').replace(/\r/g, '\n') }
      catch { return null }
    }
    const oldText = pristine.has(rel) ? read(pristine.get(rel)) : ''
    const newText = modern.has(rel) ? read(modern.get(rel)) : ''
    if (oldText === null && newText === null) continue
    if (oldText === newText) continue // unchanged (or missing identically)
    const d = unifiedFileDiff(rel, splitLines(oldText), splitLines(newText))
    if (d) parts.push(d)
  }
  return parts.join('\n')
}

/**
 * Returns unified-diff text for the run's test modernization, or null when
 * neither tree is available (the pane then shows "no recorded diff").
 */
export function computeModernizeDiff(runsDir, runId, cacheDir) {
  const work = path.join(runsDir, runId, 'work')
  const cached = path.join(cacheDir, runId)
  const pristineRoot = firstDir(path.join(work, 'pristine_src'), path.join(cached, 'pristine_src'))
  const modernRoot = firstDir(path.join(work, 'src'), path.join(cached, 'src'))
  if (pristineRoot === null || modernRoot === null) return null
  const diff = diffTrees(pristineRoot, modernRoot)
  if (diff === '') return null
  const lines = diff.split('\n')
  return lines.length <= DIFF_MAX_LINES
    ? diff
    : lines.slice(0, DIFF_MAX_LINES).join('\n') + `\n(diff truncated at ${DIFF_MAX_LINES} lines)`
}

function firstDir(...candidates) {
  for (const c of candidates) {
    try {
      if (fs.statSync(c).isDirectory()) return c
    } catch { /* try next */ }
  }
  return null
}
