/** The Grimoire — every Kiro spec, hook and steering file, with its spell from the import. */
import { useData } from '../catalog'
import { SubPage } from './SubPage'
import LayerImage from '../world/LayerImage'
import { GLYPHS } from '../home25d/chapters/Ch5Spellbook'
import './grimoire.css'
import { CausesSection } from '../components/CausesSection'

type FileLink = { name: string; url: string }
type KiroData = {
  specs: {
    folder: string
    shortId: string
    url: string
    tasks: number
    completed: number
    files: FileLink[]
  }[]
  hooks: FileLink[]
  steering: FileLink[]
  hookStory: string[]
  totals: { specs: number; tasks: number }
}
type Spell = { shortId: string; name: string; souls: number }

export default function Kiro() {
  const result = useData<KiroData>('kiro.json')
  const spells = useData<Spell[]>('spells.json')?.data ?? []
  const data = result?.data
  return (
    <SubPage grainId="pg-grimoire" className="grimoire-page">
      <h1 className="ledger-title">The Grimoire</h1>
      <p className="grimoire-lede">Every ward the necromancer works with, sealed to its spell.</p>
      {result?.error && <p role="alert">Could not load the grimoire. {result.error}</p>}
      {!result && <p role="status">Opening the grimoire…</p>}
      {data && (
        <>
          <section className="sub-section">
            <h2>{data.totals.specs} specs · {data.totals.tasks} tasks</h2>
            <ul className="spec-cards" aria-label="Kiro specification files">
              {data.specs.map((spec) => {
                const auditLike = /^r00[1-5]$/.test(spec.shortId)
                // same order as the home Spellbook wheel, so each rune matches
                const at = spells.findIndex((row) => row.shortId === spec.shortId)
                const spell = spells[at]
                const tally = auditLike
                  ? `${spec.tasks} findings`
                  : spec.tasks > 0 ? `${spec.completed} / ${spec.tasks} tasks` : undefined
                return (
                  <li className="spec-card parch-panel" key={spec.folder}>
                    {spell && <span className="spec-rune" aria-hidden="true">{GLYPHS[at] ?? '᚛'}</span>}
                    <h3><a href={spec.url}>{spell?.name ?? spec.folder}</a></h3>
                    {spell && <p className="spec-folder mono">{spec.folder}</p>}
                    {(tally || (spell && spell.souls > 0)) && (
                      <p className="spec-tally mono">
                        {[tally, spell && spell.souls > 0 ? `${spell.souls} raised` : undefined].filter(Boolean).join(' · ')}
                      </p>
                    )}
                    {auditLike && <p className="spec-note">spec written after implementation; tasks are audit findings</p>}
                    {spec.shortId === 'r008' && <p className="spec-note">superseded by The Modernizing Quill (t001)</p>}
                    <div className="file-links">{spec.files.map((file) => <a className="tap" href={file.url} key={file.name}>{file.name}</a>)}</div>
                  </li>
                )
              })}
            </ul>
          </section>
          <section className="sub-section">
            <h2>Wards ({data.hooks.length} hooks)</h2>
            <div className="ward-story">{data.hookStory.map((line) => <p key={line}>{line}</p>)}</div>
            <Notes files={data.hooks} />
          </section>
          <section className="sub-section">
            <h2>Steering ({data.steering.length})</h2>
            <Notes files={data.steering} />
          </section>
          <div className="sub-section stone-panel"><CausesSection /></div>
        </>
      )}
    </SubPage>
  )
}

function Notes({ files }: { files: FileLink[] }) {
  return (
    <ul className="sealed-notes">
      {files.map((file) => (
        <li key={file.name}>
          <a className="sealed-note parch-panel" href={file.url}>
            <LayerImage art="wax-seal" alt="" width="56" height="56" loading="lazy" />
            <span className="mono">{file.name}</span>
          </a>
        </li>
      ))}
    </ul>
  )
}
