import { Navigate } from 'react-router-dom'
import { useStudentAuth } from '../context/StudentAuthContext.jsx'

/** Redirects to /student/login unless a student is logged in. */
export default function ProtectedRoute({ children }) {
  const { student, loading } = useStudentAuth()

  if (loading) return <p className="p-3">Loading...</p>
  if (!student) return <Navigate to="/student/login" replace />
  return children
}
