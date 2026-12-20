// "Take control" mode: the user flies the aircraft with WASD / arrow keys and the trust engine
// runs live. Sensor outputs change with the zones the aircraft flies through (jamming, spoofing,
// cloud cover, flat magnetic map). Everything here is simulated in the browser, like the replay.

import {
  EVENTS, SOURCES, T, UNIT_M, lerpPos, stepAt,
  type GpsState, type NavStatus, type ReplayEvent, type SourceId, type Step, type Vec2,
} from '../data/scenario'
import { FLIGHT_AGL, TERRAIN_SIZE, heightAt } from './terrain'
import { nav } from './store'

// ---------- zones ----------
export type ZoneKind = 'jam' | 'spoof' | 'cloud' | 'flat'
export interface Zone { id: string; kind: ZoneKind; c: Vec2; r: number; label: string }

const along = (t: number, side = 0): Vec2 => {
  // a point on the demo route, pushed `side` units to the left of the track
  const s = stepAt(t)
  return { x: s.truth.x - Math.cos(s.heading) * side, y: s.truth.y + Math.sin(s.heading) * side }
}

/** Zones sit along the demo route, so flying straight on tells the same story as the replay. */
export const ZONES: Zone[] = [
  { id: 'jam-1', kind: 'jam', c: along(420), r: 95, label: 'GPS jamming' },
  { id: 'spoof-1', kind: 'spoof', c: along(720, 25), r: 120, label: 'GPS spoofing' },
  { id: 'cloud-1', kind: 'cloud', c: along(960, -20), r: 110, label: 'Cloud cover' },
  // the flat magnetic region is the one already drawn on the terrain
  { id: 'flat-1', kind: 'flat', c: stepAt((T.flat + T.flatEnd) / 2).truth, r: 230, label: 'Flat magnetic map' },
  // a couple off the route, for anyone who wanders
  { id: 'jam-2', kind: 'jam', c: along(250, 260), r: 80, label: 'GPS jamming' },
  { id: 'spoof-2', kind: 'spoof', c: along(560, -300), r: 100, label: 'GPS spoofing' },
]

const clamp = (v: number, a = 0, b = 1) => Math.min(b, Math.max(a, v))
const smooth = (e0: number, e1: number, x: number) => {
  const k = clamp((x - e0) / (e1 - e0))
  return k * k * (3 - 2 * k)
}
const lerp = (a: number, b: number, k: number) => a + (b - a) * k
const dist = (a: Vec2, b: Vec2) => Math.hypot(a.x - b.x, a.y - b.y)

/** 0..1, how deep inside zones of this kind a point is (1 = well inside). */
function zoneDepth(p: Vec2, kind: ZoneKind) {
  let d = 0
  for (const z of ZONES) if (z.kind === kind) d = Math.max(d, 1 - smooth(z.r * 0.6, z.r, dist(p, z.c)))
  return d
}
function zoneAt(p: Vec2): Zone | null {
  for (const z of ZONES) if (dist(p, z.c) < z.r) return z
  return null
}

// ---------- flight model ----------
const TIME_SCALE = 10 // sim seconds per real second, same as the replay's default 10x
const SPD_MIN = 0.8, SPD_MAX = 2.0, SPD_START = 1.2 // world units per sim second (1.2 = 120 m/s)
const TURN_RATE = 0.42 // rad per real second at full stick
const EDGE = TERRAIN_SIZE / 2 - 120

const ev = (kind: ReplayEvent['kind'], patch: Partial<ReplayEvent> = {}): ReplayEvent => {
  const base = EVENTS.find((e) => e.kind === kind) ?? EVENTS[0]
  return { ...base, ...patch }
}

