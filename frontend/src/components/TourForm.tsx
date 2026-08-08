import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import type { Difficulty, MeetingPoint, Tour, TourStatus } from '../lib/types'

export interface TourFormValues {
  name: string
  route_description: string
  start_date: string
  end_date: string
  capacity: number
  price: string
  currency: string
  difficulty: Difficulty
  status: TourStatus
  meeting_point_id: number | null
  meeting_point: string
  what_to_bring: string
}

const EMPTY: TourFormValues = {
  name: '',
  route_description: '',
  start_date: new Date().toISOString().slice(0, 10),
  end_date: '',
  capacity: 15,
  price: '0',
  currency: 'UZS',
  difficulty: 'moderate',
  status: 'draft',
  meeting_point_id: null,
  meeting_point: '',
  what_to_bring: '',
}

export function toValues(tour: Tour): TourFormValues {
  return {
    name: tour.name,
    route_description: tour.route_description ?? '',
    start_date: tour.start_date,
    end_date: tour.end_date ?? '',
    capacity: tour.capacity,
    price: tour.price,
    currency: tour.currency,
    difficulty: tour.difficulty,
    status: tour.status,
    meeting_point_id: tour.meeting_point_id,
    meeting_point: tour.meeting_point ?? '',
    what_to_bring: tour.what_to_bring ?? '',
  }
}

/** Blank optional text fields are sent as null, not "". */
export function toPayload(values: TourFormValues) {
  return {
    ...values,
    end_date: values.end_date || null,
    route_description: values.route_description || null,
    meeting_point_id: values.meeting_point_id,
    meeting_point: values.meeting_point || null,
    what_to_bring: values.what_to_bring || null,
    capacity: Number(values.capacity),
  }
}

interface Props {
  initial?: TourFormValues
  submitLabel: string
  busy?: boolean
  onSubmit: (values: TourFormValues) => void
  onCancel: () => void
}

export default function TourForm({ initial, submitLabel, busy, onSubmit, onCancel }: Props) {
  const [values, setValues] = useState<TourFormValues>(initial ?? EMPTY)
  const [points, setPoints] = useState<MeetingPoint[]>([])

  useEffect(() => {
    api
      .get<MeetingPoint[]>('/api/meeting-points')
      .then(setPoints)
      .catch(() => setPoints([]))
  }, [])

  function set<K extends keyof TourFormValues>(key: K, value: TourFormValues[K]) {
    setValues((current) => ({ ...current, [key]: value }))
  }

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault()
        onSubmit(values)
      }}
    >
      <div className="field">
        <label htmlFor="tour-name">Name</label>
        <input
          id="tour-name"
          required
          value={values.name}
          onChange={(e) => set('name', e.target.value)}
        />
      </div>

      <div className="grid-2">
        <div className="field">
          <label htmlFor="tour-start">Start date</label>
          <input
            id="tour-start"
            type="date"
            required
            value={values.start_date}
            onChange={(e) => set('start_date', e.target.value)}
          />
        </div>
        <div className="field">
          <label htmlFor="tour-end">End date (optional)</label>
          <input
            id="tour-end"
            type="date"
            value={values.end_date}
            onChange={(e) => set('end_date', e.target.value)}
          />
        </div>
      </div>

      <div className="grid-2">
        <div className="field">
          <label htmlFor="tour-capacity">Capacity</label>
          <input
            id="tour-capacity"
            type="number"
            min={0}
            required
            value={values.capacity}
            onChange={(e) => set('capacity', Number(e.target.value))}
          />
        </div>
        <div className="field">
          <label htmlFor="tour-price">Price</label>
          <div className="row" style={{ flexWrap: 'nowrap' }}>
            <input
              id="tour-price"
              type="number"
              min={0}
              step="1000"
              required
              value={values.price}
              onChange={(e) => set('price', e.target.value)}
            />
            <input
              aria-label="Currency"
              style={{ width: 90 }}
              value={values.currency}
              onChange={(e) => set('currency', e.target.value)}
            />
          </div>
        </div>
      </div>

      <div className="grid-2">
        <div className="field">
          <label htmlFor="tour-difficulty">Difficulty</label>
          <select
            id="tour-difficulty"
            value={values.difficulty}
            onChange={(e) => set('difficulty', e.target.value as Difficulty)}
          >
            <option value="easy">Easy</option>
            <option value="moderate">Moderate</option>
            <option value="hard">Hard</option>
          </select>
        </div>
        <div className="field">
          <label htmlFor="tour-status">Status</label>
          <select
            id="tour-status"
            value={values.status}
            onChange={(e) => set('status', e.target.value as TourStatus)}
          >
            <option value="draft">Draft</option>
            <option value="open">Open</option>
            <option value="full">Full</option>
            <option value="completed">Completed</option>
            <option value="cancelled">Cancelled</option>
          </select>
        </div>
      </div>

      <div className="field">
        <label htmlFor="tour-route">Route description</label>
        <textarea
          id="tour-route"
          value={values.route_description}
          onChange={(e) => set('route_description', e.target.value)}
        />
      </div>
      <div className="field">
        <label htmlFor="tour-meeting-point">Meeting point</label>
        <select
          id="tour-meeting-point"
          value={values.meeting_point_id ?? 'custom'}
          onChange={(e) =>
            set('meeting_point_id', e.target.value === 'custom' ? null : Number(e.target.value))
          }
        >
          <option value="custom">Custom / one-off…</option>
          {points
            .filter((point) => point.is_active || point.id === values.meeting_point_id)
            .map((point) => (
              <option key={point.id} value={point.id}>
                {point.name} — {point.address}
                {point.is_active ? '' : ' (inactive)'}
              </option>
            ))}
        </select>
        {values.meeting_point_id === null ? (
          <textarea
            aria-label="Custom meeting point"
            style={{ minHeight: 60, marginTop: 8 }}
            placeholder="Type a one-off meeting point, or save it under Meeting points to reuse it"
            value={values.meeting_point}
            onChange={(e) => set('meeting_point', e.target.value)}
          />
        ) : (
          <p className="muted small" style={{ margin: '6px 0 0' }}>
            Edit this spot's address under Meeting points — every tour using it updates.
          </p>
        )}
      </div>
      <div className="field">
        <label htmlFor="tour-bring">What to bring</label>
        <textarea
          id="tour-bring"
          style={{ minHeight: 60 }}
          value={values.what_to_bring}
          onChange={(e) => set('what_to_bring', e.target.value)}
        />
      </div>

      <div className="row">
        <button className="primary" type="submit" disabled={busy}>
          {busy ? 'Saving…' : submitLabel}
        </button>
        <button type="button" onClick={onCancel}>
          Cancel
        </button>
      </div>
    </form>
  )
}
