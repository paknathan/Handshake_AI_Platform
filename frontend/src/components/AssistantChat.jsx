import { useEffect, useRef, useState } from 'react'
import { useDispatch, useSelector } from 'react-redux'
import {
  confirmAction, loadConversation, selectAssistantError, selectAssistantSending, selectChatMessages,
  selectContextUsage, selectConversationLoaded, selectPendingAction, sendMessage,
} from '../store/assistantSlice.js'

/** Show the model's **bold** markers as bold text instead of literal asterisks. */
function renderText(text) {
  return text.split(/\*\*(.+?)\*\*/g).map((part, i) => (i % 2 ? <strong key={i}>{part}</strong> : part))
}

/** Token use of the conversation (Part 6): tokens in the context window, as a bar; amber above 70 %. */
function ContextMeter({ usage }) {
  const pct = Math.min(100, usage.context_percent)
  return (
    <div className="small text-muted mt-1" title={usage.reported_by_model ? 'Counted by the model' : 'Estimated'}>
      Context: {usage.context_tokens.toLocaleString()} / {usage.context_window.toLocaleString()} tokens ({usage.context_percent}%)
      {usage.turn_prompt_tokens != null && ` · last reply: ${usage.turn_prompt_tokens.toLocaleString()} in, ${usage.turn_completion_tokens.toLocaleString()} out`}
      <div className="progress mt-1" style={{ height: 4 }} role="progressbar" aria-label="Context used" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100}>
        <div className={`progress-bar ${usage.warning ? 'bg-warning' : ''}`} style={{ width: `${pct}%` }} />
      </div>
    </div>
  )
}

/**
 * Chat panel for the AI assistant. The conversation lives in the Redux store (store/assistantSlice.js), not in this
 * component, so leaving the page and coming back keeps the thread; after a full reload it is fetched again from the
 * server. When the assistant wants to change something (save a job, register for an event) the reply carries a
 * pending action and the student must Approve or Decline it before it happens.
 */
export default function AssistantChat() {
  const dispatch = useDispatch()
  const messages = useSelector(selectChatMessages)
  const pending = useSelector(selectPendingAction)
  const sending = useSelector(selectAssistantSending)
  const error = useSelector(selectAssistantError)
  const loaded = useSelector(selectConversationLoaded)
  const usage = useSelector(selectContextUsage)
  const [input, setInput] = useState('') // what is being typed is local UI state, not app state
  const bottomRef = useRef(null)

  useEffect(() => {
    if (!loaded) dispatch(loadConversation())
  }, [loaded, dispatch])

  useEffect(() => {
    bottomRef.current?.scrollIntoView?.({ behavior: 'smooth' })
  }, [messages, sending])

  function handleSend(e) {
    e.preventDefault()
    const text = input.trim()
    if (!text || sending || pending) return
    setInput('')
    dispatch(sendMessage(text))
  }

  function handleConfirm(approved) {
    dispatch(confirmAction(approved))
  }

  return (
    <div className="card">
      <div className="card-header">
        <div className="fw-semibold">AI Assistant</div>
        {usage && <ContextMeter usage={usage} />}
      </div>
      {usage?.warning && (
        <div className="alert alert-warning rounded-0 mb-0 py-2 small" role="status">
          The conversation is using {usage.context_percent}% of my context window. Type <code>/compact</code> to
          summarize it (I also do this on my own at 60%).
        </div>
      )}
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
