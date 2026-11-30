/** A grimoire spell card: name, technical id in mono, one-line fix, souls returned. */
export function SpellCard({ spell }: { spell: { shortId: string; name: string; fixes: string; souls: number; url?: string } }) {
  const body = (
    <>
      <span className="spell-name">{spell.name}</span>
      <span className="spell-id mono">{spell.shortId}</span>
      <p className="spell-fixes">{spell.fixes}</p>
      <span className="spell-souls">{spell.souls === 1 ? '1 soul returned' : `${spell.souls.toLocaleString()} souls returned`}</span>
    </>
  )
  return spell.url
    ? <a className="spell-card" href={spell.url}>{body}</a>
    : <div className="spell-card" data-dim="true">{body}</div>
}
