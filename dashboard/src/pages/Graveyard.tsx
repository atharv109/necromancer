/**
 * The Necropolis landing: a five-act scroll story.
 * Every number on this page comes from the import; nothing is typed in.
 */
import { lazy, Suspense, useRef, useState, type CSSProperties } from 'react'
import { Link } from 'react-router-dom'
import { packageKey, packageShard, useData } from '../catalog'
import { WorldBackdrop } from '../components/WorldBackdrop'
import { ActHeader } from '../components/ActHeader'
import { StatNumber } from '../components/StatNumber'
import { SpellCard } from '../components/SpellCard'
import { DeathCertificate } from '../components/DeathCertificate'
import { ResurrectionRecord } from '../components/ResurrectionRecord'
import { killerText } from '../components/killerText'
import { WaxSeal } from '../components/WaxSeal'
import { SEAL_STORY, sealOf } from '../components/tiers'
import { useInView, useLoop, useStillness } from '../machine/kit/react/live'

const format = new Intl.NumberFormat()

const Machine = lazy(() => import('../machine/Machine'))

type KiroWards = { hooks: { name: string; url: string }[]; steering: { name: string; url: string }[]; hookStory: string[] }

type Stage = { label: string; count: number; source: string; field: string; definition: string }
type IndexData = { stages: Stage[]; broughtBack: Record<string, number>; verdicts: Record<string, number>; ran: number }
type Spell = { shortId: string; name: string; fixes: string; souls: number; ruleId: string; url?: string }
type KillerRow = { killer: string; release: string | null; died: number; broughtBack: number; saved: number }
type CausesData = { total: number; broughtBack: number; unknown: number; killers: KillerRow[] }
type VersioneerData = { url?: string; rule: string; rows: { name: string; before?: number; after?: number; rules: RuleChip[] }[] }
type RuleChip = { id: string; title: string; url?: string }

type PkgRecord = {
  name: string
  revive?: { version?: string }
  rerun?: { version?: string }
  checked?: { version?: string }
  era?: { version: string; release_date?: string; passed?: number; failed?: number; errors?: number; collected?: number }
  preFunnel?: { version?: string }
  killer?: string
  refusal?: string
  runTier?: string
  firstError?: string
  before?: { passed?: number }
  after?: { passed?: number }
  ruleChips: RuleChip[]
}

const KILLER_ORDER = ['collections ABCs', 'imp', 'distutils', 'configparser / versioneer.py', 'PEP 594 module', 'pkg_resources']
const WEAPONS: Record<string, string> = {
  'collections ABCs': 'the collections ABC aliases',
  'imp': 'the imp module',
  'distutils': 'distutils',
  'configparser / versioneer.py': 'the old configparser spellings, and every stale versioneer.py',
  'PEP 594 module': 'a PEP 594 stdlib module (asyncore, cgi and friends)',
  'pkg_resources': 'pkg_resources',
}
const RELEASE_OF: Record<string, string> = {
  'collections ABCs': 'Python 3.10',
  'imp': 'Python 3.12',
  'distutils': 'Python 3.12',
  'configparser / versioneer.py': 'Python 3.12',
  'PEP 594 module': 'Python 3.13',
  'pkg_resources': 'setuptools 82',
}

function Stone({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 320 400" className={className} role="presentation" aria-hidden="true">
      <ellipse cx="160" cy="378" rx="120" ry="10" fill="rgba(14,12,11,.55)" />
      <rect x="40" y="334" width="240" height="44" rx="6" fill="var(--stone-edge)" />
      <path d="M62 336 L62 96 Q62 28 160 28 Q258 28 258 96 L258 336 Z" fill="var(--stone)" stroke="var(--stone-edge)" strokeWidth="2" />
      <path d="M74 328 L74 100 Q74 40 160 40 Q246 40 246 100 L246 328" fill="none" stroke="var(--line)" strokeWidth="1.4" />
      <text x="160" y="140" textAnchor="middle" fontSize="58" fill="var(--bone)" style={{ fontFamily: 'var(--fraktur)' }}>R.I.P.</text>
      <text x="160" y="200" textAnchor="middle" fontSize="20" fill="var(--ash)" style={{ fontFamily: 'var(--mono)', letterSpacing: 2 }}>python 3.8 → 3.13</text>
      <text x="160" y="254" textAnchor="middle" fontSize="30" fill="rgba(142,134,115,.9)" style={{ fontFamily: 'var(--fraktur)' }}>here lies a package</text>
      <text x="160" y="306" textAnchor="middle" fontSize="20" fill="var(--ash)" style={{ fontFamily: 'var(--mono)' }}>its tests were its soul</text>
    </svg>
  )
}

