import { useState } from 'react'
import { useNavigate, Link } from 'react-router-dom'
import { useStudentAuth } from '../../context/StudentAuthContext.jsx'
import AuthLayout from '../../components/AuthLayout.jsx'
import errorMessage from '../../utils/errorMessage.js'

export default function StudentLogin() {
  const { login } = useStudentAuth()
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  async function handleSubmit(e) {
    e.preventDefault()
    setError('')
    setSubmitting(true)
    try {
      await login(email.trim(), password)
      navigate('/student/home')
    } catch (err) {
      setError(errorMessage(err, 'Login failed'))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <AuthLayout
      audience="student"
      title="Welcome back"
      subtitle="Log in to your student account."
      footer={<>New here? <Link to="/student/signup">Create an account</Link></>}
    >
      {error && <div className="alert alert-danger">{error}</div>}
      <form onSubmit={handleSubmit}>
        <div className="mb-3">
          <label className="form-label">Email</label>
          <input className="form-control" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
        </div>
        <div className="mb-4">
          <label className="form-label">Password</label>
          <input className="form-control" type="password" value={password} onChange={(e) => setPassword(e.target.value)} required />
        </div>
        <button className="btn btn-primary w-100" type="submit" disabled={submitting}>
          {submitting ? 'Logging in...' : 'Log in'}
        </button>
      </form>
    </AuthLayout>
  )
}
