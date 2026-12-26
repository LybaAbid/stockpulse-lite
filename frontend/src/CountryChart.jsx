import { useEffect, useState } from 'react'
import {
  Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'

const money = new Intl.NumberFormat('en-GB', { style: 'currency', currency: 'GBP' })
const number = new Intl.NumberFormat('en-GB')

const METRICS = {
  revenue: { key: 'total_revenue', label: 'Revenue', format: money },
  orders: { key: 'unique_orders', label: 'Orders', format: number },
  average_order_value: { key: 'average_order_value', label: 'Average order value', format: money },
}

function CountryChart({ query }) {
  const [metric, setMetric] = useState('revenue')
  const [hideUk, setHideUk] = useState(true)
  const [result, setResult] = useState({ url: null, countries: [], error: '' })

  const url = `/api/v1/analytics/countries/performance?sort_by=${metric}&${query}`
  const loading = result.url !== url

  useEffect(() => {
    const controller = new AbortController()

    fetch(url, { signal: controller.signal })
      .then((response) => {
        if (!response.ok) throw new Error('Request failed')
        return response.json()
      })
      .then((body) => setResult({ url, countries: body.countries, error: '' }))
      .catch((problem) => {
        if (problem.name === 'AbortError') return
        setResult({ url, countries: [], error: 'Could not load the countries.' })
      })

    return () => controller.abort()
  }, [url])

  const { countries, error } = result
  const { key, label, format } = METRICS[metric]
  const uk = countries.find((item) => item.country === 'United Kingdom')
  const shown = countries
    .filter((item) => item.country !== 'Unspecified')
    .filter((item) => !hideUk || item.country !== 'United Kingdom')
    .slice(0, 10)

  return (
    <section className="chart-section">
      <h2>Country comparison</h2>

      <label>
        Compare{' '}
        <select value={metric} onChange={(event) => setMetric(event.target.value)}>
          <option value="revenue">Revenue</option>
          <option value="orders">Orders</option>
          <option value="average_order_value">Average order value</option>
        </select>
      </label>{' '}
      <label>
        <input type="checkbox" checked={hideUk}
          onChange={(event) => setHideUk(event.target.checked)} />
        {' '}Hide United Kingdom
      </label>

      {loading && <p>Loading…</p>}
      {!loading && error && <p role="alert">{error}</p>}
      {!loading && !error && shown.length === 0 && <p>No countries to show for these choices.</p>}

      {!loading && uk && (
        <p>The United Kingdom provides {uk.revenue_contribution_pct.toFixed(2)}% of revenue in this period.</p>
      )}

      {!loading && shown.length > 0 && (
        <>
          <ResponsiveContainer width="100%" height={shown.length * 36 + 40}>
            <BarChart data={shown} layout="vertical" margin={{ right: 30, left: 10 }}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis type="number" tickFormatter={(value) => number.format(value)} />
              <YAxis type="category" dataKey="country" width={150} interval={0} tick={{ fontSize: 12 }} />
              <Tooltip formatter={(value) => format.format(value)} />
              <Bar dataKey={key} name={label} fill="#14b8a6" />
            </BarChart>
          </ResponsiveContainer>

          {metric === 'average_order_value' && (
            <p>Some countries have very few orders, so their averages can be misleading.</p>
          )}
        </>
      )}
    </section>
  )
}

export default CountryChart