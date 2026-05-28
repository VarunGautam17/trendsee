import React, { useEffect, useState } from 'react'
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid,
  Tooltip, ResponsiveContainer, Legend
} from 'recharts'

export default function Overview() {
  const [curve, setCurve] = useState([])

  useEffect(() => {
    fetch('/api/equity')
      .then(r => r.json())
      .then(data => setCurve(data.curve || []))
      .catch(console.error)
  }, [])

  return (
    <div>
      <h2 style={{ fontSize: 18, marginBottom: 12 }}>Equity Curve</h2>
      {curve.length === 0 ? (
        <p style={{ color: '#7f8c8d' }}>No trade data yet.</p>
      ) : (
        <ResponsiveContainer width="100%" height={360}>
          <LineChart data={curve} margin={{ top: 5, right: 20, left: 10, bottom: 5 }}>
            <CartesianGrid stroke="#2c3e50" strokeDasharray="3 3" />
            <XAxis dataKey="timestamp" tick={{ fill: '#95a5a6', fontSize: 10 }} />
            <YAxis tick={{ fill: '#95a5a6', fontSize: 10 }} domain={['auto', 'auto']} />
            <Tooltip
              contentStyle={{ background: '#1a1a2e', border: '1px solid #2c3e50', color: '#ecf0f1' }}
              labelStyle={{ color: '#95a5a6' }}
            />
            <Legend />
            <Line type="monotone" dataKey="equity" stroke="#2ecc71" strokeWidth={2} dot={false} />
          </LineChart>
        </ResponsiveContainer>
      )}
    </div>
  )
}
