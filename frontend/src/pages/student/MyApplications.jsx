import { useEffect, useState } from 'react'
import apiClient from '../../api/client.js'

const STATUSES = ['Pending', 'Reviewed', 'Declined']

export default function MyApplications() {
  const [status, setStatus] = useState('')
  const [applications, setApplications] = useState(null)

  useEffect(() => {
    const params = status ? { status } : {}
    apiClient.get('/students/me/applications', { params }).then((res) => setApplications(res.data))
  }, [status])

  return (
    <div className="container">
      <h2 className="mt-4 mb-3">My Applications</h2>
      <div className="mb-3" style={{ maxWidth: 240 }}>
        <select className="form-select" value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">All statuses</option>
          {STATUSES.map((s) => (
            <option key={s} value={s}>{s}</option>
          ))}
        </select>
      </div>

      {applications && applications.length === 0 && <p>No applications yet.</p>}

      {applications && applications.length > 0 && (
        <table className="table">
          <thead>
            <tr>
              <th>Job</th>
              <th>Company</th>
              <th>Applied on</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {applications.map((a) => (
              <tr key={a.id}>
                <td>{a.job_title}</td>
                <td>{a.company_name}</td>
                <td>{new Date(a.applied_date).toLocaleDateString()}</td>
                <td>
                  <span className={`badge text-bg-${a.status === 'Pending' ? 'warning' : a.status === 'Reviewed' ? 'info' : 'secondary'}`}>
                    {a.status}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  )
}
