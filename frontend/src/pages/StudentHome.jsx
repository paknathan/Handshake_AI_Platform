import { Routes, Route, Navigate, useNavigate } from 'react-router-dom'
import { useAuthBootstrap, useStudentAuth } from '../store/authHooks.js'
import ProtectedRoute from '../components/ProtectedRoute.jsx'
import AppNavbar from '../components/AppNavbar.jsx'
import StudentSignup from './student/StudentSignup.jsx'
import StudentLogin from './student/StudentLogin.jsx'
import StudentProfile from './student/StudentProfile.jsx'
import JobSearch from './student/JobSearch.jsx'
import JobDetails from './student/JobDetails.jsx'
import MyApplications from './student/MyApplications.jsx'
import EventsBrowse from './student/EventsBrowse.jsx'
import EventDetails from './student/EventDetails.jsx'
import MyRegistrations from './student/MyRegistrations.jsx'
import StudentDashboard from './student/StudentDashboard.jsx'
import StudentsBrowse from './student/StudentsBrowse.jsx'
import StudentPublicProfile from './student/StudentPublicProfile.jsx'
import StudentPreferences from './student/StudentPreferences.jsx'

const STUDENT_LINKS = [
  { to: '/student/home', label: 'Home' },
  { to: '/student/jobs', label: 'Jobs' },
  { to: '/student/events', label: 'Events' },
  { to: '/student/students', label: 'Students' },
  { to: '/student/applications', label: 'Applications' },
  { to: '/student/registrations', label: 'Registrations' },
]
const STUDENT_MENU = [
  { to: '/student/profile', label: 'My profile' },
  { to: '/student/preferences', label: 'Preferences' },
]

function StudentNav() {
  const { student, logout } = useStudentAuth()
  const navigate = useNavigate()
  async function handleLogout() {
    await logout()
    navigate('/student/login')
  }
  return (
    <AppNavbar
      homeTo={student ? '/student/home' : '/'}
      links={STUDENT_LINKS}
      menuItems={STUDENT_MENU}
      user={student && { name: student.name, picture: student.profile_picture }}
      onLogout={handleLogout}
      search={{ placeholder: 'Search jobs', onSubmit: (q) => navigate(q ? `/student/jobs?q=${encodeURIComponent(q)}` : '/student/jobs') }}
      switcher={{ to: '/company/login', label: 'For employers' }}
    />
  )
}

function StudentIndex() {
  const { student, loading } = useStudentAuth()
  if (loading) return <p className="p-3">Loading...</p>
  return <Navigate to={student ? '/student/home' : '/student/login'} replace />
}

/** Everything under /student/*. Who is logged in comes from the Redux auth slice (checked once on load). */
export default function StudentHome() {
  useAuthBootstrap()
  return (
    <>
      <StudentNav />
      <Routes>
        <Route index element={<StudentIndex />} />
        <Route path="signup" element={<StudentSignup />} />
        <Route path="login" element={<StudentLogin />} />
        <Route path="home" element={<ProtectedRoute><StudentDashboard /></ProtectedRoute>} />
        <Route path="profile" element={<ProtectedRoute><StudentProfile /></ProtectedRoute>} />
        <Route path="jobs" element={<ProtectedRoute><JobSearch /></ProtectedRoute>} />
        <Route path="jobs/:jobId" element={<ProtectedRoute><JobDetails /></ProtectedRoute>} />
        <Route path="applications" element={<ProtectedRoute><MyApplications /></ProtectedRoute>} />
        <Route path="events" element={<ProtectedRoute><EventsBrowse /></ProtectedRoute>} />
        <Route path="events/:eventId" element={<ProtectedRoute><EventDetails /></ProtectedRoute>} />
        <Route path="registrations" element={<ProtectedRoute><MyRegistrations /></ProtectedRoute>} />
        <Route path="students" element={<ProtectedRoute><StudentsBrowse /></ProtectedRoute>} />
        <Route path="students/:studentId" element={<ProtectedRoute><StudentPublicProfile /></ProtectedRoute>} />
        <Route path="preferences" element={<ProtectedRoute><StudentPreferences /></ProtectedRoute>} />
      </Routes>
    </>
  )
}
