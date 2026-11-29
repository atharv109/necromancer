import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { loadCauses, loadPackages, loadVerdicts } from '../data'
import type { CauseSummary } from '../data'
import type { PackageInfo, VerdictEvent } from '../types'
import { Padlock } from '../components/Glyphs'

/**
 * /score — the tally. Headline with the total count of packages actually
 * tested, one bar per outcome group (same grouping as the graveyard,
 * including ALIVE counts for already_works), and a table of revived
 * packages showing tests before -> after, linking to each package ledger.
 */

interface Row {
  pkg: PackageInfo
  verdict: VerdictEvent | null
  group: string
}

const BAR_GROUPS: { key: string; word: string }[] = [
  { key: 'revived (behavior-matched)', word: 'revived (behavior-matched)' },
  { key: 'revived (tests modernized)', word: 'revived (tests modernized)' },
  { key: 'revived', word: 'revived' },
  { key: 'restored to era', word: 'restored to era' },
  { key: 'alive (matches era)', word: 'alive (matches era)' },
  { key: 'alive (behavior-verified)', word: 'alive (behavior-verified)' },
  { key: 'alive (no rule applied)', word: 'alive (no rule applied)' },
  { key: 'partial', word: 'partial' },
  { key: 'failed', word: 'failed' },
  { key: 'blocked', word: 'blocked' },
  { key: 'already_works', word: 'ALIVE (already works)' },
  { key: 'reviving', word: 'reviving' },
  { key: 'dead', word: 'dead (no ritual yet)' },
  { key: 'no_tests', word: 'no tests shipped' },
]

const BROUGHT_BACK = ['revived', 'revived (tests modernized)', 'revived (behavior-matched)',
  'restored to era']

function outcomeOf(pkg: PackageInfo, v: VerdictEvent | null): string {
  // a no-tests package stays in its group unless behavior-match judged it
  if (pkg.category === 'no_tests' && v?.behavior_calls_kept === undefined) return 'no_tests'
  if (v?.tier) return v.tier // engine/tiers.py (data.loadVerdicts fills it in)
  const status = v?.status ?? pkg.status
  if (status === 'revived') return v?.tests_modernized ? 'revived (tests modernized)' : 'revived'
  if (
    status === 'already_works' || status === 'partial' || status === 'failed' ||
    status === 'blocked' || status === 'reviving'
  ) return status
  return 'dead'
}

export function Scoreboard() {
  const [pkgs, setPkgs] = useState<PackageInfo[] | null>(null)
  const [verdicts, setVerdicts] = useState<(VerdictEvent | null)[] | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [causes, setCauses] = useState<Record<string, CauseSummary> | null>(null)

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
    loadCauses().then((c) => { if (live) setCauses(c) })
    return () => {
      live = false
    }
  }, [])

  useEffect(() => {
    document.title = 'Necromancer — scoreboard'
  }, [])

  if (err !== null) {
    return (
      <div className="stage scoreboard sc-error">
        <h1 className="gv-title">the ledger is torn</h1>
        <p className="gv-sub">could not load packages.json: {err}</p>
        <p className="gv-nav"><Link className="back-link" to="/">← back to the graveyard</Link></p>
      </div>
    )
  }
  if (pkgs === null || verdicts === null) {
    return (
      <div className="stage scoreboard sc-loading">
        <h1 className="gv-title">tallying the graveyard…</h1>
      </div>
    )
  }

  const rows: Row[] = pkgs.map((p, i) => ({
    pkg: p,
    verdict: verdicts[i],
    group: outcomeOf(p, verdicts[i]),
  }))
  const counts = new Map<string, number>()
  for (const r of rows) counts.set(r.group, (counts.get(r.group) ?? 0) + 1)
  const max = Math.max(...BAR_GROUPS.map((g) => counts.get(g.key) ?? 0), 1)

  // brought back only: an alive tier (no rule applied, or matched the era) is not
  const revived = rows
    .filter((r) => BROUGHT_BACK.includes(r.group))
    .sort((a, b) => (b.verdict?.after.passed ?? 0) - (a.verdict?.after.passed ?? 0))

  return (
    <div className="stage scoreboard">
      <div className="moon" aria-hidden="true" />
      <header className="sc-header">
        <p className="gv-eyebrow">Kiroween 2026 · python 3.13 revival engine — real runs</p>
        <h1 className="gv-title sc-headline">{`${pkgs.length} abandoned PyPI packages tested on Python 3.13`}</h1>
      </header>

      <div className="sc-bars">
        {BAR_GROUPS.map((g) => {
          const n = counts.get(g.key) ?? 0
          if (n === 0) return null
          return (
            <div className="sc-bar-row" key={g.key}>
              <span className="sc-bar-word">
                {g.key === 'blocked' ? <Padlock className="legend-lock" /> : null}
                {g.word}
              </span>
              <div className="sc-bar-track">
                <div
                  className={`sc-bar-fill o-${g.key.split(' ')[0]}`}
                  style={{ width: `${(n / max) * 100}%` }}
                />
              </div>
              <span className="sc-bar-count mono">{n}</span>
            </div>
          )
        })}
      </div>

      <section className="sc-revived">
        <h2 className="sc-table-head">revived packages — tests before → after</h2>
        <table className="sc-table">
          <thead>
            <tr>
              <th scope="col">package</th>
              <th scope="col">tests passed</th>
              <th scope="col">note</th>
            </tr>
          </thead>
          <tbody>
            {revived.map((r) => (
              <tr key={r.pkg.name}>
                <td>
                  <Link className="back-link" to={`/pkg/${r.pkg.name}`}>{r.pkg.name}</Link>
                </td>
                <td className="mono">
                  {r.verdict?.behavior_matched
                    ? `${r.verdict.behavior_calls_matched}/${r.verdict.behavior_calls_kept} calls`
                    : `${r.verdict?.before.passed} → ${r.verdict?.after.passed}`}
                </td>
                <td className="sc-note">
                  {r.verdict?.behavior_matched
                    ? 'behavior-matched: no tests shipped; every kept call returns on 3.13 what it returned on 3.8'
                    : r.verdict?.tests_modernized ? 'tests modernized (byte-identical re-application: pass)' : ''}
                </td>
              </tr>
            ))}
            {revived.length === 0 ? (
              <tr>
                <td colSpan={3} className="sc-note">no packages revived yet — the hill keeps its dead</td>
              </tr>
            ) : null}
          </tbody>
        </table>
      </section>

      {causes ? (
        <section className="sc-revived sc-causes">
          <h2 className="sc-table-head">why they broke</h2>
          <table className="sc-table">
            <thead><tr><th scope="col">cause</th><th scope="col">packages</th><th scope="col">brought back</th><th scope="col">rate</th></tr></thead>
            <tbody>
              {['stdlib', 'third-party', 'toolchain', 'test', 'unclassified'].map((cause) => {
                const row = causes[cause]
                return row ? <tr key={cause}><td>{cause}</td><td className="mono">{row.packages}</td><td className="mono">{row.brought_back}</td><td className="mono">{(row.rate * 100).toFixed(1)}%</td></tr> : null
              })}
            </tbody>
          </table>
        </section>
      ) : null}

      <footer className="sc-footer">
        <Link className="back-link" to="/">← back to the graveyard</Link>
      </footer>
    </div>
  )
}
