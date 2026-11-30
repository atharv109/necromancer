/** An act header: small mono act label + large fraktur title + optional subtitle. */
export function ActHeader({ act, title, sub }: { act: string; title: string; sub?: string }) {
  return (
    <header className="act-header">
      <p className="act-no"><b>ACT {act}</b></p>
      <h2>{title}</h2>
      {sub && <p>{sub}</p>}
    </header>
  )
}
