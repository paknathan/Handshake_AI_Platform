/**
 * The Redux store (Lab 2, Part 4): reducers and selectors, tested with Node's built-in runner (`npm test`).
 * Thunk results are fed in as their fulfilled / rejected actions, so no server is needed.
 */
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { makeStore } from '../src/store/index.js'
import { fetchMe, loginStudent, logout, selectAuthLoading, selectCompany, selectStudent, userUpdated } from '../src/store/authSlice.js'
import { fetchJob, jobSelected, searchJobs, selectCompanyByName, selectJobDetail, selectJobsByCompany, selectSearchResults } from '../src/store/jobsSlice.js'
import {
  applyToJob, fetchApplications, selectApplicationCounts, selectFilteredApplications, selectHasApplied, statusFilterChanged,
} from '../src/store/applicationsSlice.js'
import { fetchRegistrations, registerForEvent, searchEvents, selectEventResults, selectIsRegistered, selectRegistrations } from '../src/store/eventsSlice.js'
import { fetchSavedJobs, saveJob, selectIsSaved, selectSavedCount, unsaveJob } from '../src/store/savedSlice.js'
import {
  GREETING, confirmAction, loadConversation, selectChatMessages, selectContextUsage, selectPendingAction, sendMessage,
} from '../src/store/assistantSlice.js'

const ok = (thunk, payload, arg) => thunk.fulfilled(payload, 'req', arg)
const pending = (thunk, arg) => thunk.pending('req', arg)
const failed = (thunk, message, arg) => thunk.rejected(null, 'req', arg, { name: 'ApiError', message, detail: message })

const ADA = { id: 1, name: 'Ada Lovelace', email: 'ada@example.com' }
const job = (id, extra = {}) => ({ id, title: `Job ${id}`, company_name: 'Acme', category: 'internship', ...extra })

// ---------- auth ----------
test('auth: loading until /auth/me answers, then the student is selected', () => {
  const store = makeStore()
  assert.equal(selectAuthLoading(store.getState()), true)
  store.dispatch(pending(fetchMe))
  store.dispatch(ok(fetchMe, { role: 'student', user: ADA }))
  assert.equal(selectAuthLoading(store.getState()), false)
  assert.deepEqual(selectStudent(store.getState()), ADA)
  assert.equal(selectCompany(store.getState()), null)
})

test('auth: nobody logged in (null) and a company login are told apart', () => {
  const store = makeStore()
  store.dispatch(ok(fetchMe, null))
  assert.equal(selectStudent(store.getState()), null)
  store.dispatch(ok(fetchMe, { role: 'company', user: { id: 9, name: 'Acme' } }))
  assert.equal(selectStudent(store.getState()), null)
  assert.equal(selectCompany(store.getState()).name, 'Acme')
})

test('auth: a later refresh does not show the loading screen again; profile edits update the top bar', () => {
  const store = makeStore()
  store.dispatch(ok(loginStudent, ADA, { email: ADA.email, password: 'x' }))
  store.dispatch(pending(fetchMe))
  assert.equal(selectAuthLoading(store.getState()), false)
  store.dispatch(userUpdated({ name: 'Ada King' }))
  assert.equal(selectStudent(store.getState()).name, 'Ada King')
})

test('logging out empties every slice, so the next user sees nothing of the last one', () => {
  const store = makeStore()
  store.dispatch(ok(loginStudent, ADA, {}))
  store.dispatch(ok(searchJobs, [job(1)], {}))
  store.dispatch(ok(fetchApplications, [{ id: 5, job_id: 1, status: 'Pending', applied_date: '2026-11-01T00:00:00' }]))
  store.dispatch(ok(fetchSavedJobs, [job(1)]))
  store.dispatch(pending(sendMessage, 'hello'))
  store.dispatch(ok(logout))
  const s = store.getState()
  assert.equal(selectStudent(s), null)
  assert.equal(selectSearchResults(s), null)
  assert.equal(selectFilteredApplications(s).length, 0)
  assert.equal(s.saved.jobs, null)
  assert.deepEqual(selectChatMessages(s), [GREETING])
})

