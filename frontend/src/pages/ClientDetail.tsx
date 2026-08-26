import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api } from '../lib/api'
import ReceiptCard from '../components/ReceiptCard'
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

  const { client, bookings, interactions, stats, referral, receipts } = data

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

      <div className="kpis">
        <div className="kpi">
          <div className="label">Lifetime value</div>
          <div className="value">{money(stats.ltv)}</div>
          <span className="muted small">{stats.tours_completed} trek(s) completed</span>
        </div>
        <div className="kpi">
          <div className="label">Outstanding</div>
          <div
            className="value"
            style={{ color: Number(stats.outstanding) > 0 ? 'var(--warn)' : undefined }}
          >
            {money(stats.outstanding)}
          </div>
        </div>
        <div className="kpi">
          <div className="label">Avg per trek</div>
          <div className="value">{money(stats.avg_order)}</div>
        </div>
        <div className="kpi">
          <div className="label">Invited</div>
          <div className="value">{referral.invited.length}</div>
          <span className="muted small">
            {referral.invited.filter((i) => i.travelled).length} travelled
          </span>
        </div>
        <div className="kpi">
          <div className="label">Discount available</div>
          <div className="value">{Number(referral.available_percent)}%</div>
        </div>
      </div>

      <div className="card">
        <h2>Referrals</h2>
        <p className="small" style={{ marginTop: 0 }}>
          <strong>Invited by:</strong>{' '}
          {referral.invited_by_id ? (
            <Link to={`/clients/${referral.invited_by_id}`}>
              {referral.invited_by_name ?? `Client #${referral.invited_by_id}`}
            </Link>
          ) : (
            <span className="muted">nobody — came in on their own</span>
          )}
        </p>
        {referral.link && (
          <p className="small">
            <strong>Their link:</strong> <code>{referral.link}</code>
          </p>
        )}

        {referral.invited.length === 0 ? (
          <p className="muted small" style={{ marginBottom: 0 }}>
            They have not invited anyone yet.
          </p>
        ) : (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Invited</th>
                  <th>Joined</th>
                  <th>Status</th>
                  <th>Bookings</th>
                  <th>Travelled</th>
                </tr>
              </thead>
              <tbody>
                {referral.invited.map((person) => (
                  <tr key={person.id}>
                    <td>
                      <Link to={`/clients/${person.id}`}>
                        {person.name ?? `Client #${person.id}`}
                      </Link>
                    </td>
                    <td className="small">{day(person.joined_at)}</td>
                    <td>
                      <span className={`badge ${person.status}`}>{person.status}</span>
                    </td>
                    <td>{person.bookings}</td>
                    <td>{person.travelled ? '✅' : '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {referral.rewards.length > 0 && (
          <>
            <h2 style={{ marginTop: 18 }}>Reward history</h2>
            <div className="table-scroll">
              <table>
                <thead>
                  <tr>
                    <th>From</th>
                    <th>Tour</th>
                    <th>Discount</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {referral.rewards.map((reward) => (
                    <tr key={reward.id}>
                      <td className="small">{reward.invitee_name ?? `#${reward.invitee_id}`}</td>
                      <td className="small">{reward.tour_name ?? '—'}</td>
                      <td>{Number(reward.percent)}%</td>
                      <td>
                        <span
                          className={`badge ${
                            reward.status === 'earned'
                              ? 'paid'
                              : reward.status === 'void'
                                ? 'cancelled'
                                : reward.status === 'used'
                                  ? 'open'
                                  : 'deposit'
                          }`}
                        >
                          {reward.status}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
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
                  <th>Price</th>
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
                    <td className="small">
                      {money(booking.price_due)}
                      {Number(booking.discount_percent) > 0 && (
                        <div className="muted small">
                          {Number(booking.discount_percent)}% referral discount
                        </div>
                      )}
                    </td>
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
        <h2>Payment receipts ({receipts.length})</h2>
        {receipts.length === 0 ? (
          <p className="muted small" style={{ margin: 0 }}>
            They have not sent any receipts.
          </p>
        ) : (
          <p className="muted small" style={{ margin: 0 }}>
            {receipts.filter((r) => r.status === 'pending').length} waiting for review.
          </p>
        )}
      </div>
      {receipts.map((receipt) => (
        <ReceiptCard key={receipt.id} receipt={receipt} onDecided={load} />
      ))}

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
