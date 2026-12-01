/**
 * Regenerates NECROPOLIS-PHASE2A-ART-REPORT.md from its template, the import
 * output in public/data/, the visitor walk (screenshots/visitor/visitor.json)
 * and its contrast check (screenshots/visitor/contrast.json). Every number in
 * the report comes from those files. Exits non-zero if any check fails: a
 * number on screen that does not match the import, two chapters on screen at
 * once, an empty frame, or a missing ezodf row.
 *
 * Run after: node scripts/import-data.mjs && node scripts/visitor-scroll.mjs
 *            && python scripts/check-scroll-frames.py screenshots/visitor/visitor.json
 *            && python scripts/measure-art-contrast.py
 */
import { readFileSync, writeFileSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const read = (file) => JSON.parse(readFileSync(path.join(root, file), 'utf8'))
const index = read('public/data/index.json')
const districts = read('public/data/districts.json')
const versioneer = read('public/data/versioneer.json')
const featured = read('public/data/featured.json')
const visitor = read('screenshots/visitor/visitor.json')
const contrast = read('screenshots/visitor/contrast.json')

// chapter spans as scroll fractions, from the same heights as src/necropolis/chapters.ts
// index 1 is the ezodf explainer (ex), which has no DOM chapter copy of its own
const CHAPTER_VH = [170, 600, 100, 100, 100, 320, 100, 130]
const TOTAL_VH = CHAPTER_VH.reduce((sum, vh) => sum + vh, 0)
const boundsOf = (i) => CHAPTER_VH.slice(0, i).reduce((sum, vh) => sum + vh, 0) / TOTAL_VH
const RISE = { start: boundsOf(5), end: boundsOf(6) }
const CRYPT = { start: boundsOf(6), end: boundsOf(7) }
const EZODF = { start: boundsOf(7), end: 1 }

const n = (value) => (value == null ? 'not recorded' : Number(value).toLocaleString('en-US'))
const tier = (name) => index.broughtBack[name] ?? 0
const risen = Object.values(index.broughtBack).reduce((sum, value) => sum + value, 0)
const versioneerCount = versioneer.rows.length
const ezodf = featured.find((row) => row.name === 'ezodf')
const pkgResDistrict = districts.districts.find((d) => d.killer === 'pkg_resources') ?? {}
const districtsRisen = districts.districts.reduce((sum, d) => sum + (d.risen ?? 0), 0) + (districts.plain?.risen ?? 0)

const failures = []
const checks = []
const check = (label, ok, detail = '') => {
  checks.push(`- ${ok ? 'pass' : 'FAIL'}: ${label}${detail ? ` (${detail})` : ''}`)
  if (!ok) failures.push(label)
}

const frames = visitor.frames
const inSpan = (frame, span) => frame.cam && frame.cam.progress >= span.start && frame.cam.progress < span.end
const walk = frames.filter((frame) => frame.label.startsWith('walk'))

// the import: every number on screen must equal it
check('counter at the end of the rising equals the import brought-back total',
  (() => {
    // walk frames only: random jumps land mid-count and are reported separately
    const risingFrames = walk.filter((f) => inSpan(f, RISE) && f.counter)
    const last = risingFrames.at(-1)
    return last?.counter === n(risen)
  })(),
  `import ${n(risen)}`)
check('counter is visible on every walk frame inside the rising, after it starts counting',
  walk.filter((f) => inSpan(f, { start: RISE.start + 0.01, end: RISE.end - 0.005 })).every((f) => f.counterVisible),
  `${walk.filter((f) => inSpan(f, { start: RISE.start + 0.01, end: RISE.end - 0.005 })).length} frames`)
check('versioneer story on the Crypt frames equals versioneer.json rows',
  frames.filter((f) => inSpan(f, CRYPT)).some((f) => f.stories?.some((s) => s.includes(n(versioneerCount)))),
  `import ${n(versioneerCount)}`)
check('ezodf row present in featured.json, so the ezodf story beat is shown',
  Boolean(ezodf),
  ezodf ? `before ${ezodf.before}, after ${ezodf.after}` : 'row missing: the beat is hidden and this report fails')
if (ezodf) {
  check('ezodf story on the ezodf frames equals featured.json',
    frames.filter((f) => inSpan(f, EZODF)).some((f) => f.stories?.some((s) => s.includes(n(ezodf.after)))),
    `import ${n(ezodf.before)} → ${n(ezodf.after)}`)
}
check('district brought-back sum equals the counter total',
  districtsRisen === risen, `districts ${districtsRisen}, counter ${risen}`)

// the walk: top to bottom, one chapter on screen at a time, no empty frame
check('walk runs from the top of the page to the end',
  walk[0]?.cam?.progress === 0 && (walk.at(-1)?.cam?.progress ?? 0) >= 0.99,
  `start ${walk[0]?.cam?.progress}, end ${walk.at(-1)?.cam?.progress}`)
check('one chapter on screen per frame (no overlapping copy)',
  frames.every((f) => f.active.length <= 1),
  `${frames.filter((f) => f.active.length > 1).length} frame(s) with two chapters`)
check('no empty frame (mean sRGB ≥ 0.06 on every frame)',
  frames.every((f) => typeof f.mean === 'number' && f.mean >= 0.06),
  `${frames.filter((f) => typeof f.mean !== 'number' || f.mean < 0.06).length} empty`)
check('contrast: every visible text run meets AA',
  contrast.summary.failures === 0 && contrast.summary.runs > 0,
  `${contrast.summary.runs} runs over ${contrast.summary.frames} frames, ${contrast.summary.failures} failing`)

if (failures.length) {
  console.error(`render-art-report: ${failures.length} check(s) failed:\n${checks.join('\n')}`)
  process.exit(1)
}

const framesBlock = frames.map((f) => {
  const counter = f.counter ? `; counter "${f.counter}" (${f.counterVisible ? 'visible' : 'hidden'})` : ''
  const stories = f.stories?.length ? `; stories ${f.stories.map((s) => `"${s}"`).join(', ')}` : ''
  return `- \`screenshots/visitor/${f.file}\` (${f.label}): progress ${Number(f.progress).toFixed(3)}, chapter on screen ${JSON.stringify(f.active)}, mean ${f.mean}${counter}${stories}`
}).join('\n')

const randomBlock = frames.filter((f) => f.label.startsWith('random')).map((f) => `- \`${f.file}\`: ${f.label}, progress ${Number(f.progress).toFixed(3)}`).join('\n')

const contrastBlock = ['## Contrast (every visible text run on every walk and random frame; AA = 4.5:1 body, 3:1 large)', '',
  `${contrast.summary.runs} text runs over ${contrast.summary.frames} frames, ${contrast.summary.failures} failing.`,
  ...(contrast.summary.worst ? [`Lowest margin: "${contrast.summary.worst.text}" at ${contrast.summary.worst.ratio}:1 (needs ${contrast.summary.worst.threshold}:1) on ${contrast.summary.worst.frame}.`] : []),
].join('\n')

const examples = versioneer.rows.slice(0, 3)
  .map((row) => `- ${row.name}: ${n(row.before)} → ${n(row.after)} tests`).join('\n')

const values = {
  ref: index.funnelRef,
  commit: String(index.funnelCommit).slice(0, 8),
  pop: n(districts.total),
  risen: n(risen),
  revived: n(tier('revived')),
  modernized: n(tier('revived (tests modernized)')),
  behavior: n(tier('revived (behavior-matched)')),
  restored: n(tier('restored to era')),
  versioneer: n(versioneerCount),
  ezodfBefore: n(ezodf?.before ?? 0),
  ezodfAfter: n(ezodf?.after),
  pkgRes: n(pkgResDistrict.risen),
  districtCount: n(districts.districts.length),
  districtsRisen: n(districtsRisen),
  versioneerExamples: examples,
  framesBlock: `${framesBlock}\n\nRandom positions:\n\n${randomBlock}`,
  checksBlock: checks.join('\n'),
  contrastBlock,
  video: `\`screenshots/visitor/${visitor.video}\``,
}

const template = readFileSync(path.join(root, 'NECROPOLIS-PHASE2A-ART-REPORT.tpl.md'), 'utf8')
const missing = []
const output = template.replace(/\{\{(\w+)\}\}/g, (_, key) => {
  if (!(key in values)) { missing.push(key); return '' }
  return String(values[key])
})
if (missing.length) {
  console.error(`render-art-report: template keys with no value: ${missing.join(', ')}`)
  process.exit(1)
}
writeFileSync(path.join(root, 'NECROPOLIS-PHASE2A-ART-REPORT.md'), output)
console.log(`wrote NECROPOLIS-PHASE2A-ART-REPORT.md: ${checks.length} checks passed, risen ${values.risen}, versioneer ${values.versioneer}`)
