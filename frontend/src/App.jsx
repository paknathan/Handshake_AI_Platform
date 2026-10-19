import { Routes, Route, Navigate } from 'react-router-dom'
import Landing from './pages/Landing.jsx'
import StudentHome from './pages/StudentHome.jsx'
import CompanyHome from './pages/CompanyHome.jsx'

/**
 * Public landing page at "/", then one nested router per persona -- see
 * StudentHome.jsx (/student/*) and CompanyHome.jsx (/company/*). Each area
 * draws its own top navigation bar.
 */
function App() {
  return (
    <Routes>
      <Route path="/" element={<Landing />} />
      <Route path="/student/*" element={<StudentHome />} />
      <Route path="/company/*" element={<CompanyHome />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}

export default App
