import { useState } from 'react'
import { useNavigate, Link } from 'react-router-dom'
import { useCompanyAuth } from '../../context/CompanyAuthContext.jsx'
import errorMessage from '../../utils/errorMessage.js'

/**
 * Matches the doc's company signup bullet: company name, email, password,
 * and location. Description, contact info and picture come later via Profile.
 */
export default function CompanySignup() {
  const { signup } = useCompanyAuth()
  const navigate = useNavigate()
  const [form, setForm] = useState({ name: '', email: '', password: '', location: '' })
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  function handleChange(e) {
    setForm({ ...form, [e.target.name]: e.target.value })
  }

  async function handleSubmit(e) {
    e.preventDefault()
    setError('')
    setSubmitting(true)
    try {
      await signup({
        name: form.name.trim(),
        email: form.email.trim(),
        password: form.password,
        location: form.location.trim() || null,
      })
      navigate('/company/profile')
    } catch (err) {
      setError(errorMessage(err, 'Signup failed'))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="container" style={{ maxWidth: 480 }}>
      <h2 className="mt-4 mb-3">Company Signup</h2>
      {error && <div className="alert alert-danger">{error}</div>}
      <form onSubmit={handleSubmit}>
        <div className="mb-3">
          <label className="form-label">Company name</label>
          <input className="form-control" name="name" value={form.name} onChange={handleChange} required />
        </div>
        <div className="mb-3">
          <label className="form-label">Email</label>
          <input className="form-control" type="email" name="email" value={form.email} onChange={handleChange} required />
        </div>
        <div className="mb-3">
          <label className="form-label">Password</label>
          <input className="form-control" type="password" name="password" value={form.password} onChange={handleChange} minLength={8} required />
        </div>
        <div className="mb-3">
          <label className="form-label">Location</label>
          <input className="form-control" name="location" value={form.location} onChange={handleChange} />
        </div>
        <button className="btn btn-primary" type="submit" disabled={submitting}>
          {submitting ? 'Signing up...' : 'Sign up'}
        </button>
      </form>
      <p className="mt-3">
        Already have an account? <Link to="/company/login">Log in</Link>
      </p>
    </div>
  )
}
