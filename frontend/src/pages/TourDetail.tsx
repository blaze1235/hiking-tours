import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import AnnounceDialog from '../components/AnnounceDialog'
import AuthImage from '../components/AuthImage'
import ReceiptCard from '../components/ReceiptCard'
import Modal from '../components/Modal'
import TourForm, { toPayload, toValues, type TourFormValues } from '../components/TourForm'
import { api, token } from '../lib/api'
import { day, money, moment } from '../lib/format'
import type { PaymentStatus, Receipt, RosterEntry, Tour, TourImage } from '../lib/types'

export default function TourDetail() {
  const { id } = useParams()
  const [tour, setTour] = useState<Tour | null>(null)
  const [roster, setRoster] = useState<RosterEntry[]>([])
  const [images, setImages] = useState<TourImage[]>([])
  const [receipts, setReceipts] = useState<Receipt[]>([])
  const [uploading, setUploading] = useState(false)
  const fileInput = useRef<HTMLInputElement>(null)
  const [error, setError] = useState('')
  const [editing, setEditing] = useState(false)
  const [announcing, setAnnouncing] = useState(false)
  const [busy, setBusy] = useState(false)

  const load = useCallback(async () => {
    try {
      const [t, r, imgs, rcpts] = await Promise.all([
        api.get<Tour>(`/api/tours/${id}`),
        api.get<RosterEntry[]>(`/api/tours/${id}/roster`),
        api.get<TourImage[]>(`/api/tours/${id}/images`),
        api.get<Receipt[]>(`/api/receipts?tour_id=${id}`),
      ])
      setTour(t)
      setRoster(r)
      setImages(imgs)
      setReceipts(rcpts)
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

  async function finishTour() {
    if (
      !confirm(
        'Mark this tour as finished?\n\nIt closes to new bookings and referral discounts ' +
          'are released to whoever invited the people who came.',
      )
    )
      return
    try {
      await api.post(`/api/tours/${id}/complete`)
      await load()
    } catch (err) {
      setError((err as Error).message)
    }
  }

  async function cancelTour() {
    if (!confirm('Cancel this tour? Registered clients keep their record but it closes to new sign-ups.'))
      return
    await api.post(`/api/tours/${id}/cancel`)
    await load()
  }

  async function setPayment(bookingId: number, payment_status: PaymentStatus) {
    const entry = roster.find((r) => r.booking_id === bookingId)
    // Send the amount this booking actually owes, not the headline tour price —
    // they may have a referral discount.
    const amount_paid =
      payment_status === 'paid' ? entry?.price_due : entry?.deposit_due
    await api.patch(`/api/tours/${id}/roster/${bookingId}`, { payment_status, amount_paid })
    await load()
  }

  async function remove(bookingId: number, name: string | null) {
    if (!confirm(`Remove ${name ?? 'this client'} from the tour?`)) return
    await api.del(`/api/tours/${id}/roster/${bookingId}`)
    await load()
  }

  async function uploadPhotos(files: FileList | null) {
    if (!files || files.length === 0) return
    setUploading(true)
    setError('')
    try {
      for (const file of Array.from(files)) {
        const body = new FormData()
        body.append('file', file)
        const response = await fetch(`/api/tours/${id}/images`, {
          method: 'POST',
          headers: { Authorization: `Bearer ${token.get() ?? ''}` },
          body,
        })
        if (!response.ok) {
          const detail = await response.json().catch(() => ({}))
          throw new Error(detail.detail ?? `Upload failed (${response.status})`)
        }
      }
      await load()
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setUploading(false)
      if (fileInput.current) fileInput.current.value = ''
    }
  }

  async function deletePhoto(imageId: number) {
    if (!confirm('Delete this photo?')) return
    await api.del(`/api/tours/${id}/images/${imageId}`)
    await load()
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
          {['open', 'full', 'draft'].includes(tour.status) && (
            <button onClick={finishTour}>🏁 Mark finished</button>
          )}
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
        {tour.destination_name && (
          <p className="small">
            <strong>Destination:</strong> {tour.destination_name}
          </p>
        )}
        {tour.resolved_route_description && (
          <p className="small">
            <strong>Route:</strong> {tour.resolved_route_description}
            {tour.route_inherited && (
              <span className="muted small">
                {' '}
                — from destination, shown in each client's language
              </span>
            )}
          </p>
        )}
        {tour.resolved_meeting_point && (
          <p className="small" style={{ whiteSpace: 'pre-line' }}>
            <strong>Meeting point:</strong> {tour.resolved_meeting_point}
          </p>
        )}
        {tour.resolved_what_to_bring && (
          <p className="small" style={{ marginBottom: 0 }}>
            <strong>What to bring:</strong> {tour.resolved_what_to_bring}
            {tour.bring_inherited && (
              <span className="muted small">
                {' '}
                — from destination, shown in each client's language
              </span>
            )}
          </p>
        )}
      </div>

      <div className="card">
        <div className="page-head" style={{ marginBottom: 12 }}>
          <h2 style={{ margin: 0 }}>Photos ({images.length})</h2>
          <div className="row">
            <input
              ref={fileInput}
              type="file"
              accept="image/jpeg,image/png,image/webp"
              multiple
              style={{ display: 'none' }}
              onChange={(e) => uploadPhotos(e.target.files)}
            />
            <button
              className="primary"
              disabled={uploading}
              onClick={() => fileInput.current?.click()}
            >
              {uploading ? 'Uploading…' : '+ Add photos'}
            </button>
          </div>
        </div>
        {images.length === 0 ? (
          <p className="muted small" style={{ margin: 0 }}>
            No photos yet. Clients see these in the bot before the tour details — JPEG, PNG or
            WebP, up to 5 MB each.
          </p>
        ) : (
          <div className="gallery">
            {images.map((image) => (
              <figure key={image.id}>
                <AuthImage src={image.url} alt={image.filename ?? 'Tour photo'} />
                <button className="danger" onClick={() => deletePhoto(image.id)}>
                  ✕
                </button>
              </figure>
            ))}
          </div>
        )}
      </div>

      <div className="card">
        <h2>Payment receipts ({receipts.length})</h2>
        {receipts.length === 0 ? (
          <p className="muted small" style={{ margin: 0 }}>
            No receipts sent for this tour yet.
          </p>
        ) : (
          <p className="muted small">
            {receipts.filter((r) => r.status === 'pending').length} waiting for review.
          </p>
        )}
      </div>
      {receipts.map((receipt) => (
        <ReceiptCard key={receipt.id} receipt={receipt} onDecided={load} />
      ))}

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
                  <th>Due</th>
                  <th>Payment</th>
                  <th>Paid</th>
                  <th>Balance</th>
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
                      <div className="muted small">booked {moment(entry.registered_at)}</div>
                    </td>
                    <td>{entry.phone ?? '—'}</td>
                    <td className="small">
                      {money(entry.price_due, tour.currency)}
                      {Number(entry.discount_percent) > 0 && (
                        <div className="muted small">
                          −{Number(entry.discount_percent)}% referral
                        </div>
                      )}
                    </td>
                    <td>
                      <span className={`badge ${entry.payment_status}`}>
                        {entry.payment_status}
                      </span>
                    </td>
                    <td>{money(entry.amount_paid, tour.currency)}</td>
                    <td
                      style={{
                        color: Number(entry.balance_due) > 0 ? 'var(--warn)' : undefined,
                      }}
                    >
                      {money(entry.balance_due, tour.currency)}
                    </td>
                    <td>
                      <div className="row">
                        {entry.payment_status !== 'paid' && (
                          <button
                            className="small"
                            onClick={() => setPayment(entry.booking_id, 'paid')}
                            title={`Record the full ${money(entry.price_due, tour.currency)}`}
                          >
                            Mark paid
                          </button>
                        )}
                        {entry.payment_status === 'unpaid' && (
                          <button
                            className="small"
                            onClick={() => setPayment(entry.booking_id, 'deposit')}
                            title={`Record the ${money(entry.deposit_due, tour.currency)} deposit`}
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

    </>
  )
}
