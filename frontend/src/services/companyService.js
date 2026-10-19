import apiClient from '../api/client.js'

// ---- profile ----
export async function getProfile() {
  return (await apiClient.get('/companies/me/profile')).data
}

export async function updateProfile(payload) {
  return (await apiClient.put('/companies/me/profile', payload)).data
}

/** Upload a PNG/JPEG logo (a File). Resolves to the updated profile. */
export async function uploadLogo(file) {
  const body = new FormData()
  body.append('picture', file)
  return (await apiClient.post('/companies/me/profile-picture', body)).data
}

// ---- jobs ----
export async function listJobs() {
  return (await apiClient.get('/companies/me/jobs')).data
}

export async function createJob(payload) {
  return (await apiClient.post('/companies/me/jobs', payload)).data
}

// ---- applicants ----
export async function listApplicants(jobId, status) {
  const params = status ? { status } : {}
  return (await apiClient.get(`/companies/me/jobs/${jobId}/applications`, { params })).data
}

export async function updateApplicationStatus(applicationId, status) {
  return (await apiClient.put(`/companies/me/applications/${applicationId}/status`, { status })).data
}

/** The applicant's resume as a PDF Blob (ready for URL.createObjectURL). */
export async function getResumePdf(applicationId) {
  const { data } = await apiClient.get(`/companies/me/applications/${applicationId}/resume`, { responseType: 'blob' })
  return new Blob([data], { type: 'application/pdf' })
}

// ---- students ----
export async function searchStudents({ q, major, skill } = {}) {
  const params = {}
  if (q) params.q = q
  if (major) params.major = major
  if (skill) params.skill = skill
  return (await apiClient.get('/companies/me/students', { params })).data
}

export async function getStudent(studentId) {
  return (await apiClient.get(`/companies/me/students/${studentId}`)).data
}

// ---- events ----
export async function listEvents() {
  return (await apiClient.get('/companies/me/events')).data
}

export async function createEvent(payload) {
  return (await apiClient.post('/companies/me/events', payload)).data
}

export async function listEventRegistrations(eventId) {
  return (await apiClient.get(`/companies/me/events/${eventId}/registrations`)).data
}
