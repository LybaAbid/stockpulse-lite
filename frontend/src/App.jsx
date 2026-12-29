import { useEffect, useState } from 'react'
import './App.css'
import TrendChart from './TrendChart.jsx'
import ProductChart from './ProductChart.jsx'
import CountryChart from './CountryChart.jsx'
import CustomerSection from './CustomerSection.jsx'
import DataExplorer from './DataExplorer.jsx'
import RevenueEstimate from './RevenueEstimate.jsx'
import AssistantChat from './AssistantChat.jsx'
import ReportSection from './ReportSection.jsx'

// The dataset's prices are in pounds sterling.
const money = new Intl.NumberFormat('en-GB', { style: 'currency', currency: 'GBP' })
const number = new Intl.NumberFormat('en-GB')

// First and last sale dates in our dataset.
const FIRST_DATE = '2009-12-01'
const LAST_DATE = '2011-12-09'

function App() {
  const [startDate, setStartDate] = useState('')
  const [endDate, setEndDate] = useState('')
  const [result, setResult] = useState({ query: null, kpis: null, error: '' })

  // Builds text such as "start_date=2011-01-01&end_date=2011-03-31".
  const params = new URLSearchParams()
  if (startDate) params.set('start_date', startDate)
  if (endDate) params.set('end_date', endDate)
  const query = params.toString()

  const wrongOrder = startDate !== '' && endDate !== '' && startDate > endDate
  const loading = !wrongOrder && result.query !== query
  const { kpis, error } = result

  // Runs when the page opens and whenever the dates change.
  useEffect(() => {
    if (wrongOrder) return
    const controller = new AbortController()

    fetch(`/api/v1/dashboard/kpis?${query}`, { signal: controller.signal })
      .then((response) => {
        if (!response.ok) throw new Error('Request failed')
        return response.json()
      })
      .then((data) => setResult({ query, kpis: data, error: '' }))
      .catch((problem) => {
        if (problem.name === 'AbortError') return
        setResult({ query, kpis: null, error: 'Could not load the figures. Is the backend running?' })
      })

    // Cancels the old request if the dates change before it finishes.
    return () => controller.abort()
  }, [query, wrongOrder])

  function resetDates() {
    setStartDate('')
    setEndDate('')
  }

  const cards = kpis
    ? [
        { label: 'Total revenue', value: money.format(kpis.total_revenue),
          hint: 'Quantity × price across cleaned sales' },
        { label: 'Orders', value: number.format(kpis.total_orders),
          hint: 'Unique invoice numbers' },
        { label: 'Units sold', value: number.format(kpis.total_units_sold),
          hint: 'Total quantity of items sold' },
        { label: 'Average order value', value: money.format(kpis.average_order_value),
          hint: 'Revenue divided by orders' },
        { label: 'Identified customers', value: number.format(kpis.total_customers),
          hint: 'Unique customer IDs; sales without one are not counted' },
      ]
    : []

  return (
    <>
        <nav className="sidebar">
        <strong>StockPulse Lite</strong>
        <a href="#overview">Overview</a>
        <a href="#trends">Sales trends</a>
        <a href="#products">Products</a>
        <a href="#countries">Countries</a>
        <a href="#customers">Customers</a>
        <a href="#explorer">Data explorer</a>
        <a href="#estimate">Revenue estimate</a>
        <a href="#report">Report</a>
      </nav>

      <main>
        <AssistantChat />
        <header id="overview">
          <h1>Sales overview</h1>
          <p>Online retail sales, December 2009 to 9 December 2011</p>
        </header>

        <div className="filters">
          <label>
            From{' '}
            <input type="date" min={FIRST_DATE} max={LAST_DATE} value={startDate}
              onChange={(event) => setStartDate(event.target.value)} />
          </label>
          <label>
            To{' '}
            <input type="date" min={FIRST_DATE} max={LAST_DATE} value={endDate}
              onChange={(event) => setEndDate(event.target.value)} />
          </label>
          <button type="button" onClick={resetDates}>All dates</button>
        </div>

        {wrongOrder && <p role="alert">The start date must not be after the end date.</p>}
        {loading && <p>Loading…</p>}
        {!wrongOrder && !loading && error && <p role="alert">{error}</p>}
        {!wrongOrder && !loading && kpis?.total_orders === 0 && <p>No sales in this date range.</p>}

        <div className="kpi-grid" style={{ opacity: loading || wrongOrder ? 0.4 : 1 }}>
          {cards.map((card) => (
            <div className="kpi-card" key={card.label} tabIndex={0}>
              <p>{card.label}</p>
              <h2>{card.value}</h2>
              <p className="hint">{card.hint}</p>
            </div>
          ))}
        </div>

        {!wrongOrder && (
          <>
            <div id="trends"><TrendChart query={query} /></div>
            <div id="products"><ProductChart query={query} /></div>
            <div id="countries"><CountryChart query={query} /></div>
            <div id="customers"><CustomerSection query={query} /></div>
            <div id="explorer"><DataExplorer query={query} /></div>
            <div id="estimate"><RevenueEstimate /></div>
            <div id="report"><ReportSection query={query} /></div>
          </>
        )}
      </main>
    </>
  )
}

export default App