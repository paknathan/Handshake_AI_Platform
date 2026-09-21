import { Routes, Route, Link } from 'react-router-dom'
import StudentHome from './pages/StudentHome.jsx'
import CompanyHome from './pages/CompanyHome.jsx'

/**
 * Week 1 scope: routing shell only, splitting Student vs. Company personas.
 * Real pages (signup, login, profile, job search, etc.) are built in
 * Week 2+ per the Part A feature list.
 */
function App() {
  return (
    <div>
      <nav>
        <Link to="/student">Student</Link> | <Link to="/company">Company</Link>
      </nav>
      <Routes>
        <Route path="/student" element={<StudentHome />} />
        <Route path="/company" element={<CompanyHome />} />
        <Route path="/" element={<h1>Handshake — Pair 05</h1>} />
      </Routes>
    </div>
  )
}

export default App
