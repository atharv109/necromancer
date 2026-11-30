import { useEffect, useMemo, useState } from 'react'
import { useParams } from 'react-router-dom'
import { packageKey, packageShard, useData } from '../catalog'
import { DiffView } from '../components/DiffView'
import { DeathCertificate } from '../components/DeathCertificate'
import { ResurrectionRecord } from '../components/ResurrectionRecord'
import { firstErrorLine, killerText } from '../components/killerText'
import type { RuleAppliedEvent, RunEvent } from '../types'

type Counts = { passed?: number; failed?: number; errors?: number; collected?: number }
type Rule = { id: string; title: string; url?: string }
type Spell = { shortId: string; name: string; fixes: string; souls: number; ruleId: string; url?: string }
type PkgRecord = {
  name: string
  revive?: { version?: string; run_id?: string; reason?: string }
  rerun?: { version?: string; run_id?: string; reason?: string }
  checked?: { version?: string }
  era?: { version: string; release_date?: string; passed?: number; failed?: number; errors?: number; collected?: number }
  preFunnel?: { version?: string; run_id?: string }
  killer?: string
  refusal?: string
  runTier?: string
  firstError?: string
  before?: Counts
  after?: Counts
  eventRuns: string[]
  diffRuns: string[]
  ruleChips: Rule[]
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
  const causes = useData<{ killers: { killer: string; release: string | null }[] }>('causes.json')
  const final = pkg?.rerun ?? pkg?.revive ?? pkg?.preFunnel
  const run = final?.run_id
  const log = useRunText(run && pkg?.eventRuns.includes(run) ? `${run}/events.jsonl` : null)
  const diffLog = useRunText(run && pkg?.diffRuns.includes(run) ? `${run}/modernize.diff` : null)
  const events = useMemo(() => parseEvents(log?.text), [log?.text])
  const diffs: RuleAppliedEvent[] = (events ?? [])
    .filter((event): event is RuleAppliedEvent => event.type === 'rule_applied' && Boolean(event.diff?.trim()))
  const spellsFor = (chipId: string) => (spells?.data ?? []).find((spell) => spell.ruleId === chipId)
  const release = (pkg?.killer && causes?.data?.killers.find((row) => row.killer === pkg.killer)?.release) ?? null
  return (
    <main className="ledger" id="content">
      <h1 className="ledger-title">{pkg?.name ?? name}</h1>
      {!result && <p role="status">Loading package runs…</p>}
      {result?.error && <p role="alert">Coroner could not load the package record. {result.error}</p>}
      {result?.data && !pkg && <p>No package record found.</p>}
      {pkg && (
        <CertificateBlock pkg={pkg} spellsFor={spellsFor} release={release} diffLog={diffLog?.text} diffs={diffs} />
      )}
    </main>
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

function CertificateBlock({ pkg, spellsFor, release, diffLog, diffs }: {
  pkg: PkgRecord
  spellsFor: (id: string) => Spell | undefined
  release: string | null
  diffLog?: string
  diffs: RuleAppliedEvent[]
}) {
  const saved = Boolean(pkg.runTier && (pkg.runTier.startsWith('revived') || pkg.runTier === 'restored to era'))
  const era = pkg.era
  const mainSpell = pkg.ruleChips.map((chip) => spellsFor(chip.id)).find(Boolean)
  const eraCounts = era ? { passed: era.passed, failed: era.failed, errors: era.errors, collected: era.collected } : undefined
  const plainError = firstErrorLine(pkg.firstError)
  const killedBy = killerText(pkg.killer)
  const amendments = (
    <div className="amendments">
      {pkg.ruleChips.map((chip, index) => {
        const event = diffs[index]
        const spell = spellsFor(chip.id)
        return (
          <details key={chip.id} open={index === 0}>
            <summary>{spell?.name ?? chip.title} <span className="mono">({chip.id})</span></summary>
            {event?.diff ? <DiffView diff={event.diff} /> : <p>no recorded diff for this rule</p>}
          </details>
        )
      })}
      {diffLog ? (
        <details open={!pkg.ruleChips.length}>
          <summary>The Modernizing Quill <span className="mono">(t001)</span></summary>
          <DiffView diff={diffLog} />
        </details>
      ) : null}
      {!pkg.ruleChips.length && !diffLog && <p>no recorded amendment for this run</p>}
    </div>
  )
  return (
    <>
      <DeathCertificate
        name={pkg.name}
        version={pkg.revive?.version ?? pkg.checked?.version ?? pkg.preFunnel?.version}
        eraVersion={era?.version}
        eraYear={era?.release_date?.slice(0, 4)}
        eraCounts={eraCounts}
        killedBy={killedBy}
        release={release}
        runTier={pkg.runTier}
      />
      {saved
        ? (
          <ResurrectionRecord
            name={pkg.name}
            tier={pkg.runTier}
            spellName={mainSpell?.name}
            ruleId={mainSpell?.shortId}
            specUrl={mainSpell?.url ?? pkg.ruleChips[0]?.url}
            before={pkg.before?.passed}
            after={pkg.after?.passed}
            beforeTotal={pkg.after?.collected}
            diff={amendments}
          />
        )
        : (
          <div className="not-saved">
            <strong>NOT SAVED.</strong> {(pkg.refusal ?? 'no recorded refusal reason').toString()}
            {plainError && <p className="mono">{plainError}</p>}
          </div>
        )}
      <details className="coroners-notes">
        <summary>Coroner's notes</summary>
        <ul>{pkg.eventRuns.map((id) => <li key={id}><a href={`/data/runs/${id}/events.jsonl`}>{id}</a></li>)}</ul>
      </details>
    </>
  )
}
