import { useEffect, useState } from 'react'
import { useParams, Link } from 'react-router-dom'
import * as eventService from '../../services/eventService.js'
import errorMessage from '../../utils/errorMessage.js'
import { dateParts, formatDate, formatTime } from '../../utils/format.js'

export default function EventDetails() {
  const { eventId } = useParams()
  const [event, setEvent] = useState(null)
  const [notFound, setNotFound] = useState(false)
  const [message, setMessage] = useState('')
  const [messageType, setMessageType] = useState('success')
  const [registering, setRegistering] = useState(false)

  useEffect(() => {
    setNotFound(false)
    setEvent(null)
    eventService
      .getEvent(eventId)
      .then(setEvent)
      .catch(() => setNotFound(true))
  }, [eventId])

  async function handleRegister() {
    setRegistering(true)
    setMessage('')
    try {
      await eventService.registerForEvent(eventId)
      setMessage('You are registered!')
      setMessageType('success')
    } catch (err) {
      setMessage(errorMessage(err, 'Registration failed'))
      setMessageType('danger')
    } finally {
      setRegistering(false)
    }
  }

  if (notFound) return <div className="container hs-page"><p>Event not found.</p><Link to="/student/events">&larr; Back to events</Link></div>
  if (!event) return <p className="p-4">Loading...</p>

  const { month, day } = dateParts(event.date)
  return (
    <div className="container hs-page" style={{ maxWidth: 820 }}>
      <p className="mb-3"><Link to="/student/events">&larr; Back to events</Link></p>
      <div className="hs-card p-4">
        <div className="d-flex gap-3 align-items-start mb-3">
          <div className="hs-date-tile"><div className="m">{month}</div><div className="d">{day}</div></div>
          <div>
            <h2 className="mb-1" style={{ fontSize: '1.6rem' }}>{event.name}</h2>
            <div className="hs-meta">Hosted by {event.company_name}</div>
          </div>
        </div>
        <div className="d-flex flex-wrap gap-2 mb-4">
          <span className="hs-chip">{formatDate(event.date)}{formatTime(event.time) ? ` · ${formatTime(event.time)}` : ''}</span>
          {event.location && <span className="hs-chip muted">{event.location}</span>}
          <span className="hs-chip muted">Open to: {event.eligibility || 'All majors'}</span>
        </div>
        <h5>About this event</h5>
        <p style={{ whiteSpace: 'pre-wrap' }}>{event.description || 'No description provided.'}</p>
        {message && <div className={`alert alert-${messageType}`}>{message}</div>}
        <button className="btn btn-primary" onClick={handleRegister} disabled={registering}>
          {registering ? 'Registering...' : 'Register'}
        </button>
      </div>
    </div>
  )
}
