import { Routes, Route, Link, Navigate } from 'react-router-dom'
import { CompanyAuthProvider, useCompanyAuth } from '../context/CompanyAuthContext.jsx'
import CompanyProtectedRoute from '../components/CompanyProtectedRoute.jsx'
import CompanySignup from './company/CompanySignup.jsx'
import CompanyLogin from './company/CompanyLogin.jsx'
import CompanyProfile from './company/CompanyProfile.jsx'
import CompanyJobs from './company/CompanyJobs.jsx'
import JobApplicants from './company/JobApplicants.jsx'
import CompanyStudents from './company/CompanyStudents.jsx'
import CompanyStudentProfile from './company/CompanyStudentProfile.jsx'
import CompanyEvents from './company/CompanyEvents.jsx'
import EventRegistrants from './company/EventRegistrants.jsx'

function CompanyNav() {
  const { company, logout } = useCompanyAuth()
  if (!company) return null
  return (
    <nav className="navbar navbar-expand bg-light border-bottom px-3 mb-2">
      <span className="navbar-brand">{company.name}</span>
      <div className="navbar-nav">
        <Link className="nav-link" to="/company/jobs">Jobs</Link>
        <Link className="nav-link" to="/company/students">Students</Link>
        <Link className="nav-link" to="/company/events">Events</Link>
        <Link className="nav-link" to="/company/profile">Profile</Link>
        <button className="btn btn-outline-secondary btn-sm ms-2" onClick={logout}>Log out</button>
      </div>
    </nav>
  )
}

function CompanyIndex() {
  const { company, loading } = useCompanyAuth()
  if (loading) return <p className="p-3">Loading...</p>
  return <Navigate to={company ? '/company/jobs' : '/company/login'} replace />
}

const guard = (page) => <CompanyProtectedRoute>{page}</CompanyProtectedRoute>

/** Everything under /company/*, wrapped in its own auth context. */
export default function CompanyHome() {
  return (
    <CompanyAuthProvider>
      <CompanyNav />
      <Routes>
        <Route index element={<CompanyIndex />} />
        <Route path="signup" element={<CompanySignup />} />
        <Route path="login" element={<CompanyLogin />} />
        <Route path="profile" element={guard(<CompanyProfile />)} />
        <Route path="jobs" element={guard(<CompanyJobs />)} />
        <Route path="jobs/:jobId/applicants" element={guard(<JobApplicants />)} />
        <Route path="students" element={guard(<CompanyStudents />)} />
        <Route path="students/:studentId" element={guard(<CompanyStudentProfile />)} />
        <Route path="events" element={guard(<CompanyEvents />)} />
        <Route path="events/:eventId/registrations" element={guard(<EventRegistrants />)} />
      </Routes>
    </CompanyAuthProvider>
  )
}
