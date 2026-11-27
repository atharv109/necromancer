import type { ReactNode } from 'react'

export function Pane({
  numeral,
  title,
  tone,
  className,
  children,
}: {
  numeral: string
  title: string
  tone?: string
  className?: string
  children: ReactNode
}) {
  return (
    <section className={`pane ${tone ?? ''} ${className ?? ''}`} aria-label={title}>
      <header className="pane-head">
        <span className="pane-numeral" aria-hidden="true">{numeral}</span>
        <h2 className="pane-title">{title}</h2>
      </header>
      <div className="pane-body">{children}</div>
    </section>
  )
}

