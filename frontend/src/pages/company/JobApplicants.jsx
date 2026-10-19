import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import apiClient from '../../api/client.js'
import Avatar from '../../components/Avatar.jsx'
import errorMessage from '../../utils/errorMessage.js'

const STATUSES = ['Pending', 'Reviewed', 'Declined']

/**
 * With responseType 'blob', an error body also arrives as a Blob rather than
 * parsed JSON, so read the text out of it to show the backend's message.
 */
async function resumeErrorMessage(err) {
  const data = err?.response?.data
  if (data instanceof Blob) {
    try {
      const parsed = JSON.parse(await data.text())
      if (typeof parsed.detail === 'string') return parsed.detail
    } catch {
      /* fall through to the generic message */
    }
  }
  return errorMessage(err, 'Could not load the resume')
}

export default function JobApplicants() {
  const { jobId } = useParams()
  const [jobTitle, setJobTitle] = useState('')
  const [applicants, setApplicants] = useState(null)
  const [statusFilter, setStatusFilter] = useState('')
  const [loadError, setLoadError] = useState('')
  const [notFound, setNotFound] = useState(false)

  const [savingId, setSavingId] = useState(null)
  const [rowError, setRowError] = useState({})

  const [preview, setPreview] = useState(null) // { applicationId, name, url }
  const [previewLoadingId, setPreviewLoadingId] = useState(null)
  const [previewError, setPreviewError] = useState('')

  // The job title isn't returned by the applicants endpoint, so find it in
  // this company's own job list (which also confirms the job is theirs).
  useEffect(() => {
    apiClient
      .get('/companies/me/jobs')
      .then((res) => {
        const job = res.data.find((j) => String(j.id) === String(jobId))
        if (job) setJobTitle(job.title)
        else setNotFound(true)
      })
      .catch(() => { /* the applicants request below reports the error */ })
  }, [jobId])

  useEffect(() => {
    setApplicants(null)
    setLoadError('')
    const params = statusFilter ? { status: statusFilter } : {}
    apiClient
      .get(`/companies/me/jobs/${jobId}/applications`, { params })
      .then((res) => setApplicants(res.data))
      .catch((err) => {
        if (err.response?.status === 404) setNotFound(true)
        else setLoadError(errorMessage(err, 'Could not load applicants'))
      })
  }, [jobId, statusFilter])

  // Release the in-memory PDF when it's replaced, closed, or the page unmounts.
  useEffect(() => {
    return () => { if (preview?.url) URL.revokeObjectURL(preview.url) }
  }, [preview])

  async function changeStatus(applicationId, newStatus) {
    setSavingId(applicationId)
    setRowError((r) => ({ ...r, [applicationId]: '' }))
    try {
      const res = await apiClient.put(`/companies/me/applications/${applicationId}/status`, { status: newStatus })
      setApplicants((list) =>
        list
          .map((a) => (a.application_id === applicationId ? res.data : a))
          // when filtering by a status, a row that no longer matches drops out
          .filter((a) => !statusFilter || a.status === statusFilter),
      )
    } catch (err) {
      setRowError((r) => ({ ...r, [applicationId]: errorMessage(err, 'Could not update status') }))
    } finally {
      setSavingId(null)
    }
  }

  async function openResume(applicant) {
    setPreviewError('')
    setPreviewLoadingId(applicant.application_id)
    try {
      const res = await apiClient.get(`/companies/me/applications/${applicant.application_id}/resume`, {
        responseType: 'blob',
      })
      const url = URL.createObjectURL(new Blob([res.data], { type: 'application/pdf' }))
      setPreview({ applicationId: applicant.application_id, name: applicant.student.name, url })
    } catch (err) {
      setPreviewError(await resumeErrorMessage(err))
    } finally {
      setPreviewLoadingId(null)
    }
  }

  if (notFound) {
    return (
      <div className="container hs-page">
        <p>Job not found.</p>
        <Link to="/company/jobs">&larr; Back to my jobs</Link>
      </div>
    )
  }

  return (
    <div className="container hs-page">
      <p className="mb-1"><Link to="/company/jobs">&larr; Back to my jobs</Link></p>
      <h2 className="mb-3">Applicants{jobTitle ? ` — ${jobTitle}` : ''}</h2>

      <div className="mb-3" style={{ maxWidth: 240 }}>
        <select className="form-select" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
          <option value="">All statuses</option>
          {STATUSES.map((s) => <option key={s} value={s}>{s}</option>)}
        </select>
      </div>

      {loadError && <div className="alert alert-danger">{loadError}</div>}
      {!applicants && !loadError && <p>Loading...</p>}
      {applicants && applicants.length === 0 && (
        <p>{statusFilter ? `No ${statusFilter} applicants.` : 'No applicants yet.'}</p>
      )}

      {applicants && applicants.length > 0 && (
        <div className="hs-card hs-table-card"><table className="table align-middle">
          <thead>
            <tr>
              <th></th>
              <th>Name</th>
              <th>College</th>
              <th>Major</th>
              <th>Applied</th>
              <th>Status</th>
              <th>Resume</th>
            </tr>
          </thead>
          <tbody>
            {applicants.map((a) => (
              <tr key={a.application_id}>
                <td><Avatar src={a.student.profile_picture} name={a.student.name} size={36} /></td>
                <td><Link to={`/company/students/${a.student.id}`}>{a.student.name}</Link></td>
                <td>{a.student.college_name}</td>
                <td>{a.student.major}</td>
                <td>{new Date(a.applied_date).toLocaleDateString()}</td>
                <td style={{ minWidth: 150 }}>
                  <select
                    className="form-select form-select-sm"
                    value={a.status}
                    disabled={savingId === a.application_id}
                    onChange={(e) => changeStatus(a.application_id, e.target.value)}
                    aria-label={`Status for ${a.student.name}`}
                  >
                    {STATUSES.map((s) => <option key={s} value={s}>{s}</option>)}
                  </select>
                  {rowError[a.application_id] && (
                    <div className="text-danger small">{rowError[a.application_id]}</div>
                  )}
                </td>
                <td>
                  <button
                    className="btn btn-outline-primary btn-sm"
                    disabled={!a.resume_available || previewLoadingId === a.application_id}
                    title={a.resume_available ? '' : 'No resume file on record for this application'}
                    onClick={() => openResume(a)}
                  >
                    {previewLoadingId === a.application_id ? 'Loading...' : 'Preview'}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table></div>
      )}

      {previewError && <div className="alert alert-danger">{previewError}</div>}

      {preview && (
        <div className="mt-4 mb-5">
          <div className="d-flex justify-content-between align-items-center mb-2">
            <h5 className="mb-0">Resume — {preview.name}</h5>
            <button className="btn btn-outline-secondary btn-sm" onClick={() => setPreview(null)}>Close preview</button>
          </div>
          <iframe
            title={`Resume of ${preview.name}`}
            src={preview.url}
            style={{ width: '100%', height: 600, border: '1px solid #ccc' }}
          />
        </div>
      )}
    </div>
  )
}
