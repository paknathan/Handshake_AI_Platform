import { createContext, useContext, useEffect, useState } from 'react'
import apiClient from '../api/client.js'

const CompanyAuthContext = createContext(null)

/**
 * Wraps the company area. On mount, checks /auth/me once so a page refresh
 * keeps you logged in. Mirrors StudentAuthContext; the only differences are
 * the role it accepts and the login/signup endpoints.
 *
 * Note: there is ONE session cookie shared by both personas, so logging in
 * as a company replaces any student session in the same browser.
 */
export function CompanyAuthProvider({ children }) {
  const [company, setCompany] = useState(null)
  const [loading, setLoading] = useState(true)

  async function refreshMe() {
    try {
      const res = await apiClient.get('/auth/me')
      setCompany(res.data.role === 'company' ? res.data.user : null)
    } catch {
      setCompany(null)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    refreshMe()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  async function login(email, password) {
    const res = await apiClient.post('/auth/company/login', { email, password })
    setCompany(res.data)
  }

  async function signup(payload) {
    const res = await apiClient.post('/auth/company/signup', payload)
    setCompany(res.data)
  }

  async function logout() {
    await apiClient.post('/auth/logout')
    setCompany(null)
  }

  return (
    <CompanyAuthContext.Provider value={{ company, loading, login, signup, logout, refreshMe }}>
      {children}
    </CompanyAuthContext.Provider>
  )
}

export function useCompanyAuth() {
  const ctx = useContext(CompanyAuthContext)
  if (!ctx) throw new Error('useCompanyAuth must be used inside CompanyAuthProvider')
  return ctx
}
