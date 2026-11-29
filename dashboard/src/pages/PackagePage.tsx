import { useEffect, useMemo, useState } from 'react'
import { useParams, useSearchParams } from 'react-router-dom'
import { packageKey, packageShard, useData } from '../catalog'
import { DiffView } from '../components/DiffView'
import { revealedSlice, useReplay } from '../replay'
import type { RunEvent } from '../types'

type Counts = { passed?: number; failed?: number; errors?: number; collected?: number; first_error?: string }
type Run = {
  version?: string; run_id?: string; status?: string; error?: string; reason?: string
  baseline?: Counts; after?: Counts; rules?: string[]
}
type RecordData = {
  name: string
  checked?: Run & { has_tests?: string }
  era?: Run & Counts & { worked?: boolean }
  revive?: Run
  rerun?: Run
  behavior?: Run & { candidate?: boolean }
  behaviorRevive?: Run
  runTier?: string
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
  const specs = useData<{ ruleLinks: Record<string, string> }>('kiro.json')
  const pkg = result?.data && Object.hasOwn(result.data, key) ? result.data[key] : undefined
  return (
    <main className="ledger">
      <h1 className="ledger-title">{pkg?.name ?? name}</h1>
      {!result && <p role="status">Loading package runs…</p>}
      {result?.error && <p role="alert">Could not load the package record. {result.error}</p>}
      {result?.data && !pkg && <p>No package record found.</p>}
      {pkg && <PackageRuns key={key} pkg={pkg} rules={specs?.data?.ruleLinks ?? {}} />}
    </main>
  )
}

function PackageRuns({ pkg, rules }: { pkg: RecordData; rules: Record<string, string> }) {
  const [params] = useSearchParams()
  const final = pkg.rerun ?? pkg.revive
  const finalRun = final?.run_id ?? pkg.behaviorRevive?.run_id
  const requestedRun = params.get('replay')
  const replaying = !!requestedRun && pkg.eventRuns.includes(requestedRun) &&
    !window.matchMedia('(prefers-reduced-motion: reduce)').matches
  const run = replaying ? requestedRun : finalRun
  const beforeRun = pkg.revive?.run_id
  const activeLog = useRunText(run && pkg.eventRuns.includes(run) ? `${run}/events.jsonl` : null)
  const beforeLog = useRunText(beforeRun && beforeRun !== run && pkg.eventRuns.includes(beforeRun)
    ? `${beforeRun}/events.jsonl` : null)
  const diffLog = useRunText(run && pkg.diffRuns.includes(run) ? `${run}/modernize.diff` : null)
  const events = useMemoEvents(activeLog?.text)
  const beforeEvents = useMemoEvents(beforeLog?.text) ?? (beforeRun === run ? events : null)
  const replay = useReplay(replaying ? events : null, params.get('speed') === '2' ? 2 : 1)
  const visible = replaying ? revealedSlice(events ?? [], replay.revealed) : events ?? []
  const firstBaseline = beforeEvents?.slice().reverse().find((event) => event.type === 'baseline')
  const finalTest = events?.slice().reverse().find((event) => event.type === 'tests_run')
  const recordedError = firstBaseline?.first_error ?? (pkg.revive?.baseline?.passed === 0 ? pkg.revive?.error : undefined)
  const ruleEvents = visible.filter((event) => event.type === 'rule_applied')
  const ids = [...new Set(replaying ? ruleEvents.map((event) => event.rule_id)
    : [...(final?.rules ?? pkg.behaviorRevive?.rules ?? []), ...ruleEvents.map((event) => event.rule_id)])]
  const diffs = ruleEvents.filter((event) => event.diff?.trim())
  const after = final?.after && { ...final.after, collected: final.after.collected ?? (run === finalRun ? finalTest?.collected : undefined) }
  return (
    <>
      <p className="package-meta">{[
        pkg.era?.version ?? pkg.revive?.version ?? pkg.checked?.version ?? pkg.behavior?.version,
        pkg.runTier?.replaceAll('_', ' '),
        pkg.checked?.has_tests && `test discovery: ${pkg.checked.has_tests}`,
      ].filter(Boolean).join(' · ')}</p>
      <div className="test-columns">
        <TestColumn title="3.8 era run" counts={pkg.era} error={pkg.era?.first_error} />
        <TestColumn title="3.13 before" counts={pkg.revive?.baseline} error={recordedError} />
        <TestColumn title="3.13 after" counts={after} error={final?.after?.first_error ?? final?.error} />
      </div>
      {pkg.behavior && (
        <section>
          <h2>Behavior matching</h2>
          <p>{pkg.behaviorRevive?.reason ?? (pkg.behavior.candidate ? 'Behavior-match candidate' : 'Behavior check recorded')}</p>
        </section>
      )}
      <section>
        <h2>Recorded changes</h2>
        {run && pkg.eventRuns.includes(run) && <p><a href={`/data/runs/${run}/events.jsonl`}>Run events</a> · {run}</p>}
        {pkg.eventRuns.length > 0 && <ul>{pkg.eventRuns.map((id) => (
          <li key={id}><a href={`/data/runs/${id}/events.jsonl`}>{id}</a>{' · '}
            <a href={`?replay=${encodeURIComponent(id)}`}>Replay recorded changes</a>
          </li>
        ))}</ul>}
        {replaying && <p role="status">{replay.done ? 'Replay complete' : 'Replaying recorded changes…'}</p>}
        {ids.length > 0 && <p className="file-links">{ids.map((id) => rules[id]
          ? <a className="chip" key={id} href={rules[id]}>{id}</a>
          : <span className="chip" key={id}>{id}</span>)}</p>}
        {activeLog?.error || diffLog?.error ? <p role="alert">Could not load all recorded changes.</p> : null}
        {diffs.map((event) => <details key={event.seq} open={diffs.length === 1}>
          <summary>{event.title}</summary>
          <DiffView diff={event.diff} />
        </details>)}
        {diffLog?.text && (!replaying || replay.done) && <details><summary>Test modernizer diff</summary><DiffView diff={diffLog.text} /></details>}
        {!diffs.length && !diffLog?.text && <p>no recorded diff for this run</p>}
      </section>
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
      <p className="test-error mono">{error || 'None recorded'}</p>
    </section>
  )
}
