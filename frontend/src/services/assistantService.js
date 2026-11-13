import apiClient from '../api/client.js'

/** Send a message to the AI assistant; resolves to { reply, pending_action }. */
export async function sendMessage(message) {
  return (await apiClient.post('/assistant/chat', { message })).data
}

/** Answer the assistant's "may I save this?" question; resolves to { reply, pending_action }. */
export async function confirmAction(approved) {
  return (await apiClient.post('/assistant/confirm', { approved })).data
}

/** The current conversation as the chat shows it; resolves to { messages: [{ role, text }], pending_action }. */
export async function getConversation() {
  return (await apiClient.get('/assistant/conversation')).data
}
