import { Suspense, lazy, useEffect, useMemo, useRef, useState } from 'react'
import {
  DURATION, EVENTS, REPLAY, SOURCES, SOURCE_LABEL, currentEvent, fmtTime, radiusLabel, severityOf, stepAt,
  type GpsState, type ReplayEvent, type SourceId, type Step,
} from '../data/scenario'
import { Icon, Mark, SourceIcon } from '../ui/icons'
import { nav, startClock, useNav, type Tab, type ViewPreset } from './store'
import { camApi } from './camApi'
import { manual } from './manual'
import './nav.css'

const Scene = lazy(() => import('./Scene'))

/** Current replay step (or live step when flying), refreshed whenever the integer second changes. */
function useStep(): Step {
  const sec = useNav((s) => (s.manual ? `m${Math.floor(s.mt)}` : Math.floor(s.t)))
  return typeof sec === 'string' && manual.isOn() ? manual.step() : stepAt(typeof sec === 'number' ? sec : 0)
}

/** True for a few seconds after `key` changes, so a panel can brighten and pulse once. */
function useLit(key: string, ms = 4000) {
  const [lit, setLit] = useState(false)
  const first = useRef(true)
  useEffect(() => {
    if (first.current) {
      first.current = false
      return
    }
    setLit(true)
    const id = setTimeout(() => setLit(false), ms)
    return () => clearTimeout(id)
  }, [key, ms])
  return lit
}

const sevClass = (v: number) => `sev-${severityOf(v)}`

function Panel({ className = '', title, lit, children, action }: { className?: string; title?: string; lit?: boolean; children: React.ReactNode; action?: React.ReactNode }) {
  return (
    <section className={`glass ${lit ? 'is-lit' : ''} ${className}`}>
      {title && (
        <header className="glass__head">
          <span>{title}</span>
          {action}
        </header>
      )}
      {children}
    </section>
  )
}

// ---------- panels ----------
function SensorTrust() {
  const s = useStep()
  const worst = SOURCES.map((id) => severityOf(s.trust[id])).join()
  const lit = useLit(worst)
  return (
    <Panel className="p-trust" title="Sensor trust" lit={lit}>
      <ul className="trust-list">
        {SOURCES.map((id) => {
          const v = s.trust[id]
          const off = id === 'gps' && (s.gpsState === 'excluded' || s.gpsState === 'jammed')
          return (
            <li key={id} className={`${sevClass(v)} ${off ? 'is-off' : ''}`}>
              <span className="trust-ico"><SourceIcon id={id} /></span>
              <span className="trust-name">{SOURCE_LABEL[id]}</span>
              <span className="trust-val num">{off ? (s.gpsState === 'jammed' ? 'NO SIGNAL' : 'EXCLUDED') : v.toFixed(2)}</span>
              <span className="bar"><i style={{ width: `${Math.max(2, v * 100)}%` }} /></span>
            </li>
          )
        })}
      </ul>
    </Panel>
  )
}

const GPS_STATE_TEXT: Record<GpsState, string> = { trusted: 'Trusted', 'down-weighted': 'Down-weighted', excluded: 'Excluded', jammed: 'Jammed' }

function SensorsDetail() {
  const s = useStep()
  const describe: Record<SourceId, string> = {
    gps: GPS_STATE_TEXT[s.gpsState],
    ins: 'Always on. Drifts slowly without help',
    magnav: s.flatMag > 0.5 ? 'Weak: flat magnetic map' : 'Matching the magnetic anomaly map',
    vision: s.night ? 'Unavailable at night' : 'Matching ground features',
    terrain: 'Matching terrain height profile',
  }
  return (
    <Panel className="p-trust p-sensors" title="Sensors · how trust is earned">
      <p className="muted small">Trust = context × consistency. Context: can this sensor work here? Consistency: does it agree with the others?</p>
      <ul className="sensor-detail">
        {SOURCES.map((id) => (
          <li key={id} className={sevClass(s.trust[id])}>
            <div className="sd-head">
              <span className="trust-ico"><SourceIcon id={id} /></span>
              <b>{SOURCE_LABEL[id]}</b>
              <span className="num trust-val">{s.trust[id].toFixed(2)}</span>
            </div>
            <div className="sd-row"><span>Context</span><span className="bar thin"><i style={{ width: `${s.context[id] * 100}%` }} /></span></div>
            <div className="sd-row"><span>Consistency</span><span className="bar thin"><i style={{ width: `${s.consistency[id] * 100}%` }} /></span></div>
            <div className="sd-note">{describe[id]}</div>
          </li>
        ))}
      </ul>
    </Panel>
  )
}

