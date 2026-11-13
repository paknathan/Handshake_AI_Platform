import { useEffect, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { useDispatch, useSelector } from 'react-redux'
import {
  fetchJob, jobSelected, searchJobs, selectJobDetail, selectJobDetailStatus, selectJobSearch, selectSearchResults,
  selectSelectedJobId,
} from '../../store/jobsSlice.js'
import CompanyTile from '../../components/CompanyTile.jsx'
import { categoryLabel, formatDate, formatSalary } from '../../utils/format.js'

const CATEGORIES = ['full_time', 'part_time', 'on_campus', 'internship']

/**
 * Job search: filter bar on top, results on the left, and a preview of the
 * selected job on the right. On small screens there is no preview pane, so a
 * click opens the full details page instead. The results, the filters and the
 * selection live in the Redux jobs slice, so coming back to this page shows the
 * same search without another request.
 */
export default function JobSearch() {
  const navigate = useNavigate()
  const dispatch = useDispatch()
  const [params] = useSearchParams()
  const urlQ = params.get('q') // set by the search box in the top bar (null when absent)

  const search = useSelector(selectJobSearch)
  const jobs = useSelector(selectSearchResults)
  const selectedId = useSelector(selectSelectedJobId)
  const detail = useSelector((state) => selectJobDetail(state, selectedId))
  const detailStatus = useSelector((state) => selectJobDetailStatus(state, selectedId))
  const loading = search.status === 'loading'
  const error = search.status === 'failed' ? search.error : ''
  const detailError = detailStatus === 'failed' ? 'Could not load this job' : ''

  // The form fields are local until submitted; they start from the last search.
  const [q, setQ] = useState(urlQ ?? search.filters.q)
  const [category, setCategory] = useState(search.filters.category)
  const [city, setCity] = useState(search.filters.city)

  function runSearch(overrides = {}) {
    const f = { q, category, city, ...overrides }
    dispatch(searchJobs({ q: f.q.trim(), category: f.category, city: f.city.trim() }))
  }

  // First visit, or the top-bar search changed the URL: search. Coming back to the page: keep the last results.
  useEffect(() => {
    if (search.ids === null || (urlQ !== null && urlQ !== search.filters.q)) {
      setQ(urlQ ?? '')
      runSearch({ q: urlQ ?? '' })
    }
  }, [urlQ]) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (selectedId != null && detailStatus === 'idle') dispatch(fetchJob(selectedId))
  }, [selectedId, detailStatus, dispatch])

  function openJob(id) {
    if (window.matchMedia('(min-width: 992px)').matches) dispatch(jobSelected(id))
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
