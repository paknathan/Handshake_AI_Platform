import { useEffect } from 'react'
import { useDispatch, useSelector } from 'react-redux'
import {
  fetchMe, loginCompany, loginStudent, logout, selectAuthLoading, selectCompany, selectStudent, signupCompany, signupStudent,
} from './authSlice.js'

/**
 * The login state for components, read from the Redux auth slice. These replaced the two React auth contexts of
 * Lab 1, keeping their shape ({ student, loading, login, signup, logout, refreshMe }), so pages did not
 * have to change how they use it. login/signup/logout resolve or throw like before (unwrap()).
 */
export function useStudentAuth() {
  const dispatch = useDispatch()
  return {
    student: useSelector(selectStudent),
    loading: useSelector(selectAuthLoading),
    login: (email, password) => dispatch(loginStudent({ email, password })).unwrap(),
    signup: (payload) => dispatch(signupStudent(payload)).unwrap(),
    logout: () => dispatch(logout()).unwrap(),
    refreshMe: () => dispatch(fetchMe()),
  }
}

export function useCompanyAuth() {
  const dispatch = useDispatch()
  return {
    company: useSelector(selectCompany),
    loading: useSelector(selectAuthLoading),
    login: (email, password) => dispatch(loginCompany({ email, password })).unwrap(),
    signup: (payload) => dispatch(signupCompany(payload)).unwrap(),
    logout: () => dispatch(logout()).unwrap(),
    refreshMe: () => dispatch(fetchMe()),
  }
}

/** Check /auth/me once when the app opens, so a page refresh keeps you logged in. */
export function useAuthBootstrap() {
  const dispatch = useDispatch()
  const status = useSelector((state) => state.auth.status)
  useEffect(() => {
    if (status === 'idle') dispatch(fetchMe())
  }, [status, dispatch])
}
