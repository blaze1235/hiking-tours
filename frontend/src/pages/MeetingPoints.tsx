import { useEffect, useState } from 'react'
import Modal from '../components/Modal'
import { api } from '../lib/api'
import { day } from '../lib/format'
import type { MeetingPoint } from '../lib/types'

interface FormValues {
  name: string
  address: string
  notes: string
}

const EMPTY: FormValues = { name: '', address: '', notes: '' }

export default function MeetingPoints() {
  const [points, setPoints] = useState<MeetingPoint[]>([])
  const [editing, setEditing] = useState<MeetingPoint | null>(null)
  const [values, setValues] = useState<FormValues>(EMPTY)
  const [open, setOpen] = useState(false)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function load() {
    setPoints(await api.get<MeetingPoint[]>('/api/meeting-points'))
  }

  useEffect(() => {
    load().catch((err) => setError((err as Error).message))
  }, [])

  function startCreate() {
    setEditing(null)
    setValues(EMPTY)
    setError('')
    setOpen(true)
  }

  function startEdit(point: MeetingPoint) {
    setEditing(point)
    setValues({ name: point.name, address: point.address, notes: point.notes ?? '' })
    setError('')
    setOpen(true)
  }

  async function submit(event: React.FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError('')
    const body = { ...values, notes: values.notes.trim() || null }
    try {
      if (editing) await api.patch(`/api/meeting-points/${editing.id}`, body)
      else await api.post('/api/meeting-points', body)
      setOpen(false)
      await load()
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  async function toggleActive(point: MeetingPoint) {
    await api.patch(`/api/meeting-points/${point.id}`, { is_active: !point.is_active })
    await load()
  }

  async function remove(point: MeetingPoint) {
    if (!confirm(`Delete “${point.name}”?`)) return
    try {
      await api.del(`/api/meeting-points/${point.id}`)
      await load()
    } catch (err) {
      setError((err as Error).message)
    }
  }

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Meeting points</h1>
          <p className="muted small" style={{ margin: 0 }}>
            Save the spots you use often, then pick one when creating a tour.
          </p>
        </div>
        <button className="primary" onClick={startCreate}>
          + New meeting point
        </button>
      </div>

      {error && <div className="error">{error}</div>}

      <div className="card">
        {points.length === 0 ? (
          <p className="muted small">
            No saved meeting points yet. Add the ones you use most — Alay Bazaar, Buyuk Ipak Yoli
            metro — and they'll appear in the tour form.
          </p>
        ) : (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Address</th>
                  <th>Used by</th>
                  <th>Status</th>
                  <th>Added</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {points.map((point) => (
                  <tr key={point.id}>
                    <td>
                      <strong>{point.name}</strong>
                      {point.notes && <div className="muted small">{point.notes}</div>}
                    </td>
                    <td className="small">{point.address}</td>
                    <td>
                      {point.tours_count} tour{point.tours_count === 1 ? '' : 's'}
                    </td>
                    <td>
                      <span className={`badge ${point.is_active ? 'open' : 'cancelled'}`}>
                        {point.is_active ? 'active' : 'inactive'}
                      </span>
                    </td>
                    <td className="small">{day(point.created_at)}</td>
                    <td>
                      <div className="row">
                        <button className="small" onClick={() => startEdit(point)}>
                          Edit
                        </button>
                        <button className="small" onClick={() => toggleActive(point)}>
                          {point.is_active ? 'Deactivate' : 'Activate'}
                        </button>
                        <button className="small danger" onClick={() => remove(point)}>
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

      {open && (
        <Modal
          title={editing ? `Edit “${editing.name}”` : 'New meeting point'}
          onClose={() => setOpen(false)}
        >
          {error && <div className="error">{error}</div>}
          <form onSubmit={submit}>
            <div className="field">
              <label htmlFor="mp-name">Name</label>
              <input
                id="mp-name"
                required
                placeholder="Alay Bazaar"
                value={values.name}
                onChange={(e) => setValues({ ...values, name: e.target.value })}
              />
            </div>
            <div className="field">
              <label htmlFor="mp-address">Address</label>
              <textarea
                id="mp-address"
                required
                style={{ minHeight: 60 }}
                placeholder="Amir Temur 45, by the west gate"
                value={values.address}
                onChange={(e) => setValues({ ...values, address: e.target.value })}
              />
            </div>
            <div className="field">
              <label htmlFor="mp-notes">Notes (optional)</label>
              <textarea
                id="mp-notes"
                style={{ minHeight: 50 }}
                placeholder="Minibus leaves 15 min after the meeting time"
                value={values.notes}
                onChange={(e) => setValues({ ...values, notes: e.target.value })}
              />
            </div>
            <div className="row">
              <button className="primary" type="submit" disabled={busy}>
                {busy ? 'Saving…' : editing ? 'Save changes' : 'Create'}
              </button>
              <button type="button" onClick={() => setOpen(false)}>
                Cancel
              </button>
            </div>
          </form>
        </Modal>
      )}
    </>
  )
}
