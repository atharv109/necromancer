import { lazy, Suspense, useLayoutEffect } from 'react'
import { BrowserRouter, NavLink, Route, Routes, useLocation, useNavigationType } from 'react-router-dom'
import Graveyard from './pages/Graveyard'
import Necropolis from './necropolis/Necropolis'

const Scoreboard = lazy(() => import('./pages/Scoreboard'))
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

export default function App() {
  return (
    <BrowserRouter>
      <RestoreScroll />
      <a className="skip-link" href="#content">Skip to content</a>
      <nav className="site-nav" aria-label="Necropolis">
        <NavLink className="brand" to="/" end>Necromancer</NavLink>
        <NavLink to="/score">The Register</NavLink>
        <NavLink to="/versioneer">The Crypt</NavLink>
        <NavLink to="/kiro">The Grimoire</NavLink>
        <a href={`${REPO}/blob/main/DEVLOG.md`}>Devlog</a>
      </nav>
      <Suspense fallback={<main className="ledger" id="content">Loading page…</main>}>
        <Routes>
          <Route path="/" element={<Necropolis />} />
          <Route path="/ledger" element={<Graveyard />} />
          <Route path="/score" element={<Scoreboard />} />
          <Route path="/pkg/:name" element={<PackagePage />} />
          <Route path="/versioneer" element={<Versioneer />} />
          <Route path="/kiro" element={<Kiro />} />
          <Route path="*" element={<main className="ledger" id="content"><h1>Page not found</h1></main>} />
        </Routes>
        <footer className="main-foot">
          <NavLink to="/ledger">The full ledger</NavLink>
          <a href={REPO}>GitHub repo</a>
          <a href={`${REPO}/blob/main/DEVLOG.md`}>Devlog</a>
          <span>3D models: Kenney Graveyard Kit (CC0) · ground texture: Poly Haven (CC0)</span>
        </footer>
      </Suspense>
    </BrowserRouter>
  )
}
