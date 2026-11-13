import { createAsyncThunk } from '@reduxjs/toolkit'

/**
 * createAsyncThunk for a service call. A failure is rejected with a plain, serializable copy of the ApiError
 * (name, message, status, detail, networkError), so reducers can store it and `utils/errorMessage` still recognises it
 * after `dispatch(...).unwrap()` throws it.
 */
export function apiThunk(type, call) {
  return createAsyncThunk(type, async (arg, { rejectWithValue }) => {
    try {
      return await call(arg)
    } catch (err) {
      return rejectWithValue({
        name: err?.name ?? 'Error',
        message: err?.message ?? 'Request failed',
        status: err?.status ?? null,
        detail: err?.detail ?? null,
        networkError: !!err?.networkError,
      })
    }
  })
}

/** The message to keep in state for a rejected thunk. */
export const rejectionMessage = (action) => action.payload?.message ?? action.error?.message ?? 'Request failed'
