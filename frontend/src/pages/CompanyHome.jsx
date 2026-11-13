import { Routes, Route, Navigate, useNavigate } from 'react-router-dom'
import { useAuthBootstrap, useCompanyAuth } from '../store/authHooks.js'
import CompanyProtectedRoute from '../components/CompanyProtectedRoute.jsx'
import AppNavbar from '../components/AppNavbar.jsx'
import CompanySignup from './company/CompanySignup.jsx'
import CompanyLogin from './company/CompanyLogin.jsx'
import CompanyProfile from './company/CompanyProfile.jsx'
import CompanyJobs from './company/CompanyJobs.jsx'
import JobApplicants from './company/JobApplicants.jsx'
import CompanyStudents from './company/CompanyStudents.jsx'
import CompanyStudentProfile from './company/CompanyStudentProfile.jsx'
import CompanyEvents from './company/CompanyEvents.jsx'
import EventRegistrants from './company/EventRegistrants.jsx'

const COMPANY_LINKS = [
  { to: '/company/jobs', label: 'Jobs' },
  { to: '/company/students', label: 'Students' },
  { to: '/company/events', label: 'Events' },
]
const COMPANY_MENU = [{ to: '/company/profile', label: 'Company profile' }]

function CompanyNav() {
  const { company, logout } = useCompanyAuth()
  const navigate = useNavigate()
  async function handleLogout() {
    await logout()
    navigate('/company/login')
  }
  return (
    <AppNavbar
      homeTo={company ? '/company/jobs' : '/'}
      links={COMPANY_LINKS}
      menuItems={COMPANY_MENU}
      user={company && { name: company.name, picture: company.profile_picture }}
      onLogout={handleLogout}
      switcher={{ to: '/student/login', label: 'For students' }}
    />
  )
}

function CompanyIndex() {
  const { company, loading } = useCompanyAuth()
  if (loading) return <p className="p-3">Loading...</p>
  return <Navigate to={company ? '/company/jobs' : '/company/login'} replace />
}

const guard = (page) => <CompanyProtectedRoute>{page}</CompanyProtectedRoute>

/** Everything under /company/*. Who is logged in comes from the Redux auth slice (checked once on load). */
export default function CompanyHome() {
  useAuthBootstrap()
  return (
    <>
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
    </>
  )
}
