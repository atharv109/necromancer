import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { packageKey, packageShard, useData } from '../catalog'
import { SubPage } from './SubPage'
import { DiffView } from '../components/DiffView'
import { firstErrorLine, killerText } from '../components/killerText'
import type { RuleAppliedEvent, RunEvent } from '../types'
import './record.css'

type Counts = { passed?: number; failed?: number; errors?: number; collected?: number; failing_ids?: string[] }
type Rule = { id: string; title: string; url?: string }
type Spell = { shortId: string; name: string; ruleId: string; url?: string }
type Attempt = { version?: string; run_id?: string; reason?: string }
type PkgRecord = {
  name: string
  revive?: Attempt
  rerun?: Attempt
  final?: Attempt
  checked?: { version?: string; has_tests?: string; reason?: string }
  preFunnel?: Attempt
  killer?: string
  refusal?: string
  runTier?: string
  integrityClaim?: string
  firstError?: string
  before?: Counts
  after?: Counts
  eventRuns?: string[]
  diffRuns?: string[]
  ruleChips: Rule[]
}

const format = new Intl.NumberFormat()
const repo = 'https://github.com/atharv109/necromancer'
const recordRoot = `${repo}/blob/site-25d/dashboard/public/data`
const runEventsUrl = (id: string) => `/data/runs/${encodeURIComponent(id)}/events.jsonl`
const tierLabels: Record<string, string> = {
  revived: 'Revived',
  'revived (tests modernized)': 'Revived with tests modernized',
  'restored to era': 'Restored to era',
  'alive (matches era)': 'Matches its era',
  already_works: 'Already works',
}

const plain = (text: string) => text
  .replace(/\b(?:behavior-verified|proven alive)\b/gi, 'checked against its era')
  .replace(/\bproven\b/gi, 'verified')
  .replace(/\bprove\b/gi, 'show')
  .replace(/\bnot recorded\b/gi, 'unavailable')
  .replace(/\buntouched\b/gi, 'unchanged')
  .replace(/\bMR-2026-(\d+)[\w-]*/gi, 'r$1')
  .replace(/\bKenney\b/gi, 'the asset author')

function breakage(pkg: PkgRecord, error?: string) {
  const missing = error?.match(/ModuleNotFoundError: No module named ['"]([^'"]+)['"]/)
  if (pkg.killer === 'undeclared dependency' && missing) {
    const cause = `${pkg.name} used ${missing[1]} but never declared it`
    const baseline = pkg.before
    if (baseline && baseline.errors && baseline.collected === baseline.errors && baseline.passed === 0 &&
      baseline.failing_ids?.length === baseline.errors && baseline.failing_ids.every((id) => id.endsWith('.py'))) {
      const count = baseline.errors
      return `${cause}, so ${count === 1 ? 'the test file crashed' : `all ${format.format(count)} test files crashed`} before running.`
    }
    return `${cause}, so the tests could not import it.`
  }
  if (pkg.killer === 'test-expectation drift') return 'The tests relied on behavior from an older Python version.'
  if (pkg.killer && pkg.killer !== 'unknown') return plain(killerText(pkg.killer) ?? pkg.killer)
}

function refusalReason(pkg: PkgRecord, attempt?: Attempt) {
  if (pkg.checked?.has_tests === 'none' && !pkg.runTier) {
    if (pkg.checked.reason === 'no test files in sdist; no github repo') {
      return 'The source distribution contained no test files, and no GitHub repository was found.'
    }
    return pkg.checked.reason ? plain(pkg.checked.reason) : 'The source check found no tests to run.'
  }
  return plain(pkg.refusal ?? attempt?.reason ?? 'The available runs did not establish a revival.')
}

function diffExcerpt(diff: string) {
  return diff.split(/\r?\n/).filter((line) => line.startsWith('+') || line.startsWith('-')).slice(0, 6).join('\n')
}

type RunEvidence = { id: string; events: RunEvent[]; modernDiff?: string }

async function readText(path: string, signal: AbortSignal) {
  const response = await fetch(path, { signal })
  if (!response.ok || response.headers.get('content-type')?.includes('text/html')) return undefined
  return response.text()
}

function useRunEvidence(pkg?: PkgRecord, preferred?: string) {
  const [result, setResult] = useState<{ pkg: PkgRecord; run: RunEvidence }>()
  useEffect(() => {
    const runs = pkg?.eventRuns
    if (!pkg || !runs?.length) return
    const controller = new AbortController()
    const load = async () => {
      const ids = [...new Set([...runs].reverse())]
      if (preferred && ids.includes(preferred)) {
        ids.splice(ids.indexOf(preferred), 1)
        ids.unshift(preferred)
      }
      for (const id of ids) {
        const text = await readText(runEventsUrl(id), controller.signal)
        if (!text?.trim()) continue
        let events: RunEvent[]
        try {
          events = text.trim().split(/\r?\n/).filter(Boolean).map((line) => JSON.parse(line) as RunEvent)
        } catch {
          continue
        }
        const modernDiff = pkg.diffRuns?.includes(id)
          ? await readText(`/data/runs/${id}/modernize.diff`, controller.signal)
          : undefined
        if (!controller.signal.aborted) setResult({ pkg, run: { id, events, modernDiff } })
        return
      }
    }
    void load().catch(() => { /* The package summary is usable without the run files. */ })
    return () => controller.abort()
  }, [pkg, preferred])
  return result && result.pkg === pkg ? result.run : undefined
}