const STATUS_SEV = { NORMAL: 'ok', DEGRADED: 'caution', 'SPOOF DETECTED': 'alert' } as const

function NavStatus({ compact = false }: { compact?: boolean }) {
  const s = useStep()
  const sev = STATUS_SEV[s.status]
  const lit = useLit(s.status)
  return (
    <Panel className={`p-status sev-${sev} ${compact ? 'is-compact' : ''}`} title={compact ? undefined : 'Navigation status'} lit={lit}>
      <div className="status-word">
        <span className="status-ico"><Icon name={sev === 'ok' ? 'check' : 'warn'} size={compact ? 22 : 26} /></span>
        <span>{s.status}</span>
      </div>
      {!compact && (
        <div className="status-rows">
          <div className="status-row">
            <span className="trust-ico"><SourceIcon id={s.primary[0]} /></span>
            <div>
              <div className="label">Primary source</div>
              <div className="value">{SOURCE_LABEL[s.primary[0]]} + {SOURCE_LABEL[s.primary[1]]}</div>
            </div>
          </div>
          <div className="status-row">
            <span className="trust-ico"><Icon name="recenter" /></span>
            <div>
              <div className="label">Confidence radius</div>
              <div className={`value sev-text-${s.radiusM < 42 ? 'ok' : 'caution'}`}>
                {radiusLabel(s.radiusM)} <span className="num dim">· {Math.round(s.radiusM)} m</span>
              </div>
            </div>
          </div>
        </div>
      )}
    </Panel>
  )
}

function AlertPanel() {
  const t = useNav((s) => Math.floor(s.t))
  useNav((s) => (s.manual ? Math.floor(s.mt) : -1))
  const why = useNav((s) => s.whyOpen)
  const ev: ReplayEvent = manual.isOn() ? manual.event() : currentEvent(t)
  const lit = useLit(ev.title)
  useEffect(() => nav.set({ whyOpen: false }), [ev.title])
  return (
    <Panel
      className={`p-alert sev-${ev.severity}`}
      title="Alert"
      lit={lit}
      action={
        <button className="link-btn" onClick={() => nav.set({ whyOpen: !why })} aria-expanded={why}>
          Why? <Icon name="chevron" size={14} />
        </button>
      }
    >
      <div className="alert-main">
        <span className="status-ico"><Icon name={ev.severity === 'ok' ? 'check' : ev.kind === 'night' ? 'moon' : 'warn'} /></span>
        <div>
          <div className="alert-title">{ev.title}</div>
          <div className="alert-detail">{ev.detail}</div>
        </div>
      </div>
      <div className={`why ${why ? 'is-open' : ''}`}>
        <p>{ev.why}</p>
      </div>
    </Panel>
  )
}

function ActiveMode() {
  const s = useStep()
  return (
    <Panel className="p-mode">
      <div className="mode-row">
        <span className="mode-ico"><Icon name="layers" size={26} /></span>
        <div>
          <div className="label caps">Active mode</div>
          <div className="mode-name">Adaptive fusion</div>
        </div>
      </div>
      <div className={`chip gps-${s.gpsState}`}>GPS · {GPS_STATE_TEXT[s.gpsState]}</div>
    </Panel>
  )
}

function SourceChain() {
  const s = useStep()
  return (
    <div className="chain">
      {SOURCES.map((id, i) => {
        const primary = s.primary.includes(id)
        const struck = id === 'gps' && (s.gpsState === 'excluded' || s.gpsState === 'jammed')
        return (
          <div key={id} className={`chain-node ${sevClass(s.trust[id])} ${primary ? 'is-primary' : ''} ${struck ? 'is-struck' : ''}`}>
            {i > 0 && <span className="chain-link" />}
            <span className="chain-dot"><SourceIcon id={id} size={20} /></span>
            <span className="chain-label">{SOURCE_LABEL[id]}</span>
            {primary && <span className="chain-sub">Primary</span>}
          </div>
        )
      })}
    </div>
  )
}

