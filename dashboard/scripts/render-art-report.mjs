/**
 * Regenerates NECROPOLIS-PHASE2A-ART-REPORT.md from its template, the import
 * output in public/data/ and the frame manifest written by
 * screenshot-phase2a-art.mjs. Every number in the report comes from those
 * files. Exits non-zero if a number on a frame does not match the import.
 *
 * Run after: node scripts/import-data.mjs && node scripts/screenshot-phase2a-art.mjs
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
const manifest = read('screenshots/necro-phase2a-art-manifest.json')

const n = (value) => (value == null ? 'not recorded' : Number(value).toLocaleString('en-US'))
const tier = (name) => index.broughtBack[name] ?? 0
const risen = Object.values(index.broughtBack).reduce((sum, value) => sum + value, 0)
const versioneerCount = versioneer.rows.length
const ezodf = featured.find((row) => row.name === 'ezodf') ?? {}
const pkgResDistrict = districts.districts.find((d) => d.killer === 'pkg_resources') ?? {}
const districtsRisen = districts.districts.reduce((sum, d) => sum + (d.risen ?? 0), 0) + (districts.plain?.risen ?? 0)

const failures = []
const checks = []
const check = (label, ok, detail = '') => {
  checks.push(`- ${ok ? 'pass' : 'FAIL'}: ${label}${detail ? ` (${detail})` : ''}`)
  if (!ok) failures.push(label)
}

const frameBy = Object.fromEntries(manifest.frames.map((frame) => [frame.name, frame]))
const rising = frameBy.rising
check('counter on the rising frame equals the import brought-back total',
  rising?.counter === n(risen), `frame "${rising?.counter}", import ${n(risen)}`)
check('versioneer story on the rising frame equals versioneer.json rows',
  rising?.storyNumbers?.[0] === n(versioneerCount), `frame "${rising?.storyNumbers?.[0]}", import ${n(versioneerCount)}`)
check('ezodf story on the rising frame equals featured.json',
  rising?.storyNumbers?.[1] === `${ezodf.before ?? 0} → ${ezodf.after ?? 'not recorded'}`,
  `frame "${rising?.storyNumbers?.[1]}", import ${ezodf.before} → ${ezodf.after}`)
check('district brought-back sum equals the counter total',
  districtsRisen === risen, `districts ${districtsRisen}, counter ${risen}`)
check('world instances equal the import graves total',
  manifest.stats?.stats?.instances === districts.total,
  `world ${manifest.stats?.stats?.instances}, import ${districts.total}`)
check('rising frame captured at a landed rise (t > 5.5 s)', (rising?.rise?.t ?? 0) > 5.5, `t ${rising?.rise?.t}`)

if (failures.length) {
  console.error(`render-art-report: ${failures.length} check(s) failed:\n${checks.join('\n')}`)
  process.exit(1)
}

const framesBlock = manifest.frames.map((frame) => {
  const storyLine = frame.storyNumbers?.length ? `; story numbers ${frame.storyNumbers.map((v) => `"${v}"`).join(', ')}` : ''
  const counterLine = frame.counter ? `; counter "${frame.counter}"` : ''
  const rise = frame.rise ? `; rise t ${Number(frame.rise.t).toFixed(2)} s, emissive ${Number(frame.rise.emissive).toFixed(2)}` : ''
  return `- \`necro-phase2a-art-${frame.name}.png\`: camera ${JSON.stringify(frame.cam ?? null)}, visible signs ${JSON.stringify(frame.visible ?? [])}${counterLine}${storyLine}${rise}`
}).join('\n')

const contrast = manifest.contrast
const contrastBlock = contrast?.length
  ? ['## Contrast (measured on the rising frame; AA = 4.5:1 body text, 3:1 large text)', '',
    ...contrast.map((row) => `- ${row.label}: ${row.ratio.toFixed(2)}:1 (needs ${row.threshold}:1) ${row.ratio >= row.threshold ? 'pass' : 'FAIL'}`)].join('\n')
  : '## Contrast\n\nNot measured in this run.'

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
  ezodfBefore: n(ezodf.before ?? 0),
  ezodfAfter: n(ezodf.after),
  pkgRes: n(pkgResDistrict.risen),
  districtCount: n(districts.districts.length),
  districtsRisen: n(districtsRisen),
  versioneerExamples: examples,
  framesBlock,
  checksBlock: checks.join('\n'),
  contrastBlock,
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
