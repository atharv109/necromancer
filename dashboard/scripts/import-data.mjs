import { execFileSync, spawnSync } from 'node:child_process'
import { existsSync, mkdirSync, readFileSync, readdirSync, rmdirSync, unlinkSync, writeFileSync } from 'node:fs'
import { gunzipSync } from 'node:zlib'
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
// Final one-engine pass (engine tree 01d5171c): supersedes revive + rerun rows.
// Its 'pre' rows are ezodf/phonetics, whose run IDs are listed in preRuns below.
const final = jsonl(funnel('final-rerun.jsonl')).filter((row) => row.group !== 'pre')
const behavior = jsonl(funnel('behavior.jsonl'))
// behavior-revive.jsonl is not read: its verdicts came from an older engine tree and
// the 01d5171c re-run could not run, so the behavior-match tiers are not published.
const broughtTiers = ['revived', 'revived (tests modernized)', 'restored to era']
const stems = ['has-tests', 'era', 'behavior', 'revive']
const transient = Object.fromEntries(stems.map((stem) => {
  const done = new Set(jsonl(funnel(stem + '.jsonl')).map(({ name }) => name))
  const retries = jsonl(optional('probe/funnel/' + stem + '-transient.jsonl') ?? '')
  return [stem, { events: retries.length, unresolved: new Set(retries.filter(({ name }) => !done.has(name)).map(({ name }) => name)).size }]
}))
const preRuns = {
  // the latest (2026-12-02) run is the verdict, on engine tree 01d5171c; older runs are history
  ezodf: ['2026-11-26-122614', '2026-11-27-031117', '2026-11-27-055104', '2026-12-02-044217'],
  phonetics: ['2026-11-26-003601', '2026-11-26-194115', '2026-11-26-194828', '2026-11-26-195016', '2026-11-27-060350',
    '2026-12-02-044224'],
}
const normalize = (name) => name.toLowerCase().replace(/[-_.]+/g, '-')
const packages = new Map()
const latest = new Map()
const runIds = new Set()
const output = new Map()
const write = (path, value) => output.set(path, JSON.stringify(value) + '\n')

for (const [source, rows] of Object.entries({ checked, era, revive, rerun, final, behavior })) {
  for (const row of rows) {
    const key = normalize(row.name)
    const record = packages.get(key) ?? { name: row.name }
    record[source] = row
    packages.set(key, record)
    if (source === 'revive' || source === 'rerun' || source === 'final') {
      latest.set(row.name, { ...latest.get(row.name), ...row })
    }
    if (row.run_id) runIds.add(row.run_id)
  }
}

for (const [name, ids] of Object.entries(preRuns)) {
  for (const id of ids) runIds.add(id + '-' + name)
}

function verdictTier(row, run, eraRow) {
  const verdict = run?.verdict
  if (!verdict) return row.status
  if (verdict.tier) return verdict.tier
  const applied = run.rules.length + (verdict.modernize_transforms?.length ?? 0)
  if (verdict.behavior_matched) return applied ? 'revived (behavior-matched)' : 'alive (behavior-verified)'
  const { status } = verdict
  if (status !== 'revived' && !(['failed', 'partial'].includes(status) && verdict.restored_to_era)) return status
  const baseline = run.baseline
  if (eraRow && baseline && baseline.install_ok !== false) {
    const { passed = 0, failed = 0, errors = 0, failing_ids } = baseline
    const idsMatch = failing_ids?.length !== failed + errors || !eraRow.failing_ids ||
      failing_ids.every((id) => eraRow.failing_ids.includes(id))
    if (idsMatch && passed + failed + errors >= eraRow.collected && passed >= eraRow.passed &&
      failed + errors <= eraRow.failed + eraRow.errors) return 'alive (matches era)'
  }
  if (!applied) return 'alive (no rule applied)'
  if (status === 'revived') return verdict.tests_modernized ? 'revived (tests modernized)' : status
  return 'restored to era'
}

const eventsByRun = new Map()
const missingRuns = []
const configParser = 'MR-2026-012-configparser'
const versioneerPackages = new Map()
let versioneerEvents = 0