export default function Graveyard() {
  const index = useData<IndexData>('index.json')
  const spells = useData<Spell[]>('spells.json')
  const causes = useData<CausesData>('causes.json')
  const versioneer = useData<VersioneerData>('versioneer.json')
  const refusals = useData<{ total: number; reasons: { text: string; count: number }[] }>('refusals.json')
  const wardData = useData<KiroWards>('kiro.json')
  const ezodf = useData<Record<string, PkgRecord>>(`packages/${packageShard(packageKey('ezodf'))}.json`)
  const flask = useData<Record<string, PkgRecord>>(`packages/${packageShard(packageKey('Flask-Seeder'))}.json`)
  const [risen, setRisen] = useState(false)
  const heroRef = useRef<HTMLElement>(null)
  const inView = useInView(heroRef)
  const still = useStillness()
  const spell = (spells?.data ?? []).find((s) => s.shortId === 'r012')

  const counts = Object.fromEntries(
    [
      ...(index?.data?.stages.map(({ label, count }) => [label, count]) ?? []),
      ...Object.entries(index?.data?.broughtBack ?? {}),
    ].filter(([, v]) => typeof v === 'number'),
  ) as Record<string, number>

  useLoop(() => {
    const node = heroRef.current
    if (!node) return false
    const p = Math.min(1, Math.max(0, window.scrollY / (innerHeight * 0.75)))
    node.style.setProperty('--crack', p.toFixed(3))
    const next = p > 0.2
    if (next !== risen) setRisen(next)
    return true
  }, inView && !still)

  const killerRows = (causes?.data?.killers ?? []).slice().sort((a, b) => b.saved - a.saved)
  const biggest = Math.max(1, killerRows[0]?.saved ?? 1)
  const deathCount = (['failed', 'blocked', 'partial'] as const)
    .reduce((sum, tier) => sum + (index?.data?.verdicts?.[tier] ?? 0), 0)

  return (
    <main className="ledger" id="content">
      <WorldBackdrop grainId="pg-ledger" />
      <section ref={heroRef} className="necro-hero grain" aria-label="Necromancer's tally">
        <div className="hero-copy">
          <h1>
            Python 3.13 buried thousands of packages.
            {' '}We dug up <em className="risen"><StatNumber value={counts['Brought back'] ?? 0} go={risen || still} className="risen-number" /></em>.
          </h1>
          <p>
            Necromancer finds packages that worked in the Python 3.8 era, seals a compatibility spell over the recorded
            break, and proves the fix with the package&rsquo;s own tests on Python 3.13.
          </p>
          <Link className="primary-link" to="/score">Follow the full register</Link>
        </div>
        <figure className="hero-stone">
          <div className="halo" aria-hidden="true" />
          <Stone className="hero-half left" />
          <Stone className="hero-half right" />
        </figure>
      </section>
      <ActHeader act="I" title="The Massacre" sub="Each release dropped its weapon. The tallies are exact." />
      <ul className="timeline">
        {(causes?.data?.killers ?? [])
          .filter((row) => KILLER_ORDER.includes(row.killer))
          .sort((a, b) => KILLER_ORDER.indexOf(a.killer) - KILLER_ORDER.indexOf(b.killer))
          .map((row) => (
            <li key={row.killer}>
              <span className="release">{RELEASE_OF[row.killer]}</span>
              <span className="weapon">
                {WEAPONS[row.killer]} <span className="mono">({row.killer})</span>
              </span>
              <span className="tally">{format.format(row.saved)} <small>buried</small></span>
            </li>
          ))}
      </ul>
      <section className="reveal">
        <ActHeader act="II" title="The Autopsy" sub="The coroner's ledger of causes of death, recomputed over every broken package." />
        <ul className="killers">
          {killerRows.map((row) => (
            <li key={row.killer}>
              <div className="bar-row">
                <span className="bar" style={{ '--width': `${Math.max(2, (100 * row.saved) / biggest)}%` } as CSSProperties} />
                <span className="bar-label">
                  <span>Death by {row.killer}</span>
                  <span className="bar-count">{format.format(row.saved)}</span>
                </span>
              </div>
              {row.broughtBack > 0 && <p className="saved-note">{format.format(row.broughtBack)} brought back</p>}
            </li>
          ))}
        </ul>
        {causes?.data && <p className="saved-note">And {format.format(causes.data.unknown)} more whose deaths no record explains.</p>}
      </section>
      <section className="reveal">
        <ActHeader act="III" title="The Ritual" sub="Find → work it in its era → fix with a spell → prove it with its own tests." />
        <MachineBlock counts={counts} spell={spell} />
        <h3 className="grimoire-title">The Grimoire</h3>
        <div className="spell-grid">
          {(spells?.data ?? []).map((s) => <SpellCard key={s.shortId} spell={s} />)}
        </div>
        <div className="ward-grid">
          {(wardData?.data?.hooks ?? []).map((hook) => (
            <div className="ward-card" key={hook.name}>
              <strong>Ward: {hook.name}</strong>
              <span className="mono"><a href={hook.url}>{hook.url.split('/').at(-1)}</a></span>
            </div>
          ))}
          {(wardData?.data?.steering ?? []).map((file) => (
            <div className="ward-card" key={file.name}>
              <strong>Steering: {file.name}</strong>
              <span className="mono"><a href={file.url}>{file.url.split('/').at(-1)}</a></span>
            </div>
          ))}
        </div>
        <p className="saved-note">{(wardData?.data?.hookStory ?? [])[0]}</p>
      </section>
      <section className="reveal">
        <ActHeader act="IV" title="The Resurrections" sub="Three case files, every number from the run records." />
        <div className="stories">
          <section className="story">
            <h3>versioneer.py, the file</h3>
            <DeathCertificate name="versioneer.py, the file" killedBy={killerText('configparser / versioneer.py')} release="Python 3.12" />
            <ResurrectionRecord name="versioneer.py" tier="revived" spellName={spell?.name} ruleId="r012" specUrl={spell?.url}
              soulsNote={`${format.format(versioneer?.data?.rows.length ?? 0)} packages brought back through this one stale file`} />
          </section>
          {ezodf?.data && <Story shard={ezodf.data} name="ezodf" spells={spells?.data ?? []} causes={causes?.data} />}
          {flask?.data && <Story shard={flask.data} name="Flask-Seeder" spells={spells?.data ?? []} causes={causes?.data} />}
        </div>
      </section>
      <section className="reveal">
        <ActHeader act="V" title="The Oath" sub="We never weaken a test." />
        <p className="oath-line">We never weaken a test. Not to make a number move, not ever.</p>
        <div className="seal-row">
          {(['revived', 'revived (tests modernized)', 'restored to era'] as const).map((tier) => (
            <div className="seal-cell" key={tier}>
              <WaxSeal kind={sealOf(tier)} label={tier} />
              <dt>{tier}</dt>
              <dd className="mono">{format.format(counts[tier] ?? 0)}</dd>
              <dd>{SEAL_STORY[sealOf(tier)]}</dd>
            </div>
          ))}
          <div className="seal-cell">
            <WaxSeal kind="death" label="failed, blocked or partial" />
            <dt>failed · blocked · partial</dt>
            <dd className="mono">{deathCount > 0 ? format.format(deathCount) : 'not recorded'}</dd>
            <dd>{SEAL_STORY.death}</dd>
          </div>
        </div>
        <h3>The ones we couldn&rsquo;t save</h3>
        <ul className="tier-list">
          {(refusals?.data?.reasons ?? []).map((row) => (
            <li key={row.text}><div><span>{row.text}</span><span className="mono">{format.format(row.count)}</span></div></li>
          ))}
        </ul>
      </section>
    </main>
  )
}