// series colours avoid green/amber/red, which are reserved for state
const SRC_COL: Record<SourceId, string> = { gps: '#EAF2FF', ins: '#22E5FF', magnav: '#8B6CFF', vision: '#6FA8FF', terrain: '#D58BFF' }

function TrustOverTime() {
  const flying = useNav((s) => s.manual)
  const sec = useNav((s) => Math.floor(s.manual ? s.mt : s.t))
  const W = 360, H = 96, WIN = 240
  // when flying, the history starts at the moment the user took control
  const steps = flying && manual.isOn() ? manual.history() : REPLAY
  const at = (t: number) => (flying ? steps[Math.min(steps.length - 1, t)] : steps[t])
  const start = Math.max(0, sec - WIN)
  const x0 = Math.max(0, sec - WIN) // left edge of the window
  const paths = useMemo(() => {
    const out: Record<string, string> = {}
    if (!steps.length) return out
    for (const id of SOURCES) {
      let d = ''
      for (let t = start; t <= sec; t += 2) {
        const x = ((t - x0) / WIN) * W
        const y = H - 6 - at(t).trust[id] * (H - 12)
        d += `${d ? 'L' : 'M'}${x.toFixed(1)},${y.toFixed(1)}`
      }
      out[id] = d
    }
    return out
  }, [sec, start, x0, flying])
  return (
    <Panel className="p-tot" title="Trust over time · last 4 min">
      <svg viewBox={`0 0 ${W} ${H}`} className="spark" preserveAspectRatio="none">
        {[0.25, 0.5, 0.75].map((g) => (
          <line key={g} x1="0" x2={W} y1={H - 6 - g * (H - 12)} y2={H - 6 - g * (H - 12)} className="gridline" />
        ))}
        {SOURCES.map((id) => (
          <path key={id} d={paths[id]} stroke={SRC_COL[id]} />
        ))}
        <line x1={((sec - x0) / WIN) * W} x2={((sec - x0) / WIN) * W} y1="0" y2={H} className="cursor" />
      </svg>
      <div className="legend">
        {SOURCES.map((id) => (
          <span key={id}><i style={{ background: SRC_COL[id] }} />{SOURCE_LABEL[id]}</span>
        ))}
      </div>
    </Panel>
  )
}

function CompareChart() {
  const flying = useNav((s) => s.manual)
  const sec = useNav((s) => Math.floor(s.manual ? s.mt : s.t))
  const W = 420, H = 150
  const steps = flying && manual.isOn() ? manual.history() : REPLAY
  // when flying, the chart spans the time since taking control (at least 5 minutes)
  const span = flying ? Math.max(300, steps.length) : DURATION
  const liveKey = flying ? sec : -1
  const ymax = Math.log10(6000), ymin = Math.log10(5)
  const y = (m: number) => H - 8 - ((Math.log10(Math.max(5, m)) - ymin) / (ymax - ymin)) * (H - 16)
  const series = [
    { k: 'insOnly' as const, label: 'INS only', col: '#8A93A6' },
    { k: 'magIns' as const, label: 'MagNav + INS', col: '#8B6CFF' },
    { k: 'fixed' as const, label: 'Fixed weights', col: '#F0ABFC' },
    { k: 'ours' as const, label: 'TrueVector', col: '#22E5FF' },
  ]
  const paths = useMemo(
    () =>
      series.map((s) => {
        let d = ''
        for (let t = 0; t < steps.length; t += flying ? 2 : 6) d += `${d ? 'L' : 'M'}${((t / span) * W).toFixed(1)},${y(steps[t].errM[s.k]).toFixed(1)}`
        return d
      }),
    [flying, liveKey],
  )
  const cur = flying && manual.isOn() ? manual.step() : stepAt(sec)
  return (
    <Panel className="p-compare" title="Position error · four systems (log scale)">
      <svg viewBox={`0 0 ${W} ${H}`} className="spark tall" preserveAspectRatio="none">
        {[10, 100, 1000].map((m) => (
          <g key={m}>
            <line x1="0" x2={W} y1={y(m)} y2={y(m)} className="gridline" />
            <text x="4" y={y(m) - 3} className="axis">{m >= 1000 ? '1 km' : `${m} m`}</text>
          </g>
        ))}
        {!flying && EVENTS.filter((e) => e.marker).map((e) => (
          <line key={e.t} x1={(e.t / DURATION) * W} x2={(e.t / DURATION) * W} y1="0" y2={H} className="evline" />
        ))}
        {paths.map((d, i) => (
          <path key={i} d={d} stroke={series[i].col} strokeWidth={series[i].k === 'ours' ? 2.4 : 1.4} />
        ))}
        <line x1={(sec / span) * W} x2={(sec / span) * W} y1="0" y2={H} className="cursor" />
      </svg>
      <div className="legend">
        {series.map((s) => (
          <span key={s.k}>
            <i style={{ background: s.col }} />
            {s.label} <b className="num">{cur.errM[s.k] >= 1000 ? (cur.errM[s.k] / 1000).toFixed(1) + ' km' : Math.round(cur.errM[s.k]) + ' m'}</b>
          </span>
        ))}
      </div>
      <p className="muted small">{flying ? 'Live flight: errors since you took control.' : 'Map now shows all four tracks. White = true path.'}</p>
    </Panel>
  )
}

