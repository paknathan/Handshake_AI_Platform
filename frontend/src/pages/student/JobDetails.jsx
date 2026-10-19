import { useEffect, useState } from 'react'
import { useParams, Link } from 'react-router-dom'
import apiClient from '../../api/client.js'
import CompanyTile from '../../components/CompanyTile.jsx'
import errorMessage from '../../utils/errorMessage.js'
import { categoryLabel, formatDate, formatSalary } from '../../utils/format.js'

export default function JobDetails() {
  const { jobId } = useParams()
  const [job, setJob] = useState(null)
  const [notFound, setNotFound] = useState(false)
  const [resumeFile, setResumeFile] = useState(null)
  const [message, setMessage] = useState('')
  const [messageType, setMessageType] = useState('success')
  const [applying, setApplying] = useState(false)

  useEffect(() => {
    apiClient
      .get(`/jobs/${jobId}`)
      .then((res) => setJob(res.data))
      .catch(() => setNotFound(true))
  }, [jobId])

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
      const formData = new FormData()
      formData.append('resume', resumeFile)
      // Don't set Content-Type manually -- the browser adds the
      // multipart boundary automatically for FormData bodies.
      await apiClient.post(`/jobs/${jobId}/apply`, formData)
      setMessage('Applied successfully!')
      setMessageType('success')
    } catch (err) {
      setMessage(errorMessage(err, 'Application failed'))
      setMessageType('danger')
    } finally {
      setApplying(false)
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
            <h5>Apply</h5>
            <p className="text-muted small">Upload your resume as a PDF. You can apply to each job once.</p>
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
              <button className="btn btn-primary w-100" type="submit" disabled={applying}>
                {applying ? 'Applying...' : 'Apply'}
              </button>
            </form>
          </div>
        </div>
      </div>
    </div>
  )
}
