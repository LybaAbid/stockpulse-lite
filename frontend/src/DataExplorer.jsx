import { useEffect, useState } from 'react'

const money = new Intl.NumberFormat('en-GB', { style: 'currency', currency: 'GBP' })
const number = new Intl.NumberFormat('en-GB')

// Each column: the heading and how to show the value from a row.
const COLUMNS = {
  transactions: [
    ['Invoice', (row) => row.invoice],
    ['Date', (row) => row.invoice_date],
    ['Code', (row) => row.stock_code],
    ['Product', (row) => row.description],
    ['Quantity', (row) => number.format(row.quantity)],
    ['Price', (row) => money.format(row.price)],
    ['Revenue', (row) => money.format(row.revenue)],
    ['Customer', (row) => row.customer_id ?? 'Unknown'],
    ['Country', (row) => row.country],
  ],
  products: [
    ['Code', (row) => row.stock_code],
    ['Product', (row) => row.description],
    ['Revenue', (row) => money.format(row.total_revenue)],
    ['Units', (row) => number.format(row.total_quantity_sold)],
    ['Orders', (row) => number.format(row.unique_orders)],
    ['Average price', (row) => money.format(row.average_selling_price)],
  ],
}

function DataExplorer({ query }) {
  const [tab, setTab] = useState('transactions')
  const [search, setSearch] = useState('')
  const [sort, setSort] = useState('date-desc')
  const [chosen, setChosen] = useState({ key: '', page: 1 })
  const [result, setResult] = useState({ url: null, body: null, error: '' })

  // A new search, tab or date range starts again at page 1.
  const key = `${tab}|${search}|${sort}|${query}`
  const page = chosen.key === key ? chosen.page : 1

  const params = new URLSearchParams(query)
  params.set('search', search)
  params.set('page', page)
  if (tab === 'transactions') {
    const [sortBy, order] = sort.split('-')
    params.set('sort_by', sortBy)
    params.set('order', order)
  }
  const url = `/api/v1/tables/${tab}?${params}`
  const loading = result.url !== url

  useEffect(() => {
    const controller = new AbortController()

    // Waits until typing pauses, so there is not one request per letter.
    const timer = setTimeout(() => {
      fetch(url, { signal: controller.signal })
        .then((response) => {
          if (!response.ok) throw new Error('Request failed')
          return response.json()
        })
        .then((body) => setResult({ url, body, error: '' }))
        .catch((problem) => {
          if (problem.name === 'AbortError') return
          setResult({ url, body: null, error: 'Could not load the table.' })
        })
    }, 300)

    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  }, [url])

  const { body, error } = result
  const rows = loading ? [] : (body?.[tab] ?? [])
  const totalPages = body?.total_pages ?? 0

  return (
    <section className="chart-section">
      <h2>Data explorer</h2>

      <div className="filters">
        <button type="button" className={tab === 'transactions' ? 'tab active' : 'tab'}
          onClick={() => setTab('transactions')}>🧾 Transactions</button>
        <button type="button" className={tab === 'products' ? 'tab active' : 'tab'}
          onClick={() => setTab('products')}>📦 Products</button>
        <input type="search" className="search" maxLength={100} value={search}
          aria-label="Search the table"
          placeholder={tab === 'transactions'
            ? 'Invoice, product, country or customer ID'
            : 'Product name or code'}
          onChange={(event) => setSearch(event.target.value)} />
        {tab === 'transactions' && (
          <label>
            Sort{' '}
            <select value={sort} onChange={(event) => setSort(event.target.value)}>
              <option value="date-desc">Newest first</option>
              <option value="date-asc">Oldest first</option>
              <option value="revenue-desc">Highest revenue</option>
              <option value="quantity-desc">Largest quantity</option>
            </select>
          </label>
        )}
      </div>

      {loading && <p>Searching…</p>}
      {!loading && error && <p role="alert">{error}</p>}

      {!loading && !error && body && (
        <div className="fade-in">
          <p className="highlight">🔎 {number.format(body.total_rows)} matching rows</p>

          <div style={{ overflowX: 'auto' }}>
            <table width="100%">
              <thead>
                <tr>{COLUMNS[tab].map(([heading]) => <th key={heading}>{heading}</th>)}</tr>
              </thead>
              <tbody>
                {rows.map((row, index) => (
                  <tr key={index}>
                    {COLUMNS[tab].map(([heading, show]) => <td key={heading}>{show(row)}</td>)}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {totalPages > 0 && (
            <div className="filters">
              <button type="button" disabled={page <= 1}
                onClick={() => setChosen({ key, page: page - 1 })}>← Previous</button>
              <span>Page {number.format(page)} of {number.format(totalPages)}</span>
              <button type="button" disabled={page >= totalPages}
                onClick={() => setChosen({ key, page: page + 1 })}>Next →</button>
            </div>
          )}
        </div>
      )}
    </section>
  )
}

export default DataExplorer