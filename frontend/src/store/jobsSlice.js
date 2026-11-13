import { createEntityAdapter, createSelector, createSlice } from '@reduxjs/toolkit'
import * as jobService from '../services/jobService.js'
import { apiThunk, rejectionMessage } from './apiThunk.js'
import { sessionChanged } from './authSlice.js'

/**
 * jobs (and the companies behind them): every job seen so far, normalized by id (an entity adapter), the last search
 * (its filters and the ids it returned, in order), the job selected in the preview pane, and the companies whose
 * details came with a job's details. Keeping the search here means leaving the Jobs page and coming back shows the
 * same results without another request.
 */
const jobsAdapter = createEntityAdapter()

export const searchJobs = apiThunk('jobs/search', (filters) => jobService.searchJobs(filters))
export const fetchJob = apiThunk('jobs/fetchOne', (jobId) => jobService.getJob(jobId))

const initialState = jobsAdapter.getInitialState({
  search: { filters: { q: '', category: '', city: '' }, ids: null, status: 'idle', error: null },
  selectedId: null,
  detail: {}, // jobId -> 'loading' | 'loaded' | 'failed'
  companies: {}, // company name -> { name, description, contact_info }
})

const jobsSlice = createSlice({
  name: 'jobs',
  initialState,
  reducers: {
    jobSelected(state, action) {
      state.selectedId = action.payload
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(searchJobs.pending, (state, { meta }) => {
        state.search.status = 'loading'
        state.search.error = null
        state.search.filters = { q: '', category: '', city: '', ...meta.arg }
      })
      .addCase(searchJobs.fulfilled, (state, { payload, meta }) => {
        jobsAdapter.upsertMany(state, payload)
        state.search.filters = { q: '', category: '', city: '', ...meta.arg } // the filters these results are for
        state.search.ids = payload.map((j) => j.id)
        state.search.status = 'succeeded'
        // keep the current selection if it is still in the results, else select the first
        if (!state.search.ids.includes(state.selectedId)) state.selectedId = state.search.ids[0] ?? null
      })
      .addCase(searchJobs.rejected, (state, action) => {
        state.search.status = 'failed'
        state.search.error = rejectionMessage(action)
      })
      .addCase(fetchJob.pending, (state, { meta }) => {
        state.detail[meta.arg] = 'loading'
      })
      .addCase(fetchJob.fulfilled, (state, { payload, meta }) => {
        jobsAdapter.upsertOne(state, payload)
        state.detail[meta.arg] = 'loaded'
        state.companies[payload.company_name] = {
          name: payload.company_name, description: payload.company_description, contact_info: payload.company_contact_info,
        }
      })
      .addCase(fetchJob.rejected, (state, { meta }) => {
        state.detail[meta.arg] = 'failed'
      })
      .addMatcher(sessionChanged, () => initialState)
  },
})

export const { jobSelected } = jobsSlice.actions
export default jobsSlice.reducer

const adapterSelectors = jobsAdapter.getSelectors((state) => state.jobs)
export const selectAllJobs = adapterSelectors.selectAll
export const selectJobById = (state, jobId) => adapterSelectors.selectById(state, Number(jobId))
export const selectJobSearch = (state) => state.jobs.search
export const selectSelectedJobId = (state) => state.jobs.selectedId
/** The full details of a job, or undefined until fetchJob has loaded them ('loading' / 'failed' via selectJobDetailStatus). */
export const selectJobDetail = (state, jobId) => (state.jobs.detail[Number(jobId)] === 'loaded' ? selectJobById(state, jobId) : undefined)
export const selectJobDetailStatus = (state, jobId) => state.jobs.detail[Number(jobId)] ?? 'idle'
/** The last search's results in order, or null before the first search. Memoized: same array until something changes. */
export const selectSearchResults = createSelector(
  [(state) => state.jobs.search.ids, (state) => state.jobs.entities],
  (ids, entities) => (ids ? ids.map((id) => entities[id]).filter(Boolean) : null),
)
export const selectCompanyByName = (state, name) => state.jobs.companies[name] ?? null
export const selectJobsByCompany = createSelector(
  [selectAllJobs, (_state, companyName) => companyName],
  (jobs, companyName) => jobs.filter((j) => j.company_name === companyName),
)
