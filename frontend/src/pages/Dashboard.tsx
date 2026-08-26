import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../lib/api'
import { day, money } from '../lib/format'
import type { Dashboard as DashboardData } from '../lib/types'

function Delta({ value }: { value: number }) {
  if (value === 0) return <span className="muted small">no change</span>
  const up = value > 0
  return (
    <span className="small" style={{ color: up ? 'var(--accent)' : 'var(--danger)' }}>
      {up ? '▲' : '▼'} {Math.abs(value)}% vs last month
    </span>
  )
}

export default function Dashboard() {
  const [data, setData] = useState<DashboardData | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    api
      .get<DashboardData>('/api/dashboard')
      .then(setData)
      .catch((err) => setError((err as Error).message))
  }, [])

  if (error) return <div className="error">{error}</div>
  if (!data) return <p className="muted">Loading…</p>

  const maxLeads = Math.max(1, ...data.leads_by_source.map((s) => s.leads))
  const maxMonth = Math.max(1, ...data.by_month.map((m) => Number(m.income)))

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Dashboard</h1>
          <p className="muted small" style={{ margin: 0 }}>
            {new Date().toLocaleDateString('en-GB', { month: 'long', year: 'numeric' })} at a glance.
          </p>
        </div>
      </div>

      {data.actions.length > 0 && (
        <div className="card" style={{ borderColor: 'var(--warn)' }}>
          <h2>Needs you</h2>
          <ul className="todo">
            {data.actions.map((action) => (
              <li key={action.kind}>
                <a href={action.href}>
                  <strong>{action.count}</strong> {action.label}
                </a>
              </li>
            ))}
          </ul>
        </div>
      )}

      <div className="kpis">
        <div className="kpi">
          <div className="label">Revenue this month</div>
          <div className="value">{money(data.revenue_this_month)}</div>
          <Delta value={data.revenue_change} />
        </div>
        <div className="kpi">
          <div className="label">Net this month</div>
          <div
            className="value"
            style={{ color: Number(data.net_this_month) < 0 ? 'var(--danger)' : undefined }}
          >
            {money(data.net_this_month)}
          </div>
          <span className="muted small">after {money(data.expenses_this_month)} costs</span>
        </div>
        <div className="kpi">
          <div className="label">Owed to you</div>
          <div className="value">{money(data.outstanding)}</div>
          <span className="muted small">{data.outstanding_bookings} unpaid booking(s)</span>
        </div>
        <div className="kpi">
          <div className="label">Bookings this month</div>
          <div className="value">{data.bookings_this_month}</div>
          <span className="muted small">{data.leads_this_week} new leads this week</span>
        </div>
        <div className="kpi">
          <div className="label">Conversion</div>
          <div className="value">{data.conversion_rate}%</div>
          <span className="muted small">{data.total_leads} leads all time</span>
        </div>
        <div className="kpi">
          <div className="label">Repeat rate</div>
          <div className="value">{data.repeat_rate}%</div>
          <span className="muted small">of clients who booked</span>
        </div>
      </div>

      <div className="grid-2">
        <div className="card">
          <h2>Revenue trend</h2>
          {data.by_month.length === 0 ? (
            <p className="muted small">
              No transactions yet. Revenue appears here as you approve receipts.
            </p>
          ) : (
            <table>
              <tbody>
                {data.by_month.map((m) => (
                  <tr key={m.month}>
                    <td style={{ width: 70 }} className="small">
                      {m.month}
                    </td>
                    <td>
                      <div className="row" style={{ flexWrap: 'nowrap' }}>
                        <div className="bar-track" style={{ flex: 1 }}>
                          <div
                            className="bar-fill"
                            style={{ width: `${(Number(m.income) / maxMonth) * 100}%` }}
                          />
                        </div>
                        <span className="small" style={{ minWidth: 90, textAlign: 'right' }}>
                          {money(m.income)}
                        </span>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          <p className="muted small" style={{ marginBottom: 0 }}>
            <Link to="/finance">Full P&amp;L →</Link>
          </p>
        </div>

        <div className="card">
          <h2>Upcoming tours</h2>
          {data.upcoming_tours.length === 0 ? (
            <p className="muted small">Nothing scheduled.</p>
          ) : (
            <div className="table-scroll">
              <table>
                <thead>
                  <tr>
                    <th>Tour</th>
                    <th>Date</th>
                    <th>Filled</th>
                  </tr>
                </thead>
                <tbody>
                  {data.upcoming_tours.map((tour) => (
                    <tr key={tour.id}>
                      <td>
                        <Link to={`/tours/${tour.id}`}>{tour.name}</Link>
                        {tour.status === 'draft' && (
                          <span className="badge cancelled" style={{ marginLeft: 6 }}>
                            draft
                          </span>
                        )}
                      </td>
                      <td className="small">{day(tour.start_date)}</td>
                      <td>
                        <div className="row" style={{ flexWrap: 'nowrap' }}>
                          <div className="progress">
                            <div
                              style={{
                                width: `${tour.capacity ? (tour.booked / tour.capacity) * 100 : 0}%`,
                              }}
                            />
                          </div>
                          <span className="small">
                            {tour.booked}/{tour.capacity}
                          </span>
                        </div>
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
        <h2>Leads by source</h2>
        {data.leads_by_source.length === 0 ? (
          <p className="muted small">
            No leads yet. Create a tracking link and put it in your Instagram bio.
          </p>
        ) : (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Source</th>
                  <th style={{ width: '34%' }}>Leads</th>
                  <th>Bookings</th>
                  <th>Conversion</th>
                  <th>Revenue</th>
                </tr>
              </thead>
              <tbody>
                {data.leads_by_source.map((stat) => (
                  <tr key={stat.source}>
                    <td>
                      <code>{stat.source}</code>
                    </td>
                    <td>
                      <div className="row" style={{ flexWrap: 'nowrap' }}>
                        <div className="bar-track" style={{ flex: 1 }}>
                          <div
                            className="bar-fill"
                            style={{ width: `${(stat.leads / maxLeads) * 100}%` }}
                          />
                        </div>
                        <strong style={{ minWidth: 28, textAlign: 'right' }}>{stat.leads}</strong>
                      </div>
                    </td>
                    <td>{stat.bookings}</td>
                    <td>{stat.conversion}%</td>
                    <td>{money(stat.revenue)}</td>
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
