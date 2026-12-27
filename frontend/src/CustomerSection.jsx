import { useEffect, useState } from 'react'
import { Pie, PieChart, ResponsiveContainer, Tooltip } from 'recharts'

const money = new Intl.NumberFormat('en-GB', { style: 'currency', currency: 'GBP' })
const number = new Intl.NumberFormat('en-GB')

// Colour, icon and meaning of each segment (the rules live in customers.py).
const SEGMENTS = {
  Champions: { icon: '👑', color: '#7c3aed', text: 'Recent, frequent and high spending.', idea: 'Reward them with early access to new products.' },
  Loyal: { icon: '💜', color: '#2563eb', text: 'Order often and have bought fairly recently.', idea: 'Suggest related products or bundles.' },
  Regular: { icon: '🙂', color: '#0d9488', text: 'In the middle on recency and frequency.', idea: 'Encourage one more order with a timely offer.' },
  'At risk': { icon: '⏰', color: '#ea580c', text: 'Ordered or spent well, but not lately.', idea: 'Send a win-back message.' },
  Inactive: { icon: '💤', color: '#6b7280', text: 'Long since their last order, with low activity.', idea: 'Try a low-cost reminder.' },
  'New or occasional': { icon: '🌱', color: '#16a34a', text: 'Bought recently, but rarely.', idea: 'Welcome them and invite a second order.' },
}

function CustomerSection({ query }) {
  const [result, setResult] = useState({ url: null, info: null, error: '' })
  const [selected, setSelected] = useState('Champions')
  const [search, setSearch] = useState('')

  const url = `/api/v1/analytics/customers?${query}`
  const loading = result.url !== url

  useEffect(() => {
    const controller = new AbortController()

    fetch(url, { signal: controller.signal })
      .then((response) => {
        if (!response.ok) throw new Error('Request failed')
        return response.json()
      })
      .then((info) => setResult({ url, info, error: '' }))
      .catch((problem) => {
        if (problem.name === 'AbortError') return
        setResult({ url, info: null, error: 'Could not load the customers.' })
      })

    return () => controller.abort()
  }, [url])

  const { info, error } = result
  const types = (info?.purchase_types ?? []).map((group) => ({
    ...group,
    fill: group.name === 'Repeat' ? '#7c3aed' : '#f59e0b',
  }))
  const segments = info?.segments ?? []
  const active = segments.find((group) => group.name === selected) ?? segments[0]
  const topCustomers = (info?.top_customers ?? []).filter((customer) =>
    customer.customer_id.includes(search.trim()),
  )

  return (
    <section className="chart-section">
      <h2>Customer insights</h2>

      {loading && <p>Loading…</p>}
      {!loading && error && <p role="alert">{error}</p>}
      {!loading && info?.identified_customers === 0 && <p>No identified customers in this date range.</p>}

      {!loading && info && info.identified_customers > 0 && (
        <div className="fade-in">
          <p className="highlight">
            🔁 {info.repeat_rate_pct}% of identified customers ordered more than once
          </p>

          <div className="split">
            <div className="donut">
              <ResponsiveContainer width="100%" height={260}>
                <PieChart>
                  <Pie data={types} dataKey="revenue" nameKey="name" innerRadius={75}
                    outerRadius={110} paddingAngle={3} cornerRadius={8} />
                  <Tooltip formatter={(value) => money.format(value)} />
                </PieChart>
              </ResponsiveContainer>
              <p>Revenue: repeat vs one-time customers</p>
            </div>

            <div>
              {types.map((group) => (
                <div className="stat" key={group.name} style={{ borderLeftColor: group.fill }}>
                  <strong>{group.name} customers: {number.format(group.customers)}</strong>
                  <span>{money.format(group.revenue)} revenue</span>
                  <span>{money.format(group.average_order_value)} average order</span>
                </div>
              ))}
            </div>
          </div>

          <h3>Customer segments (click one)</h3>
          <div className="segment-grid">
            {segments.map((group) => (
              <button type="button" key={group.name}
                className={group.name === active.name ? 'segment active' : 'segment'}
                style={{ '--segment': SEGMENTS[group.name].color }}
                aria-pressed={group.name === active.name}
                onClick={() => setSelected(group.name)}>
                <span className="segment-icon">{SEGMENTS[group.name].icon}</span>
                <strong>{group.name}</strong>
                <span>{number.format(group.customers)} customers</span>
              </button>
            ))}
          </div>

          <div className="segment-detail fade-in" key={active.name}
            style={{ '--segment': SEGMENTS[active.name].color }}>
            <strong>{active.name}: {money.format(active.revenue)} revenue</strong>
            <p>{SEGMENTS[active.name].text} Average order: {money.format(active.average_order_value)}.</p>
            <p>💡 Idea to test: {SEGMENTS[active.name].idea}</p>
          </div>

          <h3>Top 10 customers</h3>
          <input type="search" placeholder="Search these by ID" value={search}
            aria-label="Search top customers by ID"
            onChange={(event) => setSearch(event.target.value)} />
          <div style={{ overflowX: 'auto' }}>
            <table width="100%">
              <thead>
                <tr><th>Customer</th><th>Segment</th><th>Orders</th><th>Revenue</th><th>Days since order</th></tr>
              </thead>
              <tbody>
                {topCustomers.map((customer) => (
                  <tr key={customer.customer_id}>
                    <td>{customer.customer_id}</td>
                    <td>{SEGMENTS[customer.segment].icon} {customer.segment}</td>
                    <td>{number.format(customer.orders)}</td>
                    <td>{money.format(customer.revenue)}</td>
                    <td>{number.format(customer.days_since_last_order)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <p>{info.revenue_without_customer_id_pct}% of revenue has no customer ID and is not included here.</p>
        </div>
      )}
    </section>
  )
}

export default CustomerSection