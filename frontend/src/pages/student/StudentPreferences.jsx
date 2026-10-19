import { useEffect, useState } from 'react'
import apiClient from '../../api/client.js'
import ListInput from '../../components/ListInput.jsx'
import errorMessage from '../../utils/errorMessage.js'

const CATEGORIES = [
  ['full_time', 'Full time'],
  ['part_time', 'Part time'],
  ['on_campus', 'On campus'],
  ['internship', 'Internship'],
]

/** API response -> editable form values. */
function toForm(p) {
  return {
    job_categories: p.job_categories,
    job_cities: p.job_cities,
    job_keywords: p.job_keywords,
    min_salary: p.min_salary ?? '',
    remote_ok: p.remote_ok === null || p.remote_ok === undefined ? '' : String(p.remote_ok),
    event_cities: p.event_cities,
    event_keywords: p.event_keywords,
  }
}

/** Form values -> PUT body. Blank salary / "no preference" go as null. */
function toPayload(f) {
  return {
    job_categories: f.job_categories,
    job_cities: f.job_cities,
    job_keywords: f.job_keywords,
    min_salary: f.min_salary === '' ? null : Number(f.min_salary),
    remote_ok: f.remote_ok === '' ? null : f.remote_ok === 'true',
    event_cities: f.event_cities,
    event_keywords: f.event_keywords,
  }
}

export default function StudentPreferences() {
  const [saved, setSaved] = useState(null) // last response from the server
  const [form, setForm] = useState(null)
  const [loadError, setLoadError] = useState('')
  const [saving, setSaving] = useState(false)
  const [status, setStatus] = useState('')
  const [error, setError] = useState('')

  useEffect(() => {
    apiClient
      .get('/students/me/preferences')
      .then((res) => {
        setSaved(res.data)
        setForm(toForm(res.data))
      })
      .catch((err) => setLoadError(errorMessage(err, 'Could not load your preferences')))
  }, [])

  function update(field, value) {
    setForm((f) => ({ ...f, [field]: value }))
  }

  function toggleCategory(value) {
    const has = form.job_categories.includes(value)
    update('job_categories', has ? form.job_categories.filter((c) => c !== value) : [...form.job_categories, value])
  }

  async function handleSave(e) {
    e.preventDefault()
    setError('')
    setStatus('')
    setSaving(true)
    try {
      const res = await apiClient.put('/students/me/preferences', toPayload(form))
      setSaved(res.data)
      setForm(toForm(res.data))
      setStatus(res.data.has_preferences ? 'Preferences saved.' : 'Saved — but nothing is selected, so there are no preferences.')
    } catch (err) {
      setError(errorMessage(err, 'Could not save your preferences'))
    } finally {
      setSaving(false)
    }
  }

  async function handleClear() {
    setError('')
    setStatus('')
    setSaving(true)
    try {
      await apiClient.delete('/students/me/preferences')
      const res = await apiClient.get('/students/me/preferences')
      setSaved(res.data)
      setForm(toForm(res.data))
      setStatus('Preferences cleared.')
    } catch (err) {
      setError(errorMessage(err, 'Could not clear your preferences'))
    } finally {
      setSaving(false)
    }
  }

  if (loadError) return <div className="container hs-page"><div className="alert alert-danger mt-4">{loadError}</div></div>
  if (!form) return <p className="p-3">Loading...</p>

  return (
    <div className="container hs-page" style={{ maxWidth: 700 }}>
      <h2 className="hs-page-title mb-3">My Preferences</h2>

      {!saved.has_preferences && (
        <div className="alert alert-info">
          You haven't saved any preferences yet. Once you do, the AI Assistant can use them when you ask for things
          like "an internship in my city".
        </div>
      )}
      {status && <div className="alert alert-success">{status}</div>}
      {error && <div className="alert alert-danger">{error}</div>}

      <form className="hs-card p-4 mb-5" onSubmit={handleSave}>
        <h4 className="mt-4">Jobs</h4>

        <div className="mb-3">
          <div className="form-label">Job types</div>
          {CATEGORIES.map(([value, label]) => (
            <div className="form-check form-check-inline" key={value}>
              <input
                className="form-check-input"
                type="checkbox"
                id={`cat-${value}`}
                checked={form.job_categories.includes(value)}
                onChange={() => toggleCategory(value)}
              />
              <label className="form-check-label" htmlFor={`cat-${value}`}>{label}</label>
            </div>
          ))}
        </div>

        <ListInput label="Cities" values={form.job_cities} onChange={(v) => update('job_cities', v)} placeholder="e.g. San Jose" />
        <ListInput label="Roles or keywords" values={form.job_keywords} onChange={(v) => update('job_keywords', v)} placeholder="e.g. data science" />

        <div className="row g-3 mb-3">
          <div className="col-md-6">
            <label className="form-label" htmlFor="min_salary">Minimum salary</label>
            <input
              id="min_salary"
              className="form-control"
              type="number"
              min="0"
              step="0.01"
              value={form.min_salary}
              onChange={(e) => update('min_salary', e.target.value)}
            />
          </div>
          <div className="col-md-6">
            <label className="form-label" htmlFor="remote_ok">Remote work</label>
            <select id="remote_ok" className="form-select" value={form.remote_ok} onChange={(e) => update('remote_ok', e.target.value)}>
              <option value="">No preference</option>
              <option value="true">Open to remote</option>
              <option value="false">On-site only</option>
            </select>
          </div>
        </div>

        <h4 className="mt-4">Events</h4>
        <ListInput label="Cities" values={form.event_cities} onChange={(v) => update('event_cities', v)} placeholder="e.g. Palo Alto" />
        <ListInput label="Keywords" values={form.event_keywords} onChange={(v) => update('event_keywords', v)} placeholder="e.g. career fair" />

        <div className="d-flex gap-2 mt-4 mb-5">
          <button className="btn btn-primary" type="submit" disabled={saving}>
            {saving ? 'Saving...' : 'Save preferences'}
          </button>
          <button className="btn btn-outline-danger" type="button" disabled={saving || !saved.has_preferences} onClick={handleClear}>
            Clear all
          </button>
        </div>
      </form>
    </div>
  )
}
