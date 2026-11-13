import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { useDispatch, useSelector } from 'react-redux'
import { searchEvents, selectEventResults, selectEventSearch } from '../../store/eventsSlice.js'
import { dateParts, formatTime } from '../../utils/format.js'

/** Upcoming events. The last search and its results live in the Redux events slice. */
export default function EventsBrowse() {
  const dispatch = useDispatch()
  const search = useSelector(selectEventSearch)
  const events = useSelector(selectEventResults)
  const [q, setQ] = useState(search.q)
  const loading = search.status === 'loading'
  const error = search.status === 'failed' ? search.error : ''

  function runSearch(e) {
    e?.preventDefault()
    dispatch(searchEvents(q.trim()))
  }

  useEffect(() => {
    if (search.ids === null) dispatch(searchEvents(''))
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div className="container hs-page" style={{ maxWidth: 900 }}>
      <h2 className="hs-page-title">Events</h2>
      <p className="hs-page-sub">Upcoming career events, soonest first.</p>

      <form className="hs-filterbar" onSubmit={runSearch}>
        <input className="form-control hs-grow" placeholder="Search by event name" aria-label="Event name" value={q} onChange={(e) => setQ(e.target.value)} />
        <button className="btn btn-primary" type="submit" disabled={loading}>{loading ? 'Searching...' : 'Search'}</button>
      </form>

      {error && <div className="alert alert-danger">{error}</div>}
      {events && events.length === 0 && !error && (
        <div className="hs-card p-4 text-center text-muted">No upcoming events match your search.</div>
      )}

      {events && events.map((ev) => {
        const { month, day } = dateParts(ev.date)
        return (
          <Link key={ev.id} to={`/student/events/${ev.id}`} className="hs-job-card">
            <div className="d-flex gap-3 align-items-center">
              <div className="hs-date-tile"><div className="m">{month}</div><div className="d">{day}</div></div>
              <div className="flex-grow-1">
                <p className="hs-job-title">{ev.name}</p>
                <div className="hs-meta">{ev.company_name}</div>
                <div className="hs-meta">{[formatTime(ev.time), ev.location].filter(Boolean).join(' · ')}</div>
              </div>
              <span className="hs-chip muted d-none d-sm-inline-block">{ev.eligibility || 'All majors'}</span>
            </div>
          </Link>
        )
      })}
    </div>
  )
}
