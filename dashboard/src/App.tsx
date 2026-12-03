import { lazy, Suspense, useLayoutEffect } from 'react'
import { BrowserRouter, NavLink, Navigate, Route, Routes, useLocation, useNavigationType } from 'react-router-dom'
import Graveyard from './pages/Graveyard'
import Home25D from './home25d/Home25D'
import FogWipe from './world/FogWipe'

const PackagePage = lazy(() => import('./pages/PackagePage'))
const Kiro = lazy(() => import('./pages/Kiro'))
const Versioneer = lazy(() => import('./pages/Versioneer'))

const REPO = 'https://github.com/atharv109/necromancer'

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
      <a className="skip-link" href="#content">Skip to content</a>
      <nav className="site-nav" aria-label="Necropolis">
        <NavLink className="brand" to="/" end><img className="brand-icon" src="/brand/logo-128.png" alt="" width="36" height="36" /><span>Necromancer</span></NavLink>
        <NavLink to="/ledger"><span><span className="nav-the">The </span>Register</span></NavLink>
        <NavLink to="/versioneer"><span><span className="nav-the">The </span>Crypt</span></NavLink>
        <NavLink to="/kiro"><span><span className="nav-the">The </span>Grimoire</span></NavLink>
        <a href={`${REPO}/blob/main/DEVLOG.md`}>Devlog</a>
      </nav>
      <Suspense fallback={<main className="ledger" id="content">Loading page…</main>}>
        <Routes>
          <Route path="/" element={<Home25D />} />
          <Route path="/ledger" element={<Graveyard />} />
          <Route path="/score" element={<Navigate to="/ledger" replace />} />
          <Route path="/pkg/:name" element={<PackagePage />} />
          <Route path="/versioneer" element={<Versioneer />} />
          <Route path="/kiro" element={<Kiro />} />
          <Route path="*" element={<main className="ledger" id="content"><h1>Page not found</h1></main>} />
        </Routes>
        <HomeFoot />
      </Suspense>
    </BrowserRouter>
  )
}
