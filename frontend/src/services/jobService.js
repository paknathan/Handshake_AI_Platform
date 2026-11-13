import apiClient from '../api/client.js'

/** Search jobs. Blank filters are left out of the request. */
export async function searchJobs({ q, category, city } = {}) {
  const params = {}
  if (q) params.q = q
  if (category) params.category = category
  if (city) params.city = city
  return (await apiClient.get('/jobs', { params })).data
}

export async function getJob(jobId) {
  return (await apiClient.get(`/jobs/${jobId}`)).data
}

/** Apply with a PDF resume (a File from an <input type="file">). */
export async function applyToJob(jobId, resumeFile) {
  const body = new FormData()
  body.append('resume', resumeFile)
  // No manual Content-Type: the browser adds the multipart boundary for FormData bodies.
  return (await apiClient.post(`/jobs/${jobId}/apply`, body)).data
}

/** The logged-in student's saved jobs, most recently saved first. */
export async function listSavedJobs() {
  return (await apiClient.get('/jobs/saved')).data
}

export async function saveJob(jobId) {
  return (await apiClient.post(`/jobs/${jobId}/save`)).data
}

export async function unsaveJob(jobId) {
  await apiClient.delete(`/jobs/${jobId}/save`)
}
