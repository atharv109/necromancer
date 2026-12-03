import { Link } from 'react-router-dom'
import { SubPage } from './SubPage'
import './record.css'

export default function NotFound() {
  return (
    <SubPage grainId="missing-grain" className="missing-page">
      <div className="record">
        <section className="stone-panel">
          <h1 className="ledger-title">Nothing is buried here</h1>
          <div className="missing-links">
            <Link className="tap" to="/">Return home</Link>
            <Link className="tap" to="/ledger">Visit the Register</Link>
          </div>
        </section>
      </div>
    </SubPage>
  )
}