interface Sim {
  mt: number // sim seconds since taking control
  truth: Vec2
  heading: number
  speed: number
  turn: number // smoothed stick, -1..1
  alt: number
  trust: Record<SourceId, number>
  gpsState: GpsState
  gpsOff: Vec2 // current spoof offset, world units
  spoofTau: number // sim seconds spent being spoofed
  lowCons: number // sim seconds GPS has failed its check
  goodCons: number // sim seconds GPS has passed its check since trouble
  probation: number // sim seconds of probation left
  jammedFor: number
  backFor: number
  insDrift: number
  fixedLag: Vec2
  step: Step
  event: ReplayEvent
  history: Step[] // one per sim second
  trail: (Vec2 & { h: number })[]
  zone: Zone | null
  edge: boolean
}

let sim: Sim | null = null
const keys = new Set<string>()
let raf = 0
let last = 0

function stepFrom(s: Sim, gps: Vec2 | null, context: Record<SourceId, number>, consistency: Record<SourceId, number>, flat: number): Step {
  const tr = s.trust
  const info = tr.gps * 10 + tr.ins * 1 + tr.magnav * 3 + tr.vision * 3 + tr.terrain * 2
  const radiusM = 160 / Math.sqrt(Math.max(info, 1))
  const spoofLeak = s.gpsState === 'down-weighted' && s.spoofTau > 0 ? Math.min(60, s.spoofTau * 1.2) : 0
  const errOurs = radiusM * (0.55 + 0.08 * Math.sin(s.mt / 19)) + spoofLeak
  const ang = s.mt / 40
  const ours = { x: s.truth.x + Math.cos(ang) * errOurs / UNIT_M, y: s.truth.y + Math.sin(ang) * errOurs / UNIT_M }
  const insOnly = { x: s.truth.x + s.insDrift * Math.cos(0.7), y: s.truth.y + s.insDrift * Math.sin(0.7) }
  const magErr = (2.2 + 6 * flat) * (0.8 + 0.2 * Math.sin(s.mt / 31))
  const magIns = { x: s.truth.x + magErr * Math.cos(s.mt / 90), y: s.truth.y + magErr * Math.sin(s.mt / 90) }
  const fixed = { x: s.truth.x + s.fixedLag.x + 0.22, y: s.truth.y + s.fixedLag.y + 0.12 }
  const d = (p: Vec2) => dist(p, s.truth) * UNIT_M

  let status: NavStatus = 'NORMAL'
  if (s.gpsState === 'excluded') status = 'SPOOF DETECTED'
  else if (s.gpsState === 'jammed' || flat > 0.5 || radiusM > 58) status = 'DEGRADED'
  const ranked = [...SOURCES].filter((x) => x !== 'ins').sort((a, b) => tr[b] - tr[a])
  const primary: [SourceId, SourceId] = tr.gps > 0.7 ? ['gps', 'ins'] : [ranked[0], ranked[1]]

  return {
    t: s.mt, truth: { ...s.truth }, ours, insOnly, magIns, fixed, gps, heading: s.heading,
    trust: { ...tr }, context, consistency, gpsState: s.gpsState, status, radiusM,
    errM: { insOnly: d(insOnly), magIns: d(magIns), fixed: d(fixed), ours: d(ours) },
    primary, flatMag: flat, night: zoneDepth(s.truth, 'cloud') > 0.5,
  }
}

