import { useEffect, useRef, useState } from 'react'
import apiClient from '../../api/client.js'
import Avatar from '../../components/Avatar.jsx'
import errorMessage from '../../utils/errorMessage.js'
import { useCompanyAuth } from '../../context/CompanyAuthContext.jsx'

const REQUIRED_FIELDS = ['name', 'email'] // backend rejects null/empty for these
const OPTIONAL_FIELDS = ['location', 'contact_info', 'description']
const MAX_PICTURE_BYTES = 2 * 1024 * 1024
const PICTURE_TYPES = ['image/png', 'image/jpeg']

/** Blank optional fields go to the backend as null, not "". */
function buildPayload(form) {
  const payload = {}
  for (const f of REQUIRED_FIELDS) payload[f] = (form[f] ?? '').trim()
  for (const f of OPTIONAL_FIELDS) {
    const v = (form[f] ?? '').trim()
    payload[f] = v === '' ? null : v
  }
  return payload
}

export default function CompanyProfile() {
  const { refreshMe } = useCompanyAuth()
  const [profile, setProfile] = useState(null)
  const [form, setForm] = useState(null)
  const [loadError, setLoadError] = useState('')
  const [saving, setSaving] = useState(false)
  const [status, setStatus] = useState('')
  const [error, setError] = useState('')

  const [uploading, setUploading] = useState(false)
  const [pictureStatus, setPictureStatus] = useState('')
  const [pictureError, setPictureError] = useState('')
  const fileInput = useRef(null)

  useEffect(() => {
    apiClient
      .get('/companies/me/profile')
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
      const res = await apiClient.put('/companies/me/profile', buildPayload(form))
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
      const res = await apiClient.post('/companies/me/profile-picture', body)
      setProfile(res.data)
      // Only swap the picture; don't overwrite unsaved edits in the form.
      setForm((f) => ({ ...f, profile_picture: res.data.profile_picture }))
      setPictureStatus('Picture updated.')
      refreshMe() // so the logo in the top bar updates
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
      <h2 className="hs-page-title mb-3">Company Profile</h2>

      <div className="hs-card p-4 d-flex align-items-center gap-3 mb-4">
        <Avatar src={profile.profile_picture} name={profile.name} size={96} />
        <form onSubmit={handlePictureUpload}>
          <label className="form-label mb-1" htmlFor="picture">Logo / picture (PNG or JPEG, up to 2 MB)</label>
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
        <div className="mb-3">
          <label className="form-label">Company name</label>
          <input className="form-control" name="name" value={form.name ?? ''} onChange={handleChange} required />
        </div>
        <div className="mb-3">
          <label className="form-label">Email</label>
          <input className="form-control" type="email" name="email" value={form.email ?? ''} onChange={handleChange} required />
        </div>
        <div className="mb-3">
          <label className="form-label">Location</label>
          <input className="form-control" name="location" value={form.location ?? ''} onChange={handleChange} />
        </div>
        <div className="mb-3">
          <label className="form-label">Contact information</label>
          <input className="form-control" name="contact_info" value={form.contact_info ?? ''} onChange={handleChange} placeholder="Phone or recruiting email" />
        </div>
        <div className="mb-3">
          <label className="form-label">Description</label>
          <textarea className="form-control" rows={4} name="description" value={form.description ?? ''} onChange={handleChange} />
        </div>
        <button className="btn btn-primary" type="submit" disabled={saving}>
          {saving ? 'Saving...' : 'Save changes'}
        </button>
      </form>
    </div>
  )
}
