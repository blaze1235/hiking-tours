import { useEffect, useState } from 'react'
import Modal from '../components/Modal'
import { api } from '../lib/api'
import { money } from '../lib/format'
import type { Destination, Difficulty, MeetingPoint } from '../lib/types'

type Lang = 'en' | 'ru' | 'uz'

const LANG_TABS: { key: Lang; label: string }[] = [
  { key: 'en', label: '🇬🇧 English' },
  { key: 'ru', label: '🇷🇺 Русский' },
  { key: 'uz', label: '🇺🇿 O‘zbekcha' },
]

/** Suffix for a translated column: English is the base, others are `_ru`/`_uz`. */
function suffix(lang: Lang): '' | '_ru' | '_uz' {
  return lang === 'en' ? '' : (`_${lang}` as '_ru' | '_uz')
}

interface FormValues {
  name: string
  name_ru: string
  name_uz: string
  region: string
  summary: string
  summary_ru: string
  summary_uz: string
  route_description: string
  route_description_ru: string
  route_description_uz: string
  what_to_bring: string
  what_to_bring_ru: string
  what_to_bring_uz: string
  difficulty: Difficulty
  duration_days: number
  default_price: string
  default_capacity: string
  meeting_point_id: string
  notes: string
}

const EMPTY: FormValues = {
  name: '',
  name_ru: '',
  name_uz: '',
  region: '',
  summary: '',
  summary_ru: '',
  summary_uz: '',
  route_description: '',
  route_description_ru: '',
  route_description_uz: '',
  what_to_bring: '',
  what_to_bring_ru: '',
  what_to_bring_uz: '',
  difficulty: 'moderate',
  duration_days: 1,
  default_price: '',
  default_capacity: '',
  meeting_point_id: '',
  notes: '',
}

