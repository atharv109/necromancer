import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { loadPackages, loadVerdicts } from '../data'
import type { PackageInfo, VerdictEvent } from '../types'
import { Tombstone } from '../components/Tombstone'
import { Padlock } from '../components/Glyphs'

/**
 * Gravestones grouped by outcome. Group membership: package status comes
 * from packages.json, joined with the latest verdict event when a run
 * exists; `revived` + verdict tests_modernized lands in its own group, as
 * does a c001 behavior_matched verdict (`revived_bm`);
 * already_works is shown as ALIVE (not a tombstone); category no_tests is
 * collapsed by default. ~212 stones, all static — no per-node animation.
 */

type GroupKey =
  | 'revived_bm' | 'revived_tm' | 'revived' | 'restored' | 'alive_era' | 'alive_bv'
  | 'alive_nr' | 'partial' | 'failed' | 'blocked'
  | 'alive' | 'no_tests' | 'reviving' | 'dead'

const GROUPS: { key: GroupKey; word: string }[] = [
  { key: 'revived_bm', word: 'revived (behavior-matched)' },
  { key: 'revived_tm', word: 'revived (tests modernized)' },
  { key: 'revived', word: 'revived' },
  { key: 'restored', word: 'restored to era' },
  { key: 'alive_era', word: 'alive (matches era)' },
  { key: 'alive_bv', word: 'alive (behavior-verified)' },
  { key: 'alive_nr', word: 'alive (no rule applied)' },
  { key: 'partial', word: 'partial' },
  { key: 'failed', word: 'failed' },
  { key: 'blocked', word: 'blocked' },
  { key: 'alive', word: 'already works' },
  { key: 'reviving', word: 'reviving' },
  { key: 'dead', word: 'dead' },
]

const TIER_GROUP: Record<string, GroupKey> = {
  'revived (behavior-matched)': 'revived_bm', 'revived (tests modernized)': 'revived_tm',
  revived: 'revived', 'restored to era': 'restored', 'alive (matches era)': 'alive_era',
  'alive (behavior-verified)': 'alive_bv', 'alive (no rule applied)': 'alive_nr',
  already_works: 'alive', partial: 'partial', failed: 'failed', blocked: 'blocked',
}

function groupOf(pkg: PackageInfo, v: VerdictEvent | null): GroupKey {
  // a no-tests package stays collapsed unless behavior-match judged it
  if (pkg.category === 'no_tests' && v?.behavior_calls_kept === undefined) return 'no_tests'
  if (v?.tier && TIER_GROUP[v.tier]) return TIER_GROUP[v.tier] // engine/tiers.py
  const status = v?.status ?? pkg.status
  if (status === 'revived') return v?.tests_modernized ? 'revived_tm' : 'revived'
  if (status === 'already_works') return 'alive'
  if (status === 'partial' || status === 'failed' || status === 'blocked') return status
  if (status === 'reviving') return 'reviving'
  return 'dead'
}

