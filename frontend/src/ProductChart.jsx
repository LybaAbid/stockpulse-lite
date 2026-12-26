import { useEffect, useState } from 'react'
import {
  Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'

const money = new Intl.NumberFormat('en-GB', { style: 'currency', currency: 'GBP' })
const number = new Intl.NumberFormat('en-GB')

// Creates a CSV file in the browser and downloads it.
function downloadCsv(products, fileName) {
  const columns = ['stock_code', 'description', 'total_revenue', 'total_quantity_sold', 'unique_orders']
  const clean = (value) => {
    let text = String(value)
    if (/^[=+\-@]/.test(text)) text = `'${text}` // stops Excel treating text as a formula
    return `"${text.replaceAll('"', '""')}"`
  }
  const rows = products.map((product) => columns.map((column) => clean(product[column])).join(','))
  const file = new Blob(['\uFEFF' + [columns.join(','), ...rows].join('\n')], { type: 'text/csv' })

  const link = document.createElement('a')
  link.href = URL.createObjectURL(file)
  link.download = fileName
  link.click()
  URL.revokeObjectURL(link.href)
}

function ProductChart({ query }) {
  const [view, setView] = useState('top')
  const [metric, setMetric] = useState('revenue')
  const [limit, setLimit] = useState(10)
  const [result, setResult] = useState({ url: null, products: [], error: '' })

  const path = view === 'top'
    ? `top-products?sort_by=${metric}`
    : `products/low-performers?metric=${metric}`
  const url = `/api/v1/analytics/${path}&limit=${limit}&${query}`
  const loading = result.url !== url

  useEffect(() => {
    const controller = new AbortController()

    fetch(url, { signal: controller.signal })
      .then((response) => {
        if (!response.ok) throw new Error('Request failed')
        return response.json()
      })
      .then((body) => setResult({ url, products: body.products, error: '' }))
      .catch((problem) => {
        if (problem.name === 'AbortError') return
        setResult({ url, products: [], error: 'Could not load the products.' })
      })

    return () => controller.abort()
  }, [url])

  const { products, error } = result
  const dataKey = metric === 'revenue' ? 'total_revenue' : 'total_quantity_sold'
  const format = (value) => (metric === 'revenue' ? money : number).format(value)
  // The stock code keeps products with the same description apart.
  const data = products.map((product) => ({
    ...product,
    label: `${product.stock_code} ${product.description}`,
  }))

  return (
    <section className="chart-section">
      <h2>Product performance</h2>

      <label>
        Show{' '}
        <select value={view} onChange={(event) => setView(event.target.value)}>
          <option value="top">Top products</option>
          <option value="low">Low performers (watchlist)</option>
        </select>
      </label>{' '}
      <label>
        Rank by{' '}
        <select value={metric} onChange={(event) => setMetric(event.target.value)}>
          <option value="revenue">Revenue</option>
          <option value="quantity">Units sold</option>
        </select>
      </label>{' '}
      <label>
        How many{' '}
        <select value={limit} onChange={(event) => setLimit(Number(event.target.value))}>
          <option value={5}>5</option>
          <option value={10}>10</option>
          <option value={20}>20</option>
        </select>
      </label>

      {loading && <p>Loading…</p>}
      {!loading && error && <p role="alert">{error}</p>}
      {!loading && !error && products.length === 0 && <p>No sales in this date range.</p>}

      {!loading && products.length > 0 && (
        <>
          <ResponsiveContainer width="100%" height={data.length * 36 + 40}>
            <BarChart data={data} layout="vertical" margin={{ right: 30, left: 10 }}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis type="number" tickFormatter={(value) => number.format(value)} />
              <YAxis type="category" dataKey="label" width={260} interval={0}
                tick={{ fontSize: 12 }}
                tickFormatter={(value) => (value.length > 34 ? `${value.slice(0, 33)}…` : value)} />
              <Tooltip formatter={format} />
              <Bar dataKey={dataKey} name={metric === 'revenue' ? 'Revenue' : 'Units sold'}
                fill="#8b5cf6" />
            </BarChart>
          </ResponsiveContainer>

          <div style={{ overflowX: 'auto' }}>
            <table width="100%">
              <thead>
                <tr>
                  <th>Code</th><th>Product</th><th>Revenue</th><th>Units</th><th>Orders</th>
                </tr>
              </thead>
              <tbody>
                {products.map((product) => (
                  <tr key={product.stock_code}>
                    <td>{product.stock_code}</td>
                    <td>{product.description}</td>
                    <td>{money.format(product.total_revenue)}</td>
                    <td>{number.format(product.total_quantity_sold)}</td>
                    <td>{number.format(product.unique_orders)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <button type="button" onClick={() => downloadCsv(products, `${view}-products.csv`)}>
            Download CSV
          </button>

          {view === 'low' && (
            <p>
              Low sales do not prove a product is slow-moving: it may be new or discontinued,
              and products with no sales are not listed. Stock levels are not in this data.
            </p>
          )}
        </>
      )}
    </section>
  )
}

export default ProductChart