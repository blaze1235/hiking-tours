import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import AnnounceDialog from '../components/AnnounceDialog'
import Modal from '../components/Modal'
import TourForm, { toPayload, type TourFormValues } from '../components/TourForm'
import { api } from '../lib/api'
import { day, money } from '../lib/format'
import type { Tour, TourStatus } from '../lib/types'

const STATUSES: (TourStatus | 'all')[] = [
  'all',
  'draft',
  'open',
  'full',
  'completed',
  'cancelled',
]

export default function Tours() {
  const [tours, setTours] = useState<Tour[]>([])
  const [filter, setFilter] = useState<TourStatus | 'all'>('all')
  const [creating, setCreating] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  // Set right after creating an open tour — this is the announce prompt.
  const [announce, setAnnounce] = useState<Tour | null>(null)
  const [finishing, setFinishing] = useState<number | null>(null)

  async function finish(tour: Tour) {
    if (
      !confirm(
        `Mark “${tour.name}” as finished?\n\nThis closes it to new bookings and releases ` +
          `referral discounts to whoever invited the people who came.`,
      )
    )
      return
    setFinishing(tour.id)
    setError('')
    try {
      await api.post(`/api/tours/${tour.id}/complete`)
      await load()
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setFinishing(null)
    }
  }

  const load = useCallback(async () => {
    try {
      const query = filter === 'all' ? '' : `?status=${filter}`
      setTours(await api.get<Tour[]>(`/api/tours${query}`))
    } catch (err) {
      setError((err as Error).message)
    }
  }, [filter])

  useEffect(() => {
    void load()
  }, [load])

  async function create(values: TourFormValues) {
    setBusy(true)
    setError('')
    try {
      const tour = await api.post<Tour>('/api/tours', toPayload(values))
      setCreating(false)
      await load()
      // Open tours get an announce prompt; drafts stay quiet.
      if (tour.status === 'open') setAnnounce(tour)
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Tours</h1>
          <p className="muted small" style={{ margin: 0 }}>
            {tours.length} tour{tours.length === 1 ? '' : 's'}
          </p>
        </div>
        <button className="primary" onClick={() => setCreating(true)}>
          + New tour
        </button>
      </div>

      {error && <div className="error">{error}</div>}

      <div className="card">
        <div className="row" style={{ marginBottom: 12 }}>
          <label htmlFor="tour-filter" style={{ margin: 0 }}>
            Status
          </label>
          <select
            id="tour-filter"
            style={{ width: 180 }}
            value={filter}
            onChange={(e) => setFilter(e.target.value as TourStatus | 'all')}
          >
            {STATUSES.map((value) => (
              <option key={value} value={value}>
                {value === 'all' ? 'All' : value}
              </option>
            ))}
          </select>
        </div>

        {tours.length === 0 ? (
          <p className="muted small">No tours match this filter.</p>
        ) : (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Dates</th>
                  <th>Difficulty</th>
                  <th>Price</th>
                  <th>Spots</th>
                  <th>Status</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {tours.map((tour) => (
                  <tr key={tour.id}>
                    <td>
                      <Link to={`/tours/${tour.id}`}>{tour.name}</Link>
                    </td>
                    <td>
                      {day(tour.start_date)}
                      {tour.end_date && tour.end_date !== tour.start_date
                        ? ` – ${day(tour.end_date)}`
                        : ''}
                    </td>
                    <td>{tour.difficulty}</td>
                    <td>{money(tour.price, tour.currency)}</td>
                    <td>
                      {tour.booked}/{tour.capacity}{' '}
                      <span className="muted small">({tour.spots_left} left)</span>
                    </td>
                    <td>
                      <span className={`badge ${tour.status}`}>{tour.status}</span>
                    </td>
                    <td>
                      {['open', 'full', 'draft'].includes(tour.status) && (
                        <button
                          className="small"
                          disabled={finishing === tour.id}
                          onClick={() => finish(tour)}
                          title="Close the tour and settle referral rewards"
                        >
                          {finishing === tour.id ? 'Finishing…' : '🏁 Finish'}
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {creating && (
        <Modal title="New tour" onClose={() => setCreating(false)} wide>
          <TourForm
            submitLabel="Create tour"
            busy={busy}
            onSubmit={create}
            onCancel={() => setCreating(false)}
          />
        </Modal>
      )}

      {announce && (
        <AnnounceDialog
          tourId={announce.id}
          tourName={announce.name}
          onClose={() => setAnnounce(null)}
        />
      )}
    </>
  )
}
