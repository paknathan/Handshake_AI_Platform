/**
 * Turns an axios error into a string that is safe to render.
 *
 * FastAPI returns `detail` as a plain string for errors we raise ourselves
 * (e.g. "Email already registered") but as an ARRAY of objects for request
 * validation failures (422). Rendering that array directly would crash React,
 * so flatten it to "field: message" text.
 */
export default function errorMessage(err, fallback = 'Something went wrong') {
  const detail = err?.response?.data?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail
      .map((d) => {
        const field = Array.isArray(d.loc) ? d.loc.filter((p) => p !== 'body' && p !== 'query').join('.') : ''
        return field ? `${field}: ${d.msg}` : d.msg
      })
      .join('; ')
  }
  if (err?.response == null && err?.request) return 'Cannot reach the server. Is the backend running?'
  return fallback
}
