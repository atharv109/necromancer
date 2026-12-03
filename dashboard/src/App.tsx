import { lazy, Suspense, useEffect, useLayoutEffect, useRef, useState } from 'react'
import { BrowserRouter, NavLink, Navigate, Route, Routes, useLocation, useNavigationType } from 'react-router-dom'
import Home25D from './home25d/Home25D'
import FogWipe from './world/FogWipe'
import { NOT_FOUND, pageMeta } from './pageMeta'

const Graveyard = lazy(() => import('./pages/Graveyard'))
const PackagePage = lazy(() => import('./pages/PackagePage'))
const Kiro = lazy(() => import('./pages/Kiro'))
const Versioneer = lazy(() => import('./pages/Versioneer'))
const NotFound = lazy(() => import('./pages/NotFound'))

const REPO = 'https://github.com/atharv109/necromancer'

function Brand() {
  return <NavLink className="brand" to="/" end aria-label="Necromancer"><img className="brand-icon" src="/brand/logo-128.png" alt="" width="36" height="36" /><span>Necromancer</span></NavLink>
}

function PageTitle() {
  const { pathname } = useLocation()
  useEffect(() => { document.title = (pageMeta(pathname) ?? NOT_FOUND).title }, [pathname])
  return null
}

function SiteLinks() {
  return (
    <>
      <NavLink to="/ledger"><span><span className="nav-the">The </span>Register</span></NavLink>
      <NavLink to="/versioneer"><span><span className="nav-the">The </span>Crypt</span></NavLink>
      <NavLink to="/kiro"><span><span className="nav-the">The </span>Grimoire</span></NavLink>
      <a href={`${REPO}/blob/main/DEVLOG.md`}>Devlog</a>
    </>
  )
}

function HomeNav() {
  const [hidden, setHidden] = useState(false)
  const [menuOpen, setMenuOpen] = useState(false)
  const nav = useRef<HTMLElement>(null)
  const menuButton = useRef<HTMLButtonElement>(null)

  useLayoutEffect(() => {
    const threshold = 8
    let previous = Math.max(0, window.scrollY)
    const update = () => {
      const y = Math.max(0, window.scrollY)
      if (y <= threshold || Math.abs(y - previous) >= threshold) {
        setHidden(y > threshold && y > previous)
        previous = y
      }
    }
    window.addEventListener('scroll', update, { passive: true })
    return () => window.removeEventListener('scroll', update)
  }, [])

  useEffect(() => {
    if (!menuOpen) return
    const dismiss = (event: PointerEvent) => {
      if (event.target instanceof Node && !nav.current?.contains(event.target)) setMenuOpen(false)
    }
    document.addEventListener('pointerdown', dismiss)
    return () => document.removeEventListener('pointerdown', dismiss)
  }, [menuOpen])

  return (
    <nav
      ref={nav}
      className="site-nav home-nav"
      aria-label="Necropolis"
      data-hidden={hidden}
      data-open={menuOpen}
      onBlur={(event) => {
        if (event.relatedTarget && !event.currentTarget.contains(event.relatedTarget)) setMenuOpen(false)
      }}
      onKeyDown={(event) => {
        if (event.key !== 'Escape' || !menuOpen) return
        event.preventDefault()
        setMenuOpen(false)
        menuButton.current?.focus()
      }}
    >
      <Brand />
      <button
        className="home-nav-toggle"
        ref={menuButton}
        type="button"
        aria-expanded={menuOpen}
        aria-controls="home-nav-links"
        onClick={() => setMenuOpen(!menuOpen)}
      >Menu</button>
      <div className="home-nav-links stone-panel" id="home-nav-links">
        <SiteLinks />
      </div>
    </nav>
  )
}

function SiteHeader() {
  const home = useLocation().pathname === '/'
  const skip = <a className="skip-link" href="#content">Skip to content</a>
  return home ? <>{skip}<HomeNav /></> : (
    <>
      {skip}
      <nav className="site-nav" aria-label="Necropolis">
        <Brand />
        <SiteLinks />
      </nav>
    </>
  )
}

function RestoreScroll() {
  const { pathname, hash } = useLocation()
  const navigation = useNavigationType()
  useLayoutEffect(() => {
    if (!hash && navigation !== 'POP') window.scrollTo(0, 0)
  }, [pathname, hash, navigation])
  return null
}

// the footer must outlive route changes but blend into the home route's dawn
// ending; .on-dawn is styled from home25d.css
function HomeFoot() {
  const { pathname } = useLocation()
  return (
    <footer className={'main-foot' + (pathname === '/' ? ' on-dawn' : '')}>
      {pathname !== '/ledger' && <NavLink to="/ledger">The full ledger</NavLink>}
      <a href={REPO}>GitHub repo</a>
      <a href={`${REPO}/blob/main/DEVLOG.md`}>Devlog</a>
    </footer>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <RestoreScroll />
      <FogWipe />
      <SiteHeader />
      <Suspense fallback={<main className="ledger" id="content">Loading page…</main>}>
        <PageTitle />
        <Routes>
          <Route path="/" element={<Home25D />} />
          <Route path="/ledger" element={<Graveyard />} />
          <Route path="/score" element={<Navigate to="/ledger" replace />} />
          <Route path="/pkg/:name" element={<PackagePage />} />
          <Route path="/versioneer" element={<Versioneer />} />
          <Route path="/kiro" element={<Kiro />} />
          <Route path="*" element={<NotFound />} />
        </Routes>
        <HomeFoot />
      </Suspense>
    </BrowserRouter>
  )
}
