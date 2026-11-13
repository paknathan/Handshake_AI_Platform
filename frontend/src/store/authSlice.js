import { createSlice, isAnyOf } from '@reduxjs/toolkit'
import * as authService from '../services/authService.js'
import { apiThunk } from './apiThunk.js'

/**
 * auth: who is logged in. There is ONE session cookie for both personas, so there is one slice:
 * role is 'student', 'company' or null. status goes idle -> loading -> ready once, on the first /auth/me check.
 */
export const fetchMe = apiThunk('auth/fetchMe', async () => {
  try {
    return await authService.getCurrentUser()
  } catch (err) {
    if (err?.status === 401) return null // nobody logged in: not an error
    throw err
  }
})
export const loginStudent = apiThunk('auth/loginStudent', ({ email, password }) => authService.loginStudent(email, password))
export const signupStudent = apiThunk('auth/signupStudent', (payload) => authService.signupStudent(payload))
export const loginCompany = apiThunk('auth/loginCompany', ({ email, password }) => authService.loginCompany(email, password))
export const signupCompany = apiThunk('auth/signupCompany', (payload) => authService.signupCompany(payload))
export const logout = apiThunk('auth/logout', () => authService.logout())

/** Matches every action after which a DIFFERENT (or no) user owns the session: other slices reset on it. */
export const sessionChanged = isAnyOf(
  logout.fulfilled, loginStudent.fulfilled, signupStudent.fulfilled, loginCompany.fulfilled, signupCompany.fulfilled,
)

const initialState = { role: null, user: null, status: 'idle', error: null }

const authSlice = createSlice({
  name: 'auth',
  initialState,
  reducers: {
    /** The profile page saved new details: keep the name and picture in the top bar current. */
    userUpdated(state, action) {
      if (state.user) state.user = { ...state.user, ...action.payload }
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(fetchMe.pending, (state) => {
        if (state.status === 'idle') state.status = 'loading' // a later refresh must not unmount the page
      })
      .addCase(fetchMe.fulfilled, (state, { payload }) => {
        state.role = payload?.role ?? null
        state.user = payload?.user ?? null
        state.status = 'ready'
        state.error = null
      })
      .addCase(fetchMe.rejected, (state, action) => {
        Object.assign(state, initialState, { status: 'ready', error: action.payload?.message ?? 'Could not check your login' })
      })
      .addCase(logout.fulfilled, () => ({ ...initialState, status: 'ready' }))
      .addMatcher(isAnyOf(loginStudent.fulfilled, signupStudent.fulfilled), (state, { payload }) => {
        Object.assign(state, { role: 'student', user: payload, status: 'ready', error: null })
      })
      .addMatcher(isAnyOf(loginCompany.fulfilled, signupCompany.fulfilled), (state, { payload }) => {
        Object.assign(state, { role: 'company', user: payload, status: 'ready', error: null })
      })
  },
})

export const { userUpdated } = authSlice.actions
export default authSlice.reducer

export const selectAuthLoading = (state) => state.auth.status !== 'ready'
export const selectStudent = (state) => (state.auth.role === 'student' ? state.auth.user : null)
export const selectCompany = (state) => (state.auth.role === 'company' ? state.auth.user : null)