export default function PackagePage() {
  const { name = '' } = useParams()
  const shard = `packages/${packageShard(packageKey(name))}.json`
  const result = useData<Record<string, PkgRecord>>(shard)
  const key = packageKey(name)
  const pkg = result?.data && Object.hasOwn(result.data, key) ? result.data[key] : undefined
  const spells = useData<Spell[]>('spells.json')
  const attempt = pkg?.final ?? pkg?.rerun ?? pkg?.revive ?? pkg?.preFunnel
  const run = useRunEvidence(pkg, attempt?.run_id)
  const tier = pkg?.runTier
  const modernized = tier === 'revived (tests modernized)'
  const restored = tier === 'restored to era'
  const risen = Boolean(tier && Object.hasOwn(tierLabels, tier))
  const claim = pkg?.integrityClaim ?? attempt?.reason
  const integrity = restored ? 'Fails exactly the same tests it failed in its era.' :
    modernized && claim?.includes('got byte-identical files') ? 'Tests modernized by the fixed transform list, verified byte-identical.' :
    tier === 'revived' && claim?.includes('checksum-verified unchanged') ? 'Test files checksum-verified unchanged.' : undefined
  const baseline = run?.events.find((event) => event.type === 'baseline')
  const error = firstErrorLine(pkg?.firstError || baseline?.first_error)
  const rules = (pkg?.ruleChips ?? []).map((chip) => {
    const spell = spells?.data?.find((entry) => entry.ruleId === chip.id)
    return {
      id: chip.id,
      name: spell ? `${spell.name} (${spell.shortId})` : plain(chip.title),
      url: spell?.url ?? chip.url,
    }
  })
  const diffs = (run?.events ?? [])
    .filter((event): event is RuleAppliedEvent => event.type === 'rule_applied' && Boolean(event.diff?.trim()))
  const hasDiff = Boolean(diffs.length || run?.modernDiff?.trim())
  const version = attempt?.version ?? pkg?.checked?.version
  const cause = pkg && breakage(pkg, error)
  const spec = rules.find((rule) => rule.url)?.url

  return (
    <SubPage grainId="pg-pkg" className="pkg-page">
      <article className="record">
        <div className="record-stone" data-life={risen}>
          <h1>{pkg?.name ?? name}</h1>
          {version && <p className="record-version mono">v{version}</p>}
          {pkg && <p className="record-tier">{risen && tier ? tierLabels[tier] : 'Not brought back'}</p>}
          {risen && pkg?.before?.passed !== undefined && pkg.after?.passed !== undefined && (
            <>
              <p className="record-tally">{format.format(pkg.before.passed)} → {format.format(pkg.after.passed)}</p>
              <p className="record-tally-caption">tests passing on Python 3.13</p>
            </>
          )}
          {pkg && !risen && <p className="cause-text">{refusalReason(pkg, attempt)}</p>}
          {cause && <p className="cause-text">{cause}</p>}
          {rules.length > 0 && (
            <div className="record-rules">
              <h2>{risen ? 'Rule applied' : 'Rule tried'}</h2>
              <ul>
                {rules.map((rule) => <li key={rule.id}>{rule.url
                  ? <a className="tap" href={rule.url}>{rule.name}</a>
                  : rule.name}</li>)}
              </ul>
            </div>
          )}
          {integrity && <p className="record-claim">{integrity}</p>}
          {!result && <p role="status">Loading package record…</p>}
          {result?.error && <p role="alert">Could not load the package record.</p>}
          {result?.data && !pkg && <p>No package record found.</p>}
        </div>
      </article>
      <section className="parch-panel record-paper" aria-labelledby="record-paper-title">
        <h2 id="record-paper-title">{hasDiff ? 'The amendment' : 'The record'}</h2>
        {hasDiff && run?.id !== attempt?.run_id && <p>Change from an earlier run</p>}
        {diffs.map((event) => (
          <DiffView key={event.seq} diff={diffExcerpt(event.diff) || event.diff} />
        ))}
        {run?.modernDiff?.trim() && (
          <>
            <DiffView diff={diffExcerpt(run.modernDiff)} />
            <details>
              <summary>View the full test diff</summary>
              <DiffView diff={run.modernDiff} />
            </details>
          </>
        )}
        {pkg && <p>Run it yourself <code>uv run necro revive {pkg.name}</code></p>}
        <ul className="record-links">
          <li><Link to="/ledger">Back to the Register</Link></li>
          <li>{spec ? <a href={spec}>Read the rule spec</a> : <Link to="/kiro">Rule specs</Link>}</li>
          {pkg && <li>{run
            ? <a href={runEventsUrl(run.id)}>Run evidence</a>
            : <a href={`${recordRoot}/${encodeURI(shard)}`}>GitHub record</a>}
          </li>}
        </ul>
        {error && (
          <div className="coroners-notes">
            <h3>Coroner’s notes</h3>
            <p><code>{plain(error)}</code></p>
          </div>
        )}
      </section>
    </SubPage>
  )
}
