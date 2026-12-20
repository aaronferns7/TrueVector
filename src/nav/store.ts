import { useSyncExternalStore } from 'react'
import { DURATION } from '../data/scenario'

export type Tab = 'navigation' | 'sensors' | 'compare'
export type ViewPreset = 'chase' | 'top' | 'orbit'

export interface NavState {
  t: number
  playing: boolean
  speed: number
  focus: boolean
  tab: Tab
  follow: boolean
  view: ViewPreset
  viewNonce: number // bumps when a preset is (re)applied
  azimuth: number // camera heading, radians (0 = looking north)
  whyOpen: boolean
  manual: boolean // user is flying (Take control)
  mt: number // sim seconds since taking control
}

let state: NavState = {
  t: 0,
  playing: true,
  speed: 10,
  focus: false,
  tab: 'navigation',
  follow: true,
  view: 'chase',
  viewNonce: 0,
  azimuth: 0,
  whyOpen: false,
  manual: false,
  mt: 0,
}

const listeners = new Set<() => void>()
const emit = () => listeners.forEach((l) => l())

export const nav = {
  get: () => state,
  set(patch: Partial<NavState>) {
    state = { ...state, ...patch }
    emit()
  },
  subscribe(l: () => void) {
    listeners.add(l)
    return () => listeners.delete(l)
  },
  seek(t: number) {
    nav.set({ t: Math.max(0, Math.min(DURATION, t)) })
  },
  applyView(view: ViewPreset) {
    nav.set({ view, follow: true, viewNonce: state.viewNonce + 1 })
  },
}

/** Re-renders only when the selected value changes. */
export function useNav<T>(sel: (s: NavState) => T): T {
  return useSyncExternalStore(nav.subscribe, () => sel(state))
}

// Playback clock. The sim runs at 1 Hz; `speed` multiplies real time.
let last = 0
let raf = 0
function tick(now: number) {
  const dt = last ? Math.min(0.1, (now - last) / 1000) : 0
  last = now
  if (state.playing && !state.manual) {
    const t = state.t + dt * state.speed
    if (t >= DURATION) nav.set({ t: DURATION, playing: false })
    else {
      // write without notifying every frame; consumers that need per-frame time read nav.get()
      state = { ...state, t }
      if (Math.floor(t * 4) !== Math.floor((t - dt * state.speed) * 4)) emit()
    }
  }
  raf = requestAnimationFrame(tick)
}
export function startClock() {
  if (!raf) {
    last = 0
    raf = requestAnimationFrame(tick)
  }
  return () => {
    cancelAnimationFrame(raf)
    raf = 0
  }
}
