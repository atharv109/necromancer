// Builds the ghost's knowledge base from git-tracked, allowlisted public files.
// Output (bundled into the Pages Function only, never served): functions/api/kb/*.json
import { execFileSync } from 'node:child_process'
import { createHash } from 'node:crypto'
import { mkdir, readFile, writeFile } from 'node:fs/promises'
import ts from 'typescript'
import { isBroughtBack, packageKey, packageShard, recordText, sanitize } from '../functions/ghost-record.mjs'

const root = new URL('../../', import.meta.url)
const tracked = new Set(execFileSync('git', ['ls-files'], { cwd: root, encoding: 'utf8', maxBuffer: 64 * 1024 * 1024 })
  .split('\n').filter(Boolean))
const used = new Set()
async function read(path) {
  if (!tracked.has(path)) throw new Error(`Not a git-tracked file: ${path}`)
  used.add(path)
  return (await readFile(new URL(path, root), 'utf8')).replace(/\r\n/g, '\n')
}
const json = async (name) => JSON.parse(await read(`dashboard/public/data/${name}.json`))
const repo = 'https://github.com/atharv109/necromancer'
const blob = (path) => ({ label: path.split('/').at(-1), url: `${repo}/blob/main/${path}` })

// bge-base truncates at 512 tokens; 1400 characters stays under that for code-heavy markdown.
const LIMIT = 1400
const chunks = []
function add(title, text, source) {
  const clean = sanitize(text).replace(/<!--[\s\S]*?-->/g, '').trim()
  if (!clean) return
  const blocks = clean.split(/\n{2,}|\n(?=#{1,4} )/).flatMap((block) => {
    const parts = []
    let rest = block
    while (rest.length > LIMIT) {
      let cut = Math.max(rest.lastIndexOf('\n', LIMIT), rest.lastIndexOf(' ', LIMIT))
      if (cut < LIMIT / 2) cut = LIMIT
      parts.push(rest.slice(0, cut))
      rest = rest.slice(cut)
    }
    return [...parts, rest]
  })
  let body = ''
  const flush = () => {
    if (!body.trim()) return
    const full = `${title}\n${body.trim()}`
    const id = createHash('sha256').update(full).digest('hex').slice(0, 32)
    if (!chunks.some((chunk) => chunk.id === id)) chunks.push({ id, title, text: full, source })
    body = ''
  }
  for (const block of blocks) {
    if (body && body.length + block.length > LIMIT) flush()
    body += `${block}\n\n`
  }
  flush()
}

const [index, spells, causes, refusals, versioneer, kiro, featured, nameIndex, search] = await Promise.all(
  ['index', 'spells', 'causes', 'refusals', 'versioneer', 'kiro', 'featured', 'name-index', 'search'].map(json))

for (const path of ['README.md', 'DEVLOG.md', 'CONTRACT.md']) add(path, await read(path), blob(path))

// Specs: requirements and design in full, tasks as a summary.
for (const path of [...tracked].filter((p) => p.startsWith('.kiro/specs/')).sort()) {
  const [, , folder, file] = path.split('/')
  const id = folder.split('-')[0]
  const source = { label: `${id} spec`, url: `${repo}/tree/main/.kiro/specs/${folder}` }
  if (!file.endsWith('.md')) continue
  const text = await read(path)
  if (file === 'tasks.md') {
    const tasks = [...text.matchAll(/^- \[( |x|X|-)\][* ]*(.+)$/gm)]
    if (tasks.length) {
      add(`${id} spec, task summary (${folder})`,
        `${tasks.filter(([, mark]) => mark.toLowerCase() === 'x').length} of ${tasks.length} top-level tasks are checked off.\n`
        + tasks.map(([, , task]) => `- ${task}`).join('\n'), source)
    }
  } else add(`${id} spec, ${file.replace('.md', '')} (${folder})`, text, source)
}
for (const path of [...tracked].filter((p) => p.startsWith('.kiro/steering/')).sort()) {
  add(`Kiro steering: ${path.split('/').at(-1)}`, await read(path), blob(path))
}
for (const path of [...tracked].filter((p) => p.startsWith('.kiro/hooks/')).sort()) {
  const text = await read(path)
  const body = path.endsWith('.json')
    ? JSON.parse(text).hooks.map((h) => `Hook "${h.name}" (${h.trigger}): ${h.description} It runs: ${h.action.command}`).join('\n')
    : text.split('"""')[1]
  add(`Kiro hook: ${path.split('/').at(-1)}`, body, blob(path))
}

