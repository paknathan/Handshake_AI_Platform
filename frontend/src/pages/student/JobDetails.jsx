import { useEffect, useState } from 'react'
import { useParams, Link } from 'react-router-dom'
import { useDispatch, useSelector } from 'react-redux'
import { fetchJob, selectJobDetail, selectJobDetailStatus } from '../../store/jobsSlice.js'
import { applyToJob, fetchApplications, selectApplicationsState, selectHasApplied } from '../../store/applicationsSlice.js'
import { fetchSavedJobs, saveJob, selectIsSaved, selectSavedState, unsaveJob } from '../../store/savedSlice.js'
import CompanyTile from '../../components/CompanyTile.jsx'
import errorMessage from '../../utils/errorMessage.js'
import { categoryLabel, formatDate, formatSalary } from '../../utils/format.js'

export default function JobDetails() {
  const { jobId } = useParams()
  const dispatch = useDispatch()
  const job = useSelector((state) => selectJobDetail(state, jobId))
  const notFound = useSelector((state) => selectJobDetailStatus(state, jobId)) === 'failed'
  const applied = useSelector((state) => selectHasApplied(state, jobId))
  const saved = useSelector((state) => selectIsSaved(state, jobId))
  const applicationsStatus = useSelector(selectApplicationsState).status
  const savedStatus = useSelector(selectSavedState).status
  const [resumeFile, setResumeFile] = useState(null)
  const [message, setMessage] = useState('')
  const [messageType, setMessageType] = useState('success')
  const [applying, setApplying] = useState(false)
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    dispatch(fetchJob(jobId)) // always refresh the details (deadline, description may have changed)
  }, [jobId, dispatch])

  useEffect(() => {
    // whether this job is already applied to / saved comes from the applications and saved slices
    if (applicationsStatus === 'idle') dispatch(fetchApplications())
    if (savedStatus === 'idle') dispatch(fetchSavedJobs())
  }, [applicationsStatus, savedStatus, dispatch])

  async function handleApply(e) {
    e.preventDefault()
    if (!resumeFile) {
      setMessage('Please choose a PDF resume first.')
      setMessageType('danger')
      return
    }
    setApplying(true)
    setMessage('')
    try {
      await dispatch(applyToJob({ jobId, file: resumeFile })).unwrap()
      setMessage('Applied! Your application is queued and will appear in My Applications in a moment.')
      setMessageType('success')
    } catch (err) {
      setMessage(errorMessage(err, 'Application failed'))
      setMessageType('danger')
    } finally {
      setApplying(false)
    }
  }

  async function toggleSaved() {
    setSaving(true)
    try {
      await dispatch(saved ? unsaveJob(job.id) : saveJob(job)).unwrap()
    } catch (err) {
      setMessage(errorMessage(err, 'Could not update your saved jobs'))
      setMessageType('danger')
    } finally {
      setSaving(false)
    }
  }

  if (notFound) return <div className="container hs-page"><p>Job not found.</p><Link to="/student/jobs">&larr; Back to jobs</Link></div>
  if (!job) return <p className="p-4">Loading...</p>

  return (
    <div className="container hs-page" style={{ maxWidth: 1080 }}>
      <p className="mb-3"><Link to="/student/jobs">&larr; Back to jobs</Link></p>

      <div className="hs-card p-4 mb-4">
        <div className="d-flex gap-3 align-items-start">
          <CompanyTile name={job.company_name} size={64} />
          <div>
            <h2 className="mb-1" style={{ fontSize: '1.6rem' }}>{job.title}</h2>
            <div className="hs-meta mb-2">{[job.company_name, job.location].filter(Boolean).join(' · ')}</div>
            <div className="d-flex flex-wrap gap-2">
              <span className="hs-chip">{categoryLabel(job.category)}</span>
              {formatSalary(job.salary) && <span className="hs-chip muted">{formatSalary(job.salary)}</span>}
              {job.posting_date && <span className="hs-chip muted">Posted {formatDate(job.posting_date)}</span>}
              {job.deadline && <span className="hs-chip muted">Apply by {formatDate(job.deadline)}</span>}
            </div>
          </div>
        </div>
      </div>

      <div className="row g-4">
        <div className="col-lg-8">
          <div className="hs-card p-4 mb-4">
            <h5>About the job</h5>
            <p className="mb-0" style={{ whiteSpace: 'pre-wrap' }}>{job.description || 'No description provided.'}</p>
          </div>
          <div className="hs-card p-4">
            <h5>About {job.company_name}</h5>
            <p className="mb-2">{job.company_description || '—'}</p>
            {job.company_contact_info && <p className="hs-meta mb-0">Contact: {job.company_contact_info}</p>}
          </div>
        </div>

        <div className="col-lg-4">
          <div className="hs-card p-4 hs-sticky-pane">
            <button className={`btn w-100 mb-3 ${saved ? 'btn-outline-secondary' : 'btn-outline-primary'}`} onClick={toggleSaved} disabled={saving}>
              {saved ? '★ Saved (click to remove)' : '☆ Save job'}
            </button>
            <h5>Apply</h5>
            <p className="text-muted small">Upload your resume as a PDF. You can apply to each job once.</p>
            {applied && !message && <div className="alert alert-info">You have applied to this job.</div>}
            {message && <div className={`alert alert-${messageType}`}>{message}</div>}
            <form onSubmit={handleApply}>
              <div className="mb-3">
                <input
                  className="form-control"
                  type="file"
                  accept="application/pdf"
                  aria-label="Resume (PDF)"
                  onChange={(e) => setResumeFile(e.target.files[0])}
                />
              </div>
              <button className="btn btn-primary w-100" type="submit" disabled={applying || applied}>
                {applying ? 'Applying...' : 'Apply'}
              </button>
            </form>
          </div>
        </div>
      </div>
    </div>
  )
}
