import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import AnnounceDialog from '../components/AnnounceDialog'
import Modal from '../components/Modal'
import TourForm, { toPayload, toValues, type TourFormValues } from '../components/TourForm'
import { api } from '../lib/api'
import { day, money, moment } from '../lib/format'
import type { CampaignKit, PaymentStatus, RosterEntry, Tour } from '../lib/types'

function Copy({ text }: { text: string }) {
  const [done, setDone] = useState(false)
  return (
    <button
      className="small"
      onClick={async () => {
        await navigator.clipboard.writeText(text)
        setDone(true)
        setTimeout(() => setDone(false), 1500)
      }}
    >
      {done ? 'Copied ✓' : 'Copy'}
    </button>
  )
}

function CampaignView({ kit }: { kit: CampaignKit }) {
  const hashtags = kit.kit.hashtags.join(' ')
  return (
    <div>
      <p className="muted small">
        {kit.model} · generated {moment(kit.created_at)}
      </p>

      <h2>Captions</h2>
      {kit.kit.captions.map((caption) => (
        <div className="card" key={caption.angle}>
          <div className="page-head" style={{ marginBottom: 8 }}>
            <strong className="small">{caption.angle}</strong>
            <Copy text={caption.text} />
          </div>
          <div className="preview">{caption.text}</div>
        </div>
      ))}

      <h2>Reel hooks (first 2 seconds)</h2>
      <div className="card">
        <ol style={{ margin: 0, paddingLeft: 20 }}>
          {kit.kit.hooks.map((hook) => (
            <li key={hook} style={{ marginBottom: 6 }}>
              {hook}
            </li>
          ))}
        </ol>
      </div>

      <h2>Reel concept</h2>
      <div className="card">
        <p style={{ marginTop: 0 }}>{kit.kit.reel_concept.idea}</p>
        <strong className="small">Shot list</strong>
        <ol style={{ marginTop: 6, paddingLeft: 20 }}>
          {kit.kit.reel_concept.shot_list.map((shot) => (
            <li key={shot}>{shot}</li>
          ))}
        </ol>
        <p className="small muted" style={{ marginBottom: 0 }}>
          Audio: {kit.kit.reel_concept.audio_vibe}
        </p>
      </div>

      <h2>Hashtags</h2>
      <div className="card">
        <div className="page-head" style={{ marginBottom: 8 }}>
          <span className="muted small">{kit.kit.hashtags.length} tags</span>
          <Copy text={hashtags} />
        </div>
        <div className="preview">{hashtags}</div>
      </div>

      <h2>Best time to post</h2>
      <div className="card" style={{ marginBottom: 0 }}>
        {kit.kit.best_time_to_post}
      </div>
    </div>
  )
}

