import { useEffect } from 'react'
import { useDispatch, useSelector } from 'react-redux'
import {
  STATUSES, fetchApplications, selectApplicationCounts, selectApplicationsState, selectFilteredApplications,
  statusFilterChanged,
} from '../../store/applicationsSlice.js'
import { formatDate, statusChipClass } from '../../utils/format.js'

/**
 * The student's applications. All of them are loaded into the Redux applications slice; the status buttons only
 * change the filter, and a memoized selector picks the matching ones (no request per click).
 */
export default function MyApplications() {
  const dispatch = useDispatch()
  const { status: loadStatus, error, statusFilter: status } = useSelector(selectApplicationsState)
  const applications = useSelector(selectFilteredApplications)
  const counts = useSelector(selectApplicationCounts)
  const loaded = loadStatus === 'succeeded' || (loadStatus === 'loading' && counts.total > 0)

  useEffect(() => {
    dispatch(fetchApplications()) // refresh on every visit: a queued application or a new status may have arrived
  }, [dispatch])

  return (
    <div className="container hs-page" style={{ maxWidth: 960 }}>
      <h2 className="hs-page-title">My Applications</h2>
      <p className="hs-page-sub">Track where each application stands.</p>

      <div className="hs-filterbar" role="group" aria-label="Filter by status">
        {['', ...STATUSES].map((s) => (
          <button
            key={s || 'all'}
            type="button"
            className={`btn btn-sm ${status === s ? 'btn-primary' : 'btn-outline-primary'}`}
            aria-pressed={status === s}
            onClick={() => dispatch(statusFilterChanged(s))}
          >
            {s || 'All'} {loaded && <span className="opacity-75">({s ? counts[s] : counts.total})</span>}
          </button>
        ))}
      </div>

      {error && <div className="alert alert-danger">{error}</div>}
      {!loaded && !error && <p className="text-muted">Loading...</p>}
      {loaded && applications.length === 0 && (
        <div className="hs-card p-4 text-center text-muted">
          {status ? `No ${status} applications.` : 'You haven’t applied to any jobs yet.'}
        </div>
      )}

      {loaded && applications.length > 0 && (
        <div className="hs-card hs-table-card">
          <table className="table align-middle">
            <thead>
              <tr><th>Job</th><th>Company</th><th>Applied</th><th>Status</th></tr>
            </thead>
            <tbody>
              {applications.map((a) => (
                <tr key={a.id}>
                  <td className="fw-semibold">{a.job_title}</td>
                  <td>{a.company_name}</td>
                  <td>{formatDate(a.applied_date)}</td>
                  <td><span className={`hs-chip ${statusChipClass(a.status)}`}>{a.status}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
