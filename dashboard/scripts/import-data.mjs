import { execFileSync, spawnSync } from 'node:child_process'
import { mkdirSync, rmSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'

const args = process.argv.slice(2)
if (args.length && (args.length !== 2 || args[0] !== '--ref' || !args[1] || args[1].startsWith('-'))) {
  throw new Error('Usage: node scripts/import-data.mjs [--ref REF]')
}
const ref = args[1] ?? 'origin/funnel-vultr'
const dashboard = fileURLToPath(new URL('../', import.meta.url))
const options = { cwd: dashboard, encoding: 'utf8', maxBuffer: 128 * 1024 * 1024 }
const show = (path, source = ref) => execFileSync('git', ['show', `${source}:${path}`], options)
const optional = (path) => {
  const result = spawnSync('git', ['show', `${ref}:${path}`], options)
  if (result.status === 0) return result.stdout
  if (result.stderr?.includes('does not exist in')) return null
  throw result.error ?? new Error(result.stderr)
}
const lines = (input) => input.split(/\r?\n/).filter(Boolean)
const jsonl = (input) => lines(input).map((line) => JSON.parse(line))
const funnel = (file) => show(`probe/funnel/${file}`)
const pool = JSON.parse(funnel('pool-stats.json')).pool
const checked = jsonl(funnel('has-tests.jsonl'))
const era = jsonl(funnel('era.jsonl'))
const revive = jsonl(funnel('revive.jsonl'))
const rerun = jsonl(funnel('rerun.jsonl'))
const behavior = jsonl(funnel('behavior.jsonl'))
const behaviorRevive = jsonl(funnel('behavior-revive.jsonl'))
const audited = JSON.parse(show('runs/tiers.json'))
const normalize = (name) => name.toLowerCase().replace(/[-_.]+/g, '-')
const packages = new Map()
const latest = new Map()
const runIds = new Set()
const output = new Map()
const write = (path, value) => output.set(path, JSON.stringify(value) + '\n')

for (const [source, rows] of Object.entries({ checked, era, revive, rerun, behavior, behaviorRevive })) {
  for (const row of rows) {
    const key = normalize(row.name)
    const record = packages.get(key) ?? { name: row.name }
    record[source] = row
    packages.set(key, record)
    if (source === 'revive' || source === 'rerun') {
      latest.set(row.name, { ...latest.get(row.name), ...row })
    }
    if (row.run_id) runIds.add(row.run_id)
  }
}

function verdictTier(row, verdict) {
  return verdict?.tier ?? audited[row.run_id] ?? row.status
}

const eventsByRun = new Map()
const missingRuns = []
for (const id of [...runIds].sort()) {
  if (!/^[a-z0-9][a-z0-9_.-]*$/i.test(id)) throw new Error(`Invalid run ID: ${id}`)
  const path = `runs/${id}/events.jsonl`
  const raw = optional(path)
  if (raw === null) {
    missingRuns.push(id)
    continue
  }
  output.set(path, raw)
  const events = jsonl(raw)
  eventsByRun.set(id, {
    baseline: events.findLast((event) => event.type === 'baseline'),
    tests: events.findLast((event) => event.type === 'tests_run'),
    verdict: events.findLast((event) => event.type === 'verdict'),
    rules: events.filter((event) => event.type === 'rule_applied').map((event) => event.rule_id),
  })
  const diff = optional(`runs/${id}/modernize.diff`)
  if (diff !== null) output.set(`runs/${id}/modernize.diff`, diff)
}

const verdicts = {}
const alive = {}
let ran = 0
let broke = 0
let statusFallbacks = 0
for (const row of latest.values()) {
  if (!row.run_id) continue
  ran++
  const verdict = eventsByRun.get(row.run_id)?.verdict
  const tier = verdictTier(row, verdict)
  if (!verdict?.tier && !audited[row.run_id]) statusFallbacks++
  verdicts[tier] = (verdicts[tier] ?? 0) + 1
  if (row.status !== 'already_works') broke++
  if (tier === 'already_works' || tier.startsWith('alive (')) alive[tier] = (alive[tier] ?? 0) + 1
}
const broughtBack = Object.fromEntries(
  ['revived', 'revived (tests modernized)', 'restored to era'].map((tier) => [tier, verdicts[tier] ?? 0]),
)
const withTests = checked.filter((row) => ['sdist', 'repo'].includes(row.has_tests)).length
const worked = era.filter((row) => row.worked).length
const stages = [
  ['Pool', pool, 'pool-stats.json', 'pool', 'main reads stats["pool"]'],
  ['Checked', checked.length, 'has-tests.jsonl', 'rows', 'funnel_rows counts all result rows'],
  ['With tests', withTests, 'has-tests.jsonl', 'has_tests', 'funnel_rows counts sdist + repo'],
  ['Worked on 3.8', worked, 'era.jsonl', 'worked', 'funnel_rows counts truthy worked'],
  ['Broke on 3.13', broke, 'revive.jsonl + rerun.jsonl', 'run_id, status', 'latest_results overlays reruns; funnel_rows counts run IDs with status other than already_works'],
  ['Brought back', Object.values(broughtBack).reduce((sum, count) => sum + count, 0), 'revive.jsonl + rerun.jsonl + runs events and tiers.json', 'run_id, tier', 'Brought back by tier counts latest results with a run ID and a BROUGHT_BACK tier'],
].map(([label, count, source, field, definition]) => ({ label, count, source, field, definition }))
write('index.json', { stages, broughtBack, alive, verdicts, ran })

const repo = 'https://github.com/atharv109/necromancer'
const tree = (path) => lines(show(path, 'main')).slice(1)
const specs = tree('.kiro/specs').map((entry) => {
  const folder = entry.replace(/\/$/, '')
  const base = `.kiro/specs/${folder}`
  const tasks = lines(show(`${base}/tasks.md`, 'main')).filter((line) => /^\s*- \[[ xX]\]/.test(line))
  const shortId = folder.match(/^[a-z]\d+/)[0]
  return {
    folder, shortId, url: `${repo}/tree/main/${base}`,
    files: ['requirements', 'design', 'tasks'].map((name) => ({ name, url: `${repo}/blob/main/${base}/${name}.md` })),
    tasks: tasks.length, completed: tasks.filter((line) => /^\s*- \[[xX]\]/.test(line)).length,
  }
})
const links = (path) => tree(path).map((name) => ({ name, url: `${repo}/blob/main/${path}/${name}` }))
const ruleIds = new Set()
for (const row of [...revive, ...rerun, ...behaviorRevive]) {
  for (const rule of row.rules ?? []) ruleIds.add(rule)
}
for (const run of eventsByRun.values()) for (const rule of run.rules) ruleIds.add(rule)
const ruleLinks = {}
const unmappedRules = []
for (const id of [...ruleIds].sort()) {
  const shortId = id?.match(/^MR-2026-(\d{3})-/)?.[1]
  const spec = specs.find((item) => item.shortId === `r${shortId}` || item.shortId === id?.toLowerCase())
  if (spec) ruleLinks[id] = spec.url
  else unmappedRules.push(id)
}
write('kiro.json', {
  specs, hooks: links('.kiro/hooks'), steering: links('.kiro/steering'),
  hookStory: show('DEVLOG.md', 'main').split(/\r?\n/).slice(4, 6).map((line) => line.replace(/^- /, '')),
  totals: { specs: specs.length, tasks: specs.reduce((sum, spec) => sum + spec.tasks, 0) },
  ruleLinks,
})

const causes = show('probe/causes.md', 'main').split('## Cause table')[1].split(/^## /m)[0]
const causeCells = (line) => line.split('|').slice(1, -1).map((cell) => cell.trim())
const causeTable = lines(causes).filter((line) => line.startsWith('|'))
write('causes.json', { headings: causeCells(causeTable[0]), rows: causeTable.slice(2).map(causeCells) })

const versioneerRule = 'MR-2026-012-configparser'
const mentionRows = [...revive, ...rerun].filter((row) => /versioneer/i.test(JSON.stringify(row)))
const versioneer = mentionRows.filter((row) => row.rules?.includes(versioneerRule))
  .map(({ name, status, run_id }) => ({ name, status, run_id }))
write('versioneer.json', { rule: versioneerRule, url: ruleLinks[versioneerRule], rows: versioneer })

const shards = Array.from({ length: 64 }, () => Object.create(null))
const search = []
for (const [key, record] of [...packages].sort(([a], [b]) => a < b ? -1 : a > b ? 1 : 0)) {
  const shard = [...key].reduce((hash, char) => (Math.imul(hash, 31) + char.charCodeAt(0)) >>> 0, 0) % shards.length
  const result = record.rerun ?? record.revive ?? record.behaviorRevive
  const run = eventsByRun.get(result?.run_id)
  const runTier = result?.run_id ? verdictTier(result, run?.verdict) : result?.status
  const group = runTier ?? (record.era ? (record.era.worked ? 'worked on 3.8' : 'failed on 3.8') :
    ['repo', 'sdist'].includes(record.checked?.has_tests) ? 'with tests' :
      record.checked?.has_tests === 'none' ? 'no tests' : 'checked')
  record.runTier = runTier
  record.eventRuns = [record.revive, record.rerun, record.behaviorRevive]
    .map((row) => row?.run_id).filter((id) => eventsByRun.has(id))
  record.diffRuns = record.eventRuns.filter((id) => output.has(`runs/${id}/modernize.diff`))
  shards[shard][key] = record
  search.push([record.name, record.era?.version ?? record.revive?.version ?? record.checked?.version ?? record.behavior?.version ?? '', group])
}
for (const [shard, records] of shards.entries()) write(`packages/${shard}.json`, records)
write('search.json', search)

if (output.size > 15000) throw new Error(`Import produces ${output.size} files (limit 15000)`)
const destination = join(dashboard, 'public', 'data')
rmSync(destination, { recursive: true, force: true })
let bytes = 0
for (const [path, value] of output) {
  const file = join(destination, path)
  mkdirSync(join(file, '..'), { recursive: true })
  writeFileSync(file, value)
  bytes += Buffer.byteLength(value)
}
console.log(JSON.stringify({
  pool, checked: checked.length, with_tests: withTests, era: era.length, worked, engine: ran, broke,
  verdicts, broughtBack, alive, packages: packages.size, behavior: [behavior.length, behaviorRevive.length],
  versioneer: { mentions: mentionRows.length, matches: versioneer.length },
  missingRuns, statusFallbacks, unmappedRules, files: output.size, bytes,
}, null, 2))
