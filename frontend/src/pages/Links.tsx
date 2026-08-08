import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { day, money } from '../lib/format'
import type { TrackingLink } from '../lib/types'

interface Performance {
  source: string
  leads: number
  bookings: number
  conversion: number
  revenue: number
  url: string
}

export default function Links() {
  const [links, setLinks] = useState<TrackingLink[]>([])
  const [performance, setPerformance] = useState<Performance[]>([])
  const [label, setLabel] = useState('')
  const [note, setNote] = useState('')
  const [error, setError] = useState('')
  const [copied, setCopied] = useState<number | null>(null)

  async function load() {
    const [l, p] = await Promise.all([
      api.get<TrackingLink[]>('/api/links'),
      api.get<Performance[]>('/api/links/performance'),
    ])
    setLinks(l)
    setPerformance(p)
  }

  useEffect(() => {
    load().catch((err) => setError((err as Error).message))
  }, [])

  async function create(event: React.FormEvent) {
    event.preventDefault()
    setError('')
    try {
      await api.post('/api/links', { label: label.trim(), note: note.trim() || null })
      setLabel('')
      setNote('')
      await load()
    } catch (err) {
      setError((err as Error).message)
    }
  }

  async function remove(id: number, linkLabel: string) {
    if (!confirm(`Delete the “${linkLabel}” link? Leads already attributed to it are kept.`)) return
    await api.del(`/api/links/${id}`)
    await load()
  }

  async function copy(link: TrackingLink) {
    await navigator.clipboard.writeText(link.url)
    setCopied(link.id)
    setTimeout(() => setCopied(null), 1500)
  }

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Tracking links</h1>
          <p className="muted small" style={{ margin: 0 }}>
            One link per campaign. Whoever taps it is tagged with that label forever.
          </p>
        </div>
      </div>

      {error && <div className="error">{error}</div>}

      <div className="card">
        <h2>New link</h2>
        <form onSubmit={create}>
          <div className="grid-2">
            <div className="field">
              <label htmlFor="label">Label</label>
              <input
                id="label"
                required
                pattern="[A-Za-z0-9_-]+"
                title="Letters, numbers, dash and underscore only"
                placeholder="reel_gulkam_aug"
                value={label}
                onChange={(e) => setLabel(e.target.value)}
              />
            </div>
            <div className="field">
              <label htmlFor="note">Note (optional)</label>
              <input
                id="note"
                placeholder="August canyon reel"
                value={note}
                onChange={(e) => setNote(e.target.value)}
              />
            </div>
          </div>
          <button className="primary" type="submit">
            Generate link
          </button>
        </form>
      </div>

      <div className="card">
        <h2>Your links</h2>
        {links.length === 0 ? (
          <p className="muted small">No tracking links yet.</p>
        ) : (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Label</th>
                  <th>Link</th>
                  <th>Leads</th>
                  <th>Bookings</th>
                  <th>Created</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {links.map((link) => (
                  <tr key={link.id}>
                    <td>
                      <code>{link.label}</code>
                      {link.note && <div className="muted small">{link.note}</div>}
                    </td>
                    <td className="small">{link.url}</td>
                    <td>{link.leads}</td>
                    <td>{link.bookings}</td>
                    <td className="small">{day(link.created_at)}</td>
                    <td>
                      <div className="row">
                        <button className="small" onClick={() => copy(link)}>
                          {copied === link.id ? 'Copied ✓' : 'Copy'}
                        </button>
                        <button className="small danger" onClick={() => remove(link.id, link.label)}>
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

      <div className="card">
        <h2>Source performance</h2>
        <p className="muted small" style={{ marginTop: 0 }}>
          Every source that has produced a lead, including organic ones with no saved link.
        </p>
        {performance.length === 0 ? (
          <p className="muted small">No leads yet.</p>
        ) : (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Source</th>
                  <th>Leads</th>
                  <th>Bookings</th>
                  <th>Conversion</th>
                  <th>Revenue</th>
                </tr>
              </thead>
              <tbody>
                {performance.map((row) => (
                  <tr key={row.source}>
                    <td>
                      <code>{row.source}</code>
                    </td>
                    <td>{row.leads}</td>
                    <td>{row.bookings}</td>
                    <td>{row.conversion}%</td>
                    <td>{money(row.revenue)}</td>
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
