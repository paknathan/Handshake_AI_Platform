import apiClient from '../api/client.js'

// ---- my profile ----
export async function getProfile() {
  return (await apiClient.get('/students/me/profile')).data
}

export async function updateProfile(payload) {
  return (await apiClient.put('/students/me/profile', payload)).data
}

/** Upload a PNG/JPEG (a File). Resolves to the updated profile. */
export async function uploadProfilePicture(file) {
  const body = new FormData()
  body.append('picture', file)
  return (await apiClient.post('/students/me/profile-picture', body)).data
}

// ---- my activity ----
export async function listApplications(status) {
  const params = status ? { status } : {}
  return (await apiClient.get('/students/me/applications', { params })).data
}

export async function listRegistrations() {
  return (await apiClient.get('/students/me/registrations')).data
}

// ---- preferences ----
export async function getPreferences() {
  return (await apiClient.get('/students/me/preferences')).data
}

export async function savePreferences(payload) {
  return (await apiClient.put('/students/me/preferences', payload)).data
}

export async function clearPreferences() {
  await apiClient.delete('/students/me/preferences')
}

// ---- other students (the directory) ----
export async function searchStudents({ q, major } = {}) {
  const params = {}
  if (q) params.q = q
  if (major) params.major = major
  return (await apiClient.get('/students', { params })).data
}

export async function getStudent(studentId) {
  return (await apiClient.get(`/students/${studentId}`)).data
}
