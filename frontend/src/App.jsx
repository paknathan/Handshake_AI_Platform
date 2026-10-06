import { Routes, Route, Link } from 'react-router-dom'
import StudentHome from './pages/StudentHome.jsx'
import CompanyHome from './pages/CompanyHome.jsx'

/**
 * Week 1 scope: routing shell only, splitting Student vs. Company personas.
 * Week 2: both sides are built out with their own nested routes -- see
 * StudentHome.jsx (/student/*) and CompanyHome.jsx (/company/*).
 */
function App() {
  return (
    <div>
      <nav className="p-2">
        <Link to="/student">Student</Link> | <Link to="/company">Company</Link>
      </nav>
      <Routes>
        <Route path="/student/*" element={<StudentHome />} />
        <Route path="/company/*" element={<CompanyHome />} />
        <Route path="/" element={<h1 className="p-3">Handshake — Pair 05</h1>} />
      </Routes>
    </div>
  )
}

export default App
