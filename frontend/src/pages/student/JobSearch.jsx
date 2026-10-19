import { useEffect, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import apiClient from '../../api/client.js'
import CompanyTile from '../../components/CompanyTile.jsx'
import errorMessage from '../../utils/errorMessage.js'
import { categoryLabel, formatDate, formatSalary } from '../../utils/format.js'

const CATEGORIES = ['full_time', 'part_time', 'on_campus', 'internship']

/**
 * Job search: filter bar on top, results on the left, and a preview of the
 * selected job on the right. On small screens there is no preview pane, so a
 * click opens the full details page instead.
 */
export default function JobSearch() {
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const urlQ = params.get('q') ?? '' // set by the search box in the top bar

  const [q, setQ] = useState(urlQ)
  const [category, setCategory] = useState('')
  const [city, setCity] = useState('')
  const [jobs, setJobs] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const [selectedId, setSelectedId] = useState(null)
  const [detail, setDetail] = useState(null)
  const [detailError, setDetailError] = useState('')

  async function runSearch(overrides = {}) {
    const f = { q, category, city, ...overrides }
    setError('')
    setLoading(true)
    try {
      const query = {}
      if (f.q.trim()) query.q = f.q.trim()
      if (f.category) query.category = f.category
      if (f.city.trim()) query.city = f.city.trim()
      const res = await apiClient.get('/jobs', { params: query })
      setJobs(res.data)
      // keep the current selection if it's still in the results, else pick the first
      setSelectedId((prev) => (res.data.some((j) => j.id === prev) ? prev : res.data[0]?.id ?? null))
    } catch (err) {
      setError(errorMessage(err, 'Search failed'))
    } finally {
      setLoading(false)
    }
  }

  // Runs on first load and whenever the top-bar search changes the URL.
  useEffect(() => {
    setQ(urlQ)
    runSearch({ q: urlQ })
  }, [urlQ]) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (selectedId == null) {
      setDetail(null)
      return
    }
    setDetail(null)
    setDetailError('')
    apiClient
      .get(`/jobs/${selectedId}`)
      .then((res) => setDetail(res.data))
      .catch((err) => setDetailError(errorMessage(err, 'Could not load this job')))
  }, [selectedId])

  function openJob(id) {
    if (window.matchMedia('(min-width: 992px)').matches) setSelectedId(id)
    else navigate(`/student/jobs/${id}`)
  }

  return (
    <div className="container hs-page" style={{ maxWidth: 1180 }}>
      <h2 className="hs-page-title">Jobs</h2>
      <p className="hs-page-sub">Search openings and internships, then apply with your resume.</p>

      <form className="hs-filterbar" onSubmit={(e) => { e.preventDefault(); runSearch() }}>
        <input className="form-control hs-grow" placeholder="Search by job title or company" aria-label="Job title or company" value={q} onChange={(e) => setQ(e.target.value)} />
        <select className="form-select" aria-label="Job type" value={category} onChange={(e) => setCategory(e.target.value)}>
          <option value="">All job types</option>
          {CATEGORIES.map((c) => <option key={c} value={c}>{categoryLabel(c)}</option>)}
        </select>
        <input className="form-control" placeholder="City" aria-label="City" value={city} onChange={(e) => setCity(e.target.value)} />
        <button className="btn btn-primary" type="submit" disabled={loading}>{loading ? 'Searching...' : 'Search'}</button>
      </form>

      {error && <div className="alert alert-danger">{error}</div>}
      {jobs && jobs.length === 0 && !error && (
        <div className="hs-card p-4 text-center text-muted">No jobs match your search. Try different keywords or filters.</div>
      )}

      {jobs && jobs.length > 0 && (
        <div className="row g-4">
          <div className="col-lg-5">
            <div className="text-muted small mb-2">{jobs.length} job{jobs.length === 1 ? '' : 's'}</div>
            {jobs.map((job) => (
              <div
                key={job.id}
                className={`hs-job-card${job.id === selectedId ? ' selected' : ''}`}
                role="button"
                tabIndex={0}
                onClick={() => openJob(job.id)}
                onKeyDown={(e) => { if (e.key === 'Enter') openJob(job.id) }}
              >
                <div className="d-flex gap-3">
                  <CompanyTile name={job.company_name} />
                  <div className="min-w-0">
                    <p className="hs-job-title">{job.title}</p>
                    <div className="hs-meta">{job.company_name}</div>
                    <div className="hs-meta">{[job.location, categoryLabel(job.category)].filter(Boolean).join(' · ')}</div>
                    <div className="hs-meta">
                      {[formatSalary(job.salary), job.deadline && `Apply by ${formatDate(job.deadline)}`].filter(Boolean).join(' · ')}
                    </div>
                  </div>
                </div>
              </div>
            ))}
          </div>

          <div className="col-lg-7 d-none d-lg-block">
            <div className="hs-card hs-sticky-pane p-4">
              {detailError && <div className="alert alert-danger mb-0">{detailError}</div>}
              {!detail && !detailError && <p className="text-muted mb-0">Loading...</p>}
              {detail && (
                <>
                  <div className="d-flex gap-3 align-items-start mb-3">
                    <CompanyTile name={detail.company_name} size={56} />
                    <div>
                      <h3 className="mb-1" style={{ fontSize: '1.35rem' }}>{detail.title}</h3>
                      <div className="hs-meta">{[detail.company_name, detail.location].filter(Boolean).join(' · ')}</div>
                    </div>
                  </div>
                  <div className="d-flex flex-wrap gap-2 mb-3">
                    <span className="hs-chip">{categoryLabel(detail.category)}</span>
                    {formatSalary(detail.salary) && <span className="hs-chip muted">{formatSalary(detail.salary)}</span>}
                    {detail.deadline && <span className="hs-chip muted">Apply by {formatDate(detail.deadline)}</span>}
                  </div>
                  <Link to={`/student/jobs/${detail.id}`} className="btn btn-primary mb-4">View details &amp; apply</Link>
                  <h5>About the job</h5>
                  <p style={{ whiteSpace: 'pre-wrap' }}>{detail.description || 'No description provided.'}</p>
                  <h5 className="mt-4">About {detail.company_name}</h5>
                  <p className="mb-1">{detail.company_description || '—'}</p>
                  {detail.company_contact_info && <p className="hs-meta mb-0">Contact: {detail.company_contact_info}</p>}
                </>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