/** One sim second of the trust engine. */
function engineTick(s: Sim) {
  const p = s.truth
  const jam = zoneDepth(p, 'jam') > 0.35
  const spoof = zoneDepth(p, 'spoof')
  const cloud = zoneDepth(p, 'cloud')
  const flat = zoneDepth(p, 'flat')
  const perp = { x: -Math.cos(s.heading), y: Math.sin(s.heading) }

  // spoofer drags the reported position sideways while you're inside; it lets go once you leave
  if (spoof > 0.2 && !jam) {
    s.spoofTau += 1
    const mag = 0.06 * s.spoofTau + 0.0002 * s.spoofTau * s.spoofTau
    s.gpsOff = { x: lerp(s.gpsOff.x, perp.x * mag, 0.3), y: lerp(s.gpsOff.y, perp.y * mag, 0.3) }
  } else {
    s.spoofTau = Math.max(0, s.spoofTau - 4)
    s.gpsOff = { x: s.gpsOff.x * 0.85, y: s.gpsOff.y * 0.85 }
  }
  const gps = jam ? null : { x: p.x + s.gpsOff.x + (Math.random() - 0.5) * 0.15, y: p.y + s.gpsOff.y + (Math.random() - 0.5) * 0.15 }
  const offM = Math.hypot(s.gpsOff.x, s.gpsOff.y) * UNIT_M

  const prevState = s.gpsState
  const context: Record<SourceId, number> = {
    gps: jam ? 0 : 1,
    ins: clamp(0.95 - 0.1 * smooth(0, 600, s.jammedFor)),
    magnav: 0.85 - 0.6 * flat,
    vision: 0.92 * (1 - cloud),
    terrain: clamp(0.63 + 0.15 * Math.sin(s.mt / 47) + 0.05 * Math.sin(s.mt / 11)),
  }
  // GPS consistency: how far it sits from where MagNav, Vision and Terrain put us
  const gpsCons = jam ? 0 : clamp(1 - (offM - 40) / 160)
  const consistency: Record<SourceId, number> = {
    gps: gpsCons * 0.97,
    ins: 0.96,
    magnav: 0.94 + 0.03 * Math.sin(s.mt / 37),
    vision: 0.95 + 0.02 * Math.sin(s.mt / 29),
    terrain: 0.9 + 0.05 * Math.sin(s.mt / 53),
  }

  // GPS state machine, with hysteresis on readmission (mirrors the replay's rules)
  if (jam) {
    s.gpsState = 'jammed'
    s.jammedFor += 1
    s.lowCons = 0
    s.goodCons = 0
    s.backFor = 0
  } else {
    if (prevState === 'jammed') s.backFor = 0
    s.backFor += 1
    if (gpsCons < 0.6) {
      s.lowCons += 1
      s.goodCons = 0
    } else {
      s.goodCons += 1
      s.lowCons = Math.max(0, s.lowCons - 1)
    }
    if (s.gpsState === 'excluded') {
      if (s.goodCons >= 40) {
        s.gpsState = 'down-weighted'
        s.probation = 240
        s.lowCons = 0
      }
    } else if (s.lowCons >= 20) s.gpsState = 'excluded'
    else if (s.lowCons >= 3) s.gpsState = 'down-weighted'
    else if (s.backFor < 25) s.gpsState = 'down-weighted'
    else if (s.probation > 0) {
      s.probation -= 1
      s.gpsState = 'down-weighted'
    } else s.gpsState = 'trusted'
  }
  if (!jam) s.jammedFor = Math.max(0, s.jammedFor - 2)

  const onProbation = s.probation > 0
  const target: Record<SourceId, number> = {
    gps: s.gpsState === 'excluded' || s.gpsState === 'jammed'
      ? 0
      : context.gps * consistency.gps * (onProbation ? 0.36 + 0.62 * (1 - s.probation / 240) : s.gpsState === 'down-weighted' ? 0.6 : 0.98),
    ins: context.ins * consistency.ins,
    magnav: context.magnav * consistency.magnav,
    vision: context.vision * consistency.vision,
    terrain: context.terrain * consistency.terrain,
  }
  const next = { ...s.trust }
  for (const id of SOURCES) {
    const rate = id === 'gps' && target.gps === 0 ? 0.35 : 0.08
    next[id] = clamp(lerp(s.trust[id], target[id], rate) + (Math.random() - 0.5) * 0.004)
  }
  s.trust = next

  // baselines for the Compare tab
  s.insDrift += 0.004 + s.insDrift * 0.0025
  const fixedTarget = jam ? { x: perp.x * 1.6, y: perp.y * 1.6 } : { x: s.gpsOff.x * 0.82, y: s.gpsOff.y * 0.82 }
  s.fixedLag = { x: lerp(s.fixedLag.x, fixedTarget.x, 0.05), y: lerp(s.fixedLag.y, fixedTarget.y, 0.05) }

  const prevStep = s.step
  s.step = stepFrom(s, gps, context, consistency, flat)
  s.history.push(s.step)
  if (s.history.length > 3600) s.history.shift()

  // alerts on transitions
  const was = prevStep
  const now = s.step
  const at = { t: s.mt }
  if (now.gpsState !== was.gpsState) {
    if (now.gpsState === 'jammed') s.event = ev('jam', at)
    else if (now.gpsState === 'excluded') s.event = ev('spoof', at)
    else if (was.gpsState === 'jammed') s.event = ev('restore', at)
    else if (was.gpsState === 'excluded') s.event = ev('readmit', at)
    else if (now.gpsState === 'down-weighted' && s.lowCons > 0) s.event = ev('warn', at)
    else if (now.gpsState === 'trusted') s.event = ev('trusted', { ...at, why: 'GPS has agreed with the other sensors long enough, so it leads again.' })
  } else if (now.night && !was.night) {
    s.event = ev('night', { ...at, title: 'Cloud cover: Vision unavailable', why: 'The camera cannot see the ground through cloud, so Vision is given no weight until you are clear of it.' })
  } else if (!now.night && was.night) {
    s.event = ev('start', { ...at, title: 'Clear of cloud', detail: 'Vision trust recovering', why: 'The camera can see ground features again, so Vision regains weight.' })
  } else if (now.flatMag > 0.5 && was.flatMag <= 0.5) s.event = ev('flat', at)
  else if (now.flatMag <= 0.5 && was.flatMag > 0.5) s.event = ev('informative', at)
}