function scanVersioneer(events) {
  for (const event of events) {
    if (event.type === 'rule_applied' && event.rule_id === configParser &&
      event.files?.some((file) => file.split(/[\\/]/).at(-1) === 'versioneer.py')) {
      versioneerEvents++
      versioneerPackages.set(normalize(event.pkg), event.pkg)
    }
  }
}

function saveRun(id, raw) {
  if (raw === null) {
    missingRuns.push(id)
    return
  }
  const events = jsonl(raw)
  scanVersioneer(events)
  if (!runIds.has(id)) return
  output.set(`runs/${id}/events.jsonl`, raw)
  eventsByRun.set(id, {
    baseline: events.findLast((event) => event.type === 'baseline'),
    tests: events.findLast((event) => event.type === 'tests_run'),
    verdict: events.findLast((event) => event.type === 'verdict'),
    rules: events.filter((event) => event.type === 'rule_applied' || (event.type === 'test_dependency' && event.rule_id)),
    started: events.find((event) => event.type === 'run_started'),
    error: events.find((event) => event.type === 'error_found')?.message,
  })
}

const knownDirectories = lines(show('runs')).slice(1).filter((entry) => entry.endsWith('/'))
  .map((entry) => entry.slice(0, -1))
const ids = [...new Set([...runIds, ...knownDirectories])].sort()
for (const id of ids) {
  if (!/^[a-z0-9][a-z0-9_.-]*$/i.test(id)) throw new Error(`Invalid run ID: ${id}`)
}
for (let start = 0; start < ids.length; start += 48) {
  const batch = ids.slice(start, start + 48)
  const treePaths = batch.map((id) => `${ref}:runs/${id}`)
  const trees = spawnSync('git', ['show', ...treePaths], options)
  const folders = new Map()
  if (trees.status === 0) {
    for (const section of trees.stdout.split(/^tree /m).slice(1)) {
      const [tree, ...entries] = lines(section)
      folders.set(tree.slice(tree.indexOf(':runs/') + 6), new Set(entries))
    }
  }
  const eventIds = batch.filter((id) => !folders.has(id) || folders.get(id).has('events.jsonl'))
  const paths = eventIds.map((id) => `runs/${id}/events.jsonl`)
  const rawById = new Map()
  if (paths.length) {
    const batchEvents = spawnSync('git', ['show', ...paths.map((path) => `${ref}:${path}`)], options)
    if (batchEvents.status === 0) {
      // Git concatenates blobs. Recover byte boundaries from each JSONL record's run ID.
      try {
        for (const line of batchEvents.stdout.match(/[^\n]+\n?|\n/g) ?? []) {
          const id = JSON.parse(line).run_id
          if (!eventIds.includes(id)) throw new Error('Unexpected run ID')
          rawById.set(id, (rawById.get(id) ?? '') + line)
        }
      } catch {
        // Older or unterminated log files can only be read losslessly one at a time.
        rawById.clear()
      }
    }
  }
  for (const id of batch) {
    const folder = folders.get(id)
    const raw = folder && !folder.has('events.jsonl') ? null : rawById.get(id) ?? optional(`runs/${id}/events.jsonl`)
    if (raw !== null || runIds.has(id)) saveRun(id, raw)
    if (runIds.has(id) && (!folder || folder.has('modernize.diff'))) {
      const diff = optional(`runs/${id}/modernize.diff`)
      if (diff !== null) output.set(`runs/${id}/modernize.diff`, diff)
    }
  }
}

for (const [name, dates] of Object.entries(preRuns)) {
  const record = packages.get(name) ?? { name }
  const ids = dates.map((date) => date + '-' + name).sort()
  const id = ids.at(-1)
  const run = eventsByRun.get(id)
  if (!run?.verdict) throw new Error('Missing pre-funnel verdict for ' + id)
  record.preRuns = ids
  record.preFunnel = {
    name, run_id: id, version: run.started?.version, status: run.verdict.status,
    reason: run.verdict.reason, after: run.verdict.after, baseline: run.baseline ?? run.verdict.before,
  }
  if (!latest.has(record.name)) latest.set(name, record.preFunnel)
  packages.set(name, record)
}

