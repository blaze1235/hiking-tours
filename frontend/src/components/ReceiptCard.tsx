import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../lib/api'
import { money, moment } from '../lib/format'
import type { Receipt } from '../lib/types'
import AuthImage from './AuthImage'
import Modal from './Modal'

interface Props {
  receipt: Receipt
  onDecided: () => void
}

/**
 * The same receipt the bot showed the owner in Telegram. Deciding here calls
 * the same endpoint the Telegram buttons call, so the two never disagree.
 */
export default function ReceiptCard({ receipt, onDecided }: Props) {
  const [busy, setBusy] = useState('')
  const [error, setError] = useState('')
  const [zoom, setZoom] = useState(false)
  const pending = receipt.status === 'pending'

  async function decide(status: 'approved' | 'rejected', amount?: string) {
    setBusy(status)
    setError('')
    try {
      await api.post(`/api/receipts/${receipt.id}/decision`, { status, amount: amount ?? null })
      onDecided()
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy('')
    }
  }

  const half = String(Math.round(Number(receipt.tour_price) / 2))

  return (
    <div className="card">
      {error && <div className="error">{error}</div>}
      <div className="receipt">
        <AuthImage
          src={receipt.photo_url}
          alt={`Receipt from ${receipt.client_name ?? 'client'}`}
          className="receipt-thumb"
          onClick={() => setZoom(true)}
        />
        <div style={{ flex: 1, minWidth: 220 }}>
          <div className="page-head" style={{ marginBottom: 6 }}>
            <div>
              <strong>
                <Link to={`/clients/${receipt.client_id}`}>
                  {receipt.client_name ?? `Client #${receipt.client_id}`}
                </Link>
              </strong>
              <div className="muted small">{receipt.client_phone ?? 'no phone'}</div>
            </div>
            <span className={`badge ${receipt.status === 'approved' ? 'paid' : receipt.status === 'rejected' ? 'cancelled' : 'deposit'}`}>
              {receipt.status}
            </span>
          </div>

          <p className="small" style={{ margin: '0 0 4px' }}>
            <Link to={`/tours/${receipt.tour_id}`}>{receipt.tour_name}</Link> ·{' '}
            {money(receipt.tour_price, receipt.currency)}
          </p>
          <p className="muted small" style={{ margin: '0 0 4px' }}>
            Sent {moment(receipt.created_at)} · booking is{' '}
            <strong>{receipt.payment_status}</strong>
            {Number(receipt.amount_paid) > 0 &&
              ` · ${money(receipt.amount_paid, receipt.currency)} recorded`}
          </p>
          {receipt.caption && <p className="small">💬 {receipt.caption}</p>}
          {!pending && receipt.reviewed_by && (
            <p className="muted small" style={{ margin: 0 }}>
              {receipt.status} by {receipt.reviewed_by}
              {receipt.reviewed_at && ` · ${moment(receipt.reviewed_at)}`}
            </p>
          )}

          {pending && (
            <div className="row" style={{ marginTop: 10 }}>
              <button
                className="primary"
                disabled={!!busy}
                onClick={() => decide('approved', receipt.tour_price)}
              >
                {busy === 'approved' ? 'Saving…' : '✅ Paid in full'}
              </button>
              <button disabled={!!busy} onClick={() => decide('approved', half)}>
                🟡 Deposit ({money(half, receipt.currency)})
              </button>
              <button className="danger" disabled={!!busy} onClick={() => decide('rejected')}>
                ❌ Reject
              </button>
            </div>
          )}
        </div>
      </div>

      {zoom && (
        <Modal title="Payment receipt" onClose={() => setZoom(false)} wide>
          <AuthImage
            src={receipt.photo_url}
            alt="Payment receipt, full size"
            style={{ width: '100%', height: 'auto', borderRadius: 8 }}
          />
        </Modal>
      )}
    </div>
  )
}
