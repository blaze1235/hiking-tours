import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { SEGMENT_LABEL, moment } from '../lib/format'
import type { BroadcastLog, BroadcastPreview, BroadcastResult, Segment, Tour } from '../lib/types'

const SEGMENTS: Segment[] = ['all', 'past_clients', 'never_booked', 'tour_attendees']

export default function Broadcast() {
  const [segment, setSegment] = useState<Segment>('all')
  const [tourId, setTourId] = useState<number | ''>('')
  const [message, setMessage] = useState('')
  const [withButton, setWithButton] = useState(false)
  const [tours, setTours] = useState<Tour[]>([])
  const [logs, setLogs] = useState<BroadcastLog[]>([])
  const [preview, setPreview] = useState<BroadcastPreview | null>(null)
  const [result, setResult] = useState<BroadcastResult | null>(null)
  const [error, setError] = useState('')
  const [sending, setSending] = useState(false)

  async function refreshLogs() {
    setLogs(await api.get<BroadcastLog[]>('/api/broadcasts'))
  }

  useEffect(() => {
    api.get<Tour[]>('/api/tours').then(setTours).catch(() => undefined)
    refreshLogs().catch(() => undefined)
  }, [])

  const body = () => ({
    segment,
    message,
    tour_id: tourId === '' ? null : Number(tourId),
    include_register_button: withButton && tourId !== '',
  })

  async function loadPreview() {
    setError('')
    setResult(null)
    try {
      setPreview(await api.post<BroadcastPreview>('/api/broadcasts/preview', body()))
    } catch (err) {
      setError((err as Error).message)
      setPreview(null)
    }
  }

  async function send() {
    setSending(true)
    setError('')
    try {
      setResult(await api.post<BroadcastResult>('/api/broadcasts', body()))
      setPreview(null)
      setMessage('')
      await refreshLogs()
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setSending(false)
    }
  }

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Broadcast</h1>
          <p className="muted small" style={{ margin: 0 }}>
            Announce a tour or fill open spots. Nothing sends until you confirm.
          </p>
        </div>
      </div>

      {error && <div className="error">{error}</div>}
      {result && (
        <div className="notice">
          Sent to {result.delivered} of {result.recipients} clients
          {result.failed > 0 && ` — ${result.failed} unreachable.`}
        </div>
      )}

      <div className="card">
        <div className="grid-2">
          <div className="field">
            <label htmlFor="segment">Segment</label>
            <select
              id="segment"
              value={segment}
              onChange={(e) => {
                setSegment(e.target.value as Segment)
                setPreview(null)
              }}
            >
              {SEGMENTS.map((value) => (
                <option key={value} value={value}>
                  {SEGMENT_LABEL[value]}
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor="tour">
              Tour {segment === 'tour_attendees' ? '(required)' : '(optional — for the button)'}
            </label>
            <select
              id="tour"
              value={tourId}
              onChange={(e) => {
                setTourId(e.target.value === '' ? '' : Number(e.target.value))
                setPreview(null)
              }}
            >
              <option value="">None</option>
              {tours.map((tour) => (
                <option key={tour.id} value={tour.id}>
                  {tour.name}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="field">
          <label htmlFor="message">Message</label>
          <textarea
            id="message"
            value={message}
            placeholder="Two spots just opened up on the Chimgan hike this Saturday…"
            onChange={(e) => {
              setMessage(e.target.value)
              setPreview(null)
            }}
          />
          <p className="muted small" style={{ margin: '4px 0 0' }}>
            Basic HTML is supported: &lt;b&gt;, &lt;i&gt;, &lt;a href&gt;, &lt;code&gt;.
          </p>
        </div>

        {tourId !== '' && (
          <div className="field">
            <label className="row" style={{ marginBottom: 0 }}>
              <input
                type="checkbox"
                style={{ width: 'auto' }}
                checked={withButton}
                onChange={(e) => setWithButton(e.target.checked)}
              />
              <span>Attach a “See details &amp; register” button for this tour</span>
            </label>
          </div>
        )}

        {preview && (
          <div className="field">
            <label>Preview → {preview.recipients} recipients</label>
            <div className="preview">{preview.message.replace(/<[^>]+>/g, '')}</div>
          </div>
        )}

        <div className="row">
          <button onClick={loadPreview} disabled={!message.trim()}>
            Preview
          </button>
          <button className="primary" onClick={send} disabled={!preview || sending}>
            {sending ? 'Sending…' : `Send to ${preview?.recipients ?? 0} clients`}
          </button>
        </div>
      </div>

      <div className="card">
        <h2>Broadcast history</h2>
        {logs.length === 0 ? (
          <p className="muted small">Nothing sent yet.</p>
        ) : (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>When</th>
                  <th>Segment</th>
                  <th>Message</th>
                  <th>Delivered</th>
                </tr>
              </thead>
              <tbody>
                {logs.map((log) => (
                  <tr key={log.id}>
                    <td className="small">{moment(log.created_at)}</td>
                    <td className="small">{SEGMENT_LABEL[log.segment]}</td>
                    <td className="small">{log.message.replace(/<[^>]+>/g, '').slice(0, 90)}…</td>
                    <td className="small">
                      {log.delivered}/{log.recipients}
                      {log.failed > 0 && <span className="muted"> ({log.failed} failed)</span>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </>
  )
}
