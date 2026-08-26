import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import Modal from '../components/Modal'
import { api } from '../lib/api'
import { day, money } from '../lib/format'
import type { ProfitAndLoss, Tour, Transaction, TransactionType } from '../lib/types'

interface FormValues {
  type: TransactionType
  category: string
  amount: string
  occurred_on: string
  description: string
  tour_id: string
}

const EMPTY: FormValues = {
  type: 'expense',
  category: 'transport',
  amount: '',
  occurred_on: new Date().toISOString().slice(0, 10),
  description: '',
  tour_id: '',
}

function Bar({ value, max, negative }: { value: number; max: number; negative?: boolean }) {
  return (
    <div className="bar-track" style={{ flex: 1 }}>
      <div
        className="bar-fill"
        style={{
          width: `${max ? (Math.abs(value) / max) * 100 : 0}%`,
          background: negative ? 'var(--danger)' : 'var(--accent)',
        }}
      />
    </div>
  )
}

export default function Finance() {
  const [pnl, setPnl] = useState<ProfitAndLoss | null>(null)
  const [entries, setEntries] = useState<Transaction[]>([])
  const [tours, setTours] = useState<Tour[]>([])
  const [categories, setCategories] = useState<{ income: string[]; expense: string[] }>({
    income: [],
    expense: [],
  })
  const [filter, setFilter] = useState<TransactionType | 'all'>('all')
  const [open, setOpen] = useState(false)
  const [values, setValues] = useState<FormValues>(EMPTY)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const load = useCallback(async () => {
    setError('')
    try {
      const query = filter === 'all' ? '' : `?type=${filter}`
      const [p, e] = await Promise.all([
        api.get<ProfitAndLoss>('/api/finance/pnl'),
        api.get<Transaction[]>(`/api/finance/transactions${query}`),
      ])
      setPnl(p)
      setEntries(e)
    } catch (err) {
      setError((err as Error).message)
    }
  }, [filter])

  useEffect(() => {
    void load()
  }, [load])

  useEffect(() => {
    api.get<Tour[]>('/api/tours').then(setTours).catch(() => undefined)
    api
      .get<{ income: string[]; expense: string[] }>('/api/finance/categories')
      .then(setCategories)
      .catch(() => undefined)
  }, [])

  async function submit(event: React.FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      await api.post('/api/finance/transactions', {
        ...values,
        description: values.description || null,
        tour_id: values.tour_id ? Number(values.tour_id) : null,
      })
      setOpen(false)
      setValues(EMPTY)
      await load()
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  async function remove(entry: Transaction) {
    if (!confirm('Delete this entry?')) return
    try {
      await api.del(`/api/finance/transactions/${entry.id}`)
      await load()
    } catch (err) {
      setError((err as Error).message)
    }
  }

  if (error && !pnl) return <div className="error">{error}</div>
  if (!pnl) return <p className="muted">Loading…</p>

  const maxMonth = Math.max(
    1,
    ...pnl.by_month.map((m) => Math.max(Number(m.income), Number(m.expenses))),
  )
  const expenseRows = pnl.by_category.filter((c) => c.type === 'expense')
  const maxExpense = Math.max(1, ...expenseRows.map((c) => Number(c.total)))

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Finance</h1>
          <p className="muted small" style={{ margin: 0 }}>
            Every payment lands here automatically when you approve a receipt. Add costs by hand.
          </p>
        </div>
        <button
          className="primary"
          onClick={() => {
            setValues(EMPTY)
            setOpen(true)
          }}
        >
          + Add entry
        </button>
      </div>

      {error && <div className="error">{error}</div>}

      <div className="kpis">
        <div className="kpi">
          <div className="label">Income</div>
          <div className="value">{money(pnl.income)}</div>
        </div>
        <div className="kpi">
          <div className="label">Expenses</div>
          <div className="value">{money(pnl.expenses)}</div>
        </div>
        <div className="kpi">
          <div className="label">Net profit</div>
          <div className="value" style={{ color: Number(pnl.net) < 0 ? 'var(--danger)' : undefined }}>
            {money(pnl.net)}
          </div>
        </div>
        <div className="kpi">
          <div className="label">Margin</div>
          <div className="value">{pnl.margin}%</div>
        </div>
        <div className="kpi">
          <div className="label">Owed to you</div>
          <div className="value">{money(pnl.outstanding)}</div>
          <div className="muted small">{pnl.outstanding_bookings} unpaid booking(s)</div>
        </div>
      </div>

      <div className="card">
        <h2>Month by month</h2>
        {pnl.by_month.length === 0 ? (
          <p className="muted small">No transactions yet.</p>
        ) : (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Month</th>
                  <th style={{ width: '32%' }}>Income</th>
                  <th style={{ width: '32%' }}>Expenses</th>
                  <th>Net</th>
                </tr>
              </thead>
              <tbody>
                {pnl.by_month.map((m) => (
                  <tr key={m.month}>
                    <td>{m.month}</td>
                    <td>
                      <div className="row" style={{ flexWrap: 'nowrap' }}>
                        <Bar value={Number(m.income)} max={maxMonth} />
                        <span className="small">{money(m.income)}</span>
                      </div>
                    </td>
                    <td>
                      <div className="row" style={{ flexWrap: 'nowrap' }}>
                        <Bar value={Number(m.expenses)} max={maxMonth} negative />
                        <span className="small">{money(m.expenses)}</span>
                      </div>
                    </td>
                    <td style={{ color: Number(m.net) < 0 ? 'var(--danger)' : undefined }}>
                      <strong>{money(m.net)}</strong>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <div className="grid-2">
        <div className="card">
          <h2>Where the money goes</h2>
          {expenseRows.length === 0 ? (
            <p className="muted small">No expenses recorded yet.</p>
          ) : (
            <table>
              <tbody>
                {expenseRows.map((c) => (
                  <tr key={c.category}>
                    <td style={{ width: '30%' }}>{c.category}</td>
                    <td>
                      <div className="row" style={{ flexWrap: 'nowrap' }}>
                        <Bar value={Number(c.total)} max={maxExpense} negative />
                        <span className="small">{money(c.total)}</span>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>

        <div className="card">
          <h2>Profit by tour</h2>
          {pnl.by_tour.length === 0 ? (
            <p className="muted small">No tours yet.</p>
          ) : (
            <div className="table-scroll">
              <table>
                <thead>
                  <tr>
                    <th>Tour</th>
                    <th>In</th>
                    <th>Out</th>
                    <th>Net</th>
                  </tr>
                </thead>
                <tbody>
                  {pnl.by_tour.slice(0, 12).map((t) => (
                    <tr key={t.tour_id}>
                      <td>
                        <Link to={`/tours/${t.tour_id}`}>{t.name}</Link>
                        <div className="muted small">
                          {day(t.start_date)} · {t.booked} booked
                        </div>
                      </td>
                      <td className="small">{money(t.income)}</td>
                      <td className="small">{money(t.expenses)}</td>
                      <td style={{ color: Number(t.net) < 0 ? 'var(--danger)' : undefined }}>
                        <strong>{money(t.net)}</strong>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>

      <div className="card">
        <div className="page-head" style={{ marginBottom: 12 }}>
          <h2 style={{ margin: 0 }}>Transactions ({entries.length})</h2>
          <select
            style={{ width: 150 }}
            aria-label="Type"
            value={filter}
            onChange={(e) => setFilter(e.target.value as TransactionType | 'all')}
          >
            <option value="all">All</option>
            <option value="income">Income</option>
            <option value="expense">Expenses</option>
          </select>
        </div>
        {entries.length === 0 ? (
          <p className="muted small">Nothing logged yet.</p>
        ) : (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Category</th>
                  <th>Description</th>
                  <th>Tour</th>
                  <th>Amount</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {entries.map((entry) => (
                  <tr key={entry.id}>
                    <td className="small">{day(entry.occurred_on)}</td>
                    <td>
                      <span className={`badge ${entry.type === 'income' ? 'paid' : 'cancelled'}`}>
                        {entry.category}
                      </span>
                    </td>
                    <td className="small">
                      {entry.description ?? '—'}
                      {entry.client_name && (
                        <div className="muted small">{entry.client_name}</div>
                      )}
                    </td>
                    <td className="small">
                      {entry.tour_id ? (
                        <Link to={`/tours/${entry.tour_id}`}>{entry.tour_name}</Link>
                      ) : (
                        '—'
                      )}
                    </td>
                    <td style={{ color: entry.type === 'expense' ? 'var(--danger)' : undefined }}>
                      {entry.type === 'expense' ? '−' : '+'}
                      {money(entry.amount, entry.currency)}
                    </td>
                    <td>
                      {entry.receipt_id ? (
                        <span className="muted small" title="Created from an approved receipt">
                          auto
                        </span>
                      ) : (
                        <button className="small danger" onClick={() => remove(entry)}>
                          Delete
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {open && (
        <Modal title="New transaction" onClose={() => setOpen(false)}>
          {error && <div className="error">{error}</div>}
          <form onSubmit={submit}>
            <div className="grid-2">
              <div className="field">
                <label htmlFor="tx-type">Type</label>
                <select
                  id="tx-type"
                  value={values.type}
                  onChange={(e) => {
                    const type = e.target.value as TransactionType
                    setValues({
                      ...values,
                      type,
                      category: type === 'expense' ? 'transport' : 'other',
                    })
                  }}
                >
                  <option value="expense">Expense</option>
                  <option value="income">Income</option>
                </select>
              </div>
              <div className="field">
                <label htmlFor="tx-category">Category</label>
                <select
                  id="tx-category"
                  value={values.category}
                  onChange={(e) => setValues({ ...values, category: e.target.value })}
                >
                  {(values.type === 'expense' ? categories.expense : categories.income).map(
                    (c) => (
                      <option key={c} value={c}>
                        {c}
                      </option>
                    ),
                  )}
                </select>
              </div>
            </div>
            <div className="grid-2">
              <div className="field">
                <label htmlFor="tx-amount">Amount</label>
                <input
                  id="tx-amount"
                  type="number"
                  min="1"
                  step="1000"
                  required
                  value={values.amount}
                  onChange={(e) => setValues({ ...values, amount: e.target.value })}
                />
              </div>
              <div className="field">
                <label htmlFor="tx-date">Date</label>
                <input
                  id="tx-date"
                  type="date"
                  required
                  value={values.occurred_on}
                  onChange={(e) => setValues({ ...values, occurred_on: e.target.value })}
                />
              </div>
            </div>
            <div className="field">
              <label htmlFor="tx-tour">Tour (optional)</label>
              <select
                id="tx-tour"
                value={values.tour_id}
                onChange={(e) => setValues({ ...values, tour_id: e.target.value })}
              >
                <option value="">Not tied to a tour</option>
                {tours.map((tour) => (
                  <option key={tour.id} value={tour.id}>
                    {tour.name} — {day(tour.start_date)}
                  </option>
                ))}
              </select>
            </div>
            <div className="field">
              <label htmlFor="tx-description">Description</label>
              <input
                id="tx-description"
                placeholder="Minibus hire, guide fee, permits…"
                value={values.description}
                onChange={(e) => setValues({ ...values, description: e.target.value })}
              />
            </div>
            <div className="row">
              <button className="primary" type="submit" disabled={busy}>
                {busy ? 'Saving…' : 'Add entry'}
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
