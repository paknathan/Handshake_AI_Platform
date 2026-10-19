import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import * as companyService from '../../services/companyService.js'
import Avatar from '../../components/Avatar.jsx'
import errorMessage from '../../utils/errorMessage.js'

export default function EventRegistrants() {
  const { eventId } = useParams()
  const [eventName, setEventName] = useState('')
  const [registrants, setRegistrants] = useState(null)
  const [error, setError] = useState('')
  const [notFound, setNotFound] = useState(false)

  // The registrations endpoint doesn't return the event, so find its name in
  // this company's own event list.
  useEffect(() => {
    companyService
      .listEvents()
      .then((events) => {
        const ev = events.find((e) => String(e.id) === String(eventId))
        if (ev) setEventName(ev.name)
      })
      .catch(() => { /* the registrations request below reports the error */ })
  }, [eventId])

  useEffect(() => {
    setRegistrants(null)
    setNotFound(false)
    setError('')
    companyService
      .listEventRegistrations(eventId)
      .then(setRegistrants)
      .catch((err) => {
        if (err.status === 404) setNotFound(true)
        else setError(errorMessage(err, 'Could not load registrations'))
      })
  }, [eventId])

  if (notFound) {
    return (
      <div className="container hs-page">
        <p>Event not found.</p>
        <Link to="/company/events">&larr; Back to my events</Link>
      </div>
    )
  }

  return (
    <div className="container hs-page">
      <p className="mb-1"><Link to="/company/events">&larr; Back to my events</Link></p>
      <h2 className="mb-3">Registrations{eventName ? ` — ${eventName}` : ''}</h2>

      {error && <div className="alert alert-danger">{error}</div>}
      {!registrants && !error && <p>Loading...</p>}
      {registrants && registrants.length === 0 && <p>No one has registered yet.</p>}

      {registrants && registrants.length > 0 && (
        <div className="hs-card hs-table-card"><table className="table align-middle">
          <thead>
            <tr>
              <th></th>
              <th>Name</th>
              <th>College</th>
              <th>Major</th>
              <th>Registered on</th>
            </tr>
          </thead>
          <tbody>
            {registrants.map((r) => (
              <tr key={r.registration_id}>
                <td><Avatar src={r.student.profile_picture} name={r.student.name} size={36} /></td>
                <td><Link to={`/company/students/${r.student.id}`}>{r.student.name}</Link></td>
                <td>{r.student.college_name}</td>
                <td>{r.student.major}</td>
                <td>{new Date(r.registered_at).toLocaleDateString()}</td>
              </tr>
            ))}
          </tbody>
        </table></div>
      )}
    </div>
  )
}
