/*
 * A ~400ms fog wipe between home and the sub-pages. Home links to sub-pages with
 * plain <a href> (a full load), so a sub-page also fogs in on first mount.
 */
import { useLayoutEffect, useRef, useState } from 'react'
import { useLocation } from 'react-router-dom'
import './fog.css'

export default function FogWipe() {
  const { pathname } = useLocation()
  const previous = useRef('/')
  const [wipe, setWipe] = useState(0)

  useLayoutEffect(() => {
    const from = previous.current
    previous.current = pathname
    if (from !== pathname && (from === '/' || pathname === '/')) setWipe((n) => n + 1)
  }, [pathname])

  return wipe ? <div key={wipe} className="fog-wipe" aria-hidden="true" /> : null
}
