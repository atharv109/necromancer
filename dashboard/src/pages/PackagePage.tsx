import { useEffect, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import { loadAuditedTiers, loadModernizeDiff, loadPackages, loadRunEvents, tierOf } from '../data'
import type {
  BaselineEvent,
  BehaviorCallEvent,
  ErrorFoundEvent,
  PackageInfo,
  RuleAppliedEvent,
  RunEvent,
  RunStartedEvent,
  TestsRunEvent,
  VerdictEvent,
} from '../types'
import { revealedSlice, useReplay } from '../replay'
import { Pane } from '../components/Pane'
import { DiffView } from '../components/DiffView'
import { Padlock } from '../components/Glyphs'

/** verdict modernize_transforms -> human names (contract t001 subset) */
const TRANSFORM_NAMES: Record<string, string> = {
  alias_rename: 'alias rename',
  two_to_three: '2to3',
  moved_import: 'moved import',
  open_mode: 'open() mode',
}

export function PackagePage() {
  const { name } = useParams()
  const [searchParams] = useSearchParams()
  const playbackId = searchParams.get('replay')
  const speedRaw = searchParams.get('speed')
  const speed = speedRaw === '2' ? 2 : 1

  const [pkgs, setPkgs] = useState<PackageInfo[] | null>(null)
  const [events, setEvents] = useState<RunEvent[] | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [selectedRule, setSelectedRule] = useState(-1)

  // load the package index once
  useEffect(() => {
    let live = true
    loadPackages()
      .then((p) => {
        if (live) setPkgs(p)
      })
      .catch((e: unknown) => {
        if (live) setErr(e instanceof Error ? e.message : String(e))
      })
    return () => {
      live = false
    }
  }, [])

  const pkg = pkgs?.find((p) => p.name === name) ?? null
  const runId = playbackId ?? pkg?.latest_run_id ?? null

  const [audited, setAudited] = useState<Record<string, string>>({})
  useEffect(() => {
    loadAuditedTiers().then(setAudited)
  }, [])

  // load the run for this page (replay id, or the package's latest run)
  useEffect(() => {
    if (pkgs === null || runId === null) {
      setEvents(null)
      return
    }
    let live = true
    setEvents(null)
    loadRunEvents(runId)
      .then((ev) => {
        if (live) setEvents(ev)
      })
      .catch((e: unknown) => {
        if (live) setErr(e instanceof Error ? e.message : String(e))
      })
    return () => {
      live = false
    }
  }, [pkgs, runId])

  const replaying = playbackId !== null
  const replay = useReplay(events, speed)
  const revealed = replaying ? revealedSlice(events ?? [], replay.revealed) : events ?? []

  // the test-modernizer diff the engine persists at runs/<run_id>/modernize.diff
  // (served by the vite runs-plugin; null = no recorded diff for this run)
  const [modDiff, setModDiff] = useState<string | null>(null)
  useEffect(() => {
    let live = true
    setModDiff(null)
    if (runId !== null) {
      loadModernizeDiff(runId)
        .then((d) => {
          if (live) setModDiff(d)
        })
        .catch(() => {
          /* no recorded diff — the pane degrades below */
        })
    }
    return () => {
      live = false
    }
  }, [runId])

  const rules = revealed.filter((e): e is RuleAppliedEvent => e.type === 'rule_applied')
  const errors = revealed.filter((e): e is ErrorFoundEvent => e.type === 'error_found')
  const tests = revealed.filter((e): e is TestsRunEvent => e.type === 'tests_run')
  const verdicts = revealed.filter((e): e is VerdictEvent => e.type === 'verdict')
  const behaviorCalls = revealed.filter((e): e is BehaviorCallEvent => e.type === 'behavior_call')
  const verdict = verdicts.at(-1) ?? null
  const runStarted = revealed.find((e): e is RunStartedEvent => e.type === 'run_started') ?? null
  const baseline = revealed.find(
    (e): e is BaselineEvent => e.type === 'baseline',
  ) ?? null

  // the run date the badges cite (from run_started ts; ISO-8601 UTC)
  const runDate = (runStarted?.ts ?? events?.[0]?.ts ?? '').slice(0, 10)
  // live sequential playback presents itself as the real run; once finished
  // (or the final-state ledger, replayed at 1x) it admits to being a replay
  const badge = replaying && !replay.done
    ? 'Real run'
    : `Replay of real run, ${runDate || 'date unknown'}, ${replaying ? speed : 1}×`

  // during replay, auto-follow the newest revealed rule (user can pin a chip manually)
  useEffect(() => {
    setSelectedRule(-1)
  }, [rules.length])

  const ruleIdx = selectedRule === -1 ? rules.length - 1 : Math.min(selectedRule, rules.length - 1)
  const rule = ruleIdx >= 0 ? rules[ruleIdx] : null

  // the error the necromancer found *before* this rule, and the tests that
  // ran right after it
  const ruleError = rule
    ? errors.filter((e) => e.seq < rule.seq).at(-1) ?? null
    : errors.at(-1) ?? null
  const ruleTests = rule
    ? (tests.find((e) => e.seq > rule.seq) ?? null)
    : (tests.at(-1) ?? null)

  // document title + replay-state attribute for the screenshot harness
  useEffect(() => {
    document.title = `Necromancer — ${name ?? 'package'} (real run)`
  }, [name])

  const behaviorShown = behaviorCalls.length > 0 || verdict?.behavior_calls_kept !== undefined

  const replayState = replaying
    ? (replay.done ? 'complete' : 'playing')
    : 'final'

  if (err !== null) {
    return (
      <div className="stage" data-replay-state="error">
        <h1 className="gv-title">the ledger is torn</h1>
        <p className="gv-sub">{err}</p>
        <Link className="back-link" to="/">back to the graveyard</Link>
      </div>
    )
  }

  if (pkgs === null) {
    return <div className="stage gv-loading">consulting the ledger…</div>
  }

  if (pkg == null) {
    return (
      <div className="stage" data-replay-state="final">
        <h1 className="gv-title">no such stone</h1>
        <p className="gv-sub">no package named “{name ?? ''}” in packages.json</p>
        <Link className="back-link" to="/">← back to the graveyard</Link>
      </div>
    )
  }

  if (runId === null) {
    return (
      <div className="stage" data-replay-state="final">
        <div className="moon" aria-hidden="true" />
        <div className="empty-stone">
          <div className="stone st-dead">
            <div className="stone-name">{pkg.name}</div>
            <div className="stone-version">v{pkg.version}</div>
            <div className="stone-plate">NO RITUAL YET</div>
          </div>
        </div>
        <h1 className="gv-title">no ritual has been recorded for {pkg.name}</h1>
        <p className="gv-sub">still dead · still on the hill</p>
        <Link className="back-link" to="/">← back to the graveyard</Link>
      </div>
    )
  }

  const totalMs = events === null || events.length === 0
    ? 0
    : Math.max(Date.parse(events[events.length - 1].ts) - Date.parse(events[0].ts), 0)
  const pct = totalMs > 0 ? Math.min(100, (replay.elapsedMs / totalMs) * 100) : 0

  return (
    <div className="stage pkg" data-replay-state={replayState}>
      <div className="moon pkg-moon" aria-hidden="true" />
      <div className="fog fog-b" aria-hidden="true" />

      <header className="topbar">
        <Link className="back-link" to="/">← graveyard</Link>
        <div className="pkg-id">
          <h1 className="pkg-name">{pkg.name}</h1>
          <div className="pkg-tags">
            <span className="chip">v{pkg.version}</span>
            <span className="chip">{pkg.category}</span>
            <span className={`chip st-${pkg.status}`}>{pkg.status}</span>
            {replaying ? <span className="chip st-lit">replay</span> : null}
          </div>
        </div>
        <div className="run-meta mono">
          {runStarted !== null ? (
            <>run {runId} · python {runStarted.python} · started {runStarted.ts} (UTC)</>
          ) : null}
        </div>
      </header>

      <div className="strip">
        <span className="chip honesty">{badge}</span>
        {replaying ? (
          <>
            <span className="chip mono">
              {fmtClock(replay.elapsedMs)} / {fmtClock(totalMs)}
            </span>
            <div
              className="progress"
              role="progressbar"
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={Math.round(pct)}
              aria-label="replay progress"
            >
              <div className="progress-ember" style={{ width: `${pct}%` }} />
            </div>
          </>
        ) : (
          <span className="chip mono">{verdict !== null ? 'final state' : 'ledger'}</span>
        )}
      </div>

      {verdict !== null ? (
        <section className={`ribbon st-${verdict.status} rise`} key={`v-${verdict.seq}`}>
          {verdict.status === 'blocked' ? <Padlock className="ribbon-lock" /> : null}
          <span className="ribbon-status">
            {verdict.tier ?? (runId ? audited[runId] : undefined) ?? tierOf(verdict, revealed)}
          </span>
          <p className="ribbon-reason">{verdict.reason}</p>
          <span className="ribbon-counts mono">
            P {verdict.before.passed}→{verdict.after.passed} · F {verdict.before.failed}→
            {verdict.after.failed} · E {verdict.before.errors}→{verdict.after.errors}
          </span>
        </section>
      ) : replaying && !replay.done ? (
        <section className="ribbon st-none">
          <span className="ribbon-status">the necromancer works…</span>
        </section>
      ) : null}

      <nav className="chips-row" aria-label="applied migration rules">
        {rules.length === 0 ? (
          <span className="chip dim">
            {replaying ? 'no rules revealed yet' : 'no rules applied'}
          </span>
        ) : (
          rules.map((r, i) => (
            <button
              key={r.rule_id}
              type="button"
              className={`chip rule-chip ${i === ruleIdx ? 'active' : ''}`}
              onClick={() => setSelectedRule(i)}
            >
              <span className="mono rule-id">{r.rule_id}</span>
              <span className="rule-title-chip">{r.title}</span>
            </button>
          ))
        )}
      </nav>

      <div
        className={`panes${verdict?.tests_modernized || behaviorShown ? ' panes-five' : ''}`}
      >
        <Pane numeral="I" title="Error found" className="pane-error">
          <div className="rise" key={`e-${ruleError?.seq ?? 'q'}`}>
            {ruleError !== null ? (
              <>
                <span className={`chip kind-${ruleError.kind}`}>{ruleError.kind}</span>
                <p className="pane-msg">{ruleError.message}</p>
                <p className="pane-loc mono">
                  {ruleError.file}:{ruleError.line}
                </p>
              </>
            ) : baseline !== null ? (
              <p className="pane-msg dim-msg">
                baseline: {baseline.first_error}
              </p>
            ) : (
              <Quiet />
            )}
          </div>
        </Pane>

        <Pane numeral="II" title="Rule applied" className="pane-rule">
          <div className="rise" key={`r-${rule?.seq ?? 'q'}`}>
            {rule !== null ? (
              <>
                <h3 className="rule-heading">{rule.title}</h3>
                <p className="pane-loc mono">{rule.spec_path}</p>
                <p className="pane-files">
                  files touched: <span className="mono">{rule.files.join(', ')}</span>
                </p>
              </>
            ) : (
              <Quiet>{replaying ? 'awaiting the first rule…' : 'no rules applied'}</Quiet>
            )}
          </div>
        </Pane>

        <Pane numeral="III" title="Code diff" className="pane-diff">
          <div className="rise" key={`d-${rule?.seq ?? 'q'}`}>
            {rule !== null ? (
              <DiffView diff={rule.diff} />
            ) : (
              <Quiet>{replaying ? 'no stone carved yet…' : 'no diff in this ledger'}</Quiet>
            )}
          </div>
        </Pane>

        <Pane numeral="IV" title="Test output" className="pane-tests">
          <div className="rise" key={`t-${ruleTests?.seq ?? 'q'}`}>
            {ruleTests !== null ? (
              <>
                <div className="counter-row">
                  <div className="counter c-pass">
                    <span className="count-num">{ruleTests.passed}</span>
                    <span className="count-label">passed</span>
                  </div>
                  <div className="counter c-fail">
                    <span className="count-num">{ruleTests.failed + ruleTests.errors}</span>
                    <span className="count-label">failed + errors</span>
                  </div>
                </div>
                <p className="pane-loc mono">
                  collected {ruleTests.collected} · {ruleTests.duration_s}s · attempt{' '}
                  {tests.findIndex(
                    (t) => t.seq === ruleTests.seq,
                  ) + 1}/
                  { tests.length }
                </p>
                <pre className="tail" aria-label="pytest output tail">{ruleTests.output_tail.join('\n')}</pre>
              </>
            ) : (
              <Quiet>{replaying ? 'the tests have not run yet…' : 'no test output in this ledger'}</Quiet>
            )}
          </div>
        </Pane>

        {verdict?.tests_modernized ? (
          <Pane numeral="V" title="Tests modernized" className="pane-modernize">
            <div className="rise" key={`m-${verdict.seq}`}>
              <span className="chip verified">byte-identical re-application: pass</span>
              <p className="pane-loc">
                transforms used:{' '}
                <span className="mono">
                  {(verdict.modernize_transforms ?? [])
                    .map((t) => TRANSFORM_NAMES[t] ?? t)
                    .join(', ') || 'none recorded'}
                </span>
              </p>
              {modDiff !== null ? (
                <div className="modernize-diff">
                  <DiffView diff={modDiff} />
                </div>
              ) : (
                <Quiet>no recorded diff for this run</Quiet>
              )}
            </div>
          </Pane>
        ) : null}

        {behaviorShown ? (
          <Pane numeral="V" title="Behavior matched" className="pane-behavior">
            <BehaviorPane calls={behaviorCalls} verdict={verdict} />
          </Pane>
        ) : null}
      </div>
    </div>
  )
}

/** How many recorded calls pane V lists; mismatches are listed first. */
const BEHAVIOR_SHOWN = 8

function BehaviorPane({ calls, verdict }: { calls: BehaviorCallEvent[]; verdict: VerdictEvent | null }) {
  const shown = [...calls.filter((c) => !c.matched), ...calls.filter((c) => c.matched)]
    .slice(0, BEHAVIOR_SHOWN)
  const fm = verdict?.behavior_first_mismatch
  return (
    <div className="rise">
      {verdict?.behavior_calls_kept !== undefined ? (
        <p className="pane-loc">
          no tests shipped · calls recorded twice on python 3.8, replayed on 3.13:{' '}
          <span className="mono">
            {verdict.behavior_calls_matched}/{verdict.behavior_calls_kept} matched ·{' '}
            {verdict.behavior_calls_dropped} dropped as nondeterministic
          </span>
        </p>
      ) : null}
      {shown.length > 0 ? (
        <table className="bm-table">
          <thead>
            <tr>
              <th className="bm-idx" scope="col">#</th>
              <th scope="col">call</th>
              <th scope="col">recorded (3.8)</th>
              <th scope="col">replayed (3.13)</th>
              <th className="bm-ok" scope="col">match</th>
            </tr>
          </thead>
          <tbody>
            {shown.map((c) => (
              <tr key={c.index}>
                <td className="bm-idx mono">{c.index}</td>
                <td className="mono">{c.call}</td>
                <td className="mono">{c.recorded}</td>
                <td className="mono">{c.replayed}</td>
                <td className={c.matched ? 'bm-yes' : 'bm-no'}>{c.matched ? '✓ same' : '✗ differs'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : fm ? (
        <p className="pane-msg mono">
          first mismatch, call {fm.index}: {fm.call} → {fm.recorded} on 3.8, {fm.replayed} on 3.13
        </p>
      ) : (
        <Quiet>{verdict?.reason ?? 'no calls recorded'}</Quiet>
      )}
      {calls.length > shown.length ? (
        <p className="quiet">{calls.length - shown.length} more calls in events.jsonl</p>
      ) : null}
    </div>
  )
}

function fmtClock(ms: number): string {
  const s = Math.max(0, Math.floor(ms / 1000))
  const mm = String(Math.floor(s / 60)).padStart(2, '0')
  const ss = String(s % 60).padStart(2, '0')
  return `${mm}:${ss}`
}

function Quiet({ children }: { children?: string }) {
  return <p className="quiet">{children ?? 'the soil is quiet'}</p>
}





