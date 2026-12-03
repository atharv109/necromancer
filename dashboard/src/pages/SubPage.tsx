/** The shared sub-page shell: dimmed painted sky + grain, the type scale and the narrator ghost. */
import type { ReactNode } from 'react'
import { WorldBackdrop } from '../components/WorldBackdrop'
import Narrator from '../home25d/Narrator'
import './sub.css'

export function SubPage({ grainId, className = '', children }: {
  grainId: string
  className?: string
  children: ReactNode
}) {
  return (
    <>
      <main className={`ledger sub ${className}`} id="content">
        <WorldBackdrop grainId={grainId} />
        {children}
      </main>
      <Narrator />
    </>
  )
}
