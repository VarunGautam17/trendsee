import React, { useState, useEffect } from 'react'
import Overview from './components/Overview'
import StrategyRankings from './components/StrategyRankings'
import PatternLog from './components/PatternLog'

const API_BASE = '/api'

function App() {
  const [tab, setTab] = useState('overview')
  const [summary, setSummary] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    fetch(`${API_BASE}/summary`)
      .then(r => r.json())
      .then(data => { setSummary(data); setLoading(false) })
      .catch(() => setLoading(false))
  }, [])

  const kpiStyle = {
    background: '#1a1a2e',
    borderRadius: 8,
    padding: '16px 20px',
    minWidth: 140,
    textAlign: 'center',
    border: '1px solid #2c3e50'
  }

  const kpiValueStyle = { fontSize: 28, fontWeight: 700, color: '#2ecc71' }
  const kpiLabelStyle = { fontSize: 12, color: '#95a5a6', marginTop: 4 }

  return (
    <div style={{ padding: 20, maxWidth: 1200, margin: '0 auto' }}>
      <h1 style={{ margin: '0 0 16px 0', fontSize: 28 }}>Trendsee Dashboard</h1>

      {loading && <p>Loading metrics...</p>}

      {summary && (
        <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap', marginBottom: 20 }}>
          <div style={kpiStyle}>
            <div style={kpiValueStyle}>{summary.total_trades}</div>
            <div style={kpiLabelStyle}>Total Trades</div>
          </div>
          <div style={kpiStyle}>
            <div style={{...kpiValueStyle, color: summary.win_rate >= 0.5 ? '#2ecc71' : '#e74c3c'}}>
              {(summary.win_rate * 100).toFixed(1)}%
            </div>
            <div style={kpiLabelStyle}>Win Rate</div>
          </div>
          <div style={kpiStyle}>
            <div style={{...kpiValueStyle, color: summary.net_pnl >= 0 ? '#2ecc71' : '#e74c3c'}}>
              {summary.net_pnl >= 0 ? '+' : ''}{summary.net_pnl.toFixed(2)}
            </div>
            <div style={kpiLabelStyle}>Net PnL</div>
          </div>
          <div style={kpiStyle}>
            <div style={{...kpiValueStyle, color: '#e74c3c'}}>{summary.max_drawdown_percent.toFixed(2)}%</div>
            <div style={kpiLabelStyle}>Max Drawdown</div>
          </div>
        </div>
      )}

      <div style={{ display: 'flex', gap: 8, marginBottom: 16 }}>
        {['overview','strategies','patterns'].map(t => (
          <button
            key={t}
            onClick={() => setTab(t)}
            style={{
              padding: '8px 16px',
              borderRadius: 6,
              border: 'none',
              cursor: 'pointer',
              background: tab === t ? '#3498db' : '#2c3e50',
              color: '#fff',
              fontWeight: 600
            }}
          >
            {t[0].toUpperCase() + t.slice(1)}
          </button>
        ))}
      </div>

      {tab === 'overview' && <Overview />}
      {tab === 'strategies' && <StrategyRankings />}
      {tab === 'patterns' && <PatternLog />}
    </div>
  )
}

export default App
