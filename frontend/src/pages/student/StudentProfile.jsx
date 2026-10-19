import { useEffect, useRef, useState } from 'react'
import apiClient from '../../api/client.js'
import Avatar from '../../components/Avatar.jsx'
import errorMessage from '../../utils/errorMessage.js'
import { useStudentAuth } from '../../context/StudentAuthContext.jsx'

const FIELDS = [
  ['name', 'text', 'Name'],
  ['email', 'email', 'Email'],
  ['date_of_birth', 'date', 'Date of birth'],
  ['city', 'text', 'City'],
  ['state', 'text', 'State'],
  ['country', 'text', 'Country'],
  ['college_name', 'text', 'College'],
  ['degree', 'text', 'Degree'],
  ['major', 'text', 'Major'],
  ['graduation_year', 'number', 'Graduation year'],
  ['cgpa', 'number', 'CGPA'],
  ['phone', 'text', 'Phone'],
]

// Every field the update endpoint accepts, in the order they're sent.
const EDITABLE = [...FIELDS.map(([f]) => f), 'career_objective', 'experience', 'skills']
const NUMBER_FIELDS = ['graduation_year', 'cgpa']
const REQUIRED_FIELDS = ['name', 'email'] // backend rejects null/empty for these

const MAX_PICTURE_BYTES = 2 * 1024 * 1024
const PICTURE_TYPES = ['image/png', 'image/jpeg']

/**
 * Build the PUT body. Blank optional fields are sent as null (not "") so the
 * backend doesn't try to parse an empty string as a date or number; name and
 * email are sent as typed so the backend can reject them if blank.
 */
function buildPayload(form) {
  const payload = {}
  for (const field of EDITABLE) {
    const raw = form[field]
    const value = typeof raw === 'string' ? raw.trim() : raw
    if (REQUIRED_FIELDS.includes(field)) {
      payload[field] = value ?? ''
    } else if (value === '' || value == null) {
      payload[field] = null
    } else if (NUMBER_FIELDS.includes(field)) {
      payload[field] = Number(value)
    } else {
      payload[field] = value
    }
  }
  return payload
}

export default function StudentProfile() {
  const { refreshMe } = useStudentAuth()
  const [profile, setProfile] = useState(null)
  const [form, setForm] = useState(null)
  const [status, setStatus] = useState('')
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)
  const [loadError, setLoadError] = useState('')

  const [uploading, setUploading] = useState(false)
  const [pictureStatus, setPictureStatus] = useState('')
  const [pictureError, setPictureError] = useState('')
  const fileInput = useRef(null)

  useEffect(() => {
    apiClient
      .get('/students/me/profile')
      .then((res) => {
        setProfile(res.data)
        setForm(res.data)
      })
      .catch((err) => setLoadError(errorMessage(err, 'Could not load your profile')))
  }, [])

  function handleChange(e) {
    setForm({ ...form, [e.target.name]: e.target.value })
  }

  async function handleSubmit(e) {
    e.preventDefault()
    setError('')
    setStatus('')
    setSaving(true)
    try {
      const res = await apiClient.put('/students/me/profile', buildPayload(form))
      setProfile(res.data)
      setForm(res.data)
      setStatus('Profile updated.')
      refreshMe() // so the name in the top bar stays current
    } catch (err) {
      setError(errorMessage(err, 'Update failed'))
    } finally {
      setSaving(false)
    }
  }

  async function handlePictureUpload(e) {
    e.preventDefault()
    setPictureError('')
    setPictureStatus('')
    const file = fileInput.current?.files?.[0]
    if (!file) {
      setPictureError('Choose an image first.')
      return
    }
    // Quick checks for fast feedback; the backend is the real authority.
    if (!PICTURE_TYPES.includes(file.type)) {
      setPictureError('Picture must be a PNG or JPEG image.')
      return
    }
    if (file.size > MAX_PICTURE_BYTES) {
      setPictureError('Picture must be 2 MB or smaller.')
      return
    }
    const body = new FormData()
    body.append('picture', file)
    setUploading(true)
    try {
      const res = await apiClient.post('/students/me/profile-picture', body)
      setProfile(res.data)
      // Only swap the picture; don't overwrite unsaved edits in the form.
      setForm((f) => ({ ...f, profile_picture: res.data.profile_picture }))
      setPictureStatus('Picture updated.')
      refreshMe() // so the avatar in the top bar updates
      if (fileInput.current) fileInput.current.value = ''
    } catch (err) {
      setPictureError(errorMessage(err, 'Upload failed'))
    } finally {
      setUploading(false)
    }
  }

  if (loadError) return <div className="container hs-page"><div className="alert alert-danger mt-4">{loadError}</div></div>
  if (!profile) return <p className="p-3">Loading...</p>

  return (
    <div className="container hs-page" style={{ maxWidth: 600 }}>
      <h2 className="hs-page-title mb-3">My Profile</h2>

      <div className="hs-card p-4 d-flex align-items-center gap-3 mb-4">
        <Avatar src={profile.profile_picture} name={profile.name} size={96} />
        <form onSubmit={handlePictureUpload}>
          <label className="form-label mb-1" htmlFor="picture">Profile picture (PNG or JPEG, up to 2 MB)</label>
          <div className="d-flex gap-2">
            <input
              id="picture"
              ref={fileInput}
              className="form-control form-control-sm"
              type="file"
              accept="image/png,image/jpeg"
            />
            <button className="btn btn-outline-primary btn-sm" type="submit" disabled={uploading}>
              {uploading ? 'Uploading...' : 'Upload'}
            </button>
          </div>
          {pictureStatus && <div className="text-success small mt-1">{pictureStatus}</div>}
          {pictureError && <div className="text-danger small mt-1">{pictureError}</div>}
        </form>
      </div>

      {status && <div className="alert alert-success">{status}</div>}
      {error && <div className="alert alert-danger">{error}</div>}
      <form className="hs-card p-4 mb-5" onSubmit={handleSubmit}>
        {FIELDS.map(([field, type, label]) => (
          <div className="mb-3" key={field}>
            <label className="form-label">{label}</label>
            <input
              className="form-control"
              type={type}
              name={field}
              value={form[field] ?? ''}
              onChange={handleChange}
              step={field === 'cgpa' ? '0.01' : undefined}
            />
          </div>
        ))}
        <div className="mb-3">
          <label className="form-label">Career objective</label>
          <textarea
            className="form-control"
            name="career_objective"
            value={form.career_objective ?? ''}
            onChange={handleChange}
          />
        </div>
        <div className="mb-3">
          <label className="form-label">Experience</label>
          <textarea
            className="form-control"
            name="experience"
            value={form.experience ?? ''}
            onChange={handleChange}
          />
        </div>
        <div className="mb-3">
          <label className="form-label">Skills (comma-separated)</label>
          <input
            className="form-control"
            name="skills"
            value={form.skills ?? ''}
            onChange={handleChange}
            placeholder="Python, SQL, React"
          />
        </div>
        <button className="btn btn-primary" type="submit" disabled={saving}>
          {saving ? 'Saving...' : 'Save changes'}
        </button>
      </form>
    </div>
  )
}
