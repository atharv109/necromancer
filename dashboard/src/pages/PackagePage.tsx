import { useEffect, useMemo, useState } from 'react'
import { useParams } from 'react-router-dom'
import { packageKey, packageShard, useData } from '../catalog'
import { WorldBackdrop } from '../components/WorldBackdrop'
import { DiffView } from '../components/DiffView'
import { DeathCertificate } from '../components/DeathCertificate'
import { ResurrectionRecord } from '../components/ResurrectionRecord'
import { WaxSeal } from '../components/WaxSeal'
import { SEAL_STORY, sealOf } from '../components/tiers'
import { firstErrorLine, killerText } from '../components/killerText'
import type { RuleAppliedEvent, RunEvent } from '../types'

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

const format = new Intl.NumberFormat()

/** Tiers whose verdict is a judged refusal; the NOT SAVED note only appears for these. */
const NOT_SAVED_TIERS = new Set(['failed', 'blocked', 'partial', 'version_mismatch', 'engine_abort', 'alive (matches era)'])

/** The exact integrity claim the run records make for the Modernizing Quill — all 78 records match it verbatim. */
const VERIFIER_CLAIM =
  'a verifier re-applied the same transforms to the pristine tests and got byte-identical files with the same test and assertion counts'

function IntegrityLine({ reason }: { reason?: string }) {
  if (!reason) return null
  if (reason.includes('checksum-verified unchanged')) {
    return <p className="pkg-integrity">Test integrity: <strong>test files checksum-verified unchanged</strong>.</p>
  }
  if (reason.includes(VERIFIER_CLAIM)) {
    return <p className="pkg-integrity">Test integrity: {VERIFIER_CLAIM}.</p>
  }
  return null
}

/** The verdict leads the page: tier, what it means, and the before → after the record proves. */
export function VerdictHead({ pkg }: { pkg: PkgRecord }) {
  const tier = pkg.runTier
  const seal = sealOf(tier)
  const saved = Boolean(tier && (tier.startsWith('revived') || tier === 'restored to era'))
  const reason = pkg.revive?.reason ?? pkg.rerun?.reason ?? pkg.preFunnel?.reason
  const story = tier
    ? tier === 'already_works' && reason
      ? reason
      : SEAL_STORY[seal]
    : pkg.checked?.reason
  return (
    <section className="pkg-verdict grain" aria-label="Verdict">
      <WaxSeal kind={seal} label={tier ?? undefined} />
      <div className="pkg-verdict-copy">
        <p className="pkg-tier mono">{tier ?? 'no test run recorded'}</p>
        {story && <p className="pkg-story">{story}</p>}
        {saved && pkg.before?.passed !== undefined && pkg.after?.passed !== undefined && (
          <p className="pkg-result">
            <strong className="mono">{format.format(pkg.before.passed)} → {format.format(pkg.after.passed)}</strong>
            {' '}
            <span>
              tests pass on Python 3.13
              {pkg.after.collected !== undefined && <> of {format.format(pkg.after.collected)}</>}
              {pkg.after.failed !== undefined && pkg.after.failed > 0 && <>, {format.format(pkg.after.failed)} still fail</>}
              {pkg.after.errors !== undefined && pkg.after.errors > 0 && <>, {format.format(pkg.after.errors)} error out</>}
            </span>
          </p>
        )}
        <IntegrityLine reason={pkg.integrityClaim ?? reason} />
      </div>
    </section>
  )
}

/** The rule(s) applied, each linked to its .kiro spec where the record carries the url. */
function RulesApplied({ pkg, spellsFor }: { pkg: PkgRecord; spellsFor: (id: string) => Spell | undefined }) {
  if (!pkg.ruleChips.length) return null
  return (
    <section className="pkg-rules grain">
      <h2>The spell applied</h2>
      <ul>
        {pkg.ruleChips.map((chip) => {
          const spell = spellsFor(chip.id)
          return (
            <li key={chip.id}>
              <strong>{spell?.name ?? chip.title}</strong>{' '}
              <span className="mono">({chip.id})</span>
              {chip.url && <> — <a href={chip.url}>read the spell&rsquo;s spec</a></>}
            </li>
          )
        })}
      </ul>
    </section>
  )
}

