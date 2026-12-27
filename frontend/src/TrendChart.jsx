import { useEffect, useState } from 'react'
import {
  Area, AreaChart, Bar, BarChart, Brush, CartesianGrid,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import StatTiles from './StatTiles.jsx'

const money = new Intl.NumberFormat('en-GB', { style: 'currency', currency: 'GBP' })
const shortMoney = new Intl.NumberFormat('en-GB', {
  style: 'currency', currency: 'GBP', notation: 'compact',
})
const number = new Intl.NumberFormat('en-GB')
const PERIOD_NAMES = { daily: 'day', weekly: 'week', monthly: 'month' }

function TrendChart({ query }) {
  const [period, setPeriod] = useState('monthly')
  const [result, setResult] = useState({ url: null, data: [], error: '' })

  const url = `/api/v1/analytics/revenue-trend?period=${period}&${query}`
  const loading = result.url !== url

  useEffect(() => {
    const controller = new AbortController()

    fetch(url, { signal: controller.signal })
      .then((response) => {
        if (!response.ok) throw new Error('Request failed')
        return response.json()
      })
      .then((body) => setResult({ url, data: body.data, error: '' }))
      .catch((problem) => {
        if (problem.name === 'AbortError') return
        setResult({ url, data: [], error: 'Could not load the trend.' })
      })

    return () => controller.abort()
  }, [url])

  const { data, error } = result
  const best = data.reduce(
    (top, point) => (!top || point.total_revenue > top.total_revenue ? point : top),
    null,
  )
  const worst = data.reduce(
    (low, point) => (!low || point.total_revenue < low.total_revenue ? point : low),
    null,
  )
  const average = data.reduce((sum, point) => sum + point.total_revenue, 0) / data.length
  // The dataset stops on 9 December 2011, so that period is incomplete.
  const lastLabel = data.at(-1)?.period_label
  const endsPartway =
    (period === 'monthly' && lastLabel === '2011-12') ||
    (period === 'weekly' && lastLabel === '2011-12-05')

  return (
    <section className="chart-section">
      <h2>Sales trends</h2>

      <label>
        Group by{' '}
        <select value={period} onChange={(event) => setPeriod(event.target.value)}>
          <option value="daily">Day</option>
          <option value="weekly">Week</option>
          <option value="monthly">Month</option>
        </select>
      </label>

      {loading && <p>Loading…</p>}
      {!loading && error && <p role="alert">{error}</p>}
      {!loading && !error && data.length === 0 && <p>No sales in this date range.</p>}

      {!loading && data.length > 0 && (
        <>
          <StatTiles tiles={[
            { icon: '🏆', color: '#7c3aed', label: `Best ${PERIOD_NAMES[period]}`,
              value: money.format(best.total_revenue), note: best.period_label },
            { icon: '📉', color: '#ea580c', label: `Lowest ${PERIOD_NAMES[period]}`,
              value: money.format(worst.total_revenue), note: `${worst.period_label} (may be partial)` },
            { icon: '📊', color: '#0d9488', label: `Average per ${PERIOD_NAMES[period]}`,
              value: money.format(average), note: `Across ${data.length} with sales` },
          ]} />

          <h3>Revenue</h3>
          <ResponsiveContainer width="100%" height={320}>
            <AreaChart data={data} margin={{ top: 10, right: 20, left: 20 }}>
              <defs>
                <linearGradient id="revenueFill" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#7c3aed" stopOpacity={0.6} />
                  <stop offset="100%" stopColor="#7c3aed" stopOpacity={0.05} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" vertical={false} />
              <XAxis dataKey="period_label" />
              <YAxis tickFormatter={(value) => shortMoney.format(value)} />
              <Tooltip formatter={(value) => money.format(value)} />
              <Area type="monotone" dataKey="total_revenue" name="Revenue" stroke="#6d28d9"
                strokeWidth={3} fill="url(#revenueFill)" dot={data.length === 1}
                activeDot={{ r: 7 }} />
              <Brush dataKey="period_label" height={24} stroke="#7c3aed" />
            </AreaChart>
          </ResponsiveContainer>

          <h3>Orders</h3>
          <ResponsiveContainer width="100%" height={240}>
            <BarChart data={data} margin={{ top: 10, right: 20, left: 20 }}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} />
              <XAxis dataKey="period_label" />
              <YAxis tickFormatter={(value) => number.format(value)} />
              <Tooltip formatter={(value) => number.format(value)} />
              <Bar dataKey="total_orders" name="Orders" fill="#14b8a6"
                radius={[6, 6, 0, 0]} activeBar={{ fill: '#f59e0b' }} />
            </BarChart>
          </ResponsiveContainer>

          {endsPartway && <p>Note: the final period is partial. Data ends on 9 December 2011.</p>}
        </>
      )}
    </section>
  )
}

export default TrendChart