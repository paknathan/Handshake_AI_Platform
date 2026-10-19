import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import apiClient from '../../api/client.js'
import Avatar from '../../components/Avatar.jsx'
import errorMessage from '../../utils/errorMessage.js'

export default function CompanyStudents() {
  const [q, setQ] = useState('')
  const [major, setMajor] = useState('')
  const [skill, setSkill] = useState('')
  const [students, setStudents] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  async function runSearch(e) {
    e?.preventDefault()
    setError('')
    setLoading(true)
    try {
      const params = {}
      if (q.trim()) params.q = q.trim()
      if (major.trim()) params.major = major.trim()
      if (skill.trim()) params.skill = skill.trim()
      const res = await apiClient.get('/companies/me/students', { params })
      setStudents(res.data)
    } catch (err) {
      setError(errorMessage(err, 'Search failed'))
    } finally {
      setLoading(false)
    }
  }

  // Run once on mount so the page isn't empty before the first search.
  useEffect(() => { runSearch() }, []) // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div className="container hs-page">
      <h2 className="hs-page-title mb-3">Students</h2>
      <form className="hs-filterbar" onSubmit={runSearch}>
        <div className="col-md-4">
          <input className="form-control" placeholder="Name or college" value={q} onChange={(e) => setQ(e.target.value)} />
        </div>
        <div className="col-md-3">
          <input className="form-control" placeholder="Major" value={major} onChange={(e) => setMajor(e.target.value)} />
        </div>
        <div className="col-md-3">
          <input className="form-control" placeholder="Skill (e.g. Python)" value={skill} onChange={(e) => setSkill(e.target.value)} />
        </div>
        <div className="col-md-2">
          <button className="btn btn-primary w-100" type="submit" disabled={loading}>
            {loading ? 'Searching...' : 'Search'}
          </button>
        </div>
      </form>

      {error && <div className="alert alert-danger">{error}</div>}
      {students && students.length === 0 && !error && <p>No matching students.</p>}

      {students && students.length > 0 && (
        <>
          <p className="text-muted small">{students.length} student{students.length === 1 ? '' : 's'}</p>
          <div className="hs-card hs-table-card"><table className="table align-middle">
            <thead>
              <tr>
                <th></th>
                <th>Name</th>
                <th>College</th>
                <th>Major</th>
                <th>Graduation</th>
                <th>City</th>
                <th>Skills</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {students.map((s) => (
                <tr key={s.id}>
                  <td><Avatar src={s.profile_picture} name={s.name} size={36} /></td>
                  <td>{s.name}</td>
                  <td>{s.college_name}</td>
                  <td>{s.major}</td>
                  <td>{s.graduation_year}</td>
                  <td>{s.city}</td>
                  <td>{s.skills}</td>
                  <td><Link to={`/company/students/${s.id}`}>View</Link></td>
                </tr>
              ))}
            </tbody>
          </table></div>
        </>
      )}
    </div>
  )
}
