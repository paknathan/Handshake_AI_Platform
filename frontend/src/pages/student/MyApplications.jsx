import { useEffect, useState } from 'react'
import apiClient from '../../api/client.js'
import errorMessage from '../../utils/errorMessage.js'
import { formatDate, statusChipClass } from '../../utils/format.js'

const STATUSES = ['Pending', 'Reviewed', 'Declined']

export default function MyApplications() {
  const [status, setStatus] = useState('')
  const [applications, setApplications] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    setApplications(null)
    setError('')
    const params = status ? { status } : {}
    apiClient
      .get('/students/me/applications', { params })
      .then((res) => setApplications(res.data))
      .catch((err) => setError(errorMessage(err, 'Could not load your applications')))
  }, [status])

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
            onClick={() => setStatus(s)}
          >
            {s || 'All'}
          </button>
        ))}
      </div>

      {error && <div className="alert alert-danger">{error}</div>}
      {!applications && !error && <p className="text-muted">Loading...</p>}
      {applications && applications.length === 0 && (
        <div className="hs-card p-4 text-center text-muted">
          {status ? `No ${status} applications.` : 'You haven’t applied to any jobs yet.'}
        </div>
      )}

      {applications && applications.length > 0 && (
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