const verdicts = {}
const alive = {}
let ran = 0
let broke = 0
let statusFallbacks = 0
const killerOrder = ['pkg_resources', 'distutils', 'imp', 'collections ABCs', 'configparser / versioneer.py',
  'PEP 594 module', 'undeclared dependency', 'third-party change', 'test-expectation drift', 'toolchain', 'unknown']
const KILLER_RELEASE = {
  'pkg_resources': 'setuptools 82',
  'distutils': 'Python 3.12',
  'imp': 'Python 3.12',
  'collections ABCs': 'Python 3.10',
  'configparser / versioneer.py': 'Python 3.12',
  'PEP 594 module': 'Python 3.13',
}
const RULE_KILLER = {
  'MR-2026-011-pkg-resources': 'pkg_resources',
  'MR-2026-009-distutils-setup': 'distutils',
  'MR-2026-001-imp-to-importlib': 'imp',
  'MR-2026-005-collections-abc': 'collections ABCs',
  'MR-2026-012-configparser': 'configparser / versioneer.py',
  'MR-2026-006-pep594-modules': 'PEP 594 module',
}
const PEP594 = ['aifc', 'asynchat', 'asyncore', 'audioop', 'cgi', 'cgitb', 'chunk', 'crypt', 'imghdr',
  'mailcap', 'msilib', 'nis', 'nntplib', 'ossaudiodev', 'pipes', 'sndhdr', 'spwd', 'sunau',
  'telnetlib', 'uu', 'xdrlib']
const TOOLCHAIN = /No matching distribution|is not installable|Failed to build|compil|gcc|libexpat|shared object|timeout|timed out|sandbox|behavior-match could not run|behavior mismatch|kept calls returned|exit code|not supported|pip-install-|meson |BackendUnavailable|metadata-generation-failed|requires a different Python|install/i

