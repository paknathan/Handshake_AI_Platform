import axios from 'axios'

/**
 * Single axios instance for the whole app. `withCredentials: true` is
 * required so the session cookie set by the backend (SessionMiddleware)
 * is sent on every request -- without it, the backend can never tell
 * who's logged in.
 */
const apiClient = axios.create({
  baseURL: 'http://localhost:9050',
  withCredentials: true,
})

export default apiClient