export default function TourDetail() {
  const { id } = useParams()
  const [tour, setTour] = useState<Tour | null>(null)
  const [roster, setRoster] = useState<RosterEntry[]>([])
  const [kits, setKits] = useState<CampaignKit[]>([])
  const [error, setError] = useState('')
  const [editing, setEditing] = useState(false)
  const [announcing, setAnnouncing] = useState(false)
  const [showKit, setShowKit] = useState<CampaignKit | null>(null)
  const [generating, setGenerating] = useState(false)
  const [busy, setBusy] = useState(false)

  const load = useCallback(async () => {
    try {
      const [t, r, k] = await Promise.all([
        api.get<Tour>(`/api/tours/${id}`),
        api.get<RosterEntry[]>(`/api/tours/${id}/roster`),
        api.get<CampaignKit[]>(`/api/tours/${id}/campaigns`),
      ])
      setTour(t)
      setRoster(r)
      setKits(k)
    } catch (err) {
      setError((err as Error).message)
    }
  }, [id])

  useEffect(() => {
    void load()
  }, [load])

  async function save(values: TourFormValues) {
    setBusy(true)
    try {
      await api.patch<Tour>(`/api/tours/${id}`, toPayload(values))
      setEditing(false)
      await load()
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  async function cancelTour() {
    if (!confirm('Cancel this tour? Registered clients keep their record but it closes to new sign-ups.'))
      return
    await api.post(`/api/tours/${id}/cancel`)
    await load()
  }

  async function setPayment(bookingId: number, payment_status: PaymentStatus) {
    const amount_paid = payment_status === 'paid' ? tour?.price : undefined
    await api.patch(`/api/tours/${id}/roster/${bookingId}`, { payment_status, amount_paid })
    await load()
  }

  async function remove(bookingId: number, name: string | null) {
    if (!confirm(`Remove ${name ?? 'this client'} from the tour?`)) return
    await api.del(`/api/tours/${id}/roster/${bookingId}`)
    await load()
  }

  async function generate() {
    setGenerating(true)
    setError('')
    try {
      const kit = await api.post<CampaignKit>(`/api/tours/${id}/campaigns`)
      setKits((current) => [kit, ...current])
      setShowKit(kit)
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setGenerating(false)
    }
  }

  if (error && !tour) return <div className="error">{error}</div>
  if (!tour) return <p className="muted">Loading…</p>

  return (
    <>
      <p className="small">
        <Link to="/tours">← All tours</Link>
      </p>

      <div className="page-head">
        <div>
          <h1>{tour.name}</h1>
          <p className="muted small" style={{ margin: 0 }}>
            {day(tour.start_date)}
            {tour.end_date && tour.end_date !== tour.start_date ? ` – ${day(tour.end_date)}` : ''} ·{' '}
            {tour.difficulty} · {money(tour.price, tour.currency)} ·{' '}
            <span className={`badge ${tour.status}`}>{tour.status}</span>
          </p>
        </div>
        <div className="row">
          <button onClick={() => setEditing(true)}>Edit</button>
          <button onClick={() => setAnnouncing(true)}>📣 Announce</button>
          <button className="primary" onClick={generate} disabled={generating}>
            {generating ? 'Generating…' : '✨ Generate Instagram campaign'}
          </button>
          {tour.status !== 'cancelled' && (
            <button className="danger" onClick={cancelTour}>
              Cancel tour
            </button>
          )}
        </div>
      </div>

      {error && <div className="error">{error}</div>}

      <div className="card">
        <h2>Details</h2>
        <p className="small">
          <strong>Spots:</strong> {tour.booked}/{tour.capacity} booked · {tour.spots_left} left
        </p>
        {tour.route_description && (
          <p className="small">
            <strong>Route:</strong> {tour.route_description}
          </p>
        )}
        {tour.meeting_point && (
          <p className="small">
            <strong>Meeting point:</strong> {tour.meeting_point}
          </p>
        )}
        {tour.what_to_bring && (
          <p className="small" style={{ marginBottom: 0 }}>
            <strong>What to bring:</strong> {tour.what_to_bring}
          </p>
        )}
      </div>

      <div className="card">
        <h2>Roster ({roster.length})</h2>
        {roster.length === 0 ? (
          <p className="muted small">Nobody has registered yet.</p>
        ) : (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Client</th>
                  <th>Phone</th>
                  <th>Registered</th>
                  <th>Payment</th>
                  <th>Paid</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {roster.map((entry) => (
                  <tr key={entry.booking_id}>
                    <td>
                      <Link to={`/clients/${entry.client_id}`}>
                        {entry.full_name ?? `#${entry.client_id}`}
                      </Link>
                      {entry.username && <span className="muted small"> @{entry.username}</span>}
                    </td>
                    <td>{entry.phone ?? '—'}</td>
                    <td className="small">{moment(entry.registered_at)}</td>
                    <td>
                      <span className={`badge ${entry.payment_status}`}>
                        {entry.payment_status}
                      </span>
                    </td>
                    <td>{money(entry.amount_paid, tour.currency)}</td>
                    <td>
                      <div className="row">
                        {entry.payment_status !== 'paid' && (
                          <button
                            className="small"
                            onClick={() => setPayment(entry.booking_id, 'paid')}
                          >
                            Mark paid
                          </button>
                        )}
                        {entry.payment_status === 'unpaid' && (
                          <button
                            className="small"
                            onClick={() => setPayment(entry.booking_id, 'deposit')}
                          >
                            Deposit
                          </button>
                        )}
                        <button
                          className="small danger"
                          onClick={() => remove(entry.booking_id, entry.full_name)}
                        >
                          Remove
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

      <div className="card">
        <h2>Instagram campaigns ({kits.length})</h2>
        {kits.length === 0 ? (
          <p className="muted small">
            No campaign generated yet. Hit “Generate Instagram campaign” for captions, hooks, a reel
            concept and hashtags.
          </p>
        ) : (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Generated</th>
                  <th>Model</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {kits.map((kit) => (
                  <tr key={kit.id}>
                    <td>{moment(kit.created_at)}</td>
                    <td className="small muted">{kit.model}</td>
                    <td>
                      <button className="small" onClick={() => setShowKit(kit)}>
                        View
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {editing && (
        <Modal title="Edit tour" onClose={() => setEditing(false)} wide>
          <TourForm
            initial={toValues(tour)}
            submitLabel="Save changes"
            busy={busy}
            onSubmit={save}
            onCancel={() => setEditing(false)}
          />
        </Modal>
      )}

      {announcing && (
        <AnnounceDialog
          tourId={tour.id}
          tourName={tour.name}
          onClose={() => setAnnouncing(false)}
        />
      )}

      {showKit && (
        <Modal title="Instagram campaign kit" onClose={() => setShowKit(null)} wide>
          <CampaignView kit={showKit} />
        </Modal>
      )}
    </>
  )
}