// Site copy: visible text and sentence-like strings from the chapter and sub-page sources.
function copyOf(code) {
  const found = []
  const file = ts.createSourceFile('x.tsx', code, ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX)
  const walk = (node) => {
    if (ts.isImportDeclaration(node)) return
    if (ts.isJsxAttribute(node) && !['title', 'alt', 'aria-label', 'placeholder'].includes(node.name.getText())) return
    const text = ts.isJsxText(node) || ts.isStringLiteralLike(node) || ts.isTemplateHead(node)
      || ts.isTemplateMiddle(node) || ts.isTemplateTail(node) ? node.text.replace(/\s+/g, ' ').trim() : ''
    if (text.split(' ').length >= 3 && /[a-z]{3}/.test(text) && !/[{}=]|var\(|px\b|^M[0-9]/.test(text)) found.push(text)
    ts.forEachChild(node, walk)
  }
  walk(file)
  return [...new Set(found)].join('\n').replace(/&[rl]squo;/g, '’').replace(/&[a-z]+;/g, ' ')
}
const page = (label, url) => ({ label, url })
const SITE = [
  [/^dashboard\/src\/home25d\/chapters\/.*\.tsx$/, page('Home page', '/'), 'Home page chapter'],
  [/^dashboard\/src\/pages\/Graveyard\.tsx$/, page('Register', '/ledger'), 'Ledger page (the full list)'],
  [/^dashboard\/src\/components\/(PackageSearch|CausesSection)\.tsx$/, page('Register', '/ledger'), 'Ledger page'],
  [/^dashboard\/src\/pages\/Versioneer\.tsx$/, page('The Crypt', '/versioneer'), 'Versioneer page'],
  [/^dashboard\/src\/pages\/Kiro\.tsx$/, page('The Grimoire', '/kiro'), 'Kiro page'],
  [/^dashboard\/src\/pages\/PackagePage\.tsx$/, page('Register', '/ledger'), 'Package page'],
]
for (const path of [...tracked].sort()) {
  const match = SITE.find(([pattern]) => pattern.test(path))
  if (match) add(`${match[2]}: ${path.split('/').at(-1).replace('.tsx', '')}`, copyOf(await read(path)), match[1])
}

// The thirteen approved narrator answers, resolved against the import.
const { outputText } = ts.transpileModule(await read('dashboard/src/home25d/narrator-text.ts'),
  { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ESNext } })
const { QUESTIONS, resolveTemplate } = await import(`data:text/javascript;base64,${Buffer.from(outputText).toString('base64')}`)
const shards = new Map()
async function recordFor(key) {
  const shard = packageShard(key)
  if (!shards.has(shard)) shards.set(shard, await json(`packages/${shard}`))
  return Object.hasOwn(shards.get(shard), key) ? shards.get(shard)[key] : undefined
}
const data = { index, spells, causes, refusals, versioneer, kiro, ezodf: await recordFor('ezodf') }
const chips = QUESTIONS.map(({ q, a }) => ({ q: resolveTemplate(q, data), a: sanitize(resolveTemplate(a, data)) }))
if (chips.length !== 13 || chips.some(({ q, a }) => /\{[\w().-]+\}/.test(q + a))) throw new Error('13 chips must resolve')
for (const { q, a } of chips) add(`Approved answer: ${q}`, a, page('Register', '/ledger'))

// Records: every brought-back package, plus ezodf and phonetics.
const wanted = [...new Set([...search.filter((row) => isBroughtBack(row[2])).map((row) => row[0]), 'ezodf', 'phonetics']
  .map(packageKey))].sort()
