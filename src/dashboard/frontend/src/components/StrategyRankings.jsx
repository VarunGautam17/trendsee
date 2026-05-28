import React, { useEffect, useState } from 'react'

export default function StrategyRankings() {
  const [rows, setRows] = useState([])
  const [sortKey, setSortKey] = useState('sharpe_like')
  const [sortDir, setSortDir] = useState('desc')

  useEffect(() => {
    fetch('/api/strategies')
      .then(r => r.json())
      .then(data => setRows(data.strategies || []))
      .catch(console.error)
  }, [])

  const handleSort = (key) => {
    if (sortKey === key) {
      setSortDir(sortDir === 'desc' ? 'asc' : 'desc')
    } else {
      setSortKey(key)
      setSortDir('desc')
    }
  }

  const sorted = [...rows].sort((a, b) => {
    const va = a[sortKey] ?? 0
    const vb = b[sortKey] ?? 0
    return sortDir === 'desc' ? vb - va : va - vb
  })

  const thStyle = { padding: '8px 12px', textAlign: 'left', cursor: 'pointer', color: '#3498db', borderBottom: '1px solid #2c3e50' }
  const tdStyle = { padding: '8px 12px', borderBottom: '1px solid #1a1a2e' }

  return (
    <div>
      <h2 style={{ fontSize: 18, marginBottom: 12 }}>Strategy Rankings</h2>
      {rows.length === 0 ? (
        <p style={{ color: '#7f8c8d' }}>No strategy data yet.</p>
      ) : (
        <div style={{ overflowX: 'auto' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 14 }}>
            <thead>
              <tr>
                {[
                  { key: 'strategy_id', label: 'Strategy' },
                  { key: 'total_trades', label: 'Trades' },
                  { key: 'win_rate', label: 'Win Rate' },
                  { key: 'total_pnl', label: 'Total PnL' },
                  { key: 'avg_pnl', label: 'Avg PnL' },
                  { key: 'sharpe_like', label: 'Sharpe-like' },
                  { key: 'current_confidence', label: 'Confidence' },
                ].map(col => (
                  <th key={col.key} style={thStyle} onClick={() => handleSort(col.key)}>
                    {col.label} {sortKey === col.key ? (sortDir === 'desc' ? '▼' : '▲') : ''}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {sorted.map(r => (
                <tr key={r.strategy_id}>
                  <td style={tdStyle}>{r.strategy_id}</td>
                  <td style={tdStyle}>{r.total_trades}</td>
                  <td style={tdStyle}>{(r.win_rate * 100).toFixed(1)}%</td>
                  <td style={{...tdStyle, color: r.total_pnl >= 0 ? '#2ecc71' : '#e74c3c'}}>
                    {r.total_pnl >= 0 ? '+' : ''}{r.total_pnl.toFixed(2)}
                  </td>
                  <td style={tdStyle}>{r.avg_pnl.toFixed(2)}</td>
                  <td style={tdStyle}>{r.sharpe_like.toFixed(3)}</td>
                  <td style={tdStyle}>{r.current_confidence.toFixed(3)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
