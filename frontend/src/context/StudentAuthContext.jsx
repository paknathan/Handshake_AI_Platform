import { createContext, useContext, useEffect, useState } from 'react'
import apiClient from '../api/client.js'

const StudentAuthContext = createContext(null)

/**
 * Wraps the student area. On mount, checks /auth/me once to see if a
 * session cookie is already valid (e.g. the page was refreshed while
 * logged in). Exposes student, loading, and login/signup/logout.
 */
export function StudentAuthProvider({ children }) {
  const [student, setStudent] = useState(null)
  const [loading, setLoading] = useState(true)

  async function refreshMe() {
    try {
      const res = await apiClient.get('/auth/me')
      if (res.data.role === 'student') {
        setStudent(res.data.user)
      } else {
        setStudent(null) // logged in as a company, not a student
      }
    } catch {
      setStudent(null)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    refreshMe()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  async function login(email, password) {
    const res = await apiClient.post('/auth/student/login', { email, password })
    setStudent(res.data)
  }

  async function signup(payload) {
    const res = await apiClient.post('/auth/student/signup', payload)
    setStudent(res.data)
  }

  async function logout() {
    await apiClient.post('/auth/logout')
    setStudent(null)
  }

  return (
    <StudentAuthContext.Provider value={{ student, loading, login, signup, logout, refreshMe }}>
      {children}
    </StudentAuthContext.Provider>
  )
}

export function useStudentAuth() {
  const ctx = useContext(StudentAuthContext)
  if (!ctx) throw new Error('useStudentAuth must be used inside StudentAuthProvider')
  return ctx
}
