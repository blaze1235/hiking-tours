import { useCallback, useEffect, useState } from 'react'
import ReceiptCard from '../components/ReceiptCard'
import { api } from '../lib/api'
import type { Receipt, ReceiptStatus } from '../lib/types'

const FILTERS: (ReceiptStatus | 'all')[] = ['pending', 'approved', 'rejected', 'all']

export default function Receipts() {
  const [receipts, setReceipts] = useState<Receipt[]>([])
  const [filter, setFilter] = useState<ReceiptStatus | 'all'>('pending')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  const load = useCallback(async () => {
    setError('')
    try {
      const query = filter === 'all' ? '' : `?status=${filter}`
      setReceipts(await api.get<Receipt[]>(`/api/receipts${query}`))
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setLoading(false)
    }
  }, [filter])

  useEffect(() => {
    void load()
  }, [load])

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Payment receipts</h1>
          <p className="muted small" style={{ margin: 0 }}>
            Photos clients sent through the bot. Deciding here or in Telegram does the same thing.
          </p>
        </div>
        <div className="row">
          <label htmlFor="receipt-filter" style={{ margin: 0 }}>
            Show
          </label>
          <select
            id="receipt-filter"
            style={{ width: 150 }}
            value={filter}
            onChange={(e) => setFilter(e.target.value as ReceiptStatus | 'all')}
          >
            {FILTERS.map((value) => (
              <option key={value} value={value}>
                {value === 'all' ? 'All' : value}
              </option>
            ))}
          </select>
        </div>
      </div>

      {error && <div className="error">{error}</div>}

      {loading ? (
        <p className="muted">Loading…</p>
      ) : receipts.length === 0 ? (
        <div className="card">
          <p className="muted small" style={{ margin: 0 }}>
            {filter === 'pending'
              ? 'Nothing waiting for review. ✅'
              : `No ${filter === 'all' ? '' : filter + ' '}receipts yet.`}
          </p>
        </div>
      ) : (
        receipts.map((receipt) => (
          <ReceiptCard key={receipt.id} receipt={receipt} onDecided={load} />
        ))
      )}
    </>
  )
}
