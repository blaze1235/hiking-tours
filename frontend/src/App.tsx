import { Navigate, Route, Routes } from 'react-router-dom'
import Layout from './components/Layout'
import { useAuth } from './lib/auth'
import Administrators from './pages/Administrators'
import Broadcast from './pages/Broadcast'
import ClientDetail from './pages/ClientDetail'
import Clients from './pages/Clients'
import Dashboard from './pages/Dashboard'
import Destinations from './pages/Destinations'
import Finance from './pages/Finance'
import Links from './pages/Links'
import Login from './pages/Login'
import MeetingPoints from './pages/MeetingPoints'
import Receipts from './pages/Receipts'
import Referrals from './pages/Referrals'
import TourDetail from './pages/TourDetail'
import Tours from './pages/Tours'

export default function App() {
  const { email, ready } = useAuth()

  if (!ready) return <div className="login-page muted">Loading…</div>
  if (!email)
    return (
      <Routes>
        <Route path="*" element={<Login />} />
      </Routes>
    )

  return (
    <Layout>
      <Routes>
        <Route path="/" element={<Dashboard />} />
        <Route path="/tours" element={<Tours />} />
        <Route path="/tours/:id" element={<TourDetail />} />
        <Route path="/clients" element={<Clients />} />
        <Route path="/clients/:id" element={<ClientDetail />} />
        <Route path="/destinations" element={<Destinations />} />
        <Route path="/meeting-points" element={<MeetingPoints />} />
        <Route path="/administrators" element={<Administrators />} />
        <Route path="/receipts" element={<Receipts />} />
        <Route path="/finance" element={<Finance />} />
        <Route path="/referrals" element={<Referrals />} />
        <Route path="/broadcast" element={<Broadcast />} />
        <Route path="/links" element={<Links />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Layout>
  )
}