// ---------- map controls ----------
function MapControls() {
  const az = useNav((s) => s.azimuth)
  const follow = useNav((s) => s.follow)
  const view = useNav((s) => s.view)
  const presets: [ViewPreset, string][] = [['chase', 'Chase'], ['top', 'Top'], ['orbit', '3D']]
  return (
    <div className="map-ctrl">
      <div className="glass ctrl-stack">
        <button className="ctrl compass" onClick={() => camApi.northUp()} title="North up" aria-label="Rotate map to north up">
          <svg width="30" height="30" viewBox="-15 -15 30 30" style={{ transform: `rotate(${-az}rad)` }}>
            <path d="M0,-12 L4,0 L-4,0Z" fill="#22E5FF" />
            <path d="M0,12 L4,0 L-4,0Z" fill="rgba(255,255,255,.35)" />
          </svg>
        </button>
        <button className="ctrl" onClick={() => camApi.zoom(0.7)} aria-label="Zoom in"><Icon name="plus" /></button>
        <button className="ctrl" onClick={() => camApi.zoom(1.4)} aria-label="Zoom out"><Icon name="minus" /></button>
      </div>
      <div className="glass ctrl-stack">
        {presets.map(([v, l]) => (
          <button key={v} className={`ctrl txt ${view === v && follow ? 'is-on' : ''}`} onClick={() => nav.applyView(v)}>{l}</button>
        ))}
      </div>
      {!follow && (
        <button className="glass recenter" onClick={() => nav.set({ follow: true })}>
          <Icon name="recenter" /> Recenter
        </button>
      )}
    </div>
  )
}

// ---------- replay bar ----------
function ReplayBar() {
  const t = useNav((s) => s.t)
  const playing = useNav((s) => s.playing)
  const speed = useNav((s) => s.speed)
  const track = useRef<HTMLDivElement>(null)
  const scrub = (clientX: number) => {
    const r = track.current!.getBoundingClientRect()
    nav.seek(((clientX - r.left) / r.width) * DURATION)
  }
  return (
    <div className="replay glass">
      <button className="play" onClick={() => nav.set({ playing: !playing, ...(t >= DURATION ? { t: 0 } : {}) })} aria-label={playing ? 'Pause' : 'Play'}>
        <Icon name={playing ? 'pause' : 'play'} size={22} />
      </button>
      <span className="num time">{fmtTime(t)}</span>
      <div
        className="scrub"
        ref={track}
        onPointerDown={(e) => {
          ;(e.target as HTMLElement).setPointerCapture(e.pointerId)
          scrub(e.clientX)
        }}
        onPointerMove={(e) => e.buttons && scrub(e.clientX)}
        role="slider"
        aria-valuemin={0}
        aria-valuemax={DURATION}
        aria-valuenow={Math.round(t)}
        aria-label="Replay time"
      >
        <div className="scrub-fill" style={{ width: `${(t / DURATION) * 100}%` }} />
        {EVENTS.filter((e) => e.marker).map((e) => (
          <button
            key={e.t}
            className={`marker sev-${e.severity}`}
            style={{ left: `${(e.t / DURATION) * 100}%` }}
            onPointerDown={(ev) => ev.stopPropagation()}
            onClick={() => nav.seek(e.t - 15)}
            title={`Jump to: ${e.title}`}
          >
            <span>{e.marker}</span>
          </button>
        ))}
      </div>
      <span className="num time dim">{fmtTime(DURATION)}</span>
      <div className="speeds">
        {[1, 5, 10, 20].map((v) => (
          <button key={v} className={speed === v ? 'is-on' : ''} onClick={() => nav.set({ speed: v })}>{v}×</button>
        ))}
      </div>
    </div>
  )
}

