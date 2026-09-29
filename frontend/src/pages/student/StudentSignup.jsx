import { useState } from 'react'
import { useNavigate, Link } from 'react-router-dom'
import { useStudentAuth } from '../../context/StudentAuthContext.jsx'

/**
 * Matches the doc's signup bullet exactly: name, email, password, college
 * name. Everything else (career objective, education details, skills,
 * etc.) is filled in later via the Profile page.
 */
export default function StudentSignup() {
  const { signup } = useStudentAuth()
  const navigate = useNavigate()
  const [form, setForm] = useState({ name: '', email: '', password: '', college_name: '' })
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
      await signup(form)
      navigate('/student/profile')
    } catch (err) {
      setError(err.response?.data?.detail || 'Signup failed')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="container" style={{ maxWidth: 480 }}>
      <h2 className="mt-4 mb-3">Student Signup</h2>
      {error && <div className="alert alert-danger">{error}</div>}
      <form onSubmit={handleSubmit}>
        <div className="mb-3">
          <label className="form-label">Name</label>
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
          <label className="form-label">College name</label>
          <input className="form-control" name="college_name" value={form.college_name} onChange={handleChange} />
        </div>
        <button className="btn btn-primary" type="submit" disabled={submitting}>
          {submitting ? 'Signing up...' : 'Sign up'}
        </button>
      </form>
      <p className="mt-3">
        Already have an account? <Link to="/student/login">Log in</Link>
      </p>
    </div>
  )
}
