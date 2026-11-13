import { createEntityAdapter, createSelector, createSlice } from '@reduxjs/toolkit'
import * as jobService from '../services/jobService.js'
import * as studentService from '../services/studentService.js'
import { apiThunk, rejectionMessage } from './apiThunk.js'
import { sessionChanged } from './authSlice.js'

/**
 * applications: the student's applications (normalized, newest first) and the status filter of the My Applications
 * page. All of them are loaded once and filtered by a memoized selector, so switching the filter costs no request.
 * Applying goes through Kafka: the API answers 202 with the queued application, which is added right away as Pending.
 */
export const STATUSES = ['Pending', 'Reviewed', 'Declined']

const applicationsAdapter = createEntityAdapter({ sortComparer: (a, b) => String(b.applied_date).localeCompare(String(a.applied_date)) })

export const fetchApplications = apiThunk('applications/fetchAll', () => studentService.listApplications())
export const applyToJob = apiThunk('applications/apply', ({ jobId, file }) => jobService.applyToJob(jobId, file))

const initialState = applicationsAdapter.getInitialState({ status: 'idle', error: null, statusFilter: '' })

const applicationsSlice = createSlice({
  name: 'applications',
  initialState,
  reducers: {
    statusFilterChanged(state, action) {
      state.statusFilter = action.payload
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(fetchApplications.pending, (state) => {
        state.status = 'loading'
        state.error = null
      })
      .addCase(fetchApplications.fulfilled, (state, { payload }) => {
        applicationsAdapter.setAll(state, payload)
        state.status = 'succeeded'
      })
      .addCase(fetchApplications.rejected, (state, action) => {
        state.status = 'failed'
        state.error = rejectionMessage(action)
      })
      .addCase(applyToJob.fulfilled, (state, { payload }) => {
        applicationsAdapter.upsertOne(state, payload)
      })
      .addMatcher(sessionChanged, () => initialState)
  },
})

export const { statusFilterChanged } = applicationsSlice.actions
export default applicationsSlice.reducer

const adapterSelectors = applicationsAdapter.getSelectors((state) => state.applications)
export const selectAllApplications = adapterSelectors.selectAll
export const selectApplicationsState = (state) => state.applications
export const selectStatusFilter = (state) => state.applications.statusFilter
/** The applications the page shows: all of them, or only those with the chosen status. */
export const selectFilteredApplications = createSelector([selectAllApplications, selectStatusFilter], (apps, status) =>
  status ? apps.filter((a) => a.status === status) : apps,
)
/** { Pending: n, Reviewed: n, Declined: n, total: n } for the filter buttons and the dashboard. */
export const selectApplicationCounts = createSelector([selectAllApplications], (apps) => {
  const counts = { total: apps.length, ...Object.fromEntries(STATUSES.map((s) => [s, 0])) }
  for (const a of apps) counts[a.status] = (counts[a.status] ?? 0) + 1
  return counts
})
export const selectHasApplied = (state, jobId) => selectAllApplications(state).some((a) => a.job_id === Number(jobId))
