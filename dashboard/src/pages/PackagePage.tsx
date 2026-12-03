import { useEffect, useMemo, useState } from 'react'
import { useParams } from 'react-router-dom'
import { packageKey, packageShard, useData } from '../catalog'
import { SubPage } from './SubPage'
import { DiffView } from '../components/DiffView'
import { firstErrorLine, killerText } from '../components/killerText'
import type { RuleAppliedEvent, RunEvent } from '../types'
import './record.css'

type Counts = { passed?: number; failed?: number; errors?: number; collected?: number }
type Rule = { id: string; title: string; url?: string }
type Spell = { shortId: string; name: string; fixes: string; souls: number; ruleId: string; url?: string }
type PkgRecord = {
  name: string
  revive?: { version?: string; run_id?: string; reason?: string }
  rerun?: { version?: string; run_id?: string; reason?: string }
  checked?: { version?: string; has_tests?: string; reason?: string }
  era?: { version: string; release_date?: string; passed?: number; failed?: number; errors?: number; collected?: number }
  preFunnel?: { version?: string; run_id?: string; reason?: string }
  killer?: string
  refusal?: string
  runTier?: string
  /** Integrity claim the import proved (revive/rerun reason OR a run verdict), if any. */
  integrityClaim?: string
  firstError?: string
  before?: Counts
  after?: Counts
  eventRuns?: string[]
  diffRuns?: string[]
  ruleChips: Rule[]
}

/** The exact integrity claim the run records make for the Modernizing Quill — all 78 records match it verbatim. */
const VERIFIER_CLAIM =
  'a verifier re-applied the same transforms to the pristine tests and got byte-identical files with the same test and assertion counts'

const format = new Intl.NumberFormat()

/** Plain names for the engine's tier ids. */
const TIER_LABEL: Record<string, string> = {
  revived: 'revived',
  'revived (tests modernized)': 'revived with tests modernized',
  'restored to era': 'restored to how it ran in its era',
  'alive (matches era)': 'matches its era',
}

/** The imported refusal text, reworded to the site's copy rules. */
const plain = (text: string) => text.replace(/\bcould not pro[v]e\b/, 'could not show')

function recordReason(pkg: PkgRecord) {
  return pkg.revive?.reason ?? pkg.rerun?.reason ?? pkg.preFunnel?.reason
}

