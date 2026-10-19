import { Link } from 'react-router-dom'
import Logo from '../components/Logo.jsx'

/** Public home page: pick whether you're a student or an employer. */
export default function Landing() {
  return (
    <div>
      <header className="hs-navbar">
        <div className="hs-navbar-inner">
          <Logo />
          <span className="hs-navbar-spacer" />
          <Link to="/student/login" className="fw-semibold">Student login</Link>
          <Link to="/company/login" className="fw-semibold">Employer login</Link>
        </div>
      </header>

      <section className="hs-hero container">
        <h1>Where students and employers connect.</h1>
        <p>Search jobs and internships, apply with your resume, and discover events — or post openings and find your next hire.</p>
      </section>

      <section className="container pb-5" style={{ maxWidth: 900 }}>
        <div className="row g-4">
          <div className="col-md-6">
            <div className="hs-card hs-role-card">
              <span className="hs-chip">For students</span>
              <h3 className="mt-3">Find your first opportunity</h3>
              <p className="text-muted">Search jobs by title, company, category or city, apply with a PDF resume, and register for events.</p>
              <div className="d-flex gap-2">
                <Link to="/student/signup" className="btn btn-primary">Sign up</Link>
                <Link to="/student/login" className="btn btn-outline-primary">Log in</Link>
              </div>
            </div>
          </div>
          <div className="col-md-6">
            <div className="hs-card hs-role-card">
              <span className="hs-chip muted">For employers</span>
              <h3 className="mt-3">Hire the next generation</h3>
              <p className="text-muted">Post jobs and events, review applicants, preview resumes, and search students by skill.</p>
              <div className="d-flex gap-2">
                <Link to="/company/signup" className="btn btn-primary">Sign up</Link>
                <Link to="/company/login" className="btn btn-outline-primary">Log in</Link>
              </div>
            </div>
          </div>
        </div>
        <p className="text-center text-muted small mt-5 mb-0">Distributed Systems for Data Engineering · Lab 1 · Pair 05</p>
      </section>
    </div>
  )
}
