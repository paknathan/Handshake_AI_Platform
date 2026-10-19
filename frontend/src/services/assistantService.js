import apiClient from '../api/client.js'

/** Send a message to the AI assistant; resolves to { reply, pending_action }. */
export async function sendMessage(message) {
  return (await apiClient.post('/assistant/chat', { message })).data
}

/** Answer the assistant's "may I save this?" question; resolves to { reply, pending_action }. */
export async function confirmAction(approved) {
  return (await apiClient.post('/assistant/confirm', { approved })).data
}
