import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import type { MaintenanceCounts, MaintenanceScope } from '../lib/types'

const LABEL: Record<string, string> = {
  transactions: 'ledger entries',
  receipts: 'payment receipts',
  bookings: 'bookings',
  clients: 'clients',
  tours: 'tours',
  referral_rewards: 'referral rewards',
  broadcasts: 'broadcasts',
  tracking_links: 'tracking links',
  tour_images: 'tour photos',
  interactions: 'timeline entries',
}

/**
 * Owner-only. Clearing test data before going live is a real need, but it is
 * irreversible — so it takes an explicit tick per scope and the typed phrase.
 */
export default function DangerZone() {
  const [scopes, setScopes] = useState<MaintenanceScope[]>([])
  const [counts, setCounts] = useState<MaintenanceCounts>({})
  const [chosen, setChosen] = useState<string[]>([])
  const [phrase, setPhrase] = useState('')
  const [confirmWord, setConfirmWord] = useState('DELETE')
  const [error, setError] = useState('')
  const [done, setDone] = useState('')
  const [busy, setBusy] = useState(false)

  async function load() {
    const info = await api.get<{ confirm_phrase: string; scopes: MaintenanceScope[] }>(
      '/api/maintenance/scopes',
    )
    setScopes(info.scopes)
    setConfirmWord(info.confirm_phrase)
    setCounts(await api.get<MaintenanceCounts>('/api/maintenance/counts'))
  }

  useEffect(() => {
    load().catch(() => undefined)
  }, [])

  function toggle(key: string) {
    setDone('')
    setChosen((current) =>
      current.includes(key) ? current.filter((k) => k !== key) : [...current, key],
    )
  }

  async function reset(event: React.FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError('')
    setDone('')
    try {
      const result = await api.post<{ deleted: Record<string, number> }>(
        '/api/maintenance/reset',
        { scopes: chosen, confirm: phrase },
      )
      const removed = Object.entries(result.deleted)
      setDone(
        removed.length === 0
          ? 'Nothing to delete — those tables were already empty.'
          : `Deleted ${removed.map(([t, n]) => `${n} ${LABEL[t] ?? t}`).join(', ')}.`,
      )
      setChosen([])
      setPhrase('')
      await load()
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  const total = Object.values(counts).reduce((sum, n) => sum + n, 0)

  return (
    <div className="card danger-zone">
      <h2>Danger zone</h2>
      <p className="muted small" style={{ marginTop: 0 }}>
        Clear out test data so you can start for real. This cannot be undone — your logins,
        destinations, meeting points and settings are always kept.
      </p>

      {error && <div className="error">{error}</div>}
      {done && <div className="notice">{done}</div>}

      <p className="small">
        <strong>Currently stored:</strong>{' '}
        {total === 0
          ? 'nothing to clear'
          : Object.entries(counts)
              .filter(([, n]) => n > 0)
              .map(([table, n]) => `${n} ${LABEL[table] ?? table}`)
              .join(' · ')}
      </p>

      <form onSubmit={reset}>
        <div className="scope-list">
          {scopes.map((scope) => (
            <label key={scope.key}>
              <input
                type="checkbox"
                checked={chosen.includes(scope.key)}
                onChange={() => toggle(scope.key)}
              />
              <span>
                <strong>{scope.key.replace('_', ' ')}</strong> — {scope.clears}
              </span>
            </label>
          ))}
        </div>

        <div className="row">
          <label htmlFor="confirm" style={{ margin: 0 }}>
            Type <code>{confirmWord}</code> to confirm
          </label>
          <input
            id="confirm"
            style={{ width: 140 }}
            autoComplete="off"
            value={phrase}
            onChange={(e) => setPhrase(e.target.value)}
          />
          <button
            className="danger"
            type="submit"
            disabled={busy || chosen.length === 0 || phrase !== confirmWord}
          >
            {busy ? 'Deleting…' : `Delete ${chosen.length} selected`}
          </button>
        </div>
      </form>
    </div>
  )
}