// ---------- focus mode trust ring ----------
function TrustRing() {
  const s = useStep()
  const R = 30, C = 2 * Math.PI * R, seg = C / 5
  return (
    <div className="glass trust-ring">
      <svg width="84" height="84" viewBox="-42 -42 84 84">
        {SOURCES.map((id, i) => (
          <circle key={id} r={R} fill="none" strokeWidth="7" className={`ring-seg ${sevClass(s.trust[id])}`}
            strokeDasharray={`${Math.max(1, seg * s.trust[id] - 4)} ${C}`} transform={`rotate(${-90 + i * 72})`} />
        ))}
      </svg>
      <div>
        <div className="label caps">Confidence</div>
        <div className="value">{radiusLabel(s.radiusM)}</div>
      </div>
    </div>
  )
}

function TopBar({ onExit }: { onExit: () => void }) {
  const tab = useNav((s) => s.tab)
  const focus = useNav((s) => s.focus)
  const flying = useNav((s) => s.manual)
  const tabs: [Tab, string][] = [['navigation', 'Navigation'], ['sensors', 'Sensors'], ['compare', 'Compare']]
  return (
    <header className="topbar">
      <button className="brand" onClick={onExit} aria-label="Back to TrueVector home">
        <Mark size={26} /> <span>TrueVector</span>
      </button>
      {!focus && (
        <nav className="tabs glass">
          {tabs.map(([k, l], i) => (
            <button key={k} className={tab === k ? 'is-on' : ''} onClick={() => nav.set({ tab: k })}>
              {l} <kbd>{i + 1}</kbd>
            </button>
          ))}
        </nav>
      )}
      <div className="topbar-right">
        <button
          className={`focus-btn glass take-btn ${flying ? 'is-on' : ''}`}
          onClick={() => (flying ? manual.stop() : manual.start())}
          title={flying ? 'Hand control back and return to the replay' : 'Fly the aircraft yourself with WASD or the arrow keys'}
        >
          <Icon name="plane" size={18} /> {flying ? 'Back to replay' : 'Take control'}
        </button>
        <button className={`focus-btn glass ${focus ? 'is-on' : ''}`} onClick={() => nav.set({ focus: !focus })}>
          <Icon name="focus" size={18} /> Focus <kbd>F</kbd>
        </button>
        <span className="badge"><i /> {flying ? 'MANUAL FLIGHT · SIMULATED SENSORS' : 'REPLAY · SIMULATED DATA'}</span>
      </div>
    </header>
  )
}

// ---------- take control: flight bar (replaces the replay bar while flying) ----------
function HoldKey({ k, label, children }: { k: string; label: string; children: React.ReactNode }) {
  return (
    <button
      className="hold"
      aria-label={label}
      onPointerDown={(e) => {
        ;(e.target as HTMLElement).setPointerCapture?.(e.pointerId)
        manual.press(k, true)
      }}
      onPointerUp={() => manual.press(k, false)}
      onPointerCancel={() => manual.press(k, false)}
      onPointerLeave={() => manual.press(k, false)}
    >
      {children}
    </button>
  )
}

