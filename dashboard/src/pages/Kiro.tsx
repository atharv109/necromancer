import { useData } from '../catalog'
import { SubPage } from './SubPage'
import LayerImage from '../world/LayerImage'
import { GLYPHS } from '../home25d/chapters/Ch5Spellbook'
import './grimoire.css'

type FileLink = { name: string; url: string }
type KiroData = {
  specs: { folder: string; shortId: string; tasks: number; files: FileLink[] }[]
  hooks: FileLink[]
  steering: FileLink[]
  totals: { specs: number; tasks: number }
}
type Spell = { shortId: string; name: string; souls: number }

const documentUrls = import.meta.glob<string>([
  '../../../.kiro/specs/*/{requirements,design,tasks}.md',
  '../../../.kiro/hooks/{block-test-writes.json,block-test-writes.py,rules-tests-on-save.json}',
  '../../../.kiro/steering/migration-policy.md',
], { eager: true, import: 'default', query: '?url&no-inline' })

function documentUrl(file: FileLink) {
  const path = new URL(file.url).pathname.split('/.kiro/')[1]
  return documentUrls[`../../../.kiro/${path}`]
}

const names: Record<string, string> = {
  r008: 'The Unittest Alias Rule',
  c001: 'Behavior Match',
}

export default function Kiro() {
  const result = useData<KiroData>('kiro.json')
  const spells = useData<Spell[]>('spells.json')?.data ?? []
  const data = result?.data
  const specs = data?.specs.slice().sort((a, b) => a.shortId === 'c001' ? 1 : b.shortId === 'c001' ? -1 : a.shortId.localeCompare(b.shortId))
  const documents = [...(data?.hooks ?? []), ...(data?.steering ?? [])]
  const notes = [
    { text: '“Never modify a package’s tests”', files: ['migration-policy.md'] },
    { text: 'Block edits to package tests.', files: ['block-test-writes.json', 'block-test-writes.py'] },
    { text: 'Run the test suite when a rule file is saved.', files: ['rules-tests-on-save.json'] },
  ]
  return (
    <SubPage grainId="pg-grimoire" className="grimoire-page">
      <h1 className="ledger-title">The Grimoire</h1>
      {result?.error && <p role="alert">Could not load the grimoire. {result.error}</p>}
      {!result && <p role="status">Opening the grimoire…</p>}
      {data && specs && (
        <>
          <section className="sub-section">
            <h2><span className="mono">{data.totals.specs}</span> specs · <span className="mono">{data.totals.tasks}</span> tasks</h2>
            <p className="grimoire-lede parch-panel">The early rules marked Written after shipped with short specs. Kiro later expanded them into requirements, design and audit tasks. The requirements for r006 and r007 landed before their implementations.</p>
            <ul className="spec-cards" aria-label="Kiro specification files">
              {specs.map((spec) => {
                const at = spells.findIndex((spell) => spell.shortId === spec.shortId)
                const spell = spells[at]
                return (
                  <li className="spec-card parch-panel" key={spec.folder}>
                    <span className="spec-rune" aria-hidden="true">{spec.shortId === 'c001' ? 'ᛟ' : GLYPHS[at] ?? 'ᛉ'}</span>
                    <h3>{spell?.name ?? names[spec.shortId] ?? spec.folder}</h3>
                    <p className="spec-folder">{spec.shortId}</p>
                    <p className="spec-tally">
                      <span className="mono">{spec.tasks}</span> tasks
                      {spell && <> · <span className="mono">{spell.souls}</span> raised</>}
                    </p>
                    {/^r00[1-5]$/.test(spec.shortId) && <p className="spec-note">Written after</p>}
                    {spec.shortId === 'r008' && <p className="spec-note">Superseded by The Modernizing Quill</p>}
                    {spec.shortId === 'c001' && <p className="spec-note">Study: not a published tier</p>}
                    <div className="file-links">{spec.files.map((file) => <a className="tap" href={documentUrl(file)} key={file.name}>{file.name}</a>)}</div>
                  </li>
                )
              })}
            </ul>
          </section>
          <section className="sub-section">
            <h2>Steering and hooks</h2>
            <ul className="sealed-notes">
              {notes.map(({ text, files }) => (
                <li className="sealed-note parch-panel" key={text}>
                  <LayerImage art="wax-seal" alt="" width="56" height="56" loading="lazy" />
                  <div>
                    <p>{text}</p>
                    <div className="file-links">{files.map((name) => {
                      const file = documents.find((entry) => entry.name === name)
                      return file && <a className="tap" href={documentUrl(file)} key={name}>{name}</a>
                    })}</div>
                  </div>
                </li>
              ))}
            </ul>
          </section>
        </>
      )}
    </SubPage>
  )
}
