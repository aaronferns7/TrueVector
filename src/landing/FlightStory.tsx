import { forwardRef, useImperativeHandle, useMemo, useRef, useState } from 'react'
import { contours } from 'd3-contour'
import { DURATION, REPLAY, SOURCES, SOURCE_LABEL, T, stepAt, fmtTime, severityOf, type Vec2 } from '../data/scenario'
import { heightAt } from '../nav/terrain'

export interface StoryHandle { update: (p: number) => void }

const W = 760, H = 620, PAD = 70
const xs = REPLAY.map((s) => s.truth.x), ys = REPLAY.map((s) => s.truth.y)
const minX = Math.min(...xs) - PAD, maxX = Math.max(...xs) + PAD
const minY = Math.min(...ys) - PAD, maxY = Math.max(...ys) + PAD
const sc = Math.min(W / (maxX - minX), H / (maxY - minY))
const ox = (W - (maxX - minX) * sc) / 2, oy = (H - (maxY - minY) * sc) / 2
const px = (p: Vec2) => [ox + (p.x - minX) * sc, H - (oy + (p.y - minY) * sc)] as const
// Deviations from the true path are tiny at whole-flight scale, so the story map exaggerates them.
const EXAG = 6
const exag = (p: Vec2, truth: Vec2): Vec2 => ({ x: truth.x + (p.x - truth.x) * EXAG, y: truth.y + (p.y - truth.y) * EXAG })
const pathOf = (pts: Vec2[]) => pts.map((p, i) => `${i ? 'L' : 'M'}${px(p)[0].toFixed(1)},${px(p)[1].toFixed(1)}`).join('')

const STEPS = [
  { t: 0, label: '0 min', title: 'Normal flight', text: 'Every source agrees. GPS leads.' },
  { t: T.jam, label: '5 min', title: 'GPS jammed', text: 'No signal. MagNav, Vision and Terrain take over. INS alone starts to drift.' },
  { t: T.spoof, label: '10 min', title: 'GPS spoofed', text: 'A fake signal slowly drags the position sideways. Fixed-weight fusion follows it. TrueVector excludes GPS.' },
  { t: T.night, label: '15 min', title: 'Night', text: 'Vision can no longer see the ground, so its trust goes to zero.' },
  { t: T.flat, label: '18 min', title: 'Flat magnetic map', text: 'MagNav weakens. The confidence ring grows honestly instead of hiding it.' },
  { t: DURATION - 60, label: '25 min', title: 'Arrival', text: 'Error stays bounded for the whole flight.' },
]

