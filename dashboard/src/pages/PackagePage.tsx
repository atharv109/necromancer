import { useEffect, useMemo, useState } from 'react'
import { useParams } from 'react-router-dom'
import { packageKey, packageShard, useData } from '../catalog'
import { DiffView } from '../components/DiffView'
import type { RunEvent } from '../types'

type Counts = { passed?: number; failed?: number; errors?: number; collected?: number; first_error?: string }
type Rule = { id: string; title: string; url?: string }
type Run = { version?: string; run_id?: string; error?: string; reason?: string }
type RecordData = {
  name: string
  era?: Run & Counts
  revive?: Run
  rerun?: Run
  preFunnel?: Run
  behaviorRevive?: Run
  runTier?: string
  before?: Counts
  after?: Counts
  firstError?: string
  ruleChips: Rule[]
  eventRuns: string[]
  diffRuns: string[]
}

function useRunText(path: string | null) {
  const [result, setResult] = useState<{ path: string; text?: string; error?: string }>()
  useEffect(() => {
    if (!path) return
    const controller = new AbortController()
    fetch(`/data/runs/${path}`, { signal: controller.signal })
      .then((response) => {
        if (!response.ok) throw new Error(`HTTP ${response.status}`)
        return response.text()
      })
      .then((text) => setResult({ path, text }))
      .catch((error: Error) => {
        if (!controller.signal.aborted) setResult({ path, error: error.message })
      })
    return () => controller.abort()
  }, [path])
  return result?.path === path ? result : undefined
}

export default function PackagePage() {
  const { name = '' } = useParams()
  const key = packageKey(name)
  const result = useData<Record<string, RecordData>>(`packages/${packageShard(key)}.json`)
  const pkg = result?.data && Object.hasOwn(result.data, key) ? result.data[key] : undefined
  return (
    <main className="ledger" id="content">
      <h1 className="ledger-title">{pkg?.name ?? name}</h1>
      {!result && <p role="status">Loading package runs…</p>}
      {result?.error && <p role="alert">Could not load the package record. {result.error}</p>}
      {result?.data && !pkg && <p>No package record found.</p>}
      {pkg && <PackageRuns key={key} pkg={pkg} />}
    </main>
  )
}

function PackageRuns({ pkg }: { pkg: RecordData }) {
  const final = pkg.rerun ?? pkg.revive ?? pkg.preFunnel ?? pkg.behaviorRevive
  const run = final?.run_id
  const log = useRunText(run && pkg.eventRuns.includes(run) ? `${run}/events.jsonl` : null)
  const diffLog = useRunText(run && pkg.diffRuns.includes(run) ? `${run}/modernize.diff` : null)
  const events = useMemoEvents(log?.text)
  const diffs = events?.filter((event) => event.type === 'rule_applied' && event.diff?.trim()) ?? []
  const missing = pkg.firstError?.match(/No module named ['"]([^'"]+)['"]/)
  const alias = pkg.firstError?.match(/has no attribute ['"]([^'"]+)['"]/)
  const failure = missing ? `Python could not import ${missing[1]}.` : alias
    ? `Python could not find ${alias[1]}.` : pkg.firstError?.replace(/^\s*E\s+/, '')
  return (
    <>
      {pkg.runTier && <p className="package-meta">{pkg.runTier.replaceAll('_', ' ')}</p>}
      <p className="package-story">
        {failure ? <>Died on Python 3.13: {failure} </> : 'No Python 3.13 failure was recorded. '}
        {pkg.ruleChips.length ? <>Necromancer applied {pkg.ruleChips.map((rule, index) => (
          <span key={rule.id}>{index > 0 && ', '}{rule.url ? <a className="chip" href={rule.url}>{rule.title}</a> : rule.title}</span>
        ))}. </> : 'No rule was applied. '}
        {pkg.before?.passed !== undefined && pkg.after?.passed !== undefined
          && <strong>Tests passed: {pkg.before.passed} → {pkg.after.passed}.</strong>}
      </p>
      <div className="test-columns">
        <TestColumn title="3.8 era run" counts={pkg.era} error={pkg.era?.first_error} />
        <TestColumn title="3.13 before" counts={pkg.before} error={pkg.firstError} />
        <TestColumn title="3.13 after" counts={pkg.after} error={pkg.after?.first_error ?? final?.error} />
      </div>
      <section>
        <h2>Recorded changes</h2>
        {log?.error || diffLog?.error ? <p role="alert">Could not load all recorded changes.</p> : null}
        {diffs.map((event) => event.type === 'rule_applied' && <details key={event.seq}>
          <summary>{event.title}</summary><DiffView diff={event.diff} />
        </details>)}
        {diffLog?.text && <details><summary>Test modernizer diff</summary><DiffView diff={diffLog.text} /></details>}
        {!diffs.length && !diffLog?.text && <p>{run && pkg.eventRuns.includes(run) && !log
          ? 'Loading recorded changes…' : 'no recorded diff for this run'}</p>}
      </section>
      {pkg.eventRuns.length > 0 && <details>
        <summary>Run details</summary>
        <ul>{pkg.eventRuns.map((id) => <li key={id}><a href={`/data/runs/${id}/events.jsonl`}>{id}</a></li>)}</ul>
      </details>}
    </>
  )
}

function useMemoEvents(text?: string): RunEvent[] | null {
  return useMemo(() => text ? text.split(/\r?\n/).filter(Boolean).map((line) => JSON.parse(line) as RunEvent) : null, [text])
}

function TestColumn({ title, counts, error }: { title: string; counts?: Counts; error?: string }) {
  const fields = ['passed', 'failed', 'errors', 'collected'] as const
  return (
    <section className="test-column">
      <h2>{title}</h2>
      <dl className="ledger-stats">
        {fields.map((field) => <div key={field}><dt>{field}</dt><dd className="mono">{counts?.[field] ?? '—'}</dd></div>)}
      </dl>
      <h3>First error</h3>
      <p className="test-error mono">{error || (counts ? 'None recorded' : 'No run recorded')}</p>
    </section>
  )
}
