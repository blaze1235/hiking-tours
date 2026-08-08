import type { ReactNode } from 'react'
import { NavLink } from 'react-router-dom'
import { useAuth } from '../lib/auth'

const NAV = [
  { to: '/', label: 'Dashboard', end: true },
  { to: '/tours', label: 'Tours', end: false },
  { to: '/clients', label: 'Clients', end: false },
  { to: '/meeting-points', label: 'Meeting points', end: false },
  { to: '/broadcast', label: 'Broadcast', end: false },
  { to: '/links', label: 'Tracking links', end: false },
]

export default function Layout({ children }: { children: ReactNode }) {
  const { email, logout } = useAuth()
  return (
    <div className="shell">
      <nav className="sidebar">
        <div className="brand">🏔 Hiking Club</div>
        {NAV.map((item) => (
          <NavLink key={item.to} to={item.to} end={item.end}>
            {item.label}
          </NavLink>
        ))}
        <div className="spacer" />
        <div className="small muted" style={{ padding: '0 10px 8px' }}>
          {email}
        </div>
        <button className="small" onClick={logout}>
          Sign out
        </button>
      </nav>
      <main className="main">{children}</main>
    </div>
  )
}
