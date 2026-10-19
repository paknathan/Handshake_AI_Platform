import { useEffect, useRef, useState } from 'react'
import * as assistantService from '../services/assistantService.js'
import errorMessage from '../utils/errorMessage.js'

/** Show the model's **bold** markers as bold text instead of literal asterisks. */
function renderText(text) {
  return text.split(/\*\*(.+?)\*\*/g).map((part, i) => (i % 2 ? <strong key={i}>{part}</strong> : part))
}

/**
 * Chat panel for the AI assistant (POST /assistant/chat). When the assistant wants to
 * change something (save a job, register for an event) the reply carries a pending_action
 * and the student must Approve or Decline it (POST /assistant/confirm) before it happens.
 */
export default function AssistantChat() {
  const [messages, setMessages] = useState([
    { role: 'assistant', text: 'Hi! Ask me about jobs, events, or your applications.' },
  ])
  const [input, setInput] = useState('')
  const [sending, setSending] = useState(false)
  const [error, setError] = useState('')
  const [pending, setPending] = useState(null)
  const bottomRef = useRef(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView?.({ behavior: 'smooth' })
  }, [messages, sending])

  function showAnswer({ reply, pending_action: action }) {
    setMessages((m) => [...m, { role: 'assistant', text: reply }])
    setPending(action || null)
  }

  async function handleSend(e) {
    e.preventDefault()
    const text = input.trim()
    if (!text || sending || pending) return
    setError('')
    setInput('')
    setMessages((m) => [...m, { role: 'user', text }])
    setSending(true)
    try {
      showAnswer(await assistantService.sendMessage(text))
    } catch (err) {
      setError(errorMessage(err, 'The assistant could not respond'))
    } finally {
      setSending(false)
    }
  }

  async function handleConfirm(approved) {
    setError('')
    setSending(true)
    try {
      setMessages((m) => [...m, { role: 'user', text: approved ? 'Approve' : 'Decline' }])
      showAnswer(await assistantService.confirmAction(approved))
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
              {m.role === 'assistant' ? renderText(m.text) : m.text}
            </div>
          </div>
        ))}
        {sending && <div className="text-muted small">Assistant is thinking...</div>}
        <div ref={bottomRef} />
      </div>
      {error && <div className="alert alert-danger rounded-0 mb-0 py-2">{error}</div>}
      {pending && (
        <div className="alert alert-warning rounded-0 mb-0 py-2 d-flex align-items-center gap-2" role="alert">
          <span className="flex-grow-1">
            Allow the assistant to {pending.arguments?.item_type === 'event' ? 'register you for event' : 'save job'} #
            {pending.arguments?.item_id}?
          </span>
          <button className="btn btn-sm btn-success" disabled={sending} onClick={() => handleConfirm(true)}>
            Approve
          </button>
          <button className="btn btn-sm btn-outline-secondary" disabled={sending} onClick={() => handleConfirm(false)}>
            Decline
          </button>
        </div>
      )}
      <form className="card-footer d-flex gap-2" onSubmit={handleSend}>
        <input
          className="form-control"
          placeholder="Type a message..."
          value={input}
          onChange={(e) => setInput(e.target.value)}
          maxLength={2000}
          disabled={sending || !!pending}
          aria-label="Message to the assistant"
        />
        <button className="btn btn-primary" type="submit" disabled={sending || !!pending || !input.trim()}>
          Send
        </button>
      </form>
    </div>
  )
}