function MachineBlock({ counts, spell }: { counts: Record<string, number>; spell?: { name: string; souls: number } }) {
  return (
    <Suspense fallback={<div className="machine-placeholder" />}>
      <Machine counts={counts} spell={spell} />
    </Suspense>
  )
}

function Story({ shard, name, spells, causes }: {
  shard: Record<string, PkgRecord>
  name: string
  spells: Spell[]
  causes?: CausesData
}) {
  const key = packageKey(name)
  const pkg = shard[key] ?? Object.values(shard).find((row) => row.name?.toLowerCase() === name.toLowerCase())
  if (!pkg) return null
  const saved = Boolean(pkg.runTier && (pkg.runTier.startsWith('revived') || pkg.runTier === 'restored to era'))
  const spellEntry = pkg.ruleChips
    .map((chip) => spells.find((spell) => spell.ruleId === chip.id))
    .find((found) => found !== undefined)
  const release = causes?.killers.find((row) => row.killer === pkg.killer)?.release ?? null
  const era = pkg.era
  const eraCounts = era
    ? { passed: era.passed, failed: era.failed, errors: era.errors, collected: era.collected }
    : undefined
  return (
    <section className="story">
      <h3>{pkg.name}</h3>
      <DeathCertificate
        name={pkg.name}
        version={pkg.revive?.version ?? pkg.checked?.version ?? pkg.preFunnel?.version}
        eraVersion={era?.version}
        eraYear={era?.release_date?.slice(0, 4)}
        eraCounts={eraCounts}
        killedBy={killerText(pkg.killer)}
        release={release}
        runTier={pkg.runTier}
      />
      {saved
        ? (
          <ResurrectionRecord
            name={pkg.name}
            tier={pkg.runTier}
            spellName={spellEntry?.name}
            ruleId={spellEntry?.shortId}
            specUrl={spellEntry?.url ?? pkg.ruleChips[0]?.url}
            before={pkg.before?.passed}
            after={pkg.after?.passed}
          />
        )
        : <p className="not-saved">NOT SAVED — {(pkg.refusal ?? 'no recorded refusal reason').toString()}</p>}
    </section>
  )
}
