import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import apiClient from '../../api/client.js'
import errorMessage from '../../utils/errorMessage.js'

const EMPTY = { name: '', description: '', date: '', time: '', location: '', eligibility: '' }

/** Blank optional fields are left out; a blank eligibility becomes "All majors" server-side. */
function buildPayload(form) {
  const payload = { name: form.name.trim(), date: form.date }
  if (form.description.trim()) payload.description = form.description.trim()
  if (form.time) payload.time = form.time.length === 5 ? `${form.time}:00` : form.time
  if (form.location.trim()) payload.location = form.location.trim()
  if (form.eligibility.trim()) payload.eligibility = form.eligibility.trim()
  return payload
}

function todayISO() {
  const d = new Date()
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}

export default function CompanyEvents() {
  const [events, setEvents] = useState(null)
  const [loadError, setLoadError] = useState('')
  const [form, setForm] = useState(EMPTY)
  const [posting, setPosting] = useState(false)
  const [error, setError] = useState('')
  const [status, setStatus] = useState('')

  async function loadEvents() {
    try {
      const res = await apiClient.get('/companies/me/events')
      setEvents(res.data)
      setLoadError('')
    } catch (err) {
      setLoadError(errorMessage(err, 'Could not load your events'))
    }
  }

  useEffect(() => { loadEvents() }, [])

  function handleChange(e) {
    setForm({ ...form, [e.target.name]: e.target.value })
  }

  async function handleSubmit(e) {
    e.preventDefault()
    setError('')
    setStatus('')
    setPosting(true)
    try {
      await apiClient.post('/companies/me/events', buildPayload(form))
      setForm(EMPTY)
      setStatus('Event posted.')
      await loadEvents()
    } catch (err) {
      setError(errorMessage(err, 'Could not post the event'))
    } finally {
      setPosting(false)
    }
  }

  return (
    <div className="container hs-page">
      <h2 className="hs-page-title mb-3">Post an Event</h2>
      {status && <div className="alert alert-success">{status}</div>}
      {error && <div className="alert alert-danger">{error}</div>}
      <div className="hs-card p-4 mb-5"><form className="row g-3" onSubmit={handleSubmit}>
        <div className="col-md-6">
          <label className="form-label">Event name</label>
          <input className="form-control" name="name" value={form.name} onChange={handleChange} maxLength={150} required />
        </div>
        <div className="col-md-3">
          <label className="form-label">Date</label>
          <input className="form-control" type="date" name="date" min={todayISO()} value={form.date} onChange={handleChange} required />
        </div>
        <div className="col-md-3">
          <label className="form-label">Time</label>
          <input className="form-control" type="time" name="time" value={form.time} onChange={handleChange} />
        </div>
        <div className="col-md-6">
          <label className="form-label">Location</label>
          <input className="form-control" name="location" value={form.location} onChange={handleChange} maxLength={120} />
        </div>
        <div className="col-md-6">
          <label className="form-label">Eligibility <span className="text-muted small">(a major, or blank for all majors)</span></label>
          <input className="form-control" name="eligibility" value={form.eligibility} onChange={handleChange} maxLength={255} placeholder="All majors" />
        </div>
        <div className="col-12">
          <label className="form-label">Description</label>
          <textarea className="form-control" rows={3} name="description" value={form.description} onChange={handleChange} />
        </div>
        <div className="col-12">
          <button className="btn btn-primary" type="submit" disabled={posting}>
            {posting ? 'Posting...' : 'Post event'}
          </button>
        </div>
      </form></div>

      <h3 className="mb-3">My Events</h3>
      {loadError && <div className="alert alert-danger">{loadError}</div>}
      {!events && !loadError && <p>Loading...</p>}
      {events && events.length === 0 && <p>You haven't posted any events yet.</p>}
      {events && events.length > 0 && (
        <div className="hs-card hs-table-card"><table className="table align-middle">
          <thead>
            <tr>
              <th>Name</th>
              <th>Date</th>
              <th>Location</th>
              <th>Eligibility</th>
              <th>Registered</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {events.map((ev) => (
              <tr key={ev.id}>
                <td>{ev.name}</td>
                <td>{ev.date} {ev.time}</td>
                <td>{ev.location}</td>
                <td>{ev.eligibility}</td>
                <td>{ev.registration_count}</td>
                <td><Link to={`/company/events/${ev.id}/registrations`}>View registrations</Link></td>
              </tr>
            ))}
          </tbody>
        </table></div>
      )}
    </div>
  )
}
