import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { SEGMENT_LABEL, moment } from '../lib/format'
import type { BroadcastLog, BroadcastPreview, BroadcastResult, Segment, Tour } from '../lib/types'

const SEGMENTS: Segment[] = ['all', 'past_clients', 'never_booked', 'tour_attendees']

type Lang = 'en' | 'ru' | 'uz'

const LANG_TABS: { key: Lang; label: string }[] = [
  { key: 'uz', label: '🇺🇿 O‘zbekcha' },
  { key: 'ru', label: '🇷🇺 Русский' },
  { key: 'en', label: '🇬🇧 English' },
]

export default function Broadcast() {
  const [segment, setSegment] = useState<Segment>('all')
  const [tourId, setTourId] = useState<number | ''>('')
  const [drafts, setDrafts] = useState<Record<Lang, string>>({ en: '', ru: '', uz: '' })
  const [tab, setTab] = useState<Lang>('uz')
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
    message: drafts.en || null,
    message_ru: drafts.ru || null,
    message_uz: drafts.uz || null,
    tour_id: tourId === '' ? null : Number(tourId),
    include_register_button: withButton && tourId !== '',
  })

  const written = (Object.keys(drafts) as Lang[]).filter((l) => drafts[l].trim())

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
      setDrafts({ en: '', ru: '', uz: '' })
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
          {result.blocked > 0 && ` — ${result.blocked} have blocked the bot`}
          {result.failed > result.blocked &&
            ` — ${result.failed - result.blocked} other failure(s)`}
          .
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
          <label>Message</label>
          <div className="tabs">
            {LANG_TABS.map((item) => {
              const readers = preview?.by_language?.[item.key] ?? 0
              return (
                <button
                  key={item.key}
                  type="button"
                  className={tab === item.key ? 'tab active' : 'tab'}
                  onClick={() => setTab(item.key)}
                >
                  {item.label}
                  {readers > 0 && <span className="muted small"> · {readers}</span>}
                  {!drafts[item.key].trim() && (
                    <span className="tab-dot" title="Nothing written in this language" />
                  )}
                </button>
              )
            })}
          </div>
          <textarea
            id="message"
            value={drafts[tab]}
            placeholder={
              tab === 'uz'
                ? 'Shanba kuni Chimyonga ikkita joy bo‘shadi…'
                : tab === 'ru'
                  ? 'В субботу освободились два места на Чимган…'
                  : 'Two spots just opened up on the Chimgan hike this Saturday…'
            }
            onChange={(e) => {
              setDrafts({ ...drafts, [tab]: e.target.value })
              setPreview(null)
            }}
          />
          <p className="muted small" style={{ margin: '4px 0 0' }}>
            Each client gets their own language. Leave one blank and those readers get
            whichever language you did write. Basic HTML works: &lt;b&gt;, &lt;i&gt;,
            &lt;a href&gt;, &lt;code&gt;.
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
            <label>
              Preview → {preview.recipients} recipients
              {preview.blocked > 0 && (
                <span className="muted"> · {preview.blocked} blocked the bot</span>
              )}
            </label>
            {LANG_TABS.map((item) => {
              const readers = preview.by_language?.[item.key] ?? 0
              if (readers === 0) return null
              const text = preview.variants?.[item.key] ?? preview.message
              return (
                <div key={item.key} style={{ marginBottom: 8 }}>
                  <div className="muted small">
                    {item.label} · {readers} recipient{readers === 1 ? '' : 's'}
                    {!drafts[item.key].trim() && ' (falling back)'}
                  </div>
                  <div className="preview">{text.replace(/<[^>]+>/g, '')}</div>
                </div>
              )
            })}
          </div>
        )}

        <div className="row">
          <button onClick={loadPreview} disabled={written.length === 0}>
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
                  <th>Languages</th>
                  <th>Delivered</th>
                </tr>
              </thead>
              <tbody>
                {logs.map((log) => (
                  <tr key={log.id}>
                    <td className="small">{moment(log.created_at)}</td>
                    <td className="small">{SEGMENT_LABEL[log.segment]}</td>
                    <td className="small">{log.message.replace(/<[^>]+>/g, '').slice(0, 70)}…</td>
                    <td className="small">
                      {['en', log.message_ru ? 'ru' : '', log.message_uz ? 'uz' : '']
                        .filter(Boolean)
                        .join(' · ')}
                    </td>
                    <td className="small">
                      {log.delivered}/{log.recipients}
                      {log.blocked > 0 && (
                        <div className="muted small">{log.blocked} blocked</div>
                      )}
                      {log.failed > log.blocked && (
                        <div className="muted small">
                          {log.failed - log.blocked} other failure(s)
                        </div>
                      )}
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
