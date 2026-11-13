import { useEffect } from 'react'
import { Link } from 'react-router-dom'
import { useDispatch, useSelector } from 'react-redux'
import { useStudentAuth } from '../../store/authHooks.js'
import { fetchApplications, selectApplicationCounts, selectApplicationsState } from '../../store/applicationsSlice.js'
import { fetchSavedJobs, selectSavedJobs, selectSavedState, unsaveJob } from '../../store/savedSlice.js'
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

/** Saved jobs (Redux saved slice): from the Save button on a job, or saved by the assistant after you approved it. */
function SavedJobs() {
  const dispatch = useDispatch()
  const jobs = useSelector(selectSavedJobs)
  const { status, error } = useSelector(selectSavedState)

  useEffect(() => {
    if (status === 'idle') dispatch(fetchSavedJobs())
  }, [status, dispatch])

  return (
    <div className="hs-card p-4 mt-4">
      <h5 className="mb-3" style={{ fontSize: '1.05rem' }}>Saved jobs {jobs && <span className="text-muted">({jobs.length})</span>}</h5>
      {error && <div className="alert alert-danger py-2">{error}</div>}
      {!jobs && !error && <p className="text-muted mb-0">Loading...</p>}
      {jobs && jobs.length === 0 && <p className="hs-meta mb-0">No saved jobs yet. Use “Save job” on a job, or ask the assistant to save one.</p>}
      {jobs && jobs.map((j) => (
        <div key={j.id} className="d-flex align-items-center gap-2 mb-2">
          <Link to={`/student/jobs/${j.id}`} className="flex-grow-1 min-w-0">
            <span className="fw-semibold">{j.title}</span> <span className="hs-meta">· {j.company_name}</span>
          </Link>
          <button className="btn btn-sm btn-outline-secondary" onClick={() => dispatch(unsaveJob(j.id))} aria-label={`Remove ${j.title}`}>
            Remove
          </button>
        </div>
      ))}
    </div>
  )
}

export default function StudentDashboard() {
  const { student } = useStudentAuth()
  const dispatch = useDispatch()
  const counts = useSelector(selectApplicationCounts)
  const applicationsStatus = useSelector(selectApplicationsState).status
  const firstName = (student.name || '').split(' ')[0]

  useEffect(() => {
    if (applicationsStatus === 'idle') dispatch(fetchApplications())
  }, [applicationsStatus, dispatch])

  const blurb = (to, text) =>
    to === '/student/applications' && applicationsStatus === 'succeeded'
      ? `${counts.total} application${counts.total === 1 ? '' : 's'}: ${counts.Pending} pending, ${counts.Reviewed} reviewed, ${counts.Declined} declined.`
      : text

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
            {LINKS.map(([to, title, text]) => (
              <div className="col-sm-6" key={to}>
                <Link to={to} className="hs-card hs-job-card h-100 mb-0">
                  <h5 className="mb-1" style={{ fontSize: '1.05rem' }}>{title}</h5>
                  <p className="hs-meta mb-0">{blurb(to, text)}</p>
                </Link>
              </div>
            ))}
          </div>
          <SavedJobs />
        </div>
        <div className="col-lg-5">
          <AssistantChat />
        </div>
      </div>
    </div>
  )
}
