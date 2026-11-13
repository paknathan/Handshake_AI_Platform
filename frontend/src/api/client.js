import axios from 'axios'

/**
 * The one place that knows how to talk to the backend over HTTP.
 *
 * - Base URL: '/api' (same origin). The nginx gateway (Docker/Kubernetes) and the Vite dev server
 *   both forward /api to the backend, so the browser never needs to know where the services live.
 *   Set VITE_API_URL in frontend/.env to point somewhere else.
 * - `withCredentials: true` sends the session cookie on every request; without
 *   it the backend can never tell who is logged in.
 * - Every failure is turned into an ApiError, so the rest of the app (services,
 *   pages) never has to look inside an Axios error.
 */
export const API_BASE_URL = import.meta.env?.VITE_API_URL ?? '/api' // ?. so Node (the store tests) can load this file

/** A failed API call: `status` (null if the server was unreachable), `message`, and the raw `detail`. */
export class ApiError extends Error {
  constructor(message, { status = null, detail = null, networkError = false } = {}) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.detail = detail
    this.networkError = networkError
  }
}

/**
 * FastAPI sends `detail` as a plain string for errors the backend raises itself
 * ("Email already registered") but as a LIST of objects for request validation
 * failures (422). Flatten either into one readable string.
 */
function detailToMessage(detail) {
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail
      .map((d) => {
        const field = Array.isArray(d.loc) ? d.loc.filter((p) => p !== 'body' && p !== 'query').join('.') : ''
        return field ? `${field}: ${d.msg}` : d.msg
      })
      .join('; ')
  }
  return null
}

/** True for any error produced by this client (checked by name, so it works even if a module is loaded twice in dev). */
export const isApiError = (err) => err?.name === 'ApiError'

const apiClient = axios.create({ baseURL: API_BASE_URL, withCredentials: true })

apiClient.interceptors.response.use(
  (response) => response,
  async (error) => {
    if (!error.response) {
      return Promise.reject(new ApiError('Cannot reach the server. Is the backend running?', { networkError: true }))
    }
    let body = error.response.data
    // For downloads (responseType: 'blob') even an error body arrives as a Blob; read the JSON out of it.
    if (typeof Blob !== 'undefined' && body instanceof Blob) {
      try {
        body = JSON.parse(await body.text())
      } catch {
        body = null
      }
    }
    const detail = body?.detail ?? null
    return Promise.reject(
      new ApiError(detailToMessage(detail) ?? `Request failed (${error.response.status})`, { status: error.response.status, detail }),
    )
  },
)

export default apiClient
