import apiClient from '../api/client.js'

/** Upcoming events, soonest first. `q` (optional) matches the event name. */
export async function searchEvents(q) {
  const params = q ? { q } : {}
  return (await apiClient.get('/events', { params })).data
}

export async function getEvent(eventId) {
  return (await apiClient.get(`/events/${eventId}`)).data
}

export async function registerForEvent(eventId) {
  return (await apiClient.post(`/events/${eventId}/register`)).data
}
