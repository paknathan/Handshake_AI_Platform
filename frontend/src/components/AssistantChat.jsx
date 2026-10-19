import { useEffect, useRef, useState } from 'react'
import * as assistantService from '../services/assistantService.js'
import errorMessage from '../utils/errorMessage.js'

/**
 * Chat panel for the AI assistant. Posts to POST /assistant/chat, which is a
 * stub until Part B -- the UI doesn't need to change when the real agent
 * loop replaces the backend body.
 */
export default function AssistantChat() {
  const [messages, setMessages] = useState([
    { role: 'assistant', text: 'Hi! Ask me about jobs, events, or your applications.' },
  ])
  const [input, setInput] = useState('')
  const [sending, setSending] = useState(false)
  const [error, setError] = useState('')
  const bottomRef = useRef(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView?.({ behavior: 'smooth' })
  }, [messages, sending])

  async function handleSend(e) {
    e.preventDefault()
    const text = input.trim()
    if (!text || sending) return
    setError('')
    setInput('')
    setMessages((m) => [...m, { role: 'user', text }])
    setSending(true)
    try {
      const reply = await assistantService.sendMessage(text)
      setMessages((m) => [...m, { role: 'assistant', text: reply }])
    } catch (err) {
      setError(errorMessage(err, 'The assistant could not respond'))
    } finally {
      setSending(false)
    }
  }

  return (
    <div className="card">
      <div className="card-header fw-semibold">AI Assistant</div>
      <div className="card-body" style={{ height: 320, overflowY: 'auto' }}>
        {messages.map((m, i) => (
          <div key={i} className={`d-flex mb-2 ${m.role === 'user' ? 'justify-content-end' : ''}`}>
            <div
              className={`px-3 py-2 rounded ${m.role === 'user' ? 'bg-primary text-white' : 'bg-light border'}`}
              style={{ maxWidth: '80%', whiteSpace: 'pre-wrap' }}
            >
              {m.text}
            </div>
          </div>
        ))}
        {sending && <div className="text-muted small">Assistant is thinking...</div>}
        <div ref={bottomRef} />
      </div>
      {error && <div className="alert alert-danger rounded-0 mb-0 py-2">{error}</div>}
      <form className="card-footer d-flex gap-2" onSubmit={handleSend}>
        <input
          className="form-control"
          placeholder="Type a message..."
          value={input}
          onChange={(e) => setInput(e.target.value)}
          maxLength={2000}
          disabled={sending}
          aria-label="Message to the assistant"
        />
        <button className="btn btn-primary" type="submit" disabled={sending || !input.trim()}>
          Send
        </button>
      </form>
    </div>
  )
}
