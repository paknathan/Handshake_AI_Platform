import Logo from './Logo.jsx'

const COPY = {
  student: {
    headline: 'Find your first opportunity.',
    points: [
      'Search jobs and internships near you',
      'Apply with your resume in a few clicks',
      'Discover career events and meet employers',
    ],
  },
  company: {
    headline: 'Hire the next generation of talent.',
    points: [
      'Post jobs and events in minutes',
      'Review applicants and preview resumes',
      'Search students by college, major or skill',
    ],
  },
}

/**
 * Two-column layout for the login and signup pages: a brand panel on the
 * left (hidden on small screens) and the form card on the right.
 */
export default function AuthLayout({ audience, title, subtitle, children, footer }) {
  const copy = COPY[audience]
  return (
    <div className="hs-auth">
      <aside className="hs-auth-side">
        <Logo light size={44} />
        <h1 className="mt-4 mb-0" style={{ fontSize: '2.2rem' }}>{copy.headline}</h1>
        <ul>
          {copy.points.map((p) => <li key={p}>{p}</li>)}
        </ul>
      </aside>
      <main className="hs-auth-main">
        <div className="hs-card hs-auth-card">
          <h2 className="mb-1" style={{ fontSize: '1.5rem' }}>{title}</h2>
          {subtitle && <p className="text-muted mb-4">{subtitle}</p>}
          {children}
          {footer && <p className="mt-4 mb-0 text-center">{footer}</p>}
        </div>
      </main>
    </div>
  )
}
