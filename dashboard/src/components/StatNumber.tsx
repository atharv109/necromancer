/** A big number that counts up once when it enters view; the final value immediately under reduced motion. */
import { useEffect, useRef, useState } from 'react'
import { follow, useLoop, useStillness } from '../machine/kit/react/live'

const format = new Intl.NumberFormat()

export function StatNumber({ value, className, go }: { value: number; className?: string; go?: boolean }) {
  const holder = useRef<HTMLSpanElement>(null)
  const still = useStillness()
  const [armed, setArmed] = useState(false)
  const shown = useRef(0)
  const [text, setText] = useState(0)
  const [live, setLive] = useState(false)

  useEffect(() => { if (go || still) setArmed(true) }, [go, still])

  useEffect(() => {
    const node = holder.current
    if (!node || armed || still || go) return
    const observer = new IntersectionObserver(([entry]) => {
      if (entry.isIntersecting) { setArmed(true); observer.disconnect() }
    }, { rootMargin: '240px' })
    observer.observe(node)
    return () => observer.disconnect()
  }, [armed, still])

  // A value that arrives after arming (the import loading late) must restart the count-up;
  // otherwise the loop converged to the old value and nothing would ever move it again.
  useEffect(() => { setLive(true) }, [armed, value])

  useLoop((dt, calm) => {
    shown.current = follow(shown.current, value, dt, 0.9, calm)
    setText(Math.round(shown.current))
    const more = shown.current !== value
    if (!more) setLive(false)
    return more
  }, armed && !still && live)

  return <span ref={holder} className={className}>{format.format(still ? value : text)}</span>
}
