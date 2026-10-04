import apiClient from '../api/client.js'

/**
 * Turns a backend-relative path (e.g. "uploads/profile_pictures/3_ab12.png")
 * into a full URL the browser can load. Returns null when there's no path.
 */
export default function assetUrl(path) {
  if (!path) return null
  return `${apiClient.defaults.baseURL}/${path}`
}