function FlightBar() {
  const mt = useNav((s) => s.mt)
  const playing = useNav((s) => s.playing)
  const hud = manual.isOn() ? manual.hud() : null
  if (!hud) return null
  return (
    <div className="replay glass flightbar">
      <button className="play" onClick={() => nav.set({ playing: !playing })} aria-label={playing ? 'Pause' : 'Resume'}>
        <Icon name={playing ? 'pause' : 'play'} size={22} />
      </button>
      <span className="num time">{fmtTime(mt)}</span>
      <div className="fb-read">
        <span className="label">Speed</span>
        <b className="num">{hud.speedKt} kt</b>
      </div>
      <div className="fb-read">
        <span className="label">Heading</span>
        <b className="num">{String(hud.headingDeg).padStart(3, '0')}°</b>
      </div>
      <div className="fb-read fb-zone">
        <span className="label">Zone</span>
        <b className={hud.zone ? `zone-txt zone-${hud.zone.kind}` : ''}>{hud.edge ? 'Edge of map · turning back' : hud.zone ? hud.zone.label : 'Clear'}</b>
      </div>
      <div className="fb-keys">
        <HoldKey k="arrowleft" label="Turn left"><kbd>A</kbd></HoldKey>
        <div className="fb-col">
          <HoldKey k="arrowup" label="Speed up"><kbd>W</kbd></HoldKey>
          <HoldKey k="arrowdown" label="Slow down"><kbd>S</kbd></HoldKey>
        </div>
        <HoldKey k="arrowright" label="Turn right"><kbd>D</kbd></HoldKey>
        <span className="fb-hint">or arrow keys · <kbd>Esc</kbd> to hand back</span>
      </div>
    </div>
  )
}

export default function NavView({ onExit }: { onExit: () => void }) {
  const tab = useNav((s) => s.tab)
  const focus = useNav((s) => s.focus)
  const flying = useNav((s) => s.manual)

  useEffect(() => startClock(), [])
  useEffect(() => () => manual.stop(), [])
  useEffect(() => {
    if (import.meta.env.DEV) (window as unknown as { __nav: typeof nav }).__nav = nav
  }, [])
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement)?.tagName === 'INPUT') return
      const s = nav.get()
      if (e.code === 'Space') {
        e.preventDefault()
        nav.set({ playing: !s.playing })
      } else if (e.key === 'f' || e.key === 'F') nav.set({ focus: !s.focus })
      else if (e.key === '1') nav.set({ tab: 'navigation' })
      else if (e.key === '2') nav.set({ tab: 'sensors' })
      else if (e.key === '3') nav.set({ tab: 'compare' })
      else if (e.key === 'r' || e.key === 'R') nav.set({ follow: true })
      else if (e.key === 'Escape' && s.manual) manual.stop()
      else if (s.manual) return // arrows steer while flying
      else if (e.key === 'ArrowRight') nav.seek(s.t + 15)
      else if (e.key === 'ArrowLeft') nav.seek(s.t - 15)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  return (
    <div className={`navview ${focus ? 'is-focus' : ''}`}>
      <div className="map">
        <Suspense fallback={<div className="map-loading">Loading terrain…</div>}>
          <Scene />
        </Suspense>
        <div id="spoof-tag" className="map-tag map-tag--alert" aria-live="polite" />
      </div>
      <TopBar onExit={onExit} />
      {focus ? (
        <>
          <div className="focus-status"><NavStatus compact /></div>
          <div className="focus-ring"><TrustRing /></div>
        </>
      ) : (
        <>
          {/* Each side is one stack between the top bar and the replay bar, so panels can never overlap. */}
          <div className="stack stack-left">
            {tab === 'sensors' ? <SensorsDetail /> : <SensorTrust />}
            {tab !== 'sensors' && (
              <>
                <div className="stack-gap" />
                <ActiveMode />
              </>
            )}
          </div>
          <div className="stack stack-right">
            <NavStatus />
            <AlertPanel />
            <div className="stack-gap" />
            {tab === 'compare' ? <CompareChart /> : <TrustOverTime />}
          </div>
          <MapControls />
          <div className="bottom-center"><SourceChain /></div>
        </>
      )}
      {flying ? <FlightBar /> : <ReplayBar />}
    </div>
  )
}