function frame(nowMs: number) {
  const s = sim
  if (!s) return
  const dtReal = last ? Math.min(0.1, (nowMs - last) / 1000) : 0
  last = nowMs
  const playing = nav.get().playing
  if (playing && dtReal > 0) {
    const left = keys.has('a') || keys.has('arrowleft')
    const right = keys.has('d') || keys.has('arrowright')
    const up = keys.has('w') || keys.has('arrowup')
    const down = keys.has('s') || keys.has('arrowdown')
    const stick = (right ? 1 : 0) - (left ? 1 : 0)
    s.turn = lerp(s.turn, stick, Math.min(1, dtReal * 5))
    s.heading += s.turn * TURN_RATE * dtReal
    // near the edge of the map, steer back toward the middle
    s.edge = Math.abs(s.truth.x) > EDGE || Math.abs(s.truth.y) > EDGE
    if (s.edge) {
      const toC = Math.atan2(-s.truth.x, -s.truth.y)
      let dh = toC - s.heading
      dh = Math.atan2(Math.sin(dh), Math.cos(dh))
      s.heading += Math.sign(dh) * Math.min(Math.abs(dh), 0.8 * dtReal)
    }
    if (up) s.speed = Math.min(SPD_MAX, s.speed + 0.5 * dtReal)
    if (down) s.speed = Math.max(SPD_MIN, s.speed - 0.5 * dtReal)

    const dt = dtReal * TIME_SCALE
    const prevSec = Math.floor(s.mt)
    s.mt += dt
    s.truth = { x: s.truth.x + Math.sin(s.heading) * s.speed * dt, y: s.truth.y + Math.cos(s.heading) * s.speed * dt }
    // keep clear of the terrain just ahead
    let ground = heightAt(s.truth.x, s.truth.y)
    for (let k = 1; k <= 4; k++) ground = Math.max(ground, heightAt(s.truth.x + Math.sin(s.heading) * k * 10, s.truth.y + Math.cos(s.heading) * k * 10))
    s.alt = lerp(s.alt, ground + FLIGHT_AGL, Math.min(1, dtReal * 1.2))
    s.zone = zoneAt(s.truth)

    for (let k = prevSec; k < Math.floor(s.mt); k++) engineTick(s)
    if (Math.floor(s.mt) !== prevSec) {
      s.trail.push({ ...posNow(), h: s.alt })
      if (s.trail.length > 4000) s.trail.shift()
    }
    nav.set({ mt: s.mt })
  }
  raf = requestAnimationFrame(frame)
}

