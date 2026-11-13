import { configureStore } from '@reduxjs/toolkit'
import auth from './authSlice.js'
import jobs from './jobsSlice.js'
import applications from './applicationsSlice.js'
import events from './eventsSlice.js'
import saved from './savedSlice.js'
import assistant from './assistantSlice.js'

/**
 * The Redux store (Lab 2, Part 4). One slice per area of the app:
 *
 *   auth          who is logged in (student or company)       authSlice.js
 *   jobs          jobs and their companies, the last search    jobsSlice.js
 *   applications  the student's applications, status filter   applicationsSlice.js
 *   events        events and the student's registrations      eventsSlice.js
 *   saved         saved jobs                                   savedSlice.js
 *   assistant     the AI assistant conversation                assistantSlice.js
 *
 * Slices talk to the backend only through services/ (never Axios). Redux DevTools is on in every build, including
 * the Docker image, so the state can be inspected and screenshotted in the running app.
 */
export function makeStore(preloadedState) {
  return configureStore({
    reducer: { auth, jobs, applications, events, saved, assistant },
    preloadedState,
    devTools: { name: 'Handshake p05' },
  })
}

export const store = makeStore()
