import { useCallback, useEffect, useState } from 'react'
import DangerZone from '../components/DangerZone'
import Modal from '../components/Modal'
import { api } from '../lib/api'
import { moment } from '../lib/format'
import type { AdminRole, Administrator } from '../lib/types'

export default function Administrators() {
  const [admins, setAdmins] = useState<Administrator[]>([])
  const [me, setMe] = useState<Administrator | null>(null)
  const [error, setError] = useState('')
  const [forbidden, setForbidden] = useState(false)
  const [open, setOpen] = useState(false)
  const [resetting, setResetting] = useState<Administrator | null>(null)
  const [busy, setBusy] = useState(false)
  const [form, setForm] = useState({ email: '', full_name: '', password: '', role: 'staff' as AdminRole })
  const [newPassword, setNewPassword] = useState('')

  const load = useCallback(async () => {
    setError('')
    try {
      setMe(await api.get<Administrator>('/api/administrators/me'))
      setAdmins(await api.get<Administrator[]>('/api/administrators'))
    } catch (err) {
      const message = (err as Error).message
      if (message.toLowerCase().includes('owner')) setForbidden(true)
      else setError(message)
    }
  }, [])

  useEffect(() => {
    void load()
  }, [load])

  async function create(event: React.FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      await api.post('/api/administrators', {
        ...form,
        full_name: form.full_name || null,
      })
      setOpen(false)
      setForm({ email: '', full_name: '', password: '', role: 'staff' })
      await load()
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  async function resetPassword(event: React.FormEvent) {
    event.preventDefault()
    if (!resetting) return
    setBusy(true)
    setError('')
    try {
      await api.post(`/api/administrators/${resetting.id}/password`, { password: newPassword })
      setResetting(null)
      setNewPassword('')
      await load()
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  async function toggleActive(account: Administrator) {
    try {
      await api.patch(`/api/administrators/${account.id}`, { is_active: !account.is_active })
      await load()
    } catch (err) {
      setError((err as Error).message)
    }
  }

  async function changeRole(account: Administrator, role: AdminRole) {
    try {
      await api.patch(`/api/administrators/${account.id}`, { role })
      await load()
    } catch (err) {
      setError((err as Error).message)
    }
  }

  async function remove(account: Administrator) {
    if (!confirm(`Delete ${account.email}? They lose access immediately.`)) return
    try {
      await api.del(`/api/administrators/${account.id}`)
      await load()
    } catch (err) {
      setError((err as Error).message)
    }
  }

  if (forbidden)
    return (
      <>
        <h1>Administrators</h1>
        <div className="card">
          <p className="muted small" style={{ margin: 0 }}>
            Only an owner can manage staff accounts. Ask an owner if you need one added.
          </p>
        </div>
      </>
    )

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Administrators</h1>
          <p className="muted small" style={{ margin: 0 }}>
            Give your staff their own login. Owners manage accounts; staff run the day to day.
          </p>
        </div>
        <button className="primary" onClick={() => setOpen(true)}>
          + Add administrator
        </button>
      </div>

      {error && <div className="error">{error}</div>}

      <div className="card">
        {admins.length === 0 ? (
          <p className="muted small">Loading…</p>
        ) : (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Login</th>
                  <th>Name</th>
                  <th>Role</th>
                  <th>Status</th>
                  <th>Last signed in</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {admins.map((account) => (
                  <tr key={account.id}>
                    <td>
                      <code>{account.email}</code>
                      {me?.id === account.id && <span className="muted small"> (you)</span>}
                    </td>
                    <td className="small">{account.full_name ?? '—'}</td>
                    <td>
                      <select
                        aria-label={`Role for ${account.email}`}
                        style={{ width: 110 }}
                        value={account.role}
                        onChange={(e) => changeRole(account, e.target.value as AdminRole)}
                      >
                        <option value="owner">owner</option>
                        <option value="staff">staff</option>
                      </select>
                    </td>
                    <td>
                      <span className={`badge ${account.is_active ? 'open' : 'cancelled'}`}>
                        {account.is_active ? 'active' : 'disabled'}
                      </span>
                    </td>
                    <td className="small">
                      {account.last_login_at ? moment(account.last_login_at) : 'never'}
                    </td>
                    <td>
                      <div className="row">
                        <button className="small" onClick={() => setResetting(account)}>
                          Set password
                        </button>
                        <button className="small" onClick={() => toggleActive(account)}>
                          {account.is_active ? 'Disable' : 'Enable'}
                        </button>
                        <button className="small danger" onClick={() => remove(account)}>
                          Delete
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <DangerZone />

      {open && (
        <Modal title="New administrator" onClose={() => setOpen(false)}>
          {error && <div className="error">{error}</div>}
          <form onSubmit={create}>
            <div className="field">
              <label htmlFor="admin-email">Login</label>
              <input
                id="admin-email"
                required
                autoComplete="off"
                placeholder="bek or bek@club.uz"
                value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
              />
              <p className="muted small" style={{ margin: '4px 0 0' }}>
                An email or a plain username — whatever is easier to share.
              </p>
            </div>
            <div className="grid-2">
              <div className="field">
                <label htmlFor="admin-name">Full name (optional)</label>
                <input
                  id="admin-name"
                  value={form.full_name}
                  onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                />
              </div>
              <div className="field">
                <label htmlFor="admin-role">Role</label>
                <select
                  id="admin-role"
                  value={form.role}
                  onChange={(e) => setForm({ ...form, role: e.target.value as AdminRole })}
                >
                  <option value="staff">staff — everything except managing accounts</option>
                  <option value="owner">owner — can also manage accounts</option>
                </select>
              </div>
            </div>
            <div className="field">
              <label htmlFor="admin-password">Password</label>
              <input
                id="admin-password"
                type="text"
                required
                minLength={8}
                autoComplete="new-password"
                value={form.password}
                onChange={(e) => setForm({ ...form, password: e.target.value })}
              />
              <p className="muted small" style={{ margin: '4px 0 0' }}>
                At least 8 characters. Shown in plain text so you can copy it to your
                colleague — they can change it later.
              </p>
            </div>
            <div className="row">
              <button className="primary" type="submit" disabled={busy}>
                {busy ? 'Creating…' : 'Create account'}
              </button>
              <button type="button" onClick={() => setOpen(false)}>
                Cancel
              </button>
            </div>
          </form>
        </Modal>
      )}

      {resetting && (
        <Modal title={`Set password for ${resetting.email}`} onClose={() => setResetting(null)}>
          {error && <div className="error">{error}</div>}
          <form onSubmit={resetPassword}>
            <div className="field">
              <label htmlFor="new-password">New password</label>
              <input
                id="new-password"
                type="text"
                required
                minLength={8}
                autoComplete="new-password"
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
              />
            </div>
            <div className="row">
              <button className="primary" type="submit" disabled={busy}>
                {busy ? 'Saving…' : 'Set password'}
              </button>
              <button type="button" onClick={() => setResetting(null)}>
                Cancel
              </button>
            </div>
          </form>
        </Modal>
      )}
    </>
  )
}