const FlightStory = forwardRef<StoryHandle>(function FlightStory(_, ref) {
  const [sec, setSec] = useState(0)
  const ours = useRef<SVGPathElement>(null)
  const fixed = useRef<SVGPathElement>(null)
  const fake = useRef<SVGPathElement>(null)
  const ins = useRef<SVGPathElement>(null)
  const dot = useRef<SVGGElement>(null)
  const ring = useRef<SVGCircleElement>(null)

  const contourPaths = useMemo(() => {
    const n = 150, m = Math.round((n * H) / W)
    const vals = new Array(n * m)
    for (let j = 0; j < m; j++)
      for (let i = 0; i < n; i++) {
        const x = minX + ((i + 0.5) / n) * (maxX - minX)
        const y = maxY - ((j + 0.5) / m) * (maxY - minY)
        vals[j * n + i] = heightAt(x, y)
      }
    const gen = contours().size([n, m]).thresholds(Array.from({ length: 14 }, (_, k) => 10 + k * 5))
    const sx = W / n, sy = H / m
    return gen(vals).map((c, k) => ({
      k,
      d: c.coordinates
        .map((poly) => poly.map((ring) => ring.map(([x, y], i) => `${i ? 'L' : 'M'}${(x * sx).toFixed(1)},${(y * sy).toFixed(1)}`).join('') + 'Z').join(''))
        .join(''),
    }))
  }, [])

  const paths = useMemo(() => {
    const fakePts: Vec2[] = []
    for (let t = T.spoof; t <= T.spoofEnd; t++) if (REPLAY[t].gps) fakePts.push(exag(REPLAY[t].gps!, REPLAY[t].truth))
    const every = REPLAY.filter((_, i) => i % 4 === 0)
    return {
      truth: pathOf(every.map((s) => s.truth)),
      ours: pathOf(every.map((s) => exag(s.ours, s.truth))),
      fixed: pathOf(every.map((s) => exag(s.fixed, s.truth))),
      ins: pathOf(every.map((s) => ({ x: s.truth.x + (s.insOnly.x - s.truth.x) * 2, y: s.truth.y + (s.insOnly.y - s.truth.y) * 2 }))),
      fake: pathOf(fakePts),
    }
  }, [])
  const flat = px(stepAt((T.flat + T.flatEnd) / 2).truth)

  useImperativeHandle(ref, () => ({
    update(p: number) {
      const t = Math.min(DURATION, p * DURATION)
      const k = t / DURATION
      for (const el of [ours.current, fixed.current, ins.current]) el?.style.setProperty('stroke-dashoffset', String(1 - k))
      const fk = Math.min(1, Math.max(0, (t - T.spoof) / (T.spoofEnd - T.spoof)))
      if (fake.current) {
        fake.current.style.setProperty('stroke-dashoffset', String(1 - fk))
        fake.current.style.opacity = t > T.spoof && t < T.spoofEnd + 60 ? '1' : t >= T.spoofEnd + 60 ? '0.25' : '0'
      }
      const s = stepAt(t)
      const [x, y] = px(exag(s.ours, s.truth))
      dot.current?.setAttribute('transform', `translate(${x} ${y}) rotate(${(s.heading * 180) / Math.PI})`)
      ring.current?.setAttribute('r', String(6 + (s.radiusM - 38) * 0.6))
      ring.current?.setAttribute('stroke', s.status === 'SPOOF DETECTED' ? '#FF3D6E' : s.status === 'DEGRADED' ? '#FFB020' : '#22E5FF')
      setSec(Math.floor(t))
    },
  }))

  const s = stepAt(sec)
  const active = STEPS.reduce((a, st, i) => (sec >= st.t ? i : a), 0)
  const fmtErr = (m: number) => (m >= 1000 ? `${(m / 1000).toFixed(1)} km` : `${Math.round(m)} m`)

  return (
    <div className="story">
      <div className="story-map">
        <svg viewBox={`0 0 ${W} ${H}`}>
          <defs>
            <radialGradient id="flatG"><stop offset="0" stopColor="#8B6CFF" stopOpacity=".18" /><stop offset="1" stopColor="#8B6CFF" stopOpacity="0" /></radialGradient>
          </defs>
          {contourPaths.map((c) => (
            <path key={c.k} d={c.d} fill="none" stroke={c.k % 4 === 0 ? '#7C86FF' : '#4E5FD8'} strokeOpacity={c.k % 4 === 0 ? 0.42 : 0.2} strokeWidth={c.k % 5 === 0 ? 1.3 : 0.8} />
          ))}
          <circle cx={flat[0]} cy={flat[1]} r="110" fill="url(#flatG)" />
          <text x={flat[0]} y={flat[1] + 128} textAnchor="middle" className="story-maplabel">flat magnetic region</text>
          <path d={paths.truth} className="trk trk-truth" />
          <path ref={ins} d={paths.ins} pathLength={1} className="trk trk-ins draw" />
          <path ref={fixed} d={paths.fixed} pathLength={1} className="trk trk-fixed draw" />
          <path ref={fake} d={paths.fake} pathLength={1} className="trk trk-fake draw" />
          <path ref={ours} d={paths.ours} pathLength={1} className="trk trk-ours draw" />
          <g ref={dot}>
            <circle ref={ring} r="8" fill="none" stroke="#22E5FF" strokeWidth="1.5" strokeDasharray="3 3" />
            <path d="M0,-9 L5,6 L0,3 L-5,6Z" fill="#EAFBFF" />
          </g>
        </svg>
        <div className="story-legend">
          <span><i className="lg-ours" />TrueVector</span>
          <span><i className="lg-fixed" />Fixed weights</span>
          <span><i className="lg-ins" />INS only</span>
          <span><i className="lg-fake" />Fake GPS</span>
          <span><i className="lg-truth" />True path</span>
          <span className="muted">Deviations exaggerated for visibility</span>
        </div>
      </div>
      <div className="story-side">
        <div className="story-clock">
          <span className="num">{fmtTime(sec)}</span>
          <span className={`story-status sev-${s.status === 'NORMAL' ? 'ok' : s.status === 'DEGRADED' ? 'caution' : 'alert'}`}>{s.status}</span>
        </div>
        <ol className="story-steps">
          {STEPS.map((st, i) => (
            <li key={st.label} className={i === active ? 'is-active' : i < active ? 'is-past' : ''}>
              <span className="num">{st.label}</span>
              <div>
                <b>{st.title}</b>
                <p>{st.text}</p>
              </div>
            </li>
          ))}
        </ol>
        <div className="story-trust">
          {SOURCES.map((id) => {
            const v = s.trust[id]
            return (
              <div key={id} className={`st-row sev-${severityOf(v)}`}>
                <span>{SOURCE_LABEL[id]}</span>
                <span className="bar"><i style={{ width: `${Math.max(2, v * 100)}%` }} /></span>
                <span className="num">{v.toFixed(2)}</span>
              </div>
            )
          })}
        </div>
        <div className="story-err">
          <div><span className="muted">TrueVector error</span><b className="num c-cyan">{fmtErr(s.errM.ours)}</b></div>
          <div><span className="muted">Fixed weights</span><b className="num c-amber">{fmtErr(s.errM.fixed)}</b></div>
          <div><span className="muted">INS only</span><b className="num">{fmtErr(s.errM.insOnly)}</b></div>
        </div>
      </div>
    </div>
  )
})

export default FlightStory