for (const key of wanted) {
  const record = await recordFor(key)
  if (!record) throw new Error(`No record for ${key}`)
  add(`Package record: ${record.name}`, recordText(record), page(record.name, `/pkg/${record.name}`))
}

// Core facts: prepended to every question. Authoritative for every count.
const n = (value) => new Intl.NumberFormat('en-US').format(value)
const stage = Object.fromEntries(index.stages.map((s) => [s.label, s.count]))
const bb = index.broughtBack
const total = Object.values(bb).reduce((a, b) => a + b, 0)
// The cause (counted below) that a rule answers, with the release that removed it.
const BREAKS = {
  r001: 'imp, removed in Python 3.12', r005: 'collections ABCs, removed in Python 3.10',
  r006: 'PEP 594 modules, removed in Python 3.13', r009: 'distutils, removed in Python 3.12',
  r011: 'pkg_resources, removed in setuptools 82', r012: 'configparser / versioneer.py, removed in Python 3.12',
}
const raised12 = spells.find((s) => s.shortId === 'r012').souls
const core = sanitize(`CORE FACTS (authoritative for every count)

About: Necromancer is a Kiroween 2026 hackathon project built solo by Atharv Mittal. It revives abandoned Python packages: it finds ones that worked in an older Python era and still carry their own test suite, then fixes their source until that suite behaves on Python 3.13 the way it did in its era. Stack: a Python engine, a Docker sandbox, a Vite/React site, Cloudflare. Run it with: uv run necro revive <package> (needs uv and Docker). Repo: ${repo}
Why Python 3.13: it is the revival target. Several things old packages relied on are gone by then (see causes below).
Era baseline: the package's own tests run on Python 3.8, the older era, with dependencies as of its release date. It records what the package did back then, so we can compare.

Funnel: ${n(stage.Pool)} packages pooled; ${n(stage.Checked)} checked; ${n(stage['With tests'])} ship tests; ${n(stage['Worked on 3.8'])} worked on Python 3.8; ${n(stage['Broke on 3.13'])} of those broke on Python 3.13; ${n(total)} brought back.
Brought back, by tier: ${n(bb.revived)} revived (plain); ${n(bb['revived (tests modernized)'])} revived with tests modernized; ${n(bb['restored to era'])} restored to era.
Not brought back: ${n(index.verdicts.already_works)} already work on 3.13 (never died); ${n(index.verdicts['alive (matches era)'])} are alive and match their era (they fail on 3.13 the same way they failed back then); ${n(index.verdicts.failed)} failed; ${n(index.verdicts.blocked)} blocked; ${n(index.verdicts.partial)} partly fixed.

Tier definitions (exact):
- revived: ${chips[1].a}
- tests modernized: ${chips[2].a}
- restored to era: ${chips[3].a}

Honesty rules and test changes:
- "Their own tests pass again" is true only for revived and modernized packages, never for restored-to-era ones.
- Plain revivals: ${n(index.integrity.revived.checksumVerified)} of ${n(index.integrity.revived.total)} carry "test files checksum-verified unchanged".
- Modernized: tests WERE changed, only by a fixed list of old-idiom rewrites; ${n(index.integrity.modernized.verifierByteIdentical)} of ${n(index.integrity.modernized.total)} carry a verifier's byte-identical check.
- Restored to era: the ${n(index.integrity.era.total)} records carry no integrity evidence.
- The migration policy (.kiro/steering/migration-policy.md) forbids editing a package's tests, apart from those fixed rewrites and the author's own 2to3 (r004). The hook .kiro/hooks/block-test-writes.py blocks test-file writes.

The rules (id, exact name in quotes, what it fixes, the break it answers, packages raised):
${spells.map((s) => `- ${s.shortId} "${s.name}": ${s.fixes}${BREAKS[s.shortId] ? `; the break: ${BREAKS[s.shortId]}` : ''}; raised ${n(s.souls)}`).join('\n')}
(The book counts ${n(spells.length)} spells: ${n(spells.filter((s) => s.shortId.startsWith('r')).length)} source rules plus t001, the test modernizer. r008 was superseded by t001. c001 is the behavior-match study.)
versioneer: one stale versioneer.py file broke ${n(versioneer.rows.length)} packages; r012 raised ${n(raised12)} in all, ${n(raised12 - versioneer.rows.length)} of them fixed in files other than versioneer.py.

Causes of the ${n(causes.total)} breaks on Python 3.13 (cause, release that removed it; packages with this cause; still dead; brought back):
${causes.killers.map((k) => `- ${k.killer}${k.release ? ` (removed in ${k.release})` : ''}: ${n(k.saved)} with this cause, ${n(k.died)} still dead, ${n(k.broughtBack)} brought back`).join('\n')}
Unknown cause: ${n(causes.unknown)} packages in all.
Why packages stayed unsaved (${n(refusals.total)} in all):
${refusals.reasons.map((r) => `- ${n(r.count)}: ${r.text}`).join('\n')}

Kiro: ${n(kiro.totals.specs)} specs in .kiro/specs, ${n(kiro.totals.tasks)} tasks; ${kiro.steering.length} steering files (${kiro.steering.map((f) => f.name).join(', ')}); two hooks: "Block writes to test files" and "Run tests on rule save".
Spec history, from git (always mention both the short specs and the later full folders): r001 to r005 shipped with short specs in the same commits as their code; their full spec folders were written later that same day (Nov 25), after implementation, so the tasks in those folders are audit findings. r006 and r007 had requirements before implementation. r009 to r012 and t001 landed with their specs in the same commits. Do not say every later rule was spec'd in Kiro first.

Featured packages: ${featured.map((f) => `${f.name} (${f.tier}, ${n(f.before)} to ${n(f.after)} tests passing)`).join('; ')}.
Provenance: every verdict was produced by engine tree ${index.provenance.engineTree.slice(0, 8)}, tiers assigned by report.py ${index.provenance.reportPy.slice(0, 10)}, imported by import-data.mjs ${index.provenance.importDataMjs.slice(0, 10)}.

Site pages: /ledger (the funnel, causes, and the Register: search the full list of packages), /versioneer (the Crypt, the versioneer story), /kiro (the Grimoire: specs, hooks, steering), /pkg/<name> (one package's record). The home page chapters, in order, and what each shows: the opening; How it works (Python changes and packages break, one small known fix is applied, and it only counts if the package's own tests say so); the ezodf demo (one real package raised); The Rising (how many packages came back); The Spellbook (which rules raised them); Built with Kiro; and Explore (search the packages and check the record yourself).
Planned next: a one-line install, fixes sent upstream as pull requests, new rules mined from failures, a fresh run on each Python release.`)

