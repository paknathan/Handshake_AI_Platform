import { Link } from 'react-router-dom'
import { useStudentAuth } from '../../context/StudentAuthContext.jsx'
import AssistantChat from '../../components/AssistantChat.jsx'

const LINKS = [
  ['/student/jobs', 'Search jobs', 'Find openings by title, company, category, or city.'],
  ['/student/applications', 'My applications', 'Track the status of jobs you applied to.'],
  ['/student/events', 'Events', 'Browse upcoming events and register.'],
  ['/student/students', 'Students', 'Find other students by name, college, or major.'],
  ['/student/profile', 'My profile', 'Update your details and profile picture.'],
]

export default function StudentDashboard() {
  const { student } = useStudentAuth()
  return (
    <div className="container">
      <h2 className="mt-4 mb-3">Welcome, {student.name}</h2>
      <div className="row g-4">
        <div className="col-lg-7">
          <div className="row g-3">
            {LINKS.map(([to, title, blurb]) => (
              <div className="col-sm-6" key={to}>
                <Link to={to} className="card h-100 text-decoration-none text-body">
                  <div className="card-body">
                    <h5 className="card-title">{title}</h5>
                    <p className="card-text text-muted mb-0">{blurb}</p>
                  </div>
                </Link>
              </div>
            ))}
          </div>
        </div>
        <div className="col-lg-5">
          <AssistantChat />
        </div>
      </div>
    </div>
  )
}
