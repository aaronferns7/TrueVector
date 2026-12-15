import { useMemo } from 'react'
import { DURATION, EVENTS, REPLAY, T } from '../data/scenario'

const SERIES = [
  { k: 'insOnly' as const, label: 'INS only', col: '#8A93A6' },
  { k: 'magIns' as const, label: 'MagNav + INS', col: '#8B6CFF' },
  { k: 'fixed' as const, label: 'Fixed weights', col: '#F0ABFC' },
  { k: 'ours' as const, label: 'TrueVector (adaptive trust)', col: '#22E5FF' },
]

export default function Results() {
  const W = 1000, H = 340
  const ymax = Math.log10(6000), ymin = Math.log10(5)
  const y = (m: number) => H - 20 - ((Math.log10(Math.max(5, m)) - ymin) / (ymax - ymin)) * (H - 40)
  const paths = useMemo(
    () =>
      SERIES.map((s) => {
        let d = ''
        for (let t = 0; t < REPLAY.length; t += 5) d += `${d ? 'L' : 'M'}${((t / DURATION) * W).toFixed(1)},${y(REPLAY[t].errM[s.k]).toFixed(1)}`
        return d
      }),
    [],
  )
  // mean and max error during the spoofing window, computed from the replay data
  const stats = useMemo(
    () =>
      SERIES.map((s) => {
        const win = REPLAY.slice(T.spoof, T.spoofEnd)
        const vals = win.map((st) => st.errM[s.k])
        return { ...s, mean: vals.reduce((a, b) => a + b, 0) / vals.length, max: Math.max(...vals) }
      }),
    [],
  )
  const fmt = (m: number) => (m >= 1000 ? `${(m / 1000).toFixed(1)} km` : `${Math.round(m)} m`)
  return (
    <div className="results">
      <svg viewBox={`0 0 ${W} ${H}`} className="results-chart" data-draw>
        {[10, 100, 1000].map((m) => (
          <g key={m}>
            <line x1="0" x2={W} y1={y(m)} y2={y(m)} className="gridline" />
            <text x="6" y={y(m) - 6} className="axis">{m >= 1000 ? '1 km' : `${m} m`}</text>
          </g>
        ))}
        {EVENTS.filter((e) => e.marker).map((e) => (
          <g key={e.t}>
            <line x1={(e.t / DURATION) * W} x2={(e.t / DURATION) * W} y1="10" y2={H - 20} className="evline" />
            <text x={(e.t / DURATION) * W + 6} y="22" className={`evlabel sev-${e.severity}`}>{e.marker}</text>
          </g>
        ))}
        {paths.map((d, i) => (
          <path key={i} d={d} pathLength={1} className="series" stroke={SERIES[i].col} strokeWidth={SERIES[i].k === 'ours' ? 3 : 1.6} />
        ))}
        <text x={W - 4} y={H - 4} textAnchor="end" className="axis">25 min</text>
        <text x="4" y={H - 4} className="axis">0</text>
      </svg>
      <div className="results-tiles">
        {stats.map((s) => (
          <div key={s.k} className={`tile ${s.k === 'ours' ? 'is-ours' : ''}`} data-reveal>
            <span className="tile-key" style={{ background: s.col }} />
            <div className="tile-label">{s.label}</div>
            <div className="tile-val num">{fmt(s.mean)}</div>
            <div className="tile-sub">mean error while spoofed · max {fmt(s.max)}</div>
          </div>
        ))}
      </div>
      <p className="note">Simulated demo data generated from the scenario script. These numbers show how the interface presents results; they are not measured results yet.</p>
    </div>
  )
}
