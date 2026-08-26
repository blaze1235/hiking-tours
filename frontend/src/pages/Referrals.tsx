import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../lib/api'
import { money, moment } from '../lib/format'
import type { AppSettings, ReferralReward, ReferrerStat, RewardStatus } from '../lib/types'

const BADGE: Record<RewardStatus, string> = {
  pending: 'deposit',
  earned: 'paid',
  used: 'open',
  void: 'cancelled',
}

const FILTERS: (RewardStatus | 'all')[] = ['all', 'pending', 'earned', 'used', 'void']

export default function Referrals() {
  const [rewards, setRewards] = useState<ReferralReward[]>([])
  const [board, setBoard] = useState<ReferrerStat[]>([])
  const [percent, setPercent] = useState('')
  const [deposit, setDeposit] = useState('')
  const [saved, setSaved] = useState(false)
  const [filter, setFilter] = useState<RewardStatus | 'all'>('all')
  const [error, setError] = useState('')

  const load = useCallback(async () => {
    setError('')
    try {
      const query = filter === 'all' ? '' : `?status=${filter}`
      const [r, b, s] = await Promise.all([
        api.get<ReferralReward[]>(`/api/referrals/rewards${query}`),
        api.get<ReferrerStat[]>('/api/referrals/leaderboard'),
        api.get<AppSettings>('/api/settings'),
      ])
      setRewards(r)
      setBoard(b)
      setPercent(String(Number(s.referral_discount_percent)))
      setDeposit(String(Number(s.deposit_percent)))
    } catch (err) {
      setError((err as Error).message)
    }
  }, [filter])

  useEffect(() => {
    void load()
  }, [load])

  async function saveRate(event: React.FormEvent) {
    event.preventDefault()
    setError('')
    try {
      const updated = await api.put<AppSettings>('/api/settings', {
        referral_discount_percent: percent,
        deposit_percent: deposit,
      })
      setPercent(String(Number(updated.referral_discount_percent)))
      setDeposit(String(Number(updated.deposit_percent)))
      setSaved(true)
      setTimeout(() => setSaved(false), 1500)
    } catch (err) {
      setError((err as Error).message)
    }
  }

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Referrals</h1>
          <p className="muted small" style={{ margin: 0 }}>
            Clients share a link from the bot. The discount is earned only once the friend they
            invited has actually travelled.
          </p>
        </div>
      </div>

      {error && <div className="error">{error}</div>}

      <div className="card">
        <h2>Rates</h2>
        <form onSubmit={saveRate}>
          <div className="row" style={{ marginBottom: 10 }}>
            <label htmlFor="rate" style={{ margin: 0 }}>
              Each successful invite earns
            </label>
            <input
              id="rate"
              type="number"
              min="0"
              max="100"
              step="1"
              style={{ width: 100 }}
              value={percent}
              onChange={(e) => setPercent(e.target.value)}
            />
            <span>% off their next trek</span>
          </div>
          <div className="row" style={{ marginBottom: 10 }}>
            <label htmlFor="deposit" style={{ margin: 0 }}>
              Clients pay
            </label>
            <input
              id="deposit"
              type="number"
              min="1"
              max="100"
              step="1"
              style={{ width: 100 }}
              value={deposit}
              onChange={(e) => setDeposit(e.target.value)}
            />
            <span>% up front to secure a booking, the rest before departure</span>
          </div>
          <div className="row">
            <button className="primary" type="submit">
              Save
            </button>
            {saved && <span className="muted small">Saved ✓</span>}
          </div>
        </form>
        <p className="muted small" style={{ marginBottom: 0 }}>
          A discount change affects new invites only — discounts already promised stay as they
          were. The deposit split applies to new bookings from now on.
        </p>
      </div>

      <div className="card">
        <h2>Top referrers</h2>
        {board.length === 0 ? (
          <p className="muted small">Nobody has invited anyone yet.</p>
        ) : (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Client</th>
                  <th>Invited</th>
                  <th>Travelled</th>
                  <th>Revenue from their invites</th>
                </tr>
              </thead>
              <tbody>
                {board.map((row) => (
                  <tr key={row.client_id}>
                    <td>
                      <Link to={`/clients/${row.client_id}`}>
                        {row.name ?? `Client #${row.client_id}`}
                      </Link>
                    </td>
                    <td>{row.invited}</td>
                    <td>{row.travelled}</td>
                    <td>{money(row.revenue_from_invitees)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <div className="card">
        <div className="page-head" style={{ marginBottom: 12 }}>
          <h2 style={{ margin: 0 }}>Rewards ({rewards.length})</h2>
          <select
            style={{ width: 150 }}
            aria-label="Status"
            value={filter}
            onChange={(e) => setFilter(e.target.value as RewardStatus | 'all')}
          >
            {FILTERS.map((value) => (
              <option key={value} value={value}>
                {value === 'all' ? 'All' : value}
              </option>
            ))}
          </select>
        </div>
        {rewards.length === 0 ? (
          <p className="muted small">No rewards yet.</p>
        ) : (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Referrer</th>
                  <th>Invited</th>
                  <th>Tour</th>
                  <th>Discount</th>
                  <th>Status</th>
                  <th>Created</th>
                </tr>
              </thead>
              <tbody>
                {rewards.map((reward) => (
                  <tr key={reward.id}>
                    <td>
                      <Link to={`/clients/${reward.referrer_id}`}>
                        {reward.referrer_name ?? `#${reward.referrer_id}`}
                      </Link>
                    </td>
                    <td>
                      <Link to={`/clients/${reward.invitee_id}`}>
                        {reward.invitee_name ?? `#${reward.invitee_id}`}
                      </Link>
                    </td>
                    <td className="small">{reward.tour_name ?? '—'}</td>
                    <td>{Number(reward.percent)}%</td>
                    <td>
                      <span className={`badge ${BADGE[reward.status]}`}>{reward.status}</span>
                    </td>
                    <td className="small">{moment(reward.created_at)}</td>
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
