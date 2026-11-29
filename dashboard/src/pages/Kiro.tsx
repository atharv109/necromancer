import { useData } from '../catalog'

type FileLink = { name: string; url: string }
type KiroData = {
  specs: { folder: string; shortId: string; url: string; tasks: number; completed: number; files: FileLink[] }[]
  hooks: FileLink[]
  steering: FileLink[]
  hookStory: string[]
  totals: { specs: number; tasks: number }
}

export default function Kiro() {
  const result = useData<KiroData>('kiro.json')
  return (
    <main className="ledger" id="content">
      <h1 className="ledger-title">Kiro</h1>
      {result?.error && <p role="alert">Could not load Kiro files. {result.error}</p>}
      {!result && <p role="status">Loading Kiro files…</p>}
      {result?.data && (
        <>
          <h2>{result.data.totals.specs} specs · {result.data.totals.tasks} tasks</h2>
          <div className="kiro-layout">
            <div className="table-frame">
            <table className="ledger-table" aria-label="Kiro specification files">
              <thead><tr><th scope="col">Spec</th><th scope="col">Files</th><th scope="col">Completed tasks</th></tr></thead>
              <tbody>{result.data.specs.map((spec) => (
                <tr key={spec.folder}>
                  <th scope="row"><a href={spec.url}>{spec.folder}</a>
                    {/^r00[1-5]$/.test(spec.shortId) && <p>spec written after implementation; tasks are audit findings</p>}
                    {spec.shortId === 'r008' && <p>superseded by t001-test-modernizer</p>}</th>
                  <td><div className="file-links">{spec.files.map((file) => <a href={file.url} key={file.name}>{file.name}</a>)}</div></td>
                  <td>{/^r00[1-5]$/.test(spec.shortId) ? `${spec.tasks} findings` : `${spec.completed} / ${spec.tasks}`}</td>
                </tr>
              ))}</tbody>
            </table>
            </div>
            <aside>
              <section>
                <h2>Hooks ({result.data.hooks.length})</h2>
                {result.data.hookStory.map((line) => <p key={line}>{line}</p>)}
                <FileList files={result.data.hooks} />
              </section>
              <section>
                <h2>Steering ({result.data.steering.length})</h2>
                <FileList files={result.data.steering} />
              </section>
            </aside>
          </div>
        </>
      )}
    </main>
  )
}

function FileList({ files }: { files: FileLink[] }) {
  return <ul>{files.map((file) => <li key={file.name}><a href={file.url}>{file.name}</a></li>)}</ul>
}
