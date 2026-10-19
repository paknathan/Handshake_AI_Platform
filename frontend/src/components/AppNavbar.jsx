import { useEffect, useRef, useState } from 'react'
import { Link, NavLink } from 'react-router-dom'
import Logo from './Logo.jsx'
import Avatar from './Avatar.jsx'

function SearchIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" aria-hidden="true">
      <circle cx="11" cy="11" r="7" /><path d="M20 20l-3.5-3.5" />
    </svg>
  )
}

/** Avatar + name; click for a small menu (profile links and log out). */
function UserMenu({ user, menuItems, onLogout }) {
  const [open, setOpen] = useState(false)
  const ref = useRef(null)

  useEffect(() => {
    function onDocClick(e) {
      if (ref.current && !ref.current.contains(e.target)) setOpen(false)
    }
    document.addEventListener('mousedown', onDocClick)
    return () => document.removeEventListener('mousedown', onDocClick)
  }, [])

  return (
    <div className="hs-user" ref={ref}>
      <button type="button" className="hs-user-btn" aria-haspopup="menu" aria-expanded={open} onClick={() => setOpen((o) => !o)}>
        <Avatar src={user.picture} name={user.name} size={32} />
        <span className="d-none d-md-inline">{user.name}</span>
      </button>
      {open && (
        <div className="hs-menu" role="menu">
          {menuItems.map((item) => (
            <Link key={item.to} to={item.to} role="menuitem" onClick={() => setOpen(false)}>{item.label}</Link>
          ))}
          <hr />
          <button type="button" role="menuitem" onClick={() => { setOpen(false); onLogout() }}>Log out</button>
        </div>
      )}
    </div>
  )
}

/**
 * Top bar shared by the student and company areas.
 *
 * homeTo     where the logo links
 * links      [{ to, label }] main navigation (the current page is highlighted)
 * search     optional { placeholder, onSubmit(text) } -> a search box in the bar
 * user       { name, picture } when logged in; omit when logged out
 * menuItems  [{ to, label }] shown in the user menu above "Log out"
 * switcher   { to, label } link shown when logged out (e.g. "For employers")
 */
export default function AppNavbar({ homeTo, links = [], search, user, menuItems = [], onLogout, switcher }) {
  const [text, setText] = useState('')

  function submitSearch(e) {
    e.preventDefault()
    search.onSubmit(text.trim())
  }

  return (
    <header className="hs-navbar">
      <div className="hs-navbar-inner">
        <Link to={homeTo} className="text-decoration-none" aria-label="Handshake home"><Logo /></Link>

        {user && links.length > 0 && (
          <nav className="hs-nav" aria-label="Main">
            {links.map((l) => <NavLink key={l.to} to={l.to}>{l.label}</NavLink>)}
          </nav>
        )}

        {user && search ? (
          <form className="hs-search" role="search" onSubmit={submitSearch}>
            <SearchIcon />
            <input className="form-control" placeholder={search.placeholder} aria-label={search.placeholder} value={text} onChange={(e) => setText(e.target.value)} />
          </form>
        ) : (
          <span className="hs-navbar-spacer" />
        )}

        {user ? (
          <UserMenu user={user} menuItems={menuItems} onLogout={onLogout} />
        ) : (
          switcher && <Link to={switcher.to} className="fw-semibold">{switcher.label}</Link>
        )}
      </div>
    </header>
  )
}
