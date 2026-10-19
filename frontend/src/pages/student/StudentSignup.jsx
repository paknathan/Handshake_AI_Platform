import { useState } from 'react'
import { useNavigate, Link } from 'react-router-dom'
import { useStudentAuth } from '../../context/StudentAuthContext.jsx'
import AuthLayout from '../../components/AuthLayout.jsx'
import errorMessage from '../../utils/errorMessage.js'

/**
 * Matches the doc's signup bullet: name, email, password, college name.
 * Everything else (career objective, education details, skills, etc.) is
 * filled in later via the Profile page.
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
      setError(errorMessage(err, 'Signup failed'))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <AuthLayout
      audience="student"
      title="Create your student account"
      subtitle="It takes a minute. You can finish your profile afterwards."
      footer={<>Already have an account? <Link to="/student/login">Log in</Link></>}
    >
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
          <label className="form-label">Password <span className="text-muted fw-normal">(8+ characters)</span></label>
          <input className="form-control" type="password" name="password" value={form.password} onChange={handleChange} minLength={8} required />
        </div>
        <div className="mb-4">
          <label className="form-label">College name</label>
          <input className="form-control" name="college_name" value={form.college_name} onChange={handleChange} />
        </div>
        <button className="btn btn-primary w-100" type="submit" disabled={submitting}>
          {submitting ? 'Creating account...' : 'Sign up'}
        </button>
      </form>
    </AuthLayout>
  )
}
