import { createSlice, isAnyOf } from '@reduxjs/toolkit'
import * as jobService from '../services/jobService.js'
import { apiThunk, rejectionMessage } from './apiThunk.js'
import { sessionChanged } from './authSlice.js'
import { confirmAction } from './assistantSlice.js'

/**
 * saved items: the jobs the student saved (with the Save button, or through the assistant after approving it).
 * A job saved by the assistant is saved on the server, not here, so an approved assistant action marks the list
 * stale and the next page that shows it loads it again.
 */
export const fetchSavedJobs = apiThunk('saved/fetch', () => jobService.listSavedJobs())
/** Takes the job summary ({ id, title, company_name, ... }) so the list can show it without another request. */
export const saveJob = apiThunk('saved/save', async (job) => {
  await jobService.saveJob(job.id)
  return job
})
export const unsaveJob = apiThunk('saved/unsave', async (jobId) => {
  await jobService.unsaveJob(jobId)
  return Number(jobId)
})

const initialState = { jobs: null, status: 'idle', error: null }

const savedSlice = createSlice({
  name: 'saved',
  initialState,
  reducers: {},
  extraReducers: (builder) => {
    builder
      .addCase(fetchSavedJobs.pending, (state) => {
        state.status = 'loading'
        state.error = null
      })
      .addCase(fetchSavedJobs.fulfilled, (state, { payload }) => {
        state.jobs = payload
        state.status = 'succeeded'
      })
      .addCase(fetchSavedJobs.rejected, (state, action) => {
        state.status = 'failed'
        state.error = rejectionMessage(action)
      })
      .addCase(saveJob.fulfilled, (state, { payload }) => {
        state.jobs = [payload, ...(state.jobs ?? []).filter((j) => j.id !== payload.id)]
      })
      .addCase(unsaveJob.fulfilled, (state, { payload }) => {
        if (state.jobs) state.jobs = state.jobs.filter((j) => j.id !== payload)
      })
      .addCase(confirmAction.fulfilled, (state, { meta }) => {
        if (meta.arg === true) state.status = 'idle' // the assistant may have saved a job: reload when next shown
      })
      .addMatcher(isAnyOf(saveJob.rejected, unsaveJob.rejected), (state, action) => {
        state.error = rejectionMessage(action)
      })
      .addMatcher(sessionChanged, () => initialState)
  },
})

export default savedSlice.reducer

export const selectSavedState = (state) => state.saved
export const selectSavedJobs = (state) => state.saved.jobs
export const selectSavedCount = (state) => state.saved.jobs?.length ?? 0
export const selectIsSaved = (state, jobId) => !!state.saved.jobs?.some((j) => j.id === Number(jobId))
