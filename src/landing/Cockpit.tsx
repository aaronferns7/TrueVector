import { forwardRef, useImperativeHandle, useRef } from 'react'

/** Faded glass-cockpit cluster for the hero. Driven imperatively by scroll progress (0..1). */
export interface CockpitHandle { update: (p: number) => void }

const clamp = (v: number, a = 0, b = 1) => Math.min(b, Math.max(a, v))
const ss = (a: number, b: number, x: number) => {
  const k = clamp((x - a) / (b - a))
  return k * k * (3 - 2 * k)
}
const lerp = (a: number, b: number, k: number) => a + (b - a) * k

const GAUGES = ['GPS', 'INS', 'MAG', 'VIS', 'TER'] as const
const COL = { ok: '#3DFF9A', caution: '#FFB020', alert: '#FF3D6E' }
const sevCol = (v: number) => (v >= 0.7 ? COL.ok : v >= 0.3 ? COL.caution : COL.alert)

const CX = 320, CY = 300, R = 150

const Cockpit = forwardRef<CockpitHandle>(function Cockpit(_, ref) {
  const adi = useRef<SVGGElement>(null)
  const spd = useRef<SVGGElement>(null)
  const alt = useRef<SVGGElement>(null)
  const hdg = useRef<SVGGElement>(null)
  const spdTxt = useRef<SVGTextElement>(null)
  const altTxt = useRef<SVGTextElement>(null)
  const status = useRef<SVGTextElement>(null)
  const statusBox = useRef<SVGRectElement>(null)
  const gauges = useRef<(SVGCircleElement | null)[]>([])
  const gaugeVals = useRef<(SVGTextElement | null)[]>([])
  const spoofTag = useRef<SVGGElement>(null)
  const ringP = useRef<SVGCircleElement>(null)

  useImperativeHandle(ref, () => ({
    update(p: number) {
      const climb = ss(0, 0.3, p) * (1 - 0.6 * ss(0.85, 1, p))
      const pitch = 9 * climb
      const roll = 7 * Math.sin(p * Math.PI * 2.2) * (0.4 + 0.6 * climb)
      adi.current?.setAttribute('transform', `rotate(${-roll} ${CX} ${CY}) translate(0 ${pitch * 7})`)
      const speed = 180 + 70 * ss(0, 0.4, p)
      const altitude = 2400 + 16600 * ss(0, 0.9, p)
      const heading = 45 + 40 * p
      spd.current?.setAttribute('transform', `translate(0 ${(speed % 20) * 3})`)
      alt.current?.setAttribute('transform', `translate(0 ${(altitude % 500) * 0.12})`)
      hdg.current?.setAttribute('transform', `rotate(${-heading} ${CX} 590)`)
      if (spdTxt.current) spdTxt.current.textContent = String(Math.round(speed))
      if (altTxt.current) altTxt.current.textContent = String(Math.round(altitude / 10) * 10)

      // trust story: GPS disagrees, gets excluded as a spoof, others take over, then all settle
      const gps =
        p < 0.38 ? 0.95 : p < 0.52 ? lerp(0.95, 0.45, ss(0.38, 0.52, p)) : p < 0.74 ? lerp(0.45, 0, ss(0.52, 0.58, p)) : lerp(0, 0.93, ss(0.76, 0.92, p))
      const boost = ss(0.5, 0.62, p) * (1 - ss(0.85, 0.98, p))
      const vals = [gps, 0.9, 0.8 + 0.12 * boost, 0.84 + 0.09 * boost, 0.62 + 0.14 * boost]
      const C = 2 * Math.PI * 22
      vals.forEach((v, i) => {
        const g = gauges.current[i]
        if (g) {
          g.setAttribute('stroke-dasharray', `${(C * v).toFixed(1)} ${C}`)
          g.setAttribute('stroke', sevCol(v))
        }
        const tx = gaugeVals.current[i]
        if (tx) {
          tx.textContent = v.toFixed(2)
          tx.setAttribute('fill', sevCol(v))
        }
      })
      const spoof = p >= 0.55 && p < 0.76
      spoofTag.current?.setAttribute('opacity', spoof ? String(0.65 + 0.35 * Math.sin(p * 400)) : '0')

      let label = 'NAV · NORMAL', col = COL.ok
      if (p >= 0.4 && p < 0.55) { label = 'GPS DISAGREEING'; col = COL.caution }
      else if (spoof) { label = 'SPOOF DETECTED · GPS EXCLUDED'; col = COL.alert }
      else if (p >= 0.76 && p < 0.92) { label = 'HOLDING TRUE PATH'; col = '#22E5FF' }
      if (status.current) {
        status.current.textContent = label
        status.current.setAttribute('fill', col)
      }
      statusBox.current?.setAttribute('stroke', col)
      const ringR = 28 + 22 * ss(0.5, 0.6, p) * (1 - ss(0.78, 0.95, p))
      ringP.current?.setAttribute('r', ringR.toFixed(1))
    },
  }))

  const ladder = [-20, -10, 10, 20]
  return (
    <svg viewBox="0 0 640 700" className="cockpit" aria-hidden>
      <defs>
        <clipPath id="adiClip"><circle cx={CX} cy={CY} r={R} /></clipPath>
        <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#0c3a66" /><stop offset="1" stopColor="#0b2240" /></linearGradient>
        <linearGradient id="gnd" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#2a1c12" /><stop offset="1" stopColor="#140d08" /></linearGradient>
        <clipPath id="tapeL"><rect x="40" y="170" width="92" height="260" rx="10" /></clipPath>
        <clipPath id="tapeR"><rect x="508" y="170" width="92" height="260" rx="10" /></clipPath>
      </defs>

      {/* status strip */}
      <rect ref={statusBox} x="170" y="40" width="300" height="38" rx="19" fill="rgba(11,18,32,.6)" stroke="#3DFF9A" strokeOpacity=".7" />
      <text ref={status} x={CX} y="65" textAnchor="middle" className="ck-mono" fontSize="14" fill="#3DFF9A" letterSpacing="2">NAV · NORMAL</text>

      {/* attitude indicator */}
      <g clipPath="url(#adiClip)">
        <g ref={adi}>
          <rect x={CX - 400} y={CY - 600} width="800" height="600" fill="url(#sky)" />
          <rect x={CX - 400} y={CY} width="800" height="600" fill="url(#gnd)" />
          <line x1={CX - 400} x2={CX + 400} y1={CY} y2={CY} stroke="#22E5FF" strokeWidth="2.5" />
          {ladder.map((d) => (
            <g key={d}>
              <line x1={CX - (Math.abs(d) === 10 ? 40 : 60)} x2={CX + (Math.abs(d) === 10 ? 40 : 60)} y1={CY - d * 7} y2={CY - d * 7} stroke="#dff" strokeOpacity=".7" strokeWidth="2" />
              <text x={CX + 72} y={CY - d * 7 + 5} fontSize="13" fill="#dff" fillOpacity=".7" className="ck-mono">{Math.abs(d)}</text>
            </g>
          ))}
          {[-15, -5, 5, 15].map((d) => (
            <line key={d} x1={CX - 18} x2={CX + 18} y1={CY - d * 7} y2={CY - d * 7} stroke="#dff" strokeOpacity=".45" strokeWidth="1.5" />
          ))}
        </g>
      </g>
      <circle cx={CX} cy={CY} r={R} fill="none" stroke="#22E5FF" strokeOpacity=".55" strokeWidth="3" />
      {/* roll scale */}
      {[-60, -45, -30, -20, -10, 0, 10, 20, 30, 45, 60].map((a) => {
        const r1 = R + 6, r2 = R + (a % 30 === 0 ? 22 : 14)
        const rad = ((a - 90) * Math.PI) / 180
        return <line key={a} x1={CX + r1 * Math.cos(rad)} y1={CY + r1 * Math.sin(rad)} x2={CX + r2 * Math.cos(rad)} y2={CY + r2 * Math.sin(rad)} stroke="#22E5FF" strokeOpacity=".6" strokeWidth="2" />
      })}
      {/* aircraft symbol and confidence ring */}
      <circle ref={ringP} cx={CX} cy={CY} r="28" fill="none" stroke="#22E5FF" strokeOpacity=".55" strokeDasharray="4 6" strokeWidth="2" />
      <path d={`M${CX - 95},${CY} L${CX - 32},${CY} L${CX - 16},${CY + 16} L${CX},${CY} L${CX + 16},${CY + 16} L${CX + 32},${CY} L${CX + 95},${CY}`} fill="none" stroke="#FFB020" strokeWidth="5" strokeLinejoin="round" />
      <circle cx={CX} cy={CY} r="4" fill="#FFB020" />

      {/* speed tape */}
      <rect x="40" y="170" width="92" height="260" rx="10" fill="rgba(11,18,32,.65)" stroke="#22E5FF" strokeOpacity=".35" />
      <g clipPath="url(#tapeL)">
        <g ref={spd}>
          {Array.from({ length: 16 }, (_, i) => (
            <line key={i} x1="104" x2="132" y1={140 + i * 20} y2={140 + i * 20} stroke="#cfe" strokeOpacity=".55" strokeWidth={i % 2 ? 1.5 : 2.5} />
          ))}
        </g>
      </g>
      <rect x="44" y="282" width="78" height="36" rx="6" fill="#05080F" stroke="#22E5FF" />
      <text ref={spdTxt} x="83" y="307" textAnchor="middle" className="ck-mono" fontSize="20" fill="#EAFBFF">180</text>
      <text x="86" y="160" textAnchor="middle" className="ck-mono" fontSize="12" fill="#7d8aa3" letterSpacing="2">KT</text>

      {/* altitude tape */}
      <rect x="508" y="170" width="92" height="260" rx="10" fill="rgba(11,18,32,.65)" stroke="#22E5FF" strokeOpacity=".35" />
      <g clipPath="url(#tapeR)">
        <g ref={alt}>
          {Array.from({ length: 16 }, (_, i) => (
            <line key={i} x1="508" x2="536" y1={140 + i * 20} y2={140 + i * 20} stroke="#cfe" strokeOpacity=".55" strokeWidth={i % 2 ? 1.5 : 2.5} />
          ))}
        </g>
      </g>
      <rect x="518" y="282" width="78" height="36" rx="6" fill="#05080F" stroke="#22E5FF" />
      <text ref={altTxt} x="557" y="307" textAnchor="middle" className="ck-mono" fontSize="18" fill="#EAFBFF">2400</text>
      <text x="554" y="160" textAnchor="middle" className="ck-mono" fontSize="12" fill="#7d8aa3" letterSpacing="2">FT</text>

      {/* heading arc */}
      <g>
        <clipPath id="hdgClip"><rect x="150" y="470" width="340" height="70" /></clipPath>
        <g clipPath="url(#hdgClip)">
          <g ref={hdg}>
            {Array.from({ length: 72 }, (_, i) => {
              const a = i * 5
              const rad = ((a - 90) * Math.PI) / 180
              const r1 = 112, r2 = a % 30 === 0 ? 94 : a % 10 === 0 ? 100 : 105
              return (
                <g key={i}>
                  <line x1={CX + r1 * Math.cos(rad)} y1={590 + r1 * Math.sin(rad)} x2={CX + r2 * Math.cos(rad)} y2={590 + r2 * Math.sin(rad)} stroke="#cfe" strokeOpacity=".6" strokeWidth="1.5" />
                  {a % 30 === 0 && (
                    <text x={CX + 82 * Math.cos(rad)} y={590 + 82 * Math.sin(rad) + 4} textAnchor="middle" fontSize="11" fill="#9fb" fillOpacity=".7" className="ck-mono" transform={`rotate(${a} ${CX + 82 * Math.cos(rad)} ${590 + 82 * Math.sin(rad)})`}>
                      {a === 0 ? 'N' : a === 90 ? 'E' : a === 180 ? 'S' : a === 270 ? 'W' : a / 10}
                    </text>
                  )}
                </g>
              )
            })}
          </g>
        </g>
        <path d={`M${CX},474 l-7,-12 h14 z`} fill="#22E5FF" />
      </g>

      {/* trust gauges */}
      {GAUGES.map((g, i) => {
        const x = 176 + i * 72, y = 590
        return (
          <g key={g} transform={`translate(${x} ${y + 40})`}>
            <circle r="22" fill="rgba(11,18,32,.7)" stroke="rgba(255,255,255,.1)" strokeWidth="5" />
            <circle ref={(el) => { gauges.current[i] = el }} r="22" fill="none" stroke="#3DFF9A" strokeWidth="5" strokeLinecap="round" transform="rotate(-90)" strokeDasharray="130 140" />
            <text ref={(el) => { gaugeVals.current[i] = el }} y="5" textAnchor="middle" fontSize="12" className="ck-mono" fill="#3DFF9A">0.95</text>
            <text y="42" textAnchor="middle" fontSize="11" className="ck-mono" fill="#7d8aa3" letterSpacing="1.5">{g}</text>
          </g>
        )
      })}
      <g ref={spoofTag} opacity="0">
        <rect x="136" y="568" width="80" height="22" rx="11" fill="#FF3D6E" />
        <text x="176" y="583" textAnchor="middle" fontSize="11" fontWeight="700" className="ck-mono" fill="#05080F" letterSpacing="1.5">SPOOF</text>
      </g>
    </svg>
  )
})

export default Cockpit
