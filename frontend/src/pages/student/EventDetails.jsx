import { useEffect, useState } from 'react'
import { useParams, Link } from 'react-router-dom'
import apiClient from '../../api/client.js'

export default function EventDetails() {
  const { eventId } = useParams()
  const [event, setEvent] = useState(null)
  const [notFound, setNotFound] = useState(false)
  const [message, setMessage] = useState('')
  const [messageType, setMessageType] = useState('success')
  const [registering, setRegistering] = useState(false)

  useEffect(() => {
    apiClient
      .get(`/events/${eventId}`)
      .then((res) => setEvent(res.data))
      .catch(() => setNotFound(true))
  }, [eventId])

  async function handleRegister() {
    setRegistering(true)
    setMessage('')
    try {
      await apiClient.post(`/events/${eventId}/register`)
      setMessage('Registered successfully!')
      setMessageType('success')
    } catch (err) {
      setMessage(err.response?.data?.detail || 'Registration failed')
      setMessageType('danger')
    } finally {
      setRegistering(false)
    }
  }

  if (notFound) return <div className="container mt-4"><p>Event not found.</p></div>
  if (!event) return <p className="p-3">Loading...</p>

  return (
    <div className="container" style={{ maxWidth: 700 }}>
      <p className="mt-4"><Link to="/student/events">&larr; Back to events</Link></p>
      <h2>{event.name}</h2>
      <h5 className="text-muted">{event.company_name}</h5>
      <p>
        <strong>Date:</strong> {event.date} {event.time} &nbsp;|&nbsp;
        <strong> Location:</strong> {event.location} &nbsp;|&nbsp;
        <strong> Eligibility:</strong> {event.eligibility}
      </p>
      <p>{event.description}</p>

      {message && <div className={`alert alert-${messageType}`}>{message}</div>}
      <button className="btn btn-primary" onClick={handleRegister} disabled={registering}>
        {registering ? 'Registering...' : 'Register'}
      </button>
    </div>
  )
}
