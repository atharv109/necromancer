/** The Grimoire — every Kiro spec, hook and steering file, with its spell from the import. */
import { useData } from '../catalog'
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
type Spell = { shortId: string; name: string; fixes: string; souls: string | number; ruleId: string; url?: string }

export default function Kiro() {
  const result = useData<KiroData>('kiro.json')
  const spells = useData<Spell[]>('spells.json')
  const spellFor = (shortId: string) => (spells?.data ?? []).find((spell) => spell.ruleId === shortId)
  return (
    <main className="ledger" id="content">
      <h1 className="ledger-title">The Grimoire</h1>
      <p className="saved-note">Every ward the necromancer works with, sealed to its spell.</p>
      {result?.error && <p role="alert">Could not load the grimoire. {result.error}</p>}
      {!result && <p role="status">Opening the grimoire…</p>}
      {result?.data && (
        <>
          <h2>{result.data.totals.specs} specs · {result.data.totals.tasks} tasks</h2>
          <div className="kiro-layout">
            <div className="table-frame">
              <table className="ledger-table" aria-label="Kiro specification files">
                <thead><tr><th scope="col">Spec</th><th scope="col">Files</th><th scope="col">Tally</th></tr></thead>
                <tbody>{result.data.specs.map((spec) => {
                  const auditLike = /^r00[1-5]$/.test(spec.shortId)
                  const spell = spellFor(spec.shortId)
                  return (
                    <tr key={spec.folder}>
                      <th scope="row">
                        <a href={spec.url}>{spec.folder}</a>
                        {auditLike && <p>spec written after implementation; tasks are audit findings</p>}
                        {spec.shortId === 'r008' && <p>superseded by The Modernizing Quill (t001)</p>}
                      </th>
                      <td><div className="file-links">{spec.files.map((file) => <a href={file.url} key={file.name}>{file.name}</a>)}</div></td>
                      <td>{auditLike
                        ? `${spec.tasks} findings`
                        : [
                            spec.completed >= 0 ? `${spec.completed} / ${spec.tasks}` : undefined,
                            spell ? `“${spell.name}” · ${spell.souls} souls` : undefined,
                          ].filter(Boolean).join(' · ') || `${spec.tasks} tasks`}</td>
                    </tr>
                  )
                })}</tbody>
              </table>
            </div>
            <aside>
              <section>
                <h2>Wards ({result.data.hooks.length} hooks)</h2>
                {result.data.hookStory.map((line) => <p key={line}>{line}</p>)}
                <FileList files={result.data.hooks} />
              </section>
              <section>
                <h2>Steering ({result.data.steering.length})</h2>
                <FileList files={result.data.steering} />
              </section>
            </aside>
          </div>
          <CausesSection />
        </>
      )}
    </main>
  )
}

function FileList({ files }: { files: FileLink[] }) {
  return <ul>{files.map((file) => <li key={file.name}><a href={file.url}>{file.name}</a></li>)}</ul>
}
