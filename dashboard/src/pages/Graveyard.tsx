import { useEffect, useState } from 'react'
import { loadPackages } from '../data'
import type { PackageInfo, PkgStatus } from '../types'
import { Tombstone } from '../components/Tombstone'
import { Padlock } from '../components/Glyphs'

export function Graveyard() {
  const [pkgs, setPkgs] = useState<PackageInfo[] | null>(null)
  const [err, setErr] = useState<string | null>(null)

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
  if (pkgs === null) {
    return (
      <div className="stage graveyard gv-loading">
        <h1 className="gv-title">consulting the ledger…</h1>
      </div>
    )
  }

  return (
    <div className="stage graveyard">
      <div className="moon" aria-hidden="true" />
      <div className="fog fog-a" aria-hidden="true" />
      <div className="fog fog-b" aria-hidden="true" />
      <div className="hill" aria-hidden="true" />
      <header className="gv-header">
        <p className="gv-eyebrow">{EYEBROW}</p>
        <h1 className="gv-title">Necromancer</h1>
        <p className="gv-sub">{SUB}</p>
      </header>
      <div className="stones">
        {pkgs.map((p) => (
          <Tombstone key={p.name} pkg={p} />
        ))}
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

const EYEBROW = 'Kiroween 2026 · python 3.13 revival probe'
const SUB =
  'Eight Python 2-era packages lie on this hill. Three rituals were attempted tonight; every stone links to its ledger.'

interface LegendEntry {
  word: string
  status: PkgStatus
  lock?: true
}

const LEGEND: LegendEntry[] = [
  { word: 'revived', status: 'revived' },
  { word: 'reviving', status: 'reviving' },
  { word: 'failed (cracked)', status: 'failed' },
  { word: 'blocked (padlocked)', status: 'blocked', lock: true },
  { word: 'dead', status: 'dead' },
]

