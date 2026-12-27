import { useEffect, useState } from 'react'
import {
  CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import StatTiles from './StatTiles.jsx'

const money = new Intl.NumberFormat('en-GB', { style: 'currency', currency: 'GBP' })
const compact = new Intl.NumberFormat('en-GB', { notation: 'compact' })

// Loads JSON from the backend, and loads again when the address changes.
function useApi(url) {
  const [result, setResult] = useState({ url: null, body: null, error: '' })

  useEffect(() => {
    if (!url) return
    const controller = new AbortController()
    fetch(url, { signal: controller.signal })
      .then((response) => {
        if (!response.ok) throw new Error('Request failed')
        return response.json()
      })
      .then((body) => setResult({ url, body, error: '' }))
      .catch((problem) => {
        if (problem.name === 'AbortError') return
        setResult({ url, body: null, error: 'Could not load the estimate.' })
      })
    return () => controller.abort()
  }, [url])

  return result.url === url ? { ...result, loading: false } : { body: null, error: '', loading: true }
}

function RevenueEstimate() {
  const [search, setSearch] = useState('')
  const [picked, setPicked] = useState('')

  const list = useApi(`/api/v1/estimate/products?search=${encodeURIComponent(search)}`)
  const products = list.body ?? []
  // Until the person picks one, show the first product in the list.
  const code = products.some((p) => p.stock_code === picked) ? picked : products[0]?.stock_code
  const estimate = useApi(code ? `/api/v1/estimate?stock_code=${encodeURIComponent(code)}` : null)
  const info = code ? estimate.body : null

  return (
    <section className="chart-section">
      <h2>Revenue estimate</h2>
      <p>Estimates one product's revenue for the next month. The date filter above does not apply here.</p>

      <div className="filters">
        <input type="search" className="search" maxLength={100} value={search}
          placeholder="Search a product name or code" aria-label="Search products to estimate"
          onChange={(event) => setSearch(event.target.value)} />
        <select value={code ?? ''} aria-label="Product"
          onChange={(event) => setPicked(event.target.value)}>
          {products.map((p) => (
            <option key={p.stock_code} value={p.stock_code}>{p.stock_code} {p.description}</option>
          ))}
        </select>
      </div>

      {(list.loading || (code && estimate.loading)) && <p>Loading…</p>}
      {(list.error || (code && estimate.error)) && <p role="alert">{list.error || estimate.error}</p>}
      {!list.loading && !list.error && products.length === 0 && (
        <p>No match. Only products that sold in at least 12 months before September 2011 can be estimated.</p>
      )}

      {info && (
        <div className="fade-in" key={info.stock_code}>
          <StatTiles tiles={[
            { icon: '🤖', color: '#7c3aed', label: `Model estimate, ${info.estimate_month}`,
              value: money.format(info.model_estimate), note: 'Linear Regression' },
            { icon: '📏', color: '#0d9488', label: `Simple estimate, ${info.estimate_month}`,
              value: money.format(info.baseline_estimate), note: 'Same as last month' },
          ]} />

          {info.baseline_scores.mae < info.model_scores.mae && (
            <p className="warning">
              ⚠️ In testing, the simple estimate was more accurate on average than the model.
              Treat both as rough guides, not promises.
            </p>
          )}

          <h3>Actual revenue and estimates</h3>
          <ResponsiveContainer width="100%" height={320}>
            <LineChart data={info.history} margin={{ top: 10, right: 20, left: 10 }}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} />
              <XAxis dataKey="month" />
              <YAxis tickFormatter={(value) => compact.format(value)} />
              <Tooltip formatter={(value) => money.format(value)} />
              <Legend />
              <Line dataKey="actual" name="Actual" stroke="#1f2937" strokeWidth={3} />
              <Line dataKey="model" name="Model" stroke="#7c3aed" strokeWidth={3}
                strokeDasharray="6 4" />
              <Line dataKey="baseline" name="Same as last month" stroke="#0d9488" strokeWidth={2}
                strokeDasharray="2 4" />
            </LineChart>
          </ResponsiveContainer>

          <h3>How accurate were they? (September to November 2011, all eligible products)</h3>
          <table width="100%">
            <thead>
              <tr><th>Method</th><th>Note</th><th>MAE</th><th>RMSE</th><th>R²</th></tr>
            </thead>
            <tbody>
              {[['Linear Regression', 'Model', info.model_scores],
                ['Same as last month', 'Baseline', info.baseline_scores]].map(([name, note, s]) => (
                <tr key={name}>
                  <td>{name}</td><td>{note}</td>
                  <td>{money.format(s.mae)}</td><td>{money.format(s.rmse)}</td><td>{s.r2}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p>
            MAE is the average miss per product per month, and RMSE gives large misses more weight
            (lower is better for both). R² is better when closer to 1. Big sellers can miss by far
            more than the average. December 2011 is incomplete, so this estimate cannot be checked.
          </p>
        </div>
      )}
    </section>
  )
}

export default RevenueEstimate