// Simulated replay of the demo scenario (scenarios/demo.yaml in the prototype plan).
// Everything here is mock data generated in the browser. When the team's
// results/demo.parquet exists, export it to the same Replay shape and swap it in.

export type SourceId = 'gps' | 'ins' | 'magnav' | 'vision' | 'terrain'
export const SOURCES: SourceId[] = ['gps', 'ins', 'magnav', 'vision', 'terrain']
export const SOURCE_LABEL: Record<SourceId, string> = {
  gps: 'GPS',
  ins: 'INS',
  magnav: 'MagNav',
  vision: 'Vision',
  terrain: 'Terrain',
}

export type GpsState = 'trusted' | 'down-weighted' | 'excluded' | 'jammed'
export type NavStatus = 'NORMAL' | 'DEGRADED' | 'SPOOF DETECTED'
export type Severity = 'ok' | 'caution' | 'alert'

export interface Vec2 { x: number; y: number }

export interface Step {
  t: number // seconds from start
  truth: Vec2
  ours: Vec2 // adaptive trust
  insOnly: Vec2
  magIns: Vec2
  fixed: Vec2 // fixed-weight fusion
  gps: Vec2 | null // what GPS reports (null when jammed)
  heading: number // radians, 0 = +y (north)
  trust: Record<SourceId, number>
  context: Record<SourceId, number>
  consistency: Record<SourceId, number>
  gpsState: GpsState
  status: NavStatus
  radiusM: number // confidence radius, metres
  errM: { insOnly: number; magIns: number; fixed: number; ours: number }
  primary: [SourceId, SourceId]
  flatMag: number // 0..1, how flat the magnetic map is under the aircraft
  night: boolean
}

export interface ReplayEvent {
  t: number
  kind: 'jam' | 'restore' | 'warn' | 'spoof' | 'readmit' | 'night' | 'flat' | 'informative' | 'start' | 'trusted'
  severity: Severity
  title: string
  detail: string
  why: string
  marker?: string // short label for the timeline
}

/** 1 world unit = 100 m. */
export const UNIT_M = 100
export const DURATION = 25 * 60
export const SPEED_UNITS = 1.2 // 120 m/s

export const T = {
  jam: 300,
  gpsBack: 600,
  spoof: 630,
  warn: 655,
  exclude: 675,
  spoofEnd: 840,
  readmit: 880,
  fullTrust: 1380,
  night: 900,
  flat: 1080,
  flatEnd: 1320,
  informative: 1345,
}

export const EVENTS: ReplayEvent[] = [
  { t: 0, kind: 'start', severity: 'ok', title: 'All sources consistent', detail: 'GPS + INS leading', why: 'Every sensor agrees with the others, so GPS, the most precise source, leads.' },
  { t: T.jam, kind: 'jam', severity: 'caution', title: 'GPS jammed', detail: 'No signal. MagNav and Vision leading', why: 'The GPS receiver lost all satellites at once, which is the signature of jamming. The other sources take over.', marker: 'Jam' },
  { t: T.gpsBack, kind: 'restore', severity: 'ok', title: 'GPS signal restored', detail: 'Re-checking against other sensors', why: 'Satellites are back. GPS has to agree with the other sensors before it is fully trusted again.' },
  { t: T.warn, kind: 'warn', severity: 'caution', title: 'GPS disagreeing', detail: 'GPS down-weighted', why: 'GPS is drifting away from MagNav, Vision and Terrain, which all agree with each other. Its weight is being reduced.' },
  { t: T.exclude, kind: 'spoof', severity: 'alert', title: 'GPS spoofing detected', detail: 'GPS excluded. Holding the true path', why: 'GPS failed its consistency check repeatedly while the other sources agreed. A slow, steady drag like this is the signature of spoofing, so GPS is excluded.', marker: 'Spoof' },
  { t: T.readmit, kind: 'readmit', severity: 'ok', title: 'GPS readmitted', detail: 'Checks passing, on probation', why: 'GPS has agreed with the other sensors for 40 seconds. After a spoof it stays on low weight for a long probation before it leads again.' },
  { t: T.night, kind: 'night', severity: 'caution', title: 'Night: Vision unavailable', detail: 'MagNav and Terrain carry on', why: 'The camera cannot see enough ground features in the dark, so Vision is given no weight.', marker: 'Night' },
  { t: T.flat, kind: 'flat', severity: 'caution', title: 'Flat magnetic region', detail: 'MagNav weakened, confidence lower', why: 'The magnetic map barely changes here, so MagNav cannot pin down position. Its weight drops and the confidence ring grows honestly.', marker: 'Flat map' },
  { t: T.fullTrust, kind: 'trusted', severity: 'ok', title: 'GPS fully trusted again', detail: 'All available sources consistent', why: 'GPS has agreed with the other sensors for over eight minutes, so its probation ends and it leads again.' },
  { t: T.informative, kind: 'informative', severity: 'ok', title: 'Magnetic map informative again', detail: 'MagNav trust recovering', why: 'The magnetic map has strong features again, so MagNav regains weight and the confidence ring shrinks.' },
]

// ---------- helpers ----------
const clamp = (v: number, a = 0, b = 1) => Math.min(b, Math.max(a, v))
const smooth = (e0: number, e1: number, x: number) => {
  const k = clamp((x - e0) / (e1 - e0))
  return k * k * (3 - 2 * k)
}
// deterministic pseudo-random noise
function rng(seed: number) {
  let s = seed >>> 0
  return () => {
    s = (s * 1664525 + 1013904223) >>> 0
    return s / 4294967296
  }
}
const lerp = (a: number, b: number, k: number) => a + (b - a) * k

export const START = { x: -620, y: -760 }

export function headingAt(t: number) {
  return (
    Math.PI / 4 +
    0.38 * Math.sin(t / 170) +
    0.22 * Math.sin(t / 61 + 1.3) +
    0.12 * Math.sin(t / 23 + 0.4)
  )
}

/** How flat the magnetic map is at time t (1 = flat). */
function flatness(t: number) {
  return smooth(T.flat - 25, T.flat + 20, t) * (1 - smooth(T.flatEnd - 10, T.informative, t))
}

function buildReplay(): Step[] {
  const r = rng(7)
  const steps: Step[] = []
  let x = START.x
  let y = START.y
  let rwx = 0, rwy = 0 // INS random walk
  let tr: Record<SourceId, number> = { gps: 0.95, ins: 0.9, magnav: 0.8, vision: 0.85, terrain: 0.6 }
  let fixedLag = { x: 0, y: 0 }

  for (let t = 0; t <= DURATION; t++) {
    const hd = headingAt(t)
    if (t > 0) {
      x += Math.sin(hd) * SPEED_UNITS
      y += Math.cos(hd) * SPEED_UNITS
    }
    const truth = { x, y }
    const night = t >= T.night
    const flat = flatness(t)

    // --- context and consistency per source ---
    const jammed = t >= T.jam && t < T.gpsBack
    const spoofTau = t - T.spoof
    const spoofing = t >= T.spoof && t < T.spoofEnd
    const spoofMag = spoofing
      ? 0.06 * spoofTau + 0.0002 * spoofTau * spoofTau
      : t >= T.spoofEnd
        ? Math.max(0, (0.06 * 210 + 0.0002 * 210 * 210) * (1 - (t - T.spoofEnd) / 25))
        : 0
    const perp = { x: -Math.cos(hd), y: Math.sin(hd) } // to the left of the track
    const gpsPos = jammed ? null : { x: x + perp.x * spoofMag + (r() - 0.5) * 0.15, y: y + perp.y * spoofMag + (r() - 0.5) * 0.15 }

    const terrainRough = 0.55 + 0.15 * Math.sin(t / 47) + 0.05 * Math.sin(t / 11)
    const context: Record<SourceId, number> = {
      gps: jammed ? 0 : 1,
      ins: 0.95 - 0.1 * smooth(T.jam, T.jam + 600, t) + 0.05 * smooth(T.readmit, T.readmit + 60, t),
      magnav: 0.85 - 0.6 * flat,
      vision: 0.92 * (1 - smooth(T.night, T.night + 20, t)),
      terrain: clamp(terrainRough + 0.08),
    }
    const gpsConsistency = t < T.spoof + 20
      ? 0.97
      : t < T.spoofEnd + 30
        ? clamp(1 - smooth(T.spoof + 15, T.exclude, t))
        : 0.97 * smooth(T.spoofEnd + 25, T.readmit, t)
    const consistency: Record<SourceId, number> = {
      gps: jammed ? 0 : gpsConsistency,
      ins: 0.96,
      magnav: 0.94 + 0.03 * Math.sin(t / 37),
      vision: 0.95 + 0.02 * Math.sin(t / 29),
      terrain: 0.9 + 0.05 * Math.sin(t / 53),
    }

    // GPS state machine (with hysteresis on readmission)
    let gpsState: GpsState = 'trusted'
    if (jammed) gpsState = 'jammed'
    else if (t >= T.exclude && t < T.readmit) gpsState = 'excluded'
    else if (t >= T.warn && t < T.exclude) gpsState = 'down-weighted'
    else if (t >= T.gpsBack && t < T.gpsBack + 25) gpsState = 'down-weighted'
    else if (t >= T.readmit && t < T.fullTrust) gpsState = 'down-weighted'

    // target trust = context x consistency, then smoothed (the engine doesn't flip instantly)
    const target: Record<SourceId, number> = {
      gps: gpsState === 'excluded' || gpsState === 'jammed'
        ? 0
        : context.gps * consistency.gps * (t >= T.readmit && t < T.fullTrust + 40 ? 0.36 + 0.62 * smooth(T.fullTrust - 20, T.fullTrust + 40, t) : 0.98),
      ins: context.ins * consistency.ins,
      magnav: context.magnav * consistency.magnav,
      vision: context.vision * consistency.vision,
      terrain: context.terrain * consistency.terrain,
    }
    const next = { ...tr }
    for (const s of SOURCES) {
      const rate = s === 'gps' && target.gps === 0 ? 0.35 : 0.08
      next[s] = clamp(lerp(tr[s], target[s], rate) + (r() - 0.5) * 0.004)
    }
    tr = next

    // --- confidence and errors ---
    const info = tr.gps * 10 + tr.ins * 1 + tr.magnav * 3 + tr.vision * 3 + tr.terrain * 2
    const radiusM = 160 / Math.sqrt(Math.max(info, 1))
    const errOurs = radiusM * (0.55 + 0.08 * Math.sin(t / 19) + 0.04 * Math.sin(t / 7)) + (spoofing && t < T.exclude ? (t - T.spoof) * 1.2 : 0)

    // INS-only: drifts from the start
    rwx += (r() - 0.5) * 0.05
    rwy += (r() - 0.5) * 0.05
    const insDrift = 1.9e-5 * t * t
    const insOnly = { x: x + insDrift * Math.cos(0.7) + rwx, y: y + insDrift * Math.sin(0.7) + rwy }

    // MagNav + INS: bounded, worse over flat map
    const magErr = (2.2 + 6 * flat) * (0.8 + 0.2 * Math.sin(t / 31))
    const magIns = { x: x + magErr * Math.cos(t / 90), y: y + magErr * Math.sin(t / 90) }

    // Fixed weights: trusts GPS as much as always, so it gets dragged by the spoof
    const fixedTarget = jammed
      ? { x: perp.x * 1.6, y: perp.y * 1.6 }
      : { x: perp.x * spoofMag * 0.82, y: perp.y * spoofMag * 0.82 }
    fixedLag = { x: lerp(fixedLag.x, fixedTarget.x, 0.05), y: lerp(fixedLag.y, fixedTarget.y, 0.05) }
    const fixed = { x: x + fixedLag.x + 0.22 + 0.06 * Math.sin(t / 13), y: y + fixedLag.y + 0.12 + 0.06 * Math.cos(t / 17) }

    const ang = t / 40
    const oursOff = errOurs / UNIT_M
    const ours = { x: x + Math.cos(ang) * oursOff, y: y + Math.sin(ang) * oursOff }

    const dist = (p: Vec2) => Math.hypot(p.x - x, p.y - y) * UNIT_M

    let status: NavStatus = 'NORMAL'
    if (gpsState === 'excluded') status = 'SPOOF DETECTED'
    else if (jammed || flat > 0.5 || radiusM > 58) status = 'DEGRADED'

    const ranked = [...SOURCES].filter((s) => s !== 'ins').sort((a, b) => tr[b] - tr[a])
    const primary: [SourceId, SourceId] = tr.gps > 0.7 ? ['gps', 'ins'] : [ranked[0], ranked[1]]

    steps.push({
      t, truth, ours, insOnly, magIns, fixed, gps: gpsPos, heading: hd,
      trust: tr, context, consistency, gpsState, status, radiusM,
      errM: { insOnly: dist(insOnly), magIns: dist(magIns), fixed: dist(fixed), ours: dist(ours) },
      primary, flatMag: flat, night,
    })
  }
  return steps
}

export const REPLAY: Step[] = buildReplay()

export function stepAt(t: number): Step {
  const i = Math.max(0, Math.min(REPLAY.length - 1, Math.floor(t)))
  return REPLAY[i]
}

/** Interpolated position for smooth motion between 1 Hz samples. */
export function lerpPos(t: number, key: 'truth' | 'ours' | 'insOnly' | 'magIns' | 'fixed'): Vec2 {
  const i = Math.max(0, Math.min(REPLAY.length - 2, Math.floor(t)))
  const k = clamp(t - i)
  const a = REPLAY[i][key], b = REPLAY[i + 1][key]
  return { x: lerp(a.x, b.x, k), y: lerp(a.y, b.y, k) }
}

export function currentEvent(t: number): ReplayEvent {
  let e = EVENTS[0]
  for (const ev of EVENTS) if (ev.t <= t) e = ev
  return e
}

export function severityOf(v: number): Severity {
  return v >= 0.7 ? 'ok' : v >= 0.3 ? 'caution' : 'alert'
}

export function radiusLabel(m: number) {
  return m < 42 ? 'Small' : m < 60 ? 'Medium' : 'Large'
}

export const fmtTime = (t: number) => {
  const m = Math.floor(t / 60)
  const s = Math.floor(t % 60)
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
}
