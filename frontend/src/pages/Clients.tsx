import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../lib/api'
import { LANGUAGE_LABEL, day, moment } from '../lib/format'
import type { Client, ClientStatus } from '../lib/types'

const STATUSES: (ClientStatus | 'all')[] = ['all', 'new', 'contacted', 'booked', 'repeat', 'lost']

export default function Clients() {
  const [clients, setClients] = useState<Client[]>([])
  const [sources, setSources] = useState<string[]>([])
  const [q, setQ] = useState('')
  const [status, setStatus] = useState<ClientStatus | 'all'>('all')
  const [source, setSource] = useState('all')
  const [dateFrom, setDateFrom] = useState('')
  const [dateTo, setDateTo] = useState('')
  // Deep-linked from the dashboard's "blocked the bot" action.
  const [blockedOnly, setBlockedOnly] = useState(
    () => new URLSearchParams(window.location.hash.split('?')[1] ?? '').get('blocked') === '1',
  )
  const [error, setError] = useState('')

  useEffect(() => {
    api.get<string[]>('/api/clients/sources').then(setSources).catch(() => undefined)
  }, [])

  const load = useCallback(async () => {
    const params = new URLSearchParams()
    if (q.trim()) params.set('q', q.trim())
    if (status !== 'all') params.set('status', status)
    if (source !== 'all') params.set('source', source)
    if (dateFrom) params.set('date_from', dateFrom)
    if (dateTo) params.set('date_to', dateTo)
    if (blockedOnly) params.set('blocked', 'true')
    try {
      setClients(await api.get<Client[]>(`/api/clients?${params.toString()}`))
    } catch (err) {
      setError((err as Error).message)
    }
  }, [q, status, source, dateFrom, dateTo, blockedOnly])

  useEffect(() => {
    const timer = setTimeout(() => void load(), 250)
    return () => clearTimeout(timer)
  }, [load])

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Clients</h1>
          <p className="muted small" style={{ margin: 0 }}>
            {clients.length} shown
          </p>
        </div>
      </div>

      {error && <div className="error">{error}</div>}

      <div className="card">
        <div className="row" style={{ marginBottom: 12 }}>
          <input
            style={{ flex: 1, minWidth: 200 }}
            placeholder="Search name, phone or @username"
            value={q}
            onChange={(e) => setQ(e.target.value)}
          />
          <select
            style={{ width: 140 }}
            aria-label="Status"
            value={status}
            onChange={(e) => setStatus(e.target.value as ClientStatus | 'all')}
          >
            {STATUSES.map((value) => (
              <option key={value} value={value}>
                {value === 'all' ? 'All statuses' : value}
              </option>
            ))}
          </select>
          <select
            style={{ width: 170 }}
            aria-label="Source"
            value={source}
            onChange={(e) => setSource(e.target.value)}
          >
            <option value="all">All sources</option>
            {sources.map((value) => (
              <option key={value} value={value}>
                {value}
              </option>
            ))}
          </select>
          <input
            type="date"
            style={{ width: 150 }}
            aria-label="First contact from"
            value={dateFrom}
            onChange={(e) => setDateFrom(e.target.value)}
          />
          <input
            type="date"
            style={{ width: 150 }}
            aria-label="First contact to"
            value={dateTo}
            onChange={(e) => setDateTo(e.target.value)}
          />
          <label className="row" style={{ margin: 0, gap: 6 }}>
            <input
              type="checkbox"
              style={{ width: 'auto' }}
              checked={blockedOnly}
              onChange={(e) => setBlockedOnly(e.target.checked)}
            />
            <span>Blocked the bot</span>
          </label>
        </div>

        {clients.length === 0 ? (
          <p className="muted small">No clients match these filters.</p>
        ) : (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Phone</th>
                  <th>Source</th>
                  <th>Lang</th>
                  <th>Reachable</th>
                  <th>Status</th>
                  <th>Bookings</th>
                  <th>First contact</th>
                  <th>Last activity</th>
                </tr>
              </thead>
              <tbody>
                {clients.map((client) => (
                  <tr key={client.id}>
                    <td>
                      <Link to={`/clients/${client.id}`}>
                        {client.full_name ?? `#${client.id}`}
                      </Link>
                      {client.username && <div className="muted small">@{client.username}</div>}
                    </td>
                    <td>{client.phone ?? '—'}</td>
                    <td>
                      <code>{client.source ?? 'unknown'}</code>
                    </td>
                    <td className="small">{LANGUAGE_LABEL[client.language] ?? client.language}</td>
                    <td>
                      {client.bot_blocked ? (
                        <span
                          className="badge cancelled"
                          title={
                            client.bot_blocked_at
                              ? `Blocked us on ${moment(client.bot_blocked_at)}`
                              : 'Blocked the bot'
                          }
                        >
                          blocked
                        </span>
                      ) : (
                        <span className="muted small">yes</span>
                      )}
                    </td>
                    <td>
                      <span className={`badge ${client.status}`}>{client.status}</span>
                    </td>
                    <td>{client.bookings_count}</td>
                    <td className="small">{day(client.first_contact_at)}</td>
                    <td className="small">{moment(client.last_activity_at)}</td>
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
