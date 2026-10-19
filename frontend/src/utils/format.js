/** Small display helpers shared by the student and company pages. */

const CATEGORY_LABELS = {
  full_time: 'Full-time',
  part_time: 'Part-time',
  on_campus: 'On-campus',
  internship: 'Internship',
}

export function categoryLabel(value) {
  return CATEGORY_LABELS[value] ?? value
}

/** "81556.00" -> "$81,556". Returns null when there is no salary. */
export function formatSalary(value) {
  if (value === null || value === undefined || value === '') return null
  const n = Number(value)
  if (Number.isNaN(n)) return String(value)
  return n.toLocaleString('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: 0 })
}

/** "2026-10-13" -> "Oct 13, 2026" (parsed as a local date, so no timezone shift). */
export function formatDate(iso) {
  if (!iso) return null
  const [y, m, d] = String(iso).slice(0, 10).split('-').map(Number)
  return new Date(y, m - 1, d).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })
}

/** "2026-10-13" -> { month: "OCT", day: 13 } for the calendar tile on event cards. */
export function dateParts(iso) {
  const [y, m, d] = String(iso).slice(0, 10).split('-').map(Number)
  const date = new Date(y, m - 1, d)
  return { month: date.toLocaleDateString('en-US', { month: 'short' }).toUpperCase(), day: date.getDate() }
}

/** "14:30:00" -> "2:30 PM". Returns null when there is no time. */
export function formatTime(value) {
  if (!value) return null
  const [h, m] = String(value).split(':').map(Number)
  return new Date(2000, 0, 1, h, m).toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit' })
}

/** Status -> chip color class for application statuses. */
export function statusChipClass(status) {
  return { Pending: 'pending', Reviewed: 'reviewed', Declined: 'declined' }[status] ?? 'muted'
}
