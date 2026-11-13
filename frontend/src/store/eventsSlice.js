import { createEntityAdapter, createSelector, createSlice } from '@reduxjs/toolkit'
import * as eventService from '../services/eventService.js'
import * as studentService from '../services/studentService.js'
import { apiThunk, rejectionMessage } from './apiThunk.js'
import { sessionChanged } from './authSlice.js'

/**
 * events (and registrations): every event seen so far (normalized), the last event search, and the student's
 * registrations. Registering goes through Kafka (202); the queued registration is added at once, so the Register
 * button turns into "Registered" without waiting for the worker.
 */
const eventsAdapter = createEntityAdapter()

export const searchEvents = apiThunk('events/search', (q) => eventService.searchEvents(q))
export const fetchEvent = apiThunk('events/fetchOne', (eventId) => eventService.getEvent(eventId))
export const fetchRegistrations = apiThunk('events/fetchRegistrations', () => studentService.listRegistrations())
export const registerForEvent = apiThunk('events/register', (eventId) => eventService.registerForEvent(eventId))

const initialState = eventsAdapter.getInitialState({
  search: { q: '', ids: null, status: 'idle', error: null },
  detail: {}, // eventId -> 'loading' | 'loaded' | 'failed'
  registrations: { items: null, status: 'idle', error: null },
})

const eventsSlice = createSlice({
  name: 'events',
  initialState,
  reducers: {},
  extraReducers: (builder) => {
    builder
      .addCase(searchEvents.pending, (state, { meta }) => {
        state.search.status = 'loading'
        state.search.error = null
        state.search.q = meta.arg ?? ''
      })
      .addCase(searchEvents.fulfilled, (state, { payload }) => {
        eventsAdapter.upsertMany(state, payload)
        state.search.ids = payload.map((e) => e.id)
        state.search.status = 'succeeded'
      })
      .addCase(searchEvents.rejected, (state, action) => {
        state.search.status = 'failed'
        state.search.error = rejectionMessage(action)
      })
      .addCase(fetchEvent.pending, (state, { meta }) => {
        state.detail[meta.arg] = 'loading'
      })
      .addCase(fetchEvent.fulfilled, (state, { payload, meta }) => {
        eventsAdapter.upsertOne(state, payload)
        state.detail[meta.arg] = 'loaded'
      })
      .addCase(fetchEvent.rejected, (state, { meta }) => {
        state.detail[meta.arg] = 'failed'
      })
      .addCase(fetchRegistrations.pending, (state) => {
        state.registrations.status = 'loading'
        state.registrations.error = null
      })
      .addCase(fetchRegistrations.fulfilled, (state, { payload }) => {
        state.registrations.items = payload
        state.registrations.status = 'succeeded'
      })
      .addCase(fetchRegistrations.rejected, (state, action) => {
        state.registrations.status = 'failed'
        state.registrations.error = rejectionMessage(action)
      })
      .addCase(registerForEvent.fulfilled, (state, { payload }) => {
        const items = state.registrations.items ?? []
        state.registrations.items = [payload, ...items.filter((r) => r.event_id !== payload.event_id)]
      })
      .addMatcher(sessionChanged, () => initialState)
  },
})

export default eventsSlice.reducer

const adapterSelectors = eventsAdapter.getSelectors((state) => state.events)
export const selectEventById = (state, eventId) => adapterSelectors.selectById(state, Number(eventId))
export const selectEventDetail = (state, eventId) => (state.events.detail[Number(eventId)] === 'loaded' ? selectEventById(state, eventId) : undefined)
export const selectEventDetailStatus = (state, eventId) => state.events.detail[Number(eventId)] ?? 'idle'
export const selectEventSearch = (state) => state.events.search
export const selectEventResults = createSelector(
  [(state) => state.events.search.ids, (state) => state.events.entities],
  (ids, entities) => (ids ? ids.map((id) => entities[id]).filter(Boolean) : null),
)
export const selectRegistrationsState = (state) => state.events.registrations
/** The student's registrations, soonest event first (null until loaded). */
export const selectRegistrations = createSelector([(state) => state.events.registrations.items], (items) =>
  items ? [...items].sort((a, b) => String(a.date).localeCompare(String(b.date))) : null,
)
export const selectIsRegistered = (state, eventId) =>
  !!state.events.registrations.items?.some((r) => r.event_id === Number(eventId))