// ---------- jobs and companies ----------
test('jobs: a search keeps its order, selects the first result, and keeps a selection that is still there', () => {
  const store = makeStore()
  store.dispatch(pending(searchJobs, { q: 'data' }))
  assert.equal(store.getState().jobs.search.status, 'loading')
  store.dispatch(ok(searchJobs, [job(3), job(1)], { q: 'data' }))
  assert.deepEqual(selectSearchResults(store.getState()).map((j) => j.id), [3, 1])
  assert.equal(store.getState().jobs.selectedId, 3)
  store.dispatch(jobSelected(1))
  store.dispatch(ok(searchJobs, [job(1), job(7)], { q: 'intern' }))
  assert.equal(store.getState().jobs.selectedId, 1)
  assert.equal(store.getState().jobs.search.filters.q, 'intern')
})

test('jobs: details arrive with the company, and selectors are memoized', () => {
  const store = makeStore()
  store.dispatch(ok(searchJobs, [job(1), job(2, { company_name: 'Globex' })], {}))
  assert.equal(selectJobDetail(store.getState(), 1), undefined)
  store.dispatch(ok(fetchJob, job(1, { description: 'SQL', company_description: 'Rockets', company_contact_info: 'hr@acme' }), '1'))
  assert.equal(selectJobDetail(store.getState(), '1').description, 'SQL')
  assert.deepEqual(selectCompanyByName(store.getState(), 'Acme'), { name: 'Acme', description: 'Rockets', contact_info: 'hr@acme' })
  assert.deepEqual(selectJobsByCompany(store.getState(), 'Globex').map((j) => j.id), [2])
  assert.equal(selectSearchResults(store.getState()), selectSearchResults(store.getState()))
})

test('jobs: a failed search keeps its message', () => {
  const store = makeStore()
  store.dispatch(failed(searchJobs, 'Cannot reach the server.', {}))
  assert.deepEqual([store.getState().jobs.search.status, store.getState().jobs.search.error], ['failed', 'Cannot reach the server.'])
})

// ---------- applications ----------
test('applications: filtered by status in a selector, counted, newest first', () => {
  const store = makeStore()
  store.dispatch(ok(fetchApplications, [
    { id: 1, job_id: 10, status: 'Pending', applied_date: '2026-10-01T10:00:00' },
    { id: 2, job_id: 11, status: 'Reviewed', applied_date: '2026-11-01T10:00:00' },
    { id: 3, job_id: 12, status: 'Pending', applied_date: '2026-10-15T10:00:00' },
  ]))
  assert.deepEqual(selectFilteredApplications(store.getState()).map((a) => a.id), [2, 3, 1])
  store.dispatch(statusFilterChanged('Pending'))
  assert.deepEqual(selectFilteredApplications(store.getState()).map((a) => a.id), [3, 1])
  assert.deepEqual(selectApplicationCounts(store.getState()), { total: 3, Pending: 2, Reviewed: 1, Declined: 0 })
})

test('applications: an application queued through Kafka (202) shows up at once as Pending', () => {
  const store = makeStore()
  assert.equal(selectHasApplied(store.getState(), '20'), false)
  store.dispatch(ok(applyToJob, { id: 9, job_id: 20, status: 'Pending', applied_date: '2026-11-12T10:00:00' }, { jobId: '20' }))
  assert.equal(selectHasApplied(store.getState(), '20'), true)
})

// ---------- events and registrations ----------
test('events: search results in order; registering marks the event registered once', () => {
  const store = makeStore()
  store.dispatch(ok(searchEvents, [{ id: 2, name: 'Fair' }, { id: 1, name: 'Talk' }], ''))
  assert.deepEqual(selectEventResults(store.getState()).map((e) => e.id), [2, 1])
  store.dispatch(ok(fetchRegistrations, [{ id: 1, event_id: 1, event_name: 'Talk', date: '2026-12-01' }]))
  assert.equal(selectIsRegistered(store.getState(), '2'), false)
  const reg = { id: 2, event_id: 2, event_name: 'Fair', date: '2026-11-20' }
  store.dispatch(ok(registerForEvent, reg, '2'))
  store.dispatch(ok(registerForEvent, reg, '2'))
  assert.equal(selectIsRegistered(store.getState(), '2'), true)
  assert.deepEqual(selectRegistrations(store.getState()).map((r) => r.event_id), [2, 1]) // soonest first
})