export default function Destinations() {
  const [destinations, setDestinations] = useState<Destination[]>([])
  const [points, setPoints] = useState<MeetingPoint[]>([])
  const [editing, setEditing] = useState<Destination | null>(null)
  const [values, setValues] = useState<FormValues>(EMPTY)
  const [open, setOpen] = useState(false)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [tab, setTab] = useState<Lang>('en')

  async function load() {
    setDestinations(await api.get<Destination[]>('/api/destinations'))
  }

  useEffect(() => {
    load().catch((err) => setError((err as Error).message))
    api.get<MeetingPoint[]>('/api/meeting-points').then(setPoints).catch(() => undefined)
  }, [])

  function startCreate() {
    setEditing(null)
    setValues(EMPTY)
    setError('')
    setTab('en')
    setOpen(true)
  }

  function startEdit(destination: Destination) {
    setEditing(destination)
    setValues({
      name: destination.name,
      name_ru: destination.name_ru ?? '',
      name_uz: destination.name_uz ?? '',
      region: destination.region ?? '',
      summary: destination.summary ?? '',
      summary_ru: destination.summary_ru ?? '',
      summary_uz: destination.summary_uz ?? '',
      route_description: destination.route_description ?? '',
      route_description_ru: destination.route_description_ru ?? '',
      route_description_uz: destination.route_description_uz ?? '',
      what_to_bring: destination.what_to_bring ?? '',
      what_to_bring_ru: destination.what_to_bring_ru ?? '',
      what_to_bring_uz: destination.what_to_bring_uz ?? '',
      difficulty: destination.difficulty,
      duration_days: destination.duration_days,
      default_price: destination.default_price ?? '',
      default_capacity: destination.default_capacity?.toString() ?? '',
      meeting_point_id: destination.meeting_point_id?.toString() ?? '',
      notes: destination.notes ?? '',
    })
    setError('')
    setTab('en')
    setOpen(true)
  }

  async function submit(event: React.FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError('')
    // Blank translations are sent as null so the backend falls back to English
    // rather than showing an empty section to the client.
    const blanked = Object.fromEntries(
      Object.entries(values).map(([key, value]) =>
        typeof value === 'string' && value.trim() === '' ? [key, null] : [key, value],
      ),
    )
    const body = {
      ...values,
      ...blanked,
      name: values.name,
      region: values.region || null,
      notes: values.notes || null,
      default_price: values.default_price || null,
      default_capacity: values.default_capacity ? Number(values.default_capacity) : null,
      meeting_point_id: values.meeting_point_id ? Number(values.meeting_point_id) : null,
      duration_days: Number(values.duration_days),
    }
    try {
      if (editing) await api.patch(`/api/destinations/${editing.id}`, body)
      else await api.post('/api/destinations', body)
      setOpen(false)
      await load()
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  async function toggleActive(destination: Destination) {
    await api.patch(`/api/destinations/${destination.id}`, { is_active: !destination.is_active })
    await load()
  }

  async function remove(destination: Destination) {
    if (!confirm(`Delete “${destination.name}”?`)) return
    try {
      await api.del(`/api/destinations/${destination.id}`)
      await load()
    } catch (err) {
      setError((err as Error).message)
    }
  }

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Destinations</h1>
          <p className="muted small" style={{ margin: 0 }}>
            Write up each place once. Creating a tour then means picking a destination and a
            date — the route, kit list and price fill themselves in.
          </p>
        </div>
        <button className="primary" onClick={startCreate}>
          + New destination
        </button>
      </div>

      {error && <div className="error">{error}</div>}

      <div className="card">
        {destinations.length === 0 ? (
          <p className="muted small" style={{ margin: 0 }}>
            No destinations yet. Add Chimgan, Gulkam, Urungach — the places you run regularly.
          </p>
        ) : (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Region</th>
                  <th>Difficulty</th>
                  <th>Days</th>
                  <th>Default price</th>
                  <th>Languages</th>
                  <th>Tours</th>
                  <th>Status</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {destinations.map((destination) => (
                  <tr key={destination.id}>
                    <td>
                      <strong>{destination.name}</strong>
                      {destination.summary && (
                        <div className="muted small">{destination.summary}</div>
                      )}
                    </td>
                    <td className="small">{destination.region ?? '—'}</td>
                    <td className="small">{destination.difficulty}</td>
                    <td className="small">{destination.duration_days}</td>
                    <td className="small">
                      {destination.default_price ? money(destination.default_price) : '—'}
                    </td>
                    <td className="small">
                      {['en', 'ru', 'uz']
                        .filter(
                          (l) =>
                            l === 'en' ||
                            destination[
                              `route_description_${l}` as keyof Destination
                            ],
                        )
                        .join(' · ')}
                    </td>
                    <td>{destination.tours_count}</td>
                    <td>
                      <span className={`badge ${destination.is_active ? 'open' : 'cancelled'}`}>
                        {destination.is_active ? 'active' : 'inactive'}
                      </span>
                    </td>
                    <td>
                      <div className="row">
                        <button className="small" onClick={() => startEdit(destination)}>
                          Edit
                        </button>
                        <button className="small" onClick={() => toggleActive(destination)}>
                          {destination.is_active ? 'Deactivate' : 'Activate'}
                        </button>
                        <button className="small danger" onClick={() => remove(destination)}>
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
          title={editing ? `Edit “${editing.name}”` : 'New destination'}
          onClose={() => setOpen(false)}
          wide
        >
          {error && <div className="error">{error}</div>}
          <form onSubmit={submit}>
            <div className="grid-2">
              <div className="field">
                <label htmlFor="d-name">Name</label>
                <input
                  id="d-name"
                  required
                  placeholder="Chimgan"
                  value={values.name}
                  onChange={(e) => setValues({ ...values, name: e.target.value })}
                />
              </div>
              <div className="field">
                <label htmlFor="d-region">Region</label>
                <input
                  id="d-region"
                  placeholder="Tashkent region"
                  value={values.region}
                  onChange={(e) => setValues({ ...values, region: e.target.value })}
                />
              </div>
            </div>
            <div className="tabs">
              {LANG_TABS.map((item) => {
                const done =
                  item.key === 'en' ||
                  Boolean(values[`route_description${suffix(item.key)}` as keyof FormValues])
                return (
                  <button
                    key={item.key}
                    type="button"
                    className={tab === item.key ? 'tab active' : 'tab'}
                    onClick={() => setTab(item.key)}
                  >
                    {item.label}
                    {!done && <span className="tab-dot" title="No translation yet" />}
                  </button>
                )
              })}
            </div>
            <p className="muted small" style={{ margin: '0 0 12px' }}>
              {tab === 'en'
                ? 'English is the base. Anything left blank in another language falls back to this.'
                : 'Leave a field blank and clients in this language see the English text.'}
            </p>

            {tab !== 'en' && (
              <div className="field">
                <label htmlFor="d-name-tr">Name</label>
                <input
                  id="d-name-tr"
                  placeholder={values.name}
                  value={values[`name${suffix(tab)}` as keyof FormValues] as string}
                  onChange={(e) =>
                    setValues({ ...values, [`name${suffix(tab)}`]: e.target.value })
                  }
                />
              </div>
            )}
            <div className="field">
              <label htmlFor="d-summary">One-line summary</label>
              <input
                id="d-summary"
                placeholder="Classic ridge day hike above Tashkent"
                value={values[`summary${suffix(tab)}` as keyof FormValues] as string}
                onChange={(e) =>
                  setValues({ ...values, [`summary${suffix(tab)}`]: e.target.value })
                }
              />
            </div>
            <div className="field">
              <label htmlFor="d-route">Route description</label>
              <textarea
                id="d-route"
                placeholder="What clients see in the bot — the route, distance, climb, hours."
                value={values[`route_description${suffix(tab)}` as keyof FormValues] as string}
                onChange={(e) =>
                  setValues({ ...values, [`route_description${suffix(tab)}`]: e.target.value })
                }
              />
            </div>
            <div className="field">
              <label htmlFor="d-bring">What to bring</label>
              <textarea
                id="d-bring"
                style={{ minHeight: 60 }}
                value={values[`what_to_bring${suffix(tab)}` as keyof FormValues] as string}
                onChange={(e) =>
                  setValues({ ...values, [`what_to_bring${suffix(tab)}`]: e.target.value })
                }
              />
            </div>
            <div className="grid-2">
              <div className="field">
                <label htmlFor="d-difficulty">Difficulty</label>
                <select
                  id="d-difficulty"
                  value={values.difficulty}
                  onChange={(e) =>
                    setValues({ ...values, difficulty: e.target.value as Difficulty })
                  }
                >
                  <option value="easy">Easy</option>
                  <option value="moderate">Moderate</option>
                  <option value="hard">Hard</option>
                </select>
              </div>
              <div className="field">
                <label htmlFor="d-days">Duration (days)</label>
                <input
                  id="d-days"
                  type="number"
                  min={1}
                  max={60}
                  value={values.duration_days}
                  onChange={(e) =>
                    setValues({ ...values, duration_days: Number(e.target.value) })
                  }
                />
              </div>
            </div>
            <div className="grid-2">
              <div className="field">
                <label htmlFor="d-price">Usual price</label>
                <input
                  id="d-price"
                  type="number"
                  min={0}
                  step={1000}
                  value={values.default_price}
                  onChange={(e) => setValues({ ...values, default_price: e.target.value })}
                />
              </div>
              <div className="field">
                <label htmlFor="d-capacity">Usual capacity</label>
                <input
                  id="d-capacity"
                  type="number"
                  min={0}
                  value={values.default_capacity}
                  onChange={(e) => setValues({ ...values, default_capacity: e.target.value })}
                />
              </div>
            </div>
            <div className="field">
              <label htmlFor="d-meeting">Usual meeting point</label>
              <select
                id="d-meeting"
                value={values.meeting_point_id}
                onChange={(e) => setValues({ ...values, meeting_point_id: e.target.value })}
              >
                <option value="">None</option>
                {points.map((point) => (
                  <option key={point.id} value={point.id}>
                    {point.name} — {point.address}
                  </option>
                ))}
              </select>
            </div>
            <div className="field">
              <label htmlFor="d-notes">Internal notes (never shown to clients)</label>
              <textarea
                id="d-notes"
                style={{ minHeight: 50 }}
                value={values.notes}
                onChange={(e) => setValues({ ...values, notes: e.target.value })}
              />
            </div>
            <div className="row">
              <button className="primary" type="submit" disabled={busy}>
                {busy ? 'Saving…' : editing ? 'Save changes' : 'Create destination'}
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