// Names for spotting a package in a question, and the words this project uses as plain English.
const withTests = [...new Set(search.filter((row) => row[2] !== 'no tests').map((row) => packageKey(row[0])))]
const vocabulary = [...new Set([core, ...chunks.filter((c) => !c.title.startsWith('Package record')).map((c) => c.text)]
  .join(' ').toLowerCase().match(/(?<![\w.-])[a-z]{2,}(?![\w-])/g))]

const out = new URL('../functions/api/kb/', import.meta.url)
await mkdir(out, { recursive: true })
const write = (name, value) => writeFile(new URL(name, out), `${JSON.stringify(value)}\n`)
const version = createHash('sha256').update(chunks.map((c) => c.id).join()).digest('hex').slice(0, 16)
await write('chunks.json', chunks)
await write('core.json', { version, core, chips, pool: stage.Pool })
await write('names.json', {
  brought: wanted,
  withTests: withTests.join(' '),
  vocabulary: vocabulary.join(' '),
  unshipped: Object.fromEntries(Object.entries(nameIndex.unshipped).map(([k, i]) => [k, nameIndex.reasons[i]])),
})
console.log(`ghost KB ${version}: ${chunks.length} chunks, core ${core.length} chars, ${wanted.length} package records`)
if (process.argv.includes('--sources')) {
  const listed = [...used].filter((p) => !p.startsWith('dashboard/public/data/packages/')).sort()
  console.log([...listed, `dashboard/public/data/packages/*.json (${used.size - listed.length} shards)`].join('\n'))
}
