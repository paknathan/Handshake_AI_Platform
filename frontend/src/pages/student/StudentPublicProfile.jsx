import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import * as studentService from '../../services/studentService.js'
import Avatar from '../../components/Avatar.jsx'
import errorMessage from '../../utils/errorMessage.js'

/** Another student's profile -- only the fields the directory endpoint exposes. */
export default function StudentPublicProfile() {
  const { studentId } = useParams()
  const [student, setStudent] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    setStudent(null)
    setError('')
    studentService
      .getStudent(studentId)
      .then(setStudent)
      .catch((err) => setError(errorMessage(err, 'Could not load this student')))
  }, [studentId])

  if (error) {
    return (
      <div className="container hs-page" style={{ maxWidth: 600 }}>
        <div className="alert alert-danger mt-4">{error}</div>
        <Link to="/student/students">Back to students</Link>
      </div>
    )
  }
  if (!student) return <p className="p-3">Loading...</p>

  const skills = student.skills ? student.skills.split(',').map((s) => s.trim()).filter(Boolean) : []

  return (
    <div className="container hs-page" style={{ maxWidth: 600 }}>
      <Link className="d-inline-block mt-3" to="/student/students">&larr; Back to students</Link>
      <div className="d-flex align-items-center gap-3 mt-3 mb-4">
        <Avatar src={student.profile_picture} name={student.name} size={96} />
        <div>
          <h2 className="mb-0">{student.name}</h2>
          <div className="text-muted">
            {[student.degree, student.major].filter(Boolean).join(', ')}
          </div>
          <div className="text-muted">
            {[student.college_name, student.graduation_year && `Class of ${student.graduation_year}`, student.city]
              .filter(Boolean)
              .join(' · ')}
          </div>
        </div>
      </div>
      {student.career_objective && (
        <>
          <h5>Career objective</h5>
          <p>{student.career_objective}</p>
        </>
      )}
      {skills.length > 0 && (
        <>
          <h5>Skills</h5>
          <p>{skills.map((s) => <span key={s} className="badge bg-secondary me-1">{s}</span>)}</p>
        </>
      )}
    </div>
  )
}
