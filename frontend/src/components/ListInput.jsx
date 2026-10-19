import { useState } from 'react'

/**
 * Edits a list of short text values as removable chips.
 *
 * A comma-separated text box would split a value like "Washington, D.C." in
 * two, so each value is added on its own (Enter, the Add button, or leaving
 * the box with text in it) and shown as a chip with a remove button.
 * The limits mirror the backend (10 items, 80 characters each); the backend
 * is still the real authority.
 */
export default function ListInput({ label, values, onChange, placeholder, maxItems = 10, maxLength = 80 }) {
  const [draft, setDraft] = useState('')
  const [hint, setHint] = useState('')

  function add() {
    const item = draft.trim()
    if (!item) return
    if (values.some((v) => v.toLowerCase() === item.toLowerCase())) {
      setDraft('')
      setHint('')
      return
    }
    if (values.length >= maxItems) {
      setHint(`You can add up to ${maxItems} items.`)
      return
    }
    onChange([...values, item.slice(0, maxLength)])
    setDraft('')
    setHint('')
  }

  function handleKeyDown(e) {
    if (e.key === 'Enter') {
      e.preventDefault() // Enter should add the chip, not submit the whole form
      add()
    }
  }

  return (
    <div className="mb-3">
      <label className="form-label">{label}</label>
      <div className="d-flex flex-wrap gap-2 mb-2">
        {values.length === 0 && <span className="text-muted small">None added</span>}
        {values.map((v) => (
          <span key={v} className="badge text-bg-secondary d-inline-flex align-items-center gap-2 py-2">
            {v}
            <button
              type="button"
              className="btn-close btn-close-white"
              style={{ fontSize: '0.6rem' }}
              aria-label={`Remove ${v}`}
              onClick={() => onChange(values.filter((x) => x !== v))}
            />
          </span>
        ))}
      </div>
      <div className="d-flex gap-2">
        <input
          className="form-control"
          value={draft}
          placeholder={placeholder}
          maxLength={maxLength}
          aria-label={`Add to ${label}`}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={handleKeyDown}
          onBlur={add}
        />
        <button type="button" className="btn btn-outline-secondary" onClick={add}>Add</button>
      </div>
      {hint && <div className="text-danger small mt-1">{hint}</div>}
    </div>
  )
}