export function Graveyard() {
  const [pkgs, setPkgs] = useState<PackageInfo[] | null>(null)
  const [verdicts, setVerdicts] = useState<(VerdictEvent | null)[] | null>(null)
  const [err, setErr] = useState<string | null>(null)

  useEffect(() => {
    let live = true
    loadPackages()
      .then((p) => {
        if (live) setPkgs(p)
        return loadVerdicts(p)
      })
      .then((v) => {
        if (live) setVerdicts(v)
      })
      .catch((e: unknown) => {
        if (live) setErr(e instanceof Error ? e.message : String(e))
      })
    return () => {
      live = false
    }
  }, [])

  useEffect(() => {
    document.title = 'Necromancer — the graveyard of Python packages'
  }, [])

  if (err !== null) {
    return (
      <div className="stage graveyard gv-error">
        <h1 className="gv-title">the ledger is torn</h1>
        <p className="gv-sub">could not load packages.json: {err}</p>
      </div>
    )
  }
  if (pkgs === null || verdicts === null) {
    return (
      <div className="stage graveyard gv-loading">
        <h1 className="gv-title">consulting the ledger…</h1>
      </div>
    )
  }

  // group the stones
  const groups = new Map<GroupKey, PackageInfo[]>()
  pkgs.forEach((p, i) => {
    const key = groupOf(p, verdicts[i])
    const list = groups.get(key)
    if (list === undefined) groups.set(key, [p])
    else list.push(p)
  })
  const byCount = (key: GroupKey): PackageInfo[] =>
    (groups.get(key) ?? []).slice().sort((a, b) => a.name.localeCompare(b.name))

  return (
    <div className="stage graveyard">
      <div className="moon" aria-hidden="true" />
      <div className="hill" aria-hidden="true" />
      <header className="gv-header">
        <p className="gv-eyebrow">{EYEBROW}</p>
        <h1 className="gv-title">Necromancer</h1>
        <p className="gv-sub">{`${
          pkgs.length
        } abandoned PyPI packages lie on this hill, tested on Python 3.13. Every stone links to its ledger.`}</p>
        <p className="gv-nav">
          <Link className="back-link" to="/score">→ the scoreboard</Link>
        </p>
      </header>
      <div className="gv-groups">
        {GROUPS.map((g) => {
          const items = byCount(g.key)
          if (items.length === 0) return null
          const alive = g.key === 'alive'
          return (
            <section className="gv-group" key={g.key} data-group={g.key}>
              <h2 className="gv-group-head">
                <span className={`legend-dot st-${g.key}`} aria-hidden="true" />
                {alive ? 'ALIVE' : g.word}
                <span className="gv-count mono">{items.length}</span>
              </h2>
              {alive ? (
                <div className="stones stones-alive">
                  {items.map((p) => (
                    <Link
                      className="alive-card"
                      key={p.name}
                      to={`/pkg/${p.name}`}
                      aria-label={`${p.name} ${p.version}, never died`}
                    >
                      <div className="alive-name">{p.name}</div>
                      <div className="alive-version mono">v{p.version}</div>
                      <div className="alive-plate">ALIVE</div>
                    </Link>
                  ))}
                </div>
              ) : (
                <div className="stones stones-compact">
                  {items.map((p) => (
                    <Tombstone key={p.name} pkg={p} />
                  ))}
                </div>
              )}
            </section>
          )
        })}
        {byCount('no_tests').length > 0 ? (
          <section className="gv-group" data-group="no_tests">
            <h2 className="gv-group-head">
              <span className="legend-dot st-no_tests" aria-hidden="true" />
              no tests
              <span className="gv-count mono">{byCount('no_tests').length}</span>
            </h2>
            <details className="no-tests-details">
              <summary className="gv-sub">collapsed — the packages shipped no test suite</summary>
              <p className="gv-sub no-tests-list mono">
                {byCount('no_tests')
                  .map((p) => p.name)
                  .join(', ')}
              </p>
            </details>
          </section>
        ) : null}
      </div>
      <footer className="legend" aria-label="status legend">
        {LEGEND.map((item) => (
          <span key={item.status} className={`legend-item st-${item.status}`}>
            {item.lock ? <Padlock className="legend-lock" /> : null}
            <span className="legend-dot" aria-hidden="true" />
            <span className="legend-word">{item.word}</span>
          </span>
        ))}
      </footer>
    </div>
  )
}

const EYEBROW = 'Kiroween 2026 · python 3.13 revival engine — real runs'

interface LegendEntry {
  word: string
  status: GroupKey
  lock?: true
}

const LEGEND: LegendEntry[] = [
  { word: 'revived', status: 'revived' },
  { word: 'failed (cracked)', status: 'failed' },
  { word: 'blocked (padlocked)', status: 'blocked', lock: true },
  { word: 'never died (alive)', status: 'alive' },
]
