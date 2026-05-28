import React, { useEffect, useState } from 'react'

export default function PatternLog() {
  const [data, setData] = useState({ frequencies: {}, calendar: {} })

  useEffect(() => {
    fetch('/api/patterns')
      .then(r => r.json())
      .then(data => setData(data))
      .catch(console.error)
  }, [])

  const { frequencies, calendar } = data
  const freqEntries = Object.entries(frequencies)
  const calEntries = Object.entries(calendar).sort((a, b) => b[0].localeCompare(a[0]))

  return (
    <div>
      <h2 style={{ fontSize: 18, marginBottom: 12 }}>Pattern Performance</h2>

      {freqEntries.length === 0 ? (
        <p style={{ color: '#7f8c8d' }}>No pattern data yet.</p>
      ) : (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(200px, 1fr))', gap: 12, marginBottom: 20 }}>
          {freqEntries.map(([pid, stats]) => (
            <div key={pid} style={{
              background: '#1a1a2e', borderRadius: 8, padding: 14,
              border: '1px solid #2c3e50'
            }}>
              <div style={{ fontWeight: 700, fontSize: 16, marginBottom: 6 }}>{pid}</div>
              <div style={{ fontSize: 13, color: '#95a5a6' }}>
                W: {stats.win_count} &nbsp; L: {stats.loss_count}
              </div>
              <div style={{
                fontSize: 14, fontWeight: 600,
                color: stats.win_rate >= 0.5 ? '#2ecc71' : '#e74c3c',
                marginTop: 4
              }}>
                Win Rate: {(stats.win_rate * 100).toFixed(1)}%
              </div>
              <div style={{ fontSize: 13, color: '#bdc3c7', marginTop: 4 }}>
                Avg PnL: {stats.avg_pnl >= 0 ? '+' : ''}{stats.avg_pnl.toFixed(2)}
              </div>
            </div>
          ))}
        </div>
      )}

      <h3 style={{ fontSize: 16, marginBottom: 8 }}>Calendar Heatmap (recent)</h3>
      {calEntries.length === 0 ? (
        <p style={{ color: '#7f8c8d' }}>No calendar data yet.</p>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
          {calEntries.slice(0, 14).map(([day, patterns]) => (
            <div key={day} style={{
              background: '#1a1a2e', borderRadius: 6, padding: '8px 12px',
              display: 'flex', alignItems: 'center', gap: 12, border: '1px solid #2c3e50'
            }}>
              <div style={{ fontWeight: 600, minWidth: 90, color: '#3498db' }}>{day}</div>
              <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                {Object.entries(patterns).map(([p, count]) => (
                  <span key={p} style={{
                    background: '#2c3e50', borderRadius: 4, padding: '2px 8px',
                    fontSize: 12, color: '#ecf0f1'
                  }}>
                    {p}: {count}
                  </span>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
