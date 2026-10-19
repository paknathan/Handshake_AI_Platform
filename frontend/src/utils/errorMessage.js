import { isApiError } from '../api/client.js'

/**
 * A message that is safe to show the user for a failed call.
 * Server-supplied messages (and "cannot reach the server") are shown as they are;
 * anything else falls back to the text you give.
 */
export default function errorMessage(err, fallback = 'Something went wrong') {
  if (isApiError(err) && (err.networkError || err.detail != null)) return err.message
  return fallback
}
