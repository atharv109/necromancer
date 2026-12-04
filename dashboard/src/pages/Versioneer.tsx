import { Link } from 'react-router-dom'
import { packageUrl, useData } from '../catalog'
import { SubPage } from './SubPage'
import './crypt.css'

const configparserDesign = 'https://github.com/atharv109/necromancer/blob/main/.kiro/specs/r012-configparser/design.md'

type Result = { name: string; before?: number; after?: number }
type RuleTotal = { shortId: string; souls: number }

const STONES = ['arched', 'slab', 'scallop', 'arched-wide', 'risen-arched', 'risen-slab', 'risen-scallop']
// A stone per package from a hash of its name: looks random, never changes between visits,
// and never repeats the stone right before it.
function pickStones(names: string[]) {
  const picked: string[] = []
  for (const name of names) {
    let h = 0
    for (const ch of name) h = (h * 31 + ch.charCodeAt(0)) >>> 0
    let i = h % STONES.length
    if (STONES[i] === picked.at(-1)) i = (i + 1) % STONES.length
    picked.push(STONES[i])
  }
  return picked
}

export default function Versioneer() {
  const result = useData<{ rows: Result[] }>('versioneer.json')
  const ruleTotal = useData<RuleTotal[]>('spells.json')
  const raised = ruleTotal?.data?.find(({ shortId }) => shortId === 'r012')?.souls
  const data = result?.data
  const rows = (data?.rows ?? [])
    .slice()
    .sort((a, b) => ((b.after ?? 0) - (b.before ?? 0)) - ((a.after ?? 0) - (a.before ?? 0)))
  const stones = pickStones(rows.map(({ name }) => name))
  return (
    <SubPage grainId="pg-crypt" className="crypt-page">
      <header className="crypt-plaque">
        <h1>{data ? `One stale versioneer.py file broke ${data.rows.length} packages` : 'The Crypt'}</h1>
      </header>
      {result?.error && <p role="alert">Could not load the crypt. {result.error}</p>}
      {ruleTotal?.error && <p role="alert">Could not load the rule totals. {ruleTotal.error}</p>}
      {!result && <p role="status">Opening the crypt…</p>}
      {data && <>
        <div className="crypt-story parch-panel">
          <p>Many packages bundled an old copy of <code>versioneer.py</code>.</p>
          <p>It called <code>SafeConfigParser</code> and <code>readfp</code>, which Python <span className="mono">3.12</span> removed.</p>
          <p>One rule rewrites those two calls.{raised !== undefined && <> <span className="mono">{data.rows.length}</span> packages rose; <span className="mono">{raised - data.rows.length}</span> more had the same fix in other files.</>}</p>
        </div>
        <figure className="crypt-rewrite stone-panel">
          <figcaption><a className="tap" href={configparserDesign}>Read the rule’s design</a></figcaption>
          <div className="crypt-code">
            <div><p>Before</p><code>configparser.SafeConfigParser<br />.readfp(</code></div>
            <div><p>After</p><code>configparser.ConfigParser<br />.read_file(</code></div>
          </div>
        </figure>
        <section className="crypt-rankings sub-section" aria-labelledby="crypt-ranking-title">
          <h2 id="crypt-ranking-title">The tombstones</h2>
          <p>Sorted by how many tests came back.</p>
          <ul className="crypt-stones">
            {rows.map(({ name, before, after }, i) => (
              <li key={name}>
                <Link className="crypt-stone" data-stone={stones[i]} to={packageUrl(name)} title={name}>
                  <span className="crypt-stone-name">{name}</span>
                  {before !== undefined && after !== undefined && (
                    <span className="crypt-stone-tally" aria-label={`${before} tests passing before, ${after} after`}>
                      {before} → <b>{after}</b>
                    </span>
                  )}
                </Link>
              </li>
            ))}
          </ul>
        </section>
      </>}
    </SubPage>
  )
}
