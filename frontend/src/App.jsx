import { Routes, Route, Link } from 'react-router-dom'
import StudentHome from './pages/StudentHome.jsx'
import CompanyHome from './pages/CompanyHome.jsx'

/**
 * Week 1 scope: routing shell only, splitting Student vs. Company personas.
 * Week 2: the student side (/student/*) is now fully built out -- see
 * StudentHome.jsx for its nested routes. Company side is still a
 * placeholder, built in a later step.
 */
function App() {
  return (
    <div>
      <nav className="p-2">
        <Link to="/student">Student</Link> | <Link to="/company">Company</Link>
      </nav>
      <Routes>
        <Route path="/student/*" element={<StudentHome />} />
        <Route path="/company" element={<CompanyHome />} />
        <Route path="/" element={<h1 className="p-3">Handshake — Pair 05</h1>} />
      </Routes>
    </div>
  )
}

export default App
