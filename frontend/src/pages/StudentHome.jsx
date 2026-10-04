import { Routes, Route, Link, Navigate } from 'react-router-dom'
import { StudentAuthProvider, useStudentAuth } from '../context/StudentAuthContext.jsx'
import ProtectedRoute from '../components/ProtectedRoute.jsx'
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

function StudentNav() {
  const { student, logout } = useStudentAuth()
  if (!student) return null
  return (
    <nav className="navbar navbar-expand bg-light border-bottom px-3 mb-2">
      <span className="navbar-brand">Hi, {student.name}</span>
      <div className="navbar-nav">
        <Link className="nav-link" to="/student/home">Home</Link>
        <Link className="nav-link" to="/student/profile">Profile</Link>
        <Link className="nav-link" to="/student/jobs">Jobs</Link>
        <Link className="nav-link" to="/student/applications">My Applications</Link>
        <Link className="nav-link" to="/student/events">Events</Link>
        <Link className="nav-link" to="/student/registrations">My Registrations</Link>
        <Link className="nav-link" to="/student/students">Students</Link>
        <button className="btn btn-outline-secondary btn-sm ms-2" onClick={logout}>Log out</button>
      </div>
    </nav>
  )
}

function StudentIndex() {
  const { student, loading } = useStudentAuth()
  if (loading) return <p className="p-3">Loading...</p>
  return <Navigate to={student ? '/student/home' : '/student/login'} replace />
}

/** Everything under /student/*, wrapped in its own auth context. */
export default function StudentHome() {
  return (
    <StudentAuthProvider>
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
      </Routes>
    </StudentAuthProvider>
  )
}
