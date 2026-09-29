import { useEffect, useState } from 'react'
import apiClient from '../../api/client.js'

export default function MyRegistrations() {
  const [registrations, setRegistrations] = useState(null)

  useEffect(() => {
    apiClient.get('/students/me/registrations').then((res) => setRegistrations(res.data))
  }, [])

  if (!registrations) return <p className="p-3">Loading...</p>

  return (
    <div className="container">
      <h2 className="mt-4 mb-3">My Registered Events</h2>
      {registrations.length === 0 && <p>You haven't registered for any events yet.</p>}
      {registrations.length > 0 && (
        <table className="table">
          <thead>
            <tr>
              <th>Event</th>
              <th>Date</th>
              <th>Registered on</th>
            </tr>
          </thead>
          <tbody>
            {registrations.map((r) => (
              <tr key={r.id}>
                <td>{r.event_name}</td>
                <td>{r.date}</td>
                <td>{new Date(r.registered_at).toLocaleDateString()}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  )
}
