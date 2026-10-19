import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import apiClient from '../../api/client.js'
import errorMessage from '../../utils/errorMessage.js'

const CATEGORIES = ['full_time', 'part_time', 'on_campus', 'internship']
const EMPTY = { title: '', category: 'full_time', posting_date: '', deadline: '', location: '', salary: '', description: '' }

/** Blank optional fields are left out so the backend applies its defaults. */
function buildPayload(form) {
  const payload = { title: form.title.trim(), category: form.category }
  if (form.posting_date) payload.posting_date = form.posting_date
  if (form.deadline) payload.deadline = form.deadline
  if (form.location.trim()) payload.location = form.location.trim()
  if (form.salary !== '') payload.salary = Number(form.salary)
  if (form.description.trim()) payload.description = form.description.trim()
  return payload
}

export default function CompanyJobs() {
  const [jobs, setJobs] = useState(null)
  const [loadError, setLoadError] = useState('')
  const [form, setForm] = useState(EMPTY)
  const [posting, setPosting] = useState(false)
  const [error, setError] = useState('')
  const [status, setStatus] = useState('')

  async function loadJobs() {
    try {
      const res = await apiClient.get('/companies/me/jobs')
      setJobs(res.data)
      setLoadError('')
    } catch (err) {
      setLoadError(errorMessage(err, 'Could not load your jobs'))
    }
  }

  useEffect(() => { loadJobs() }, [])

  function handleChange(e) {
    setForm({ ...form, [e.target.name]: e.target.value })
  }

  async function handleSubmit(e) {
    e.preventDefault()
    setError('')
    setStatus('')
    if (form.posting_date && form.deadline && form.deadline < form.posting_date) {
      setError('Deadline cannot be before the posting date.')
      return
    }
    setPosting(true)
    try {
      await apiClient.post('/companies/me/jobs', buildPayload(form))
      setForm(EMPTY)
      setStatus('Job posted.')
      await loadJobs()
    } catch (err) {
      setError(errorMessage(err, 'Could not post the job'))
    } finally {
      setPosting(false)
    }
  }

  return (
    <div className="container hs-page">
      <h2 className="hs-page-title mb-3">Post a Job</h2>
      {status && <div className="alert alert-success">{status}</div>}
      {error && <div className="alert alert-danger">{error}</div>}
      <div className="hs-card p-4 mb-5"><form className="row g-3" onSubmit={handleSubmit}>
        <div className="col-md-6">
          <label className="form-label">Title</label>
          <input className="form-control" name="title" value={form.title} onChange={handleChange} maxLength={150} required />
        </div>
        <div className="col-md-3">
          <label className="form-label">Category</label>
          <select className="form-select" name="category" value={form.category} onChange={handleChange}>
            {CATEGORIES.map((c) => <option key={c} value={c}>{c.replace('_', ' ')}</option>)}
          </select>
        </div>
        <div className="col-md-3">
          <label className="form-label">Location</label>
          <input className="form-control" name="location" value={form.location} onChange={handleChange} maxLength={120} />
        </div>
        <div className="col-md-3">
          <label className="form-label">Posting date <span className="text-muted small">(default today)</span></label>
          <input className="form-control" type="date" name="posting_date" value={form.posting_date} onChange={handleChange} />
        </div>
        <div className="col-md-3">
          <label className="form-label">Deadline</label>
          <input className="form-control" type="date" name="deadline" value={form.deadline} onChange={handleChange} />
        </div>
        <div className="col-md-3">
          <label className="form-label">Salary</label>
          <input className="form-control" type="number" name="salary" min="0" step="0.01" value={form.salary} onChange={handleChange} />
        </div>
        <div className="col-12">
          <label className="form-label">Description</label>
          <textarea className="form-control" rows={3} name="description" value={form.description} onChange={handleChange} />
        </div>
        <div className="col-12">
          <button className="btn btn-primary" type="submit" disabled={posting}>
            {posting ? 'Posting...' : 'Post job'}
          </button>
        </div>
      </form></div>

      <h3 className="mb-3">My Job Postings</h3>
      {loadError && <div className="alert alert-danger">{loadError}</div>}
      {!jobs && !loadError && <p>Loading...</p>}
      {jobs && jobs.length === 0 && <p>You haven't posted any jobs yet.</p>}
      {jobs && jobs.length > 0 && (
        <div className="hs-card hs-table-card"><table className="table align-middle">
          <thead>
            <tr>
              <th>Title</th>
              <th>Category</th>
              <th>Posted</th>
              <th>Deadline</th>
              <th>Location</th>
              <th>Salary</th>
              <th>Applicants</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {jobs.map((j) => (
              <tr key={j.id}>
                <td>{j.title}</td>
                <td>{j.category.replace('_', ' ')}</td>
                <td>{j.posting_date}</td>
                <td>{j.deadline}</td>
                <td>{j.location}</td>
                <td>{j.salary}</td>
                <td>{j.applicant_count}</td>
                <td><Link to={`/company/jobs/${j.id}/applicants`}>View applicants</Link></td>
              </tr>
            ))}
          </tbody>
        </table></div>
      )}
    </div>
  )
}
