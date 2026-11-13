import { createSelector, createSlice } from '@reduxjs/toolkit'
import * as assistantService from '../services/assistantService.js'
import { apiThunk, rejectionMessage } from './apiThunk.js'
import { sessionChanged } from './authSlice.js'

/**
 * assistant: the conversation thread shown in the chat panel. It lives in the store, not in the chat component, so
 * leaving the dashboard and coming back keeps the thread. After a full page reload, loadConversation rebuilds it from
 * the server (GET /assistant/conversation), which stores the conversation in MongoDB.
 */
export const GREETING = { role: 'assistant', text: 'Hi! Ask me about jobs, events, or your applications.' }

export const loadConversation = apiThunk('assistant/load', () => assistantService.getConversation())
export const sendMessage = apiThunk('assistant/send', (text) => assistantService.sendMessage(text))
export const confirmAction = apiThunk('assistant/confirm', (approved) => assistantService.confirmAction(approved))

const initialState = { messages: [], pending: null, usage: null, loaded: false, sending: false, error: null }

const assistantSlice = createSlice({
  name: 'assistant',
  initialState,
  reducers: {
    errorCleared(state) {
      state.error = null
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(loadConversation.fulfilled, (state, { payload }) => {
        state.loaded = true
        if (state.sending || state.messages.length) return // the student already started typing: keep their thread
        state.messages = payload.messages
        state.pending = payload.pending_action ?? null
        state.usage = payload.usage ?? null
      })
      .addCase(loadConversation.rejected, (state) => {
        state.loaded = true // start empty; the next message still works
      })
      .addCase(sendMessage.pending, (state, { meta }) => {
        state.messages.push({ role: 'user', text: meta.arg })
        state.sending = true
        state.error = null
      })
      .addCase(sendMessage.fulfilled, (state, { payload, meta }) => {
        const reply = { role: 'assistant', text: payload.reply }
        // /new ends the conversation on the server too: start the visible thread again from the reply
        state.messages = meta.arg.trim().toLowerCase() === '/new' ? [reply] : [...state.messages, reply]
        state.pending = payload.pending_action ?? null
        state.sending = false
        if (meta.arg.trim().toLowerCase() === '/new') state.usage = null
        else if (payload.usage) state.usage = payload.usage // token use after this turn (Part 6)
      })
      .addCase(sendMessage.rejected, (state, action) => {
        state.sending = false
        state.error = rejectionMessage(action)
      })
      .addCase(confirmAction.pending, (state, { meta }) => {
        state.messages.push({ role: 'user', text: meta.arg ? 'Approve' : 'Decline' })
        state.sending = true
        state.error = null
      })
      .addCase(confirmAction.fulfilled, (state, { payload }) => {
        state.messages.push({ role: 'assistant', text: payload.reply })
        state.pending = payload.pending_action ?? null
        state.sending = false
        if (payload.usage) state.usage = payload.usage
      })
      .addCase(confirmAction.rejected, (state, action) => {
        state.sending = false
        state.error = rejectionMessage(action)
      })
      .addMatcher(sessionChanged, () => initialState)
  },
})

export const { errorCleared } = assistantSlice.actions
export default assistantSlice.reducer

/** What the panel shows: the thread, or the greeting when it is empty. Memoized, so it is the same array until it changes. */
export const selectChatMessages = createSelector([(state) => state.assistant.messages], (messages) =>
  messages.length ? messages : [GREETING],
)
export const selectPendingAction = (state) => state.assistant.pending
export const selectAssistantSending = (state) => state.assistant.sending
export const selectAssistantError = (state) => state.assistant.error
export const selectConversationLoaded = (state) => state.assistant.loaded
/** Token use of the conversation: { context_tokens, context_window, context_percent, warning, ... } or null. */
export const selectContextUsage = (state) => state.assistant.usage