function NotSaved({ pkg }: { pkg: PkgRecord }) {
  const reason = pkg.revive?.reason ?? pkg.rerun?.reason ?? pkg.preFunnel?.reason
  const text =
    pkg.refusal ??
    firstErrorLine(pkg.firstError) ??
    firstErrorLine(reason) ??
    'no recorded refusal reason'
  return (
    <div className="not-saved">
      <strong>NOT SAVED.</strong> {text}
      {pkg.refusal && pkg.firstError && <p className="mono">{firstErrorLine(pkg.firstError)}</p>}
    </div>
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
  const causes = useData<{ killers: { killer: string; release: string | null }[] }>('causes.json')
  const final = pkg?.rerun ?? pkg?.revive ?? pkg?.preFunnel
  const run = final?.run_id
  const log = useRunText(run && pkg?.eventRuns?.includes(run) ? `${run}/events.jsonl` : null)
  const diffLog = useRunText(run && pkg?.diffRuns?.includes(run) ? `${run}/modernize.diff` : null)
  const events = useMemo(() => parseEvents(log?.text), [log?.text])
  const diffs: RuleAppliedEvent[] = (events ?? [])
    .filter((event): event is RuleAppliedEvent => event.type === 'rule_applied' && Boolean(event.diff?.trim()))
  const spellsFor = (chipId: string) => (spells?.data ?? []).find((spell) => spell.ruleId === chipId)
  const release = (pkg?.killer && causes?.data?.killers.find((row) => row.killer === pkg.killer)?.release) ?? null
  return (
    <main className="ledger pkg-page" id="content">
      <WorldBackdrop grainId="pg-pkg" />
      <h1 className="ledger-title">
        {pkg?.name ?? name}
        {(pkg?.revive?.version ?? pkg?.checked?.version ?? pkg?.preFunnel?.version) &&
          <span className="pkg-version mono">v{pkg?.revive?.version ?? pkg?.checked?.version ?? pkg?.preFunnel?.version}</span>}
      </h1>
      {!result && <p role="status">Loading package runs…</p>}
      {result?.error && <p role="alert">Coroner could not load the package record. {result.error}</p>}
      {result?.data && !pkg && <p>No package record found.</p>}
      {pkg && (
        <PkgBody pkg={pkg} spellsFor={spellsFor} release={release} diffLog={diffLog?.text} diffs={diffs} />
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

function PkgBody({ pkg, spellsFor, release, diffLog, diffs }: {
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
  const killedBy = killerText(pkg.killer)
  // Only rules whose run actually recorded a diff get an amendment block; empty ones never render.
  const amendmentBlocks = pkg.ruleChips
    .map((chip, index) => ({ chip, event: diffs[index], spell: spellsFor(chip.id) }))
    .filter(({ event }) => Boolean(event?.diff))
  const amendments = amendmentBlocks.length || diffLog ? (
    <div className="amendments">
      {amendmentBlocks.map(({ chip, event, spell }) => (
        <details key={chip.id} open>
          <summary>{spell?.name ?? chip.title} <span className="mono">({chip.id})</span></summary>
          <DiffView diff={event!.diff!} />
        </details>
      ))}
      {diffLog ? (
        <details open={!amendmentBlocks.length}>
          <summary>The Modernizing Quill <span className="mono">(t001)</span></summary>
          <DiffView diff={diffLog} />
        </details>
      ) : null}
    </div>
  ) : null
  // The death certificate renders only when the record carries evidence of a death;
  // its own rows render present-only (no “not recorded” placeholders).
  const deathEvidence = Boolean(
    killedBy ||
    release ||
    era?.version ||
    (eraCounts && Object.values(eraCounts).some((v) => v !== undefined)),
  )
  return (
    <>
      <VerdictHead pkg={pkg} />
      <RulesApplied pkg={pkg} spellsFor={spellsFor} />
      {deathEvidence && (
        <DeathCertificate
          name={pkg.name}
          eraVersion={era?.version}
          eraYear={era?.release_date?.slice(0, 4)}
          eraCounts={eraCounts}
          killedBy={killedBy}
          release={release}
        />
      )}
      {saved ? (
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
      ) : (
        pkg.runTier && NOT_SAVED_TIERS.has(pkg.runTier) ? <NotSaved pkg={pkg} /> : null
      )}
      {Boolean(pkg.eventRuns?.length) && (
        <details className="coroners-notes">
          <summary>Coroner&rsquo;s notes</summary>
          <ul>{pkg.eventRuns!.map((id) => <li key={id}><a href={`/data/runs/${id}/events.jsonl`}>{id}</a></li>)}</ul>
        </details>
      )}
    </>
  )
}
