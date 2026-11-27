import { useEffect, useState } from 'react'
import type { RunEvent } from './types'

export interface ReplayState {
  elapsedMs: number
  done: boolean
  revealed: number
}

export function useReplay(events: RunEvent[] | null, speed: number): ReplayState {
  const [elapsedMs, setElapsedMs] = useState(0)
  const runKey = events !== null && events.length > 0 ? events[0].run_id : ''

  useEffect(() => {
    if (events === null || events.length === 0) return
    const t0 = Date.parse(events[0].ts)
    const end = Date.parse(events[events.length - 1].ts)
    const total = Math.max(end - t0, 0)
    setElapsedMs(0)
    let raf = 0
    let start: number | null = null
    const tick = (now: number): void => {
      if (start === null) start = now
      const el = (now - start) * speed
      setElapsedMs(Math.min(el, total))
      if (el < total) {
        raf = requestAnimationFrame(tick)
      } else {
        setElapsedMs(total)
      }
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [runKey, speed, events])

  const totalMs = events === null || events.length === 0
    ? 0
    : Math.max(Date.parse(events[events.length - 1].ts) - Date.parse(events[0].ts), 0)
  const done = events !== null && events.length > 0 && elapsedMs >= totalMs && totalMs > 0
  const revealed = events === null || events.length === 0 ? 0 : countRevealed(events, elapsedMs)
  return { elapsedMs, done, revealed }
}

export function countRevealed(events: RunEvent[], elapsedMs: number): number {
  if (events.length === 0) return 0
  const t0 = Date.parse(events[0].ts)
  let n = 0
  for (const e of events) {
    if (Date.parse(e.ts) - t0 <= elapsedMs) n += 1
    else break
  }
  return n
}

export function revealedSlice(events: RunEvent[], count: number): RunEvent[] {
  return events.slice(0, Math.max(0, Math.min(count, events.length)))
}


