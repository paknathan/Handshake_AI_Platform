import { useEffect, useState } from 'react'
import { useParams, Link } from 'react-router-dom'
import apiClient from '../../api/client.js'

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
      setMessage(err.response?.data?.detail || 'Application failed')
      setMessageType('danger')
    } finally {
      setApplying(false)
    }
  }

  if (notFound) return <div className="container mt-4"><p>Job not found.</p></div>
  if (!job) return <p className="p-3">Loading...</p>

  return (
    <div className="container" style={{ maxWidth: 700 }}>
      <p className="mt-4"><Link to="/student/jobs">&larr; Back to search</Link></p>
      <h2>{job.title}</h2>
      <h5 className="text-muted">{job.company_name} — {job.location}</h5>
      <p>
        <strong>Category:</strong> {job.category.replace('_', ' ')} &nbsp;|&nbsp;
        <strong> Salary:</strong> {job.salary} &nbsp;|&nbsp;
        <strong> Deadline:</strong> {job.deadline}
      </p>
      <p>{job.description}</p>
      <hr />
      <h5>About {job.company_name}</h5>
      <p>{job.company_description}</p>
      <p><strong>Contact:</strong> {job.company_contact_info}</p>
      <hr />

      <h5>Apply</h5>
      {message && <div className={`alert alert-${messageType}`}>{message}</div>}
      <form onSubmit={handleApply}>
        <div className="mb-3">
          <label className="form-label">Resume (PDF)</label>
          <input
            className="form-control"
            type="file"
            accept="application/pdf"
            onChange={(e) => setResumeFile(e.target.files[0])}
          />
        </div>
        <button className="btn btn-primary" type="submit" disabled={applying}>
          {applying ? 'Applying...' : 'Apply'}
        </button>
      </form>
    </div>
  )
}