function classifyKiller(tier, errorText, appliedRules, reason) {
  const err = String(errorText ?? '').replace(/^\s*E\s+/, '')
  for (const rule of appliedRules) if (RULE_KILLER[rule]) return RULE_KILLER[rule]
  if (/break is inside a test file|forbids editing tests/.test(reason ?? '')) return 'test-expectation drift'
  if (tier === 'version_mismatch' || tier === 'engine_abort') return 'toolchain'
  if (/configparser|versioneer/.test(err)) return 'configparser / versioneer.py'
  if (/distutils/.test(err)) return 'distutils'
  const missing = err.match(/No module named ['"]([^'"]+)['"]/)
  if (missing) {
    const mod = missing[1].split('.')[0]
    if (mod === 'pkg_resources') return 'pkg_resources'
    if (mod === 'distutils') return 'distutils'
    if (mod === 'imp') return 'imp'
    if (PEP594.includes(mod)) return 'PEP 594 module'
    if (/^collections/.test(missing[1])) return 'collections ABCs'
    return 'undeclared dependency'
  }
  if (/cannot import name .* from ['"]?collections\b|module ['"]collections['"] has no attribute/.test(err)) return 'collections ABCs'
  if (/\bfrom imp import|module ['"]imp['"]/.test(err)) return 'imp'
  if (appliedRules.includes('MR-2026-010-missing-dependency')) return 'undeclared dependency'
  if (/pkg_resources/.test(err)) return 'pkg_resources'
  if (/site-packages\/[a-zA-Z0-9_.-]+|soft_unicode|deprecated, use|removed in/.test(err)) return 'third-party change'
  if (TOOLCHAIN.test(err) || tier === 'blocked') return 'toolchain'
  if (/^FAILED |^ERROR tests|^ERROR: tests|AssertionError|assert/.test(err) || /^FAILED|^ERROR tests/.test(reason ?? '')) return 'test-expectation drift'
  return 'unknown'
}

function refusal(tier, reason) {
  if (/break is inside a test file/.test(reason ?? '')) return 'its break lives inside a test file, and we never rewrite tests.'
  if (/behavior-match could not run|behavior mismatch|kept calls returned/.test(reason ?? '')) return 'we could not prove a revival behaves exactly like the original on 3.8.'
  if (/sandbox run exceeded the 180s timeout|suite cannot be run with pytest/.test(reason ?? '')) return 'its tests never finished inside the sandglass, so we could not judge them.'
  if (/matched but changed nothing/.test(reason ?? '')) return 'its spell matched the files, but could not cure the recorded break.'
  if (/path escapes source root/.test(reason ?? '')) return 'its fix would reach outside the package’s own source, so we stood down.'
  if (/no matching rule for remaining error|no matching rule; no error line found/.test(reason ?? '')) return 'no spell in the book matches the break it still suffers on Python 3.13.'
  if (tier === 'blocked') return 'our rig could not stage a runnable environment for it.'
  return 'its run failed in a way no recorded reason names.'
}

const causes = Object.fromEntries(killerOrder.map((killer) => [killer, { died: 0, broughtBack: 0 }]))
const refusals = new Map()
const souls = new Map()
let soulsTotal = 0

for (const row of latest.values()) {
  if (!row.run_id) continue
  ran++
  const run = eventsByRun.get(row.run_id)
  const tier = verdictTier(row, run, packages.get(normalize(row.name))?.era)
  if (!run?.verdict) statusFallbacks++
  verdicts[tier] = (verdicts[tier] ?? 0) + 1
  if (tier === 'already_works' || tier.startsWith('alive (')) alive[tier] = (alive[tier] ?? 0) + 1
  if (row.status === 'already_works') continue
  broke++
  const killer = classifyKiller(tier, run?.baseline?.first_error || run?.error || row.error,
    (run?.rules ?? []).map((event) => event.rule_id), row.reason ?? run?.verdict?.reason)
  const brought = broughtTiers.includes(tier)
  causes[killer][brought ? 'broughtBack' : 'died']++
  const record = packages.get(normalize(row.name))
  if (record) record.killer = killer
  if (brought) {
    soulsTotal++
    const applied = new Set((run?.rules ?? []).map((event) => event.rule_id).filter(Boolean))
    for (const rule of applied) souls.set(rule, (souls.get(rule) ?? 0) + 1)
    if (run?.verdict?.tests_modernized) souls.set('t001', (souls.get('t001') ?? 0) + 1)
  } else {
    const sentence = refusal(tier, row.reason ?? run?.verdict?.reason)
    if (record) record.refusal = sentence
    refusals.set(sentence, (refusals.get(sentence) ?? 0) + 1)
  }
}
for (const value of Object.values(causes)) value.saved = value.died + value.broughtBack
const broughtBack = Object.fromEntries(
  broughtTiers.map((tier) => [tier, verdicts[tier] ?? 0]),
)
const withTests = checked.filter((row) => ['sdist', 'repo'].includes(row.has_tests)).length
const worked = era.filter((row) => row.worked).length
const stages = [
  ['Pool', pool, 'pool-stats.json', 'pool', 'main reads stats["pool"]'],
  ['Checked', checked.length, 'has-tests.jsonl', 'rows', 'funnel_rows counts all result rows'],
  ['With tests', withTests, 'has-tests.jsonl', 'has_tests', 'funnel_rows counts sdist + repo'],
  ['Worked on 3.8', worked, 'era.jsonl', 'worked', 'funnel_rows counts truthy worked'],
  ['Broke on 3.13', broke, 'revive.jsonl + rerun.jsonl + final-rerun.jsonl + pre-funnel events', 'run_id, status', 'latest_results overlays reruns; funnel_rows counts run IDs with status other than already_works'],
  ['Brought back', Object.values(broughtBack).reduce((sum, count) => sum + count, 0), 'revive.jsonl + rerun.jsonl + final-rerun.jsonl + runs events', 'run_id, tier', 'Brought back by tier counts latest results with a run ID and a BROUGHT_BACK tier'],
].map(([label, count, source, field, definition]) => ({ label, count, source, field, definition }))
const funnelCommit = execFileSync('git', ['rev-parse', ref], options).trim()
// Provenance (user review 2, item 3): computed from git at import time, never typed in.
// engineTree is the engine/ subtree of the same ref the funnel rows are read from;
// report.py is its blob id at that ref; the importer hash identifies the script actually run.
const engineTree = execFileSync('git', ['rev-parse', `${ref}:engine`], options).trim()
const reportPy = execFileSync('git', ['rev-parse', `${ref}:probe/funnel/report.py`], options).trim()
const importDataMjs = execFileSync('git', ['hash-object', fileURLToPath(import.meta.url)], options).trim()
const provenance = { engineTree, reportPy, importDataMjs }
const indexData = { stages, broughtBack, alive, verdicts, ran, funnelRef: ref, funnelCommit, provenance }
write('index.json', indexData)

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
for (const row of [...revive, ...rerun, ...final]) {
  for (const rule of row.rules ?? []) ruleIds.add(rule)
}
for (const run of eventsByRun.values()) for (const rule of run.rules) ruleIds.add(rule.rule_id)
const ruleLinks = {}
const unmappedRules = []
for (const id of [...ruleIds].sort()) {
  const folder = id?.replace(/^MR-2026-/, 'r')
  const spec = specs.find((item) => item.folder === folder || item.shortId === id?.toLowerCase())
  if (spec) ruleLinks[id] = spec.url
  else unmappedRules.push(id)
}
write('kiro.json', {
  specs, hooks: links('.kiro/hooks'), steering: links('.kiro/steering'),
  hookStory: show('DEVLOG.md', 'main').split(/\r?\n/).slice(4, 6).map((line) => line.replace(/^- /, '')),
  totals: { specs: specs.length, tasks: specs.reduce((sum, spec) => sum + spec.tasks, 0) },
  ruleLinks,
})

write('causes.json', {
  total: broke,
  broughtBack: soulsTotal,
  unknown: (causes['unknown']?.died ?? 0) + (causes['unknown']?.broughtBack ?? 0),
  killers: killerOrder.map((killer) => ({ killer, release: KILLER_RELEASE[killer] ?? null, ...causes[killer] })),
})
const SPELLS = [
  ['r012', 'The Unbinding of versioneer', 'rewrites the stale configparser calls a bundled versioneer.py makes'],
  ['r011', 'The pkg_resources Rite', 'rewires pkg_resources imports onto importlib.resources'],
  ['r010', 'Summoning the Forgotten Dependency', 'installs the test-only dependency the package never declared'],
  ['r005', 'The ABC Translocation', 'moves collections aliases over to collections.abc'],
  ['r006', 'The PEP 594 Exhumation', 'replaces removed stdlib modules with maintained stand-ins'],
  ['r009', 'The distutils Rebirth', 'restores distutils through setuptools'],
  ['r001', 'The imp Exorcism', 'replaces deleted imp calls with importlib'],
  ['r002', 'The Open-U Unsealing', 'reopens "U" file modes as plain readers'],
  ['r003', 'The Version Consecration', 'coerces version strings onto PEP 440'],
  ['r004', 'The Author’s 2to3', 'applies the author’s own 2to3'],
  ['r007', 'The flask.ext Severance', 'severs flask.ext imports to flask_'],
  ['t001', 'The Modernizing Quill', 'rewrites the package’s own tests in modern idiom, never weaker'],
]
const SPELL_RULE = {
  r001: 'MR-2026-001-imp-to-importlib', r002: 'MR-2026-002-open-u-mode',
  r003: 'MR-2026-003-pep440-version', r004: 'MR-2026-004-author-2to3',
  r005: 'MR-2026-005-collections-abc', r006: 'MR-2026-006-pep594-modules',
  r007: 'MR-2026-007-flask-ext', r009: 'MR-2026-009-distutils-setup',
  r010: 'MR-2026-010-missing-dependency', r011: 'MR-2026-011-pkg-resources',
  r012: 'MR-2026-012-configparser', t001: 't001',
}
write('spells.json', SPELLS.map(([shortId, name, fixes]) => {
  const ruleId = SPELL_RULE[shortId]
  return { shortId, name, fixes, souls: souls.get(ruleId) ?? 0, ruleId,
    url: ruleLinks[ruleId] ?? specs.find(({ folder }) => folder === shortId || folder.startsWith(shortId + '-'))?.url }
}))
write('refusals.json', {
  total: broke - soulsTotal,
  reasons: [...refusals.entries()].map(([text, count]) => ({ text, count })).sort((a, b) => b.count - a.count),
})

const versioneerTitle = 'Modernize ConfigParser usage'
const ruleChips = (run) => [...new Map((run?.rules ?? []).map((event) => [
  event.rule_id, { id: event.rule_id, title: event.title ?? 'Install missing test dependency', url: ruleLinks[event.rule_id] },
])).values()]
const versioneer = []
const versioneerExcluded = []
for (const [key, name] of [...versioneerPackages].sort(([a], [b]) => a < b ? -1 : a > b ? 1 : 0)) {
  const record = packages.get(key)
  const row = latest.get(record?.name)
  const run = eventsByRun.get(row?.run_id)
  if (row && broughtTiers.includes(verdictTier(row, run, record.era))) {
    versioneer.push({ name: record.name, before: run?.verdict?.before?.passed ?? row.baseline?.passed,
      after: row.after?.passed ?? run?.verdict?.after?.passed, rules: ruleChips(run) })
  } else versioneerExcluded.push(record?.name ?? name)
}
const versioneerSpec = [...eventsByRun.values()].flatMap((run) => run.rules)
  .find((event) => event.rule_id === configParser)
write('versioneer.json', { rule: versioneerSpec?.title ?? versioneerTitle, url: ruleLinks[configParser], rows: versioneer })

// Claim phrases the run records can prove. VERIFIER_CLAUSE is the exact wording the
// Modernizing Quill records carry.
const VERIFIER_CLAUSE =
  'a verifier re-applied the same transforms to the pristine tests and got byte-identical files with the same test and assertion counts'

const featured = []
const shards = Array.from({ length: 64 }, () => Object.create(null))
const search = []
for (const [key, record] of [...packages].sort(([a], [b]) => a < b ? -1 : a > b ? 1 : 0)) {
  const shard = [...key].reduce((hash, char) => (Math.imul(hash, 31) + char.charCodeAt(0)) >>> 0, 0) % shards.length
  const result = record.final ?? record.rerun ?? record.revive ?? record.preFunnel
  const run = eventsByRun.get(result?.run_id)
  const runTier = result?.run_id ? verdictTier(result, run, record.era) : result?.status
  const group = runTier ?? (record.era ? (record.era.worked ? 'worked on 3.8' : 'failed on 3.8') :
    ['repo', 'sdist'].includes(record.checked?.has_tests) ? 'with tests' :
      record.checked?.has_tests === 'none' ? 'no tests' : 'checked')
  record.runTier = runTier
  record.eventRuns = [record.revive, record.rerun, record.final]
    .map((row) => row?.run_id).concat(record.preRuns ?? []).filter((id) => eventsByRun.has(id))
  record.diffRuns = record.eventRuns.filter((id) => output.has(`runs/${id}/modernize.diff`))
  const original = eventsByRun.get(record.revive?.run_id) ?? run
  record.before = original?.baseline ?? original?.verdict?.before ?? record.revive?.baseline
  record.after = result?.after ?? run?.verdict?.after
  if (record.after && run?.tests) {
    record.after = { collected: run.tests.collected, ...record.after }
  }
  record.firstError = original?.baseline?.first_error || original?.error || record.revive?.error
  record.ruleChips = ruleChips(run)
  // Integrity claim: the saved-first reason strings, PLUS the recorded verdict of every run
  // of this package — some revives only state the claim in the verdict event of a re-run.
  const claims = [record.revive?.reason, record.rerun?.reason, record.preFunnel?.reason,
    ...[record.revive?.run_id, record.rerun?.run_id, record.final?.run_id, ...(record.preRuns ?? [])]
      .map((id) => eventsByRun.get(id)?.verdict?.reason)].filter(Boolean)
  record.integrityClaim = claims.some((reason) => reason.includes('checksum-verified unchanged'))
    ? 'checksum-verified unchanged'
    : claims.some((reason) => reason.includes(VERIFIER_CLAUSE)) ? VERIFIER_CLAUSE : undefined
  if (runTier === 'revived (tests modernized)') {
    const spec = specs.find(({ shortId }) => shortId === 't001')
    record.ruleChips.push({ id: 't001', title: 'Test modernizer', url: spec?.url })
  }
  if (broughtTiers.includes(runTier)) featured.push({ name: record.name, tier: runTier,
    before: record.before?.passed, after: record.after?.passed })
  shards[shard][key] = record
  search.push([record.name, record.era?.version ?? record.revive?.version ?? record.checked?.version ?? record.behavior?.version ?? '', group])
}
for (const [shard, records] of shards.entries()) write(`packages/${shard}.json`, records)

// Test-integrity coverage over the brought-back packages, computed from the run records:
// what each tier's own records actually prove, so the site never overclaims. The claim is
// the revive/rerun/preFunnel reason strings PLUS each run's recorded verdict (see above).
const integrity = {
  revived: { total: 0, checksumVerified: 0 },
  modernized: { total: 0, verifierByteIdentical: 0 },
  era: { total: 0, anyEvidence: 0 },
}
for (const record of packages.values()) {
  if (!broughtTiers.includes(record.runTier)) continue
  const claim = record.integrityClaim
  if (record.runTier === 'revived') {
    integrity.revived.total++
    if (claim === 'checksum-verified unchanged') integrity.revived.checksumVerified++
  } else if (record.runTier === 'revived (tests modernized)') {
    integrity.modernized.total++
    if (claim === VERIFIER_CLAUSE) integrity.modernized.verifierByteIdentical++
  } else if (record.runTier === 'restored to era') {
    integrity.era.total++
    if (claim) integrity.era.anyEvidence++
  }
}
write('index.json', { ...indexData, integrity })

const DISTRICT_LABEL = {
  'pkg_resources': 'pkg_resources Quarter',
  'configparser / versioneer.py': 'configparser/versioneer Crypt',
  'distutils': 'distutils Ruins',
  'collections ABCs': 'collections ABCs Yard',
  'PEP 594 module': 'PEP 594 Catacombs',
  'imp': 'imp Vault',
  'undeclared dependency': 'undeclared dependency Mausoleum',
  'third-party change': 'third-party change Chapel',
  'test-expectation drift': 'test-expectation drift Garden',
  'toolchain': 'toolchain Works',
}
// ONE GRAVE PER PACKAGE (art pass): each package contributes exactly one
// headstone, positioned in the district of its latest verdict — rerun rows
// supersede revive rows exactly as probe/funnel/report.py's latest_results()
// overlays them (verified: 280 packages have both, 0 killer conflicts). The
// population is every package with an era row or any funnel row; state comes
// from the latest verdict tier, era fallback for the never-run packages:
// worked in its era -> alive, otherwise it died before modernity. A broken
// package's killer gives it a district; everything with no recorded killer
// (the unknown killer, and the packages that never broke) goes to the plain field.
const graveState = (record) => {
  const tier = record.runTier
  if (broughtTiers.includes(tier)) return 'risen'
  if (tier === 'already_works' || tier?.startsWith('alive (')) return 'alive'
  if (tier) return 'dead'
  if (record.era) return record.era.worked ? 'alive' : 'dead'
  return null
}
const graveTally = () => ({ alive: 0, dead: 0, risen: 0 })
const districts = Object.entries(DISTRICT_LABEL).map(([killer, label]) => ({ killer, label, ...graveTally() }))
const districtByKiller = new Map(districts.map((district) => [district.killer, district]))
const plain = graveTally()
let graves = 0
for (const record of packages.values()) {
  if (!record.era && !record.revive && !record.rerun && !record.final && !record.preFunnel) continue
  const state = graveState(record)
  if (!state) continue
  graves++
  // eslint-disable-next-line no-prototype-builtins
  const target = record.killer && Object.prototype.hasOwnProperty.call(DISTRICT_LABEL, record.killer)
    ? districtByKiller.get(record.killer) : plain
  target[state]++
}
for (const district of districts) district.saved = district.dead + district.risen
write('districts.json', { total: graves, districts, plain, tiers: verdicts })

const poolBlob = execFileSync('git', ['show', `${ref}:probe/funnel/pool.jsonl.gz`], { ...options, encoding: 'buffer' })
const poolNames = jsonl(gunzipSync(poolBlob).toString('utf8')).map(({ name }) => normalize(name)).sort()
if (poolNames.length !== pool || new Set(poolNames).size !== pool) {
  throw new Error('Pool name index does not match pool-stats.json')
}
const published = new Set(search.map(([name]) => normalize(name)))
const discoveryErrors = new Map(jsonl(optional('probe/funnel/has-tests-transient.jsonl') ?? '')
  .map(({ name, error }) => [normalize(name), String(error)]))
const reasons = ['no completed check recorded', 'invalid download URL', 'download timed out', 'download failed']
const unshipped = Object.fromEntries(poolNames.filter((name) => !published.has(name)).map((name) => {
  const error = discoveryErrors.get(name)
  const reason = !error ? 0 : /InvalidURL/i.test(error) ? 1 : /timed.?out|timeout/i.test(error) ? 2 : 3
  return [name, reason]
}))
write('name-index.json', { names: poolNames, reasons, unshipped })

const exploreNames = ['ezodf', 'phonetics', 'flask-seeder', 'pandevice']
const picks = exploreNames.flatMap((name) => featured.filter((item) => normalize(item.name) === name))
const biggest = featured.filter(({ name, before, after }) =>
  !exploreNames.includes(normalize(name)) && Number.isFinite(before) && Number.isFinite(after))
  .sort((a, b) => (b.after - b.before) - (a.after - a.before))[0]
write('explore-featured.json', biggest ? [...picks, biggest] : picks)

write('search.json', search)
const chosen = ['ezodf', 'Flask-Seeder', 'phonetics', 'jinjalint', 'atdict', 'yail']
write('featured.json', chosen.flatMap((name) => featured.filter((item) => normalize(item.name) === normalize(name))))
write('graveyard.json', search.filter(([, , group]) => [...broughtTiers, 'failed', 'blocked', 'partial'].includes(group)))

if (output.size > 15000) throw new Error(`Import produces ${output.size} files (limit 15000)`)
const destination = join(dashboard, 'public', 'data')
function prune(directory, prefix = '') {
  for (const entry of readdirSync(directory, { withFileTypes: true })) {
    const path = prefix + entry.name
    const file = join(directory, entry.name)
    if (entry.isDirectory()) {
      prune(file, path + '/')
      if (!readdirSync(file).length) rmdirSync(file)
    } else if (!output.has(path)) unlinkSync(file)
  }
}
let bytes = 0
for (const [path, value] of output) {
  const file = join(destination, path)
  // Compare line-ending-insensitively so a run whose content is unchanged leaves the
  // working-tree bytes exactly as they are (the review requires byte-identical files).
  if (!existsSync(file) || readFileSync(file, 'utf8').replace(/\r\n/g, '\n') !== value) {
    mkdirSync(join(file, '..'), { recursive: true })
    writeFileSync(file, value)
  }
  bytes += Buffer.byteLength(value)
}
prune(destination)
const counts = (rows, field) => rows.reduce((counts, row) => {
  const key = row[field]
  counts[key] = (counts[key] ?? 0) + 1
  return counts
}, {})
console.log(JSON.stringify({
  pool, checked: checked.length, with_tests: withTests, era: era.length, worked, engine: ran, broke,
  verdicts, broughtBack, alive, packages: packages.size, behavior: behavior.length, final: final.length,
  versioneer: { events: versioneerEvents, packages: versioneerPackages.size, broughtBack: versioneer.length, excluded: versioneerExcluded },
  districts: { total: graves, named: districts.reduce((sum, district) => sum + district.saved, 0),
    unknown: causes['unknown']?.died + causes['unknown']?.broughtBack, plain },
  raw: { discovery: counts(checked, 'has_tests'), revive: counts(revive, 'status'), rerun: counts(rerun, 'status'), final: counts(final, 'status') },
  transient,
  missingRuns, statusFallbacks, unmappedRules, files: output.size, bytes,
}, null, 2))
