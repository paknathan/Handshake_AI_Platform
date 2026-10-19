import apiClient from '../api/client.js'

/** Send a message to the AI assistant; resolves to its reply text. */
export async function sendMessage(message) {
  return (await apiClient.post('/assistant/chat', { message })).data.reply
}
