import { useEffect, useState } from 'react'
import apiClient from '../../api/client.js'

const FIELDS = [
  ['name', 'text', 'Name'],
  ['email', 'email', 'Email'],
  ['date_of_birth', 'date', 'Date of birth'],
  ['city', 'text', 'City'],
  ['state', 'text', 'State'],
  ['country', 'text', 'Country'],
  ['college_name', 'text', 'College'],
  ['degree', 'text', 'Degree'],
  ['major', 'text', 'Major'],
  ['graduation_year', 'number', 'Graduation year'],
  ['cgpa', 'number', 'CGPA'],
  ['phone', 'text', 'Phone'],
]

export default function StudentProfile() {
  const [profile, setProfile] = useState(null)
  const [form, setForm] = useState(null)
  const [status, setStatus] = useState('')
  const [error, setError] = useState('')

  useEffect(() => {
    apiClient.get('/students/me/profile').then((res) => {
      setProfile(res.data)
      setForm(res.data)
    })
  }, [])

  function handleChange(e) {
    setForm({ ...form, [e.target.name]: e.target.value })
  }

  async function handleSubmit(e) {
    e.preventDefault()
    setError('')
    setStatus('')
    try {
      const res = await apiClient.put('/students/me/profile', form)
      setProfile(res.data)
      setForm(res.data)
      setStatus('Profile updated.')
    } catch (err) {
      setError(err.response?.data?.detail || 'Update failed')
    }
  }

  if (!profile) return <p className="p-3">Loading...</p>

  return (
    <div className="container" style={{ maxWidth: 600 }}>
      <h2 className="mt-4 mb-3">My Profile</h2>
      {status && <div className="alert alert-success">{status}</div>}
      {error && <div className="alert alert-danger">{error}</div>}
      <form onSubmit={handleSubmit}>
        {FIELDS.map(([field, type, label]) => (
          <div className="mb-3" key={field}>
            <label className="form-label">{label}</label>
            <input
              className="form-control"
              type={type}
              name={field}
              value={form[field] ?? ''}
              onChange={handleChange}
            />
          </div>
        ))}
        <div className="mb-3">
          <label className="form-label">Career objective</label>
          <textarea
            className="form-control"
            name="career_objective"
            value={form.career_objective ?? ''}
            onChange={handleChange}
          />
        </div>
        <div className="mb-3">
          <label className="form-label">Experience</label>
          <textarea
            className="form-control"
            name="experience"
            value={form.experience ?? ''}
            onChange={handleChange}
          />
        </div>
        <div className="mb-3">
          <label className="form-label">Skills (comma-separated)</label>
          <input
            className="form-control"
            name="skills"
            value={form.skills ?? ''}
            onChange={handleChange}
            placeholder="Python, SQL, React"
          />
        </div>
        <button className="btn btn-primary" type="submit">Save changes</button>
      </form>
    </div>
  )
}
