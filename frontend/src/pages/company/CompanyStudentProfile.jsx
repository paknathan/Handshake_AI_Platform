import { useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import * as companyService from '../../services/companyService.js'
import Avatar from '../../components/Avatar.jsx'
import errorMessage from '../../utils/errorMessage.js'

export default function CompanyStudentProfile() {
  const { studentId } = useParams()
  const navigate = useNavigate()
  const [student, setStudent] = useState(null)
  const [error, setError] = useState('')
  const [notFound, setNotFound] = useState(false)

  useEffect(() => {
    setStudent(null)
    setNotFound(false)
    setError('')
    companyService
      .getStudent(studentId)
      .then(setStudent)
      .catch((err) => {
        if (err.status === 404) setNotFound(true)
        else setError(errorMessage(err, 'Could not load this student'))
      })
  }, [studentId])

  const back = <button className="btn btn-link px-0 mt-4" onClick={() => navigate(-1)}>&larr; Back</button>

  if (notFound) return <div className="container hs-page">{back}<p>Student not found.</p></div>
  if (error) return <div className="container hs-page">{back}<div className="alert alert-danger">{error}</div></div>
  if (!student) return <p className="p-3">Loading...</p>

  return (
    <div className="container hs-page" style={{ maxWidth: 700 }}>
      {back}
      <div className="d-flex align-items-center gap-3 mb-3">
        <Avatar src={student.profile_picture} name={student.name} size={96} />
        <div>
          <h2 className="mb-0">{student.name}</h2>
          <div className="text-muted">
            {[student.degree, student.major].filter(Boolean).join(' in ')}
            {student.college_name ? ` — ${student.college_name}` : ''}
          </div>
          <div className="text-muted small">
            {[student.city, student.graduation_year ? `Class of ${student.graduation_year}` : null].filter(Boolean).join(' · ')}
          </div>
        </div>
      </div>

      {student.career_objective && (
        <>
          <h5>Career objective</h5>
          <p>{student.career_objective}</p>
        </>
      )}
      {student.skills && (
        <>
          <h5>Skills</h5>
          <p>{student.skills}</p>
        </>
      )}

      <h5>Contact</h5>
      {student.contact_visible ? (
        <ul className="list-unstyled">
          <li><strong>Email:</strong> {student.email}</li>
          <li><strong>Phone:</strong> {student.phone || '—'}</li>
        </ul>
      ) : (
        <p className="text-muted">
          Contact details are shown only for students who applied to one of your jobs or registered for one of your events.
        </p>
      )}
    </div>
  )
}