// ---------- saved items ----------
test('saved: save and unsave update the list; an approved assistant action marks it stale', () => {
  const store = makeStore()
  store.dispatch(ok(fetchSavedJobs, [job(1)]))
  store.dispatch(ok(saveJob, job(2), job(2)))
  assert.equal(selectSavedCount(store.getState()), 2)
  assert.equal(selectIsSaved(store.getState(), '2'), true)
  store.dispatch(ok(unsaveJob, 1, '1'))
  assert.equal(selectIsSaved(store.getState(), 1), false)
  store.dispatch(ok(confirmAction, { reply: 'Saved.', pending_action: null }, true))
  assert.equal(store.getState().saved.status, 'idle')
})

// ---------- assistant conversation ----------
test('assistant: the message shows at once, the reply follows, a pending action is kept', () => {
  const store = makeStore()
  assert.deepEqual(selectChatMessages(store.getState()), [GREETING])
  store.dispatch(pending(sendMessage, 'save job 4'))
  assert.equal(store.getState().assistant.sending, true)
  const action = { tool_name: 'save_job_or_event', arguments: { item_type: 'job', item_id: 4 } }
  store.dispatch(ok(sendMessage, { reply: 'May I save it?', pending_action: action }, 'save job 4'))
  assert.deepEqual(selectChatMessages(store.getState()).map((m) => m.text), ['save job 4', 'May I save it?'])
  assert.deepEqual(selectPendingAction(store.getState()), action)
  store.dispatch(pending(confirmAction, false))
  store.dispatch(ok(confirmAction, { reply: 'Cancelled.', pending_action: null }, false))
  assert.equal(selectPendingAction(store.getState()), null)
  assert.deepEqual(selectChatMessages(store.getState()).slice(-2).map((m) => m.text), ['Decline', 'Cancelled.'])
})

test('assistant: the thread survives leaving the page (it is in the store) and is reloaded after a refresh', () => {
  const store = makeStore()
  store.dispatch(ok(loadConversation, { messages: [{ role: 'user', text: 'hi' }, { role: 'assistant', text: 'Hello!' }], pending_action: null }))
  assert.equal(store.getState().assistant.loaded, true)
  assert.deepEqual(selectChatMessages(store.getState()).map((m) => m.text), ['hi', 'Hello!'])
  // a reload answer that arrives after the student already typed must not wipe their message
  store.dispatch(pending(sendMessage, 'more'))
  store.dispatch(ok(loadConversation, { messages: [], pending_action: null }))
  assert.equal(selectChatMessages(store.getState()).at(-1).text, 'more')
})

test('assistant: /new starts the visible thread again; an error is kept for the panel', () => {
  const store = makeStore()
  store.dispatch(pending(sendMessage, 'hello'))
  store.dispatch(ok(sendMessage, { reply: 'Hi', pending_action: null }, 'hello'))
  store.dispatch(pending(sendMessage, '/new'))
  store.dispatch(ok(sendMessage, { reply: 'Started a new conversation.', pending_action: null }, '/new'))
  assert.deepEqual(selectChatMessages(store.getState()).map((m) => m.text), ['Started a new conversation.'])
  store.dispatch(pending(sendMessage, 'x'))
  store.dispatch(failed(sendMessage, 'The assistant is busy', 'x'))
  assert.deepEqual([store.getState().assistant.sending, store.getState().assistant.error], [false, 'The assistant is busy'])
})

test('assistant: token use from each reply is kept for the context meter, and cleared by /new', () => {
  const store = makeStore()
  const usage = { context_tokens: 6100, context_window: 8192, context_percent: 74.5, warning: true }
  store.dispatch(pending(sendMessage, 'hello'))
  store.dispatch(ok(sendMessage, { reply: 'Hi', pending_action: null, usage, trace_id: 't1' }, 'hello'))
  assert.deepEqual(selectContextUsage(store.getState()), usage)
  store.dispatch(pending(sendMessage, '/memory'))
  store.dispatch(ok(sendMessage, { reply: 'Your memory', pending_action: null, usage: null }, '/memory'))
  assert.deepEqual(selectContextUsage(store.getState()), usage) // a command does not use the model: keep the figure
  store.dispatch(ok(sendMessage, { reply: 'Started a new conversation.', pending_action: null }, '/new'))
  assert.equal(selectContextUsage(store.getState()), null)
})
