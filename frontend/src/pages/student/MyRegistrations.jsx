import { useEffect } from 'react'
import { useDispatch, useSelector } from 'react-redux'
import { fetchRegistrations, selectRegistrations, selectRegistrationsState } from '../../store/eventsSlice.js'
import { dateParts, formatDate } from '../../utils/format.js'

/** The events the student registered for, soonest first (Redux events slice). */
export default function MyRegistrations() {
  const dispatch = useDispatch()
  const registrations = useSelector(selectRegistrations)
  const { error } = useSelector(selectRegistrationsState)

  useEffect(() => {
    dispatch(fetchRegistrations()) // refresh on every visit: a queued registration may have been stored since
  }, [dispatch])

  return (
    <div className="container hs-page" style={{ maxWidth: 900 }}>
      <h2 className="hs-page-title">My Registrations</h2>
      <p className="hs-page-sub">Events you've signed up for.</p>

      {error && <div className="alert alert-danger">{error}</div>}
      {!registrations && !error && <p className="text-muted">Loading...</p>}
      {registrations && registrations.length === 0 && (
        <div className="hs-card p-4 text-center text-muted">You haven't registered for any events yet.</div>
      )}

      {registrations && registrations.map((r) => {
        const { month, day } = dateParts(r.date)
        return (
          <div key={r.id} className="hs-job-card" style={{ cursor: 'default' }}>
            <div className="d-flex gap-3 align-items-center">
              <div className="hs-date-tile"><div className="m">{month}</div><div className="d">{day}</div></div>
              <div>
                <p className="hs-job-title">{r.event_name}</p>
                <div className="hs-meta">{formatDate(r.date)} · Registered {formatDate(r.registered_at)}</div>
              </div>
            </div>
          </div>
        )
      })}
    </div>
  )
}
