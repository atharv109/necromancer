import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { Graveyard } from './pages/Graveyard'
import { PackagePage } from './pages/PackagePage'

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Graveyard />} />
        <Route path="/pkg/:name" element={<PackagePage />} />
      </Routes>
    </BrowserRouter>
  )
}
