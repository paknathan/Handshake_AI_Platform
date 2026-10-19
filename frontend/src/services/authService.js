import apiClient from '../api/client.js'

/** Who is logged in? Resolves to { role, user }; rejects with a 401 ApiError if nobody is. */
export async function getCurrentUser() {
  return (await apiClient.get('/auth/me')).data
}

export async function loginStudent(email, password) {
  return (await apiClient.post('/auth/student/login', { email, password })).data
}

export async function signupStudent(payload) {
  return (await apiClient.post('/auth/student/signup', payload)).data
}

export async function loginCompany(email, password) {
  return (await apiClient.post('/auth/company/login', { email, password })).data
}

export async function signupCompany(payload) {
  return (await apiClient.post('/auth/company/signup', payload)).data
}

export async function logout() {
  await apiClient.post('/auth/logout')
}
