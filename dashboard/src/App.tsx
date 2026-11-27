import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { Graveyard } from './pages/Graveyard'
import { PackagePage } from './pages/PackagePage'
import { Scoreboard } from './pages/Scoreboard'

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Graveyard />} />
        <Route path="/score" element={<Scoreboard />} />
        <Route path="/pkg/:name" element={<PackagePage />} />
      </Routes>
    </BrowserRouter>
  )
}
