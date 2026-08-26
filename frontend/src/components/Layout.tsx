import { useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { NavLink } from 'react-router-dom'
import { api } from '../lib/api'
import { useAuth } from '../lib/auth'

const NAV = [
  { to: '/', label: 'Dashboard', end: true },
  { to: '/tours', label: 'Tours', end: false },
  { to: '/clients', label: 'Clients', end: false },
  { to: '/receipts', label: 'Receipts', end: false },
  { to: '/finance', label: 'Finance', end: false },
  { to: '/referrals', label: 'Referrals', end: false },
  { to: '/destinations', label: 'Destinations', end: false },
  { to: '/meeting-points', label: 'Meeting points', end: false },
  { to: '/broadcast', label: 'Broadcast', end: false },
  { to: '/links', label: 'Tracking links', end: false },
  { to: '/administrators', label: 'Administrators', end: false },
]

export default function Layout({ children }: { children: ReactNode }) {
  const { email, logout } = useAuth()
  const [pending, setPending] = useState(0)

  // Receipts arrive from Telegram at any time, so poll for a count to badge.
  useEffect(() => {
    const check = () =>
      api
        .get<{ pending: number }>('/api/receipts/pending/count')
        .then((r) => setPending(r.pending))
        .catch(() => undefined)
    void check()
    const timer = setInterval(check, 60_000)
    return () => clearInterval(timer)
  }, [])
  return (
    <div className="shell">
      <nav className="sidebar">
        <div className="brand">🏔 Hiking Club</div>
        {NAV.map((item) => (
          <NavLink key={item.to} to={item.to} end={item.end}>
            {item.label}
            {item.to === '/receipts' && pending > 0 && <span className="pill">{pending}</span>}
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
