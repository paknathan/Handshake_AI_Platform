import { Navigate } from 'react-router-dom'
import { useCompanyAuth } from '../context/CompanyAuthContext.jsx'

/** Redirects to /company/login unless a company is logged in. */
export default function CompanyProtectedRoute({ children }) {
  const { company, loading } = useCompanyAuth()

  if (loading) return <p className="p-3">Loading...</p>
  if (!company) return <Navigate to="/company/login" replace />
  return children
}
