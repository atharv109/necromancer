/** An engraved headstone card for one package. */
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { packageUrl } from '../catalog'

export function Headstone({ name, meta, children }: { name: string; meta?: string; children?: ReactNode }) {
  return (
    <Link className="headstone" to={packageUrl(name)}>
      <span className="stone-name">{name}</span>
      {meta && <span className="stone-meta mono">{meta}</span>}
      {children}
    </Link>
  )
}