function Record({ pkg, name, spellsFor }: {
  pkg?: PkgRecord
  name: string
  spellsFor: (id: string) => Spell | undefined
}) {
  const tier = pkg?.runTier
  const restored = tier === 'restored to era'
  const revived = Boolean(tier?.startsWith('revived'))
  const version = pkg?.revive?.version ?? pkg?.checked?.version ?? pkg?.preFunnel?.version
  const before = pkg?.before?.passed
  const after = pkg?.after?.passed
  const reason = pkg ? recordReason(pkg) : undefined
  const claim = pkg?.integrityClaim ?? reason
  const refusal = revived || restored || !pkg?.refusal ? undefined : plain(pkg.refusal)
  const error = revived || restored ? undefined : firstErrorLine(pkg?.firstError)
  // A refusal already says why; and a modernized record must not repeat "we never rewrite tests".
  const killedBy = pkg?.killer === 'unknown' || refusal || tier === 'revived (tests modernized)' ? undefined : killerText(pkg?.killer)
  const era = pkg?.era
  return (
    <article className="record">
      <div className="record-stone">
        <h1>{pkg?.name ?? name}</h1>
        {version && <p className="record-version mono">v{version}</p>}
        {tier && (
          <p className="record-tier" data-life={revived || restored}>{TIER_LABEL[tier] ?? tier.replaceAll('_', ' ')}</p>
        )}
        {before !== undefined && after !== undefined && (
          <>
            <p className="record-tally">{format.format(before)} → {format.format(after)}</p>
            <p>tests passing on Python 3.13</p>
          </>
        )}
        {restored && era?.passed !== undefined && after !== undefined && (
          <dl className="record-versus">
            <div><dt>In its era, Python 3.8</dt><dd><b>{format.format(era.passed)}</b> tests passing</dd></div>
            <div><dt>Restored, Python 3.13</dt><dd><b>{format.format(after)}</b> tests passing</dd></div>
          </dl>
        )}
        {revived && <p className="record-claim">Its own tests pass again.</p>}
        {claim?.includes('checksum-verified unchanged') && <p className="record-claim">test files checksum-verified unchanged</p>}
        {claim?.includes(VERIFIER_CLAIM) && <p className="record-claim">{VERIFIER_CLAIM}</p>}
        {killedBy && <p><span className="record-label">What broke</span><span className="cause-text">{killedBy}</span></p>}
        {pkg && pkg.ruleChips.length > 0 && (
          <div>
            <span className="record-label">{revived || restored ? 'Rule applied' : 'Rule tried'}</span>
            <ul className="record-rules">
              {pkg.ruleChips.map((chip) => {
                const label = spellsFor(chip.id)?.name ?? chip.title
                return <li key={chip.id}>{chip.url ? <a className="tap" href={chip.url}>{label}: read the spec</a> : label}</li>
              })}
            </ul>
          </div>
        )}
        {(refusal || error) && (
          <div className="record-refusal">
            <span className="record-label">Not saved</span>
            {refusal && <p className="cause-text">{refusal}</p>}
            {error && <p className="mono">{error}</p>}
          </div>
        )}
        {tier === 'already_works' && reason && <p>{reason}</p>}
      </div>
    </article>
  )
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
  const result = useData<Record<string, PkgRecord>>(`packages/${packageShard(key)}.json`)
  const pkg = result?.data && Object.hasOwn(result.data, key) ? result.data[key] : undefined
  const spells = useData<Spell[]>('spells.json')
  const final = pkg?.rerun ?? pkg?.revive ?? pkg?.preFunnel
  const run = final?.run_id
  const log = useRunText(run && pkg?.eventRuns?.includes(run) ? `${run}/events.jsonl` : null)
  const diffLog = useRunText(run && pkg?.diffRuns?.includes(run) ? `${run}/modernize.diff` : null)
  const events = useMemo(() => parseEvents(log?.text), [log?.text])
  const diffs: RuleAppliedEvent[] = (events ?? [])
    .filter((event): event is RuleAppliedEvent => event.type === 'rule_applied' && Boolean(event.diff?.trim()))
  const spellsFor = (chipId: string) => (spells?.data ?? []).find((spell) => spell.ruleId === chipId)
  return (
    <SubPage grainId="pg-pkg" className="pkg-page">
      <Record pkg={pkg} name={name} spellsFor={spellsFor} />
      {!result && <p role="status">Loading package runs…</p>}
      {result?.error && <p role="alert">Coroner could not load the package record. {result.error}</p>}
      {result?.data && !pkg && <p>No package record found.</p>}
      {(diffs.length > 0 || diffLog?.text) && (
        <section className="sub-section stone-panel amendments">
          <h2>The amendment</h2>
          {diffs.map((event) => (
            <details key={event.seq}>
              <summary>{spellsFor(event.rule_id)?.name ?? event.title}</summary>
              <DiffView diff={event.diff} />
            </details>
          ))}
          {diffLog?.text && (
            <details>
              <summary>The Modernizing Quill</summary>
              <DiffView diff={diffLog.text} />
            </details>
          )}
        </section>
      )}
      {Boolean(pkg?.eventRuns?.length) && (
        <details className="sub-section stone-panel coroners-notes">
          <summary>Coroner&rsquo;s notes</summary>
          <ul>{pkg!.eventRuns!.map((id) => <li key={id}><a className="tap" href={`/data/runs/${id}/events.jsonl`}>{id}</a></li>)}</ul>
        </details>
      )}
    </SubPage>
  )
}

function parseEvents(text?: string): RunEvent[] | null {
  if (!text) return null
  try {
    return text.split(/\r?\n/).filter(Boolean).map((line) => JSON.parse(line) as RunEvent)
  } catch {
    return null
  }
}
