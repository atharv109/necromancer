/** A ruled ledger table inside the container-query frame. */
import type { ReactNode } from 'react'

export function LedgerTable({ head, children }: { head?: ReactNode; children: ReactNode }) {
  return (
    <div className="table-frame">
      <table className="ledger-table">
        {head && <thead><tr>{head}</tr></thead>}
        <tbody>{children}</tbody>
      </table>
    </div>
  )
}