const FLIGHT_KEYS = new Set(['w', 'a', 's', 'd', 'arrowup', 'arrowdown', 'arrowleft', 'arrowright'])
const onDown = (e: KeyboardEvent) => {
  const k = e.key.toLowerCase()
  if (!FLIGHT_KEYS.has(k)) return
  e.preventDefault()
  keys.add(k)
}
const onUp = (e: KeyboardEvent) => keys.delete(e.key.toLowerCase())
const onBlur = () => keys.clear()

/** Position the aircraft is drawn at: the fused estimate, interpolated within the current second. */
function posNow(): Vec2 {
  const s = sim!
  const o = s.step.ours, tr = s.step.truth
  return { x: s.truth.x + (o.x - tr.x), y: s.truth.y + (o.y - tr.y) }
}

export const manual = {
  isOn: () => sim !== null,
  start() {
    if (sim) return
    const n = nav.get()
    const t = n.t
    const st = stepAt(t)
    const truth = lerpPos(t, 'truth')
    const s: Sim = {
      mt: 0, truth, heading: st.heading, speed: SPD_START, turn: 0,
      alt: heightAt(truth.x, truth.y) + FLIGHT_AGL,
      trust: { ...st.trust }, gpsState: st.gpsState === 'excluded' || st.gpsState === 'jammed' ? 'down-weighted' : st.gpsState,
      gpsOff: { x: 0, y: 0 }, spoofTau: 0, lowCons: 0, goodCons: 0, probation: 0, jammedFor: 0, backFor: 30,
      insDrift: 0, fixedLag: { x: 0, y: 0 },
      step: st, event: EVENTS[0],
      history: [], trail: [], zone: null, edge: false,
    }
    sim = s
    engineTick(s)
    s.event = ev('start', { t: 0, title: 'You have control', detail: 'Fly into a zone and watch the sensors react', why: 'Steer with A / D or the left and right arrows, and change speed with W / S or up and down. The marked zones jam or spoof GPS, hide the ground under cloud, or flatten the magnetic map.' })
    s.trail.push({ ...posNow(), h: s.alt })
    keys.clear()
    window.addEventListener('keydown', onDown)
    window.addEventListener('keyup', onUp)
    window.addEventListener('blur', onBlur)
    last = 0
    raf = requestAnimationFrame(frame)
    nav.set({ manual: true, mt: 0, playing: true, follow: true })
    nav.applyView('chase')
  },
  stop() {
    if (!sim) return
    cancelAnimationFrame(raf)
    window.removeEventListener('keydown', onDown)
    window.removeEventListener('keyup', onUp)
    window.removeEventListener('blur', onBlur)
    keys.clear()
    sim = null
    nav.set({ manual: false, playing: false, follow: true })
  },
  /** For on-screen buttons on touch screens. */
  press(k: string, on: boolean) {
    if (on) keys.add(k)
    else keys.delete(k)
  },
  step: (): Step => sim!.step,
  event: (): ReplayEvent => sim!.event,
  history: (): Step[] => sim!.history,
  trail: (): (Vec2 & { h: number })[] => sim!.trail,
  pos: posNow,
  truth: (): Vec2 => sim!.truth,
  alt: () => sim!.alt,
  heading: () => sim!.heading,
  /** What GPS reports right now (null when jammed), following the aircraft smoothly. */
  gps(): Vec2 | null {
    const s = sim!
    if (s.step.gps === null) return null
    return { x: s.truth.x + s.gpsOff.x, y: s.truth.y + s.gpsOff.y }
  },
  gpsOffM: () => Math.hypot(sim!.gpsOff.x, sim!.gpsOff.y) * UNIT_M,
  hud: () => {
    const s = sim!
    return { speedKt: Math.round(s.speed * UNIT_M * 1.944), headingDeg: Math.round(((s.heading * 180) / Math.PI % 360 + 360) % 360), zone: s.zone, edge: s.edge }
  },
}
