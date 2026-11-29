import { useData } from '../catalog'

type FileLink = { name: string; url: string }
type KiroData = {
  specs: { folder: string; url: string; tasks: number; completed: number; files: FileLink[] }[]
  hooks: FileLink[]
  steering: FileLink[]
  hookStory: string[]
  totals: { specs: number; tasks: number }
}

export default function Kiro() {
  const result = useData<KiroData>('kiro.json')
  return (
    <main className="ledger">
      <h1 className="ledger-title">Kiro</h1>
      {result?.error && <p role="alert">Could not load Kiro files. {result.error}</p>}
      {!result && <p role="status">Loading Kiro files…</p>}
      {result?.data && (
        <>
          <h2>{result.data.totals.specs} specs · {result.data.totals.tasks} tasks</h2>
          <div className="kiro-layout">
            <table className="ledger-table">
              <thead><tr><th scope="col">Spec</th><th scope="col">Files</th><th scope="col">Completed tasks</th></tr></thead>
              <tbody>{result.data.specs.map((spec) => (
                <tr key={spec.folder}>
                  <th scope="row"><a href={spec.url}>{spec.folder}</a></th>
                  <td><div className="file-links">{spec.files.map((file) => <a href={file.url} key={file.name}>{file.name}</a>)}</div></td>
                  <td>{spec.completed} / {spec.tasks}</td>
                </tr>
              ))}</tbody>
            </table>
            <aside>
              <section>
                <h2>Hooks</h2>
                {result.data.hookStory.map((line) => <p key={line}>{line}</p>)}
                <FileList files={result.data.hooks} />
              </section>
              <section>
                <h2>Steering</h2>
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
