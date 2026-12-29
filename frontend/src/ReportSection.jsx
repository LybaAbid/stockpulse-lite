import { useEffect, useState } from 'react'

const money = new Intl.NumberFormat('en-GB', { style: 'currency', currency: 'GBP' })

function ReportSection({ query }) {
  const [result, setResult] = useState({ url: null, report: null, error: '' })

  const url = `/api/v1/report?${query}`
  const loading = result.url !== url

  useEffect(() => {
    const controller = new AbortController()

    fetch(url, { signal: controller.signal })
      .then((response) => {
        if (!response.ok) throw new Error('Request failed')
        return response.json()
      })
      .then((report) => setResult({ url, report, error: '' }))
      .catch((problem) => {
        if (problem.name === 'AbortError') return
        setResult({ url, report: null, error: 'Could not load the report.' })
      })

    return () => controller.abort()
  }, [url])

  const { report, error } = result

  return (
    <section className="chart-section">
      <h2>Product performance report</h2>

      {loading && <p>Loading…</p>}
      {!loading && error && <p role="alert">{error}</p>}
      {!loading && report && report.findings.length === 0 && <p>No sales in this date range.</p>}

      {!loading && report && report.findings.length > 0 && (
        <div className="fade-in">
          <p className="highlight">📅 {report.period_start} to {report.period_end}</p>

          <div className="findings">
            {report.findings.map((finding, index) => (
              <article className="finding" key={finding.title}>
                <span className="finding-number">{index + 1}</span>
                <h3>{finding.title}</h3>
                <p><strong>{finding.evidence}</strong></p>
                <p>💡 {finding.action}</p>
              </article>
            ))}
          </div>

          {report.watchlist.length > 0 && (
            <>
              <h3>⚠️ Watchlist: highest earners that have gone quiet</h3>
              <div style={{ overflowX: 'auto' }}>
                <table width="100%">
                  <thead>
                    <tr><th>Code</th><th>Product</th><th>Revenue</th><th>Last sale</th><th>Days quiet</th></tr>
                  </thead>
                  <tbody>
                    {report.watchlist.map((product) => (
                      <tr key={product.stock_code}>
                        <td>{product.stock_code}</td>
                        <td>{product.description}</td>
                        <td>{money.format(product.revenue)}</td>
                        <td>{product.last_sale}</td>
                        <td>{product.days_since_sale}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}

          <a className="download" href={`/api/v1/report/products.csv?${query}`} download>
            ⬇️ Download all products (CSV)
          </a>
          <p>
            These findings come from sales records only. The data has no cost or stock figures,
            so they say nothing about profit or stock levels.
          </p>
        </div>
      )}
    </section>
  )
}

export default ReportSection