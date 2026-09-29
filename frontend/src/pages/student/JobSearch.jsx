import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import apiClient from '../../api/client.js'

const CATEGORIES = ['full_time', 'part_time', 'on_campus', 'internship']

export default function JobSearch() {
  const [q, setQ] = useState('')
  const [category, setCategory] = useState('')
  const [city, setCity] = useState('')
  const [jobs, setJobs] = useState(null)
  const [error, setError] = useState('')

  async function runSearch(e) {
    e?.preventDefault()
    setError('')
    try {
      const params = {}
      if (q) params.q = q
      if (category) params.category = category
      if (city) params.city = city
      const res = await apiClient.get('/jobs', { params })
      setJobs(res.data)
    } catch (err) {
      setError(err.response?.data?.detail || 'Search failed')
    }
  }

  // Run once on mount so the page isn't empty before the first search.
  useEffect(() => { runSearch() }, [])

  return (
    <div className="container">
      <h2 className="mt-4 mb-3">Search Jobs</h2>
      <form className="row g-2 mb-4" onSubmit={runSearch}>
        <div className="col-md-4">
          <input
            className="form-control"
            placeholder="Title or company"
            value={q}
            onChange={(e) => setQ(e.target.value)}
          />
        </div>
        <div className="col-md-3">
          <select className="form-select" value={category} onChange={(e) => setCategory(e.target.value)}>
            <option value="">All categories</option>
            {CATEGORIES.map((c) => (
              <option key={c} value={c}>{c.replace('_', ' ')}</option>
            ))}
          </select>
        </div>
        <div className="col-md-3">
          <input
            className="form-control"
            placeholder="City"
            value={city}
            onChange={(e) => setCity(e.target.value)}
          />
        </div>
        <div className="col-md-2">
          <button className="btn btn-primary w-100" type="submit">Search</button>
        </div>
      </form>

      {error && <div className="alert alert-danger">{error}</div>}

      {jobs && jobs.length === 0 && <p>No jobs match your search.</p>}

      {jobs && jobs.length > 0 && (
        <table className="table">
          <thead>
            <tr>
              <th>Title</th>
              <th>Company</th>
              <th>Location</th>
              <th>Category</th>
              <th>Salary</th>
              <th>Deadline</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {jobs.map((job) => (
              <tr key={job.id}>
                <td>{job.title}</td>
                <td>{job.company_name}</td>
                <td>{job.location}</td>
                <td>{job.category.replace('_', ' ')}</td>
                <td>{job.salary}</td>
                <td>{job.deadline}</td>
                <td><Link to={`/student/jobs/${job.id}`}>View</Link></td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  )
}
