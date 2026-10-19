import { Link } from 'react-router-dom'
import { useStudentAuth } from '../../context/StudentAuthContext.jsx'
import Avatar from '../../components/Avatar.jsx'
import AssistantChat from '../../components/AssistantChat.jsx'

const LINKS = [
  ['/student/jobs', 'Search jobs', 'Find openings by title, company, category, or city.'],
  ['/student/applications', 'My applications', 'Track the status of jobs you applied to.'],
  ['/student/events', 'Events', 'Browse upcoming events and register.'],
  ['/student/students', 'Students', 'Find other students by name, college, or major.'],
  ['/student/preferences', 'Preferences', 'Tell us what you are looking for.'],
  ['/student/profile', 'My profile', 'Update your details and profile picture.'],
]

export default function StudentDashboard() {
  const { student } = useStudentAuth()
  const firstName = (student.name || '').split(' ')[0]
  return (
    <div className="container hs-page" style={{ maxWidth: 1180 }}>
      <div className="hs-card p-4 mb-4 d-flex align-items-center gap-3">
        <Avatar src={student.profile_picture} name={student.name} size={64} />
        <div>
          <h2 className="hs-page-title mb-1">Welcome back, {firstName}</h2>
          <div className="text-muted">{[student.college_name, student.major].filter(Boolean).join(' · ') || 'Complete your profile to get better results.'}</div>
        </div>
      </div>
      <div className="row g-4">
        <div className="col-lg-7">
          <div className="row g-3">
            {LINKS.map(([to, title, blurb]) => (
              <div className="col-sm-6" key={to}>
                <Link to={to} className="hs-card hs-job-card h-100 mb-0">
                  <h5 className="mb-1" style={{ fontSize: '1.05rem' }}>{title}</h5>
                  <p className="hs-meta mb-0">{blurb}</p>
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
