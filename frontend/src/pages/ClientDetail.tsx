import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api } from '../lib/api'
import { LANGUAGE_LABEL, LANGUAGES, day, money, moment } from '../lib/format'
import type { ClientDetail as Detail, ClientStatus, Language } from '../lib/types'

const STATUSES: ClientStatus[] = ['new', 'contacted', 'booked', 'repeat', 'lost']

const INTERACTION_ICON: Record<string, string> = {
  message: '💬',
  booking: '✅',
  status_change: '🔄',
  admin_note: '📝',
}

export default function ClientDetail() {
  const { id } = useParams()
  const [data, setData] = useState<Detail | null>(null)
  const [notes, setNotes] = useState('')
  const [note, setNote] = useState('')
  const [saved, setSaved] = useState(false)
  const [error, setError] = useState('')

  const load = useCallback(async () => {
    try {
      const detail = await api.get<Detail>(`/api/clients/${id}`)
      setData(detail)
      setNotes(detail.client.notes ?? '')
    } catch (err) {
      setError((err as Error).message)
    }
  }, [id])

  useEffect(() => {
    void load()
  }, [load])

  async function saveNotes() {
    await api.patch(`/api/clients/${id}`, { notes })
    setSaved(true)
    setTimeout(() => setSaved(false), 1500)
    await load()
  }

  async function changeStatus(status: ClientStatus) {
    await api.patch(`/api/clients/${id}`, { status })
    await load()
  }

  async function changeLanguage(language: Language) {
    await api.patch(`/api/clients/${id}`, { language })
    await load()
  }

  async function addNote() {
    if (!note.trim()) return
    await api.post(`/api/clients/${id}/notes`, { content: note.trim() })
    setNote('')
    await load()
  }

  if (error && !data) return <div className="error">{error}</div>
  if (!data) return <p className="muted">Loading…</p>

  const { client, bookings, interactions } = data

  return (
    <>
      <p className="small">
        <Link to="/clients">← All clients</Link>
      </p>

      <div className="page-head">
        <div>
          <h1>{client.full_name ?? `Client #${client.id}`}</h1>
          <p className="muted small" style={{ margin: 0 }}>
            {client.phone ?? 'no phone'}
            {client.username && ` · @${client.username}`} · source <code>{client.source ?? 'unknown'}</code>
          </p>
        </div>
        <div className="row">
          <label htmlFor="client-lang" style={{ margin: 0 }}>
            Language
          </label>
          <select
            id="client-lang"
            style={{ width: 150 }}
            value={client.language}
            onChange={(e) => changeLanguage(e.target.value as Language)}
          >
            {LANGUAGES.map((value) => (
              <option key={value} value={value}>
                {LANGUAGE_LABEL[value]}
              </option>
            ))}
          </select>
          <label htmlFor="client-status" style={{ margin: 0 }}>
            Status
          </label>
          <select
            id="client-status"
            style={{ width: 150 }}
            value={client.status}
            onChange={(e) => changeStatus(e.target.value as ClientStatus)}
          >
            {STATUSES.map((value) => (
              <option key={value} value={value}>
                {value}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="card">
        <h2>Profile</h2>
        <p className="small" style={{ marginBottom: 4 }}>
          <strong>Telegram ID:</strong> {client.telegram_id}
        </p>
        <p className="small" style={{ marginBottom: 4 }}>
          <strong>First contact:</strong> {moment(client.first_contact_at)}
        </p>
        <p className="small" style={{ marginBottom: 0 }}>
          <strong>Last activity:</strong> {moment(client.last_activity_at)}
        </p>
      </div>

      <div className="card">
        <h2>Notes</h2>
        <textarea value={notes} onChange={(e) => setNotes(e.target.value)} />
        <div className="row" style={{ marginTop: 8 }}>
          <button className="primary" onClick={saveNotes}>
            Save notes
          </button>
          {saved && <span className="muted small">Saved ✓</span>}
        </div>
      </div>

      <div className="card">
        <h2>Bookings ({bookings.length})</h2>
        {bookings.length === 0 ? (
          <p className="muted small">No bookings yet.</p>
        ) : (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Tour</th>
                  <th>Date</th>
                  <th>Payment</th>
                  <th>Paid</th>
                  <th>Registered</th>
                </tr>
              </thead>
              <tbody>
                {bookings.map((booking) => (
                  <tr key={booking.booking_id}>
                    <td>
                      <Link to={`/tours/${booking.tour_id}`}>{booking.tour_name}</Link>
                    </td>
                    <td>{day(booking.start_date)}</td>
                    <td>
                      <span className={`badge ${booking.payment_status}`}>
                        {booking.payment_status}
                      </span>
                    </td>
                    <td>{money(booking.amount_paid)}</td>
                    <td className="small">{moment(booking.registered_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <div className="card">
        <h2>Timeline</h2>
        <div className="row" style={{ marginBottom: 14, flexWrap: 'nowrap' }}>
          <input
            placeholder="Add an admin note…"
            value={note}
            onChange={(e) => setNote(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && addNote()}
          />
          <button onClick={addNote}>Add</button>
        </div>
        {interactions.length === 0 ? (
          <p className="muted small">Nothing logged yet.</p>
        ) : (
          <ul style={{ listStyle: 'none', margin: 0, padding: 0 }}>
            {interactions.map((item) => (
              <li
                key={item.id}
                style={{ padding: '8px 0', borderBottom: '1px solid var(--border)' }}
              >
                <span className="muted small">
                  {INTERACTION_ICON[item.type] ?? '•'} {moment(item.created_at)} · {item.type}
                </span>
                <div>{item.content}</div>
              </li>
            ))}
          </ul>
        )}
      </div>
    </>
  )
}
