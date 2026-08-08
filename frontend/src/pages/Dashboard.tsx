import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../lib/api'
import { day, money } from '../lib/format'
import type { Dashboard as DashboardData } from '../lib/types'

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

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Dashboard</h1>
          <p className="muted small" style={{ margin: 0 }}>
            Where your leads come from and what they turn into.
          </p>
        </div>
      </div>

      <div className="kpis">
        <div className="kpi">
          <div className="label">Total leads</div>
          <div className="value">{data.total_leads}</div>
        </div>
        <div className="kpi">
          <div className="label">Leads this week</div>
          <div className="value">{data.leads_this_week}</div>
        </div>
        <div className="kpi">
          <div className="label">Bookings this month</div>
          <div className="value">{data.bookings_this_month}</div>
        </div>
        <div className="kpi">
          <div className="label">Revenue collected</div>
          <div className="value">{money(data.revenue)}</div>
        </div>
        <div className="kpi">
          <div className="label">Conversion rate</div>
          <div className="value">{data.conversion_rate}%</div>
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
                  <th style={{ width: '38%' }}>Leads</th>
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

      <div className="card">
        <h2>Upcoming tours</h2>
        {data.upcoming_tours.length === 0 ? (
          <p className="muted small">Nothing scheduled yet.</p>
        ) : (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Tour</th>
                  <th>Date</th>
                  <th>Status</th>
                  <th>Filled</th>
                </tr>
              </thead>
              <tbody>
                {data.upcoming_tours.map((tour) => (
                  <tr key={tour.id}>
                    <td>
                      <Link to={`/tours/${tour.id}`}>{tour.name}</Link>
                    </td>
                    <td>{day(tour.start_date)}</td>
                    <td>
                      <span className={`badge ${tour.status}`}>{tour.status}</span>
                    </td>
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
    </>
  )
}
