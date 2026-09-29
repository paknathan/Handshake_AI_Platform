import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import apiClient from '../../api/client.js'

export default function EventsBrowse() {
  const [q, setQ] = useState('')
  const [events, setEvents] = useState(null)

  async function runSearch(e) {
    e?.preventDefault()
    const params = q ? { q } : {}
    const res = await apiClient.get('/events', { params })
    setEvents(res.data)
  }

  useEffect(() => { runSearch() }, []) // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div className="container">
      <h2 className="mt-4 mb-3">Upcoming Events</h2>
      <form className="row g-2 mb-4" onSubmit={runSearch}>
        <div className="col-md-4">
          <input
            className="form-control"
            placeholder="Search by event name"
            value={q}
            onChange={(e) => setQ(e.target.value)}
          />
        </div>
        <div className="col-md-2">
          <button className="btn btn-primary w-100" type="submit">Search</button>
        </div>
      </form>

      {events && events.length === 0 && <p>No matching events.</p>}

      {events && events.length > 0 && (
        <table className="table">
          <thead>
            <tr>
              <th>Name</th>
              <th>Company</th>
              <th>Date</th>
              <th>Location</th>
              <th>Eligibility</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {events.map((e) => (
              <tr key={e.id}>
                <td>{e.name}</td>
                <td>{e.company_name}</td>
                <td>{e.date} {e.time}</td>
                <td>{e.location}</td>
                <td>{e.eligibility}</td>
                <td><Link to={`/student/events/${e.id}`}>View</Link></td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  )
}
