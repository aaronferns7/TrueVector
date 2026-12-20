import { useEffect, useMemo, useRef } from 'react'
import { Canvas, useFrame, useThree } from '@react-three/fiber'
import { Html, Line, OrbitControls } from '@react-three/drei'
import { Bloom, EffectComposer, Vignette } from '@react-three/postprocessing'
import * as THREE from 'three'
import type { OrbitControls as OrbitControlsImpl } from 'three-stdlib'
import { REPLAY, T, lerpPos, stepAt, UNIT_M } from '../data/scenario'
import { FLIGHT_AGL, TERRAIN_SIZE, heightAt } from './terrain'
import { nav, useNav } from './store'
import { camApi } from './camApi'
import { manual, ZONES, type Zone } from './manual'

const BG = '#05080F'
const CYAN = new THREE.Color('#22E5FF')

// Smoothed flight altitude per replay step, so the track floats over ridges without bobbing.
const ALT: number[] = (() => {
  const raw = REPLAY.map((s) => heightAt(s.truth.x, s.truth.y))
  return raw.map((_, i) => {
    let m = 0
    for (let k = Math.max(0, i - 40); k < Math.min(raw.length, i + 40); k++) m = Math.max(m, raw[k])
    return m + FLIGHT_AGL
  })
})()
const altAt = (t: number) => {
  const i = Math.max(0, Math.min(ALT.length - 2, Math.floor(t)))
  const k = t - i
  return ALT[i] + (ALT[i + 1] - ALT[i]) * Math.min(1, Math.max(0, k))
}
// world: x -> x, sim y (north) -> -z
const toV3 = (p: { x: number; y: number }, h: number) => new THREE.Vector3(p.x, h, -p.y)

// Where the aircraft is: the replay, or the live flight when the user has taken control.
const planePos = (t: number) => (manual.isOn() ? toV3(manual.pos(), manual.alt()) : toV3(lerpPos(t, 'ours'), altAt(t)))
const planeHeading = (t: number) => {
  if (manual.isOn()) return manual.heading()
  const s = stepAt(t), s2 = stepAt(t + 1)
  return s.heading + (s2.heading - s.heading) * (t - Math.floor(t))
}
const stepNow = (t: number) => (manual.isOn() ? manual.step() : stepAt(t))

// Where the flat magnetic region sits on the map
const FLAT_CENTER = stepAt((T.flat + T.flatEnd) / 2).truth

// ---------------- Terrain ----------------
const terrainVert = /* glsl */ `
  varying vec3 vWorld;
  void main() {
    vec4 w = modelMatrix * vec4(position, 1.0);
    vWorld = w.xyz;
    gl_Position = projectionMatrix * viewMatrix * w;
  }
`
const terrainFrag = /* glsl */ `
  uniform vec3 uPlane;
  uniform vec2 uFlat;
  uniform float uFlatR;
  uniform float uFlatK;
  uniform float uTime;
  uniform vec3 uBg;
  varying vec3 vWorld;

  float lineAA(float v, float w) {
    float d = abs(fract(v - 0.5) - 0.5) / max(fwidth(v) * w, 1e-4);
    return 1.0 - min(d, 1.0);
  }
  void main() {
    float h = vWorld.y;
    // magnetic flatness dims the contours inside the flat region
    float df = length(vWorld.xz - uFlat);
    float flatMask = (1.0 - smoothstep(uFlatR * 0.6, uFlatR, df)) * uFlatK;

    float minor = lineAA(h / 2.0, 1.0);
    float major = lineAA(h / 11.0, 1.6);
    float grid = max(lineAA(vWorld.x / 10.0, 0.8), lineAA(vWorld.z / 10.0, 0.8));

    vec3 low = vec3(0.20, 0.30, 0.95);
    vec3 high = vec3(0.56, 0.40, 1.00);
    vec3 lineCol = mix(low, high, smoothstep(5.0, 70.0, h));

    // shimmer travels along contour lines where the magnetic map is informative
    float shimmer = 0.75 + 0.25 * sin(h * 0.9 - uTime * 1.6 + vWorld.x * 0.01);

    float dp = length(vWorld.xz - uPlane.xz);
    float spot = 0.35 + 0.9 * exp(-dp * dp / 9000.0);

    float c = (minor * 0.45 + major * 0.95) * shimmer * (1.0 - 0.75 * flatMask);
    float g = grid * 0.10 * (1.0 - 0.5 * flatMask);

    vec3 base = vec3(0.012, 0.022, 0.05) + vec3(0.01, 0.015, 0.04) * smoothstep(0.0, 50.0, h);
    // (guard against NaN, which bloom would smear across the screen)
    vec3 col = base + lineCol * (c * spot) + vec3(0.3, 0.45, 1.0) * g * spot;
    col += vec3(0.25, 0.1, 0.35) * flatMask * 0.06;

    float dist = length(vWorld - cameraPosition);
    float fog = smoothstep(220.0, 800.0, dist);
    col = clamp(col, 0.0, 4.0);
    gl_FragColor = vec4(mix(col, uBg, fog), 1.0);
  }
`

function Terrain() {
  const geo = useMemo(() => {
    const g = new THREE.PlaneGeometry(TERRAIN_SIZE, TERRAIN_SIZE, 420, 420)
    g.rotateX(-Math.PI / 2)
    const pos = g.attributes.position as THREE.BufferAttribute
    for (let i = 0; i < pos.count; i++) {
      const x = pos.getX(i), z = pos.getZ(i)
      pos.setY(i, heightAt(x, -z))
    }
    g.computeVertexNormals()
    return g
  }, [])
  const mat = useMemo(
    () =>
      new THREE.ShaderMaterial({
        vertexShader: terrainVert,
        fragmentShader: terrainFrag,
        uniforms: {
          uPlane: { value: new THREE.Vector3() },
          uFlat: { value: new THREE.Vector2(FLAT_CENTER.x, -FLAT_CENTER.y) },
          uFlatR: { value: 230 },
          uFlatK: { value: 0 },
          uTime: { value: 0 },
          uBg: { value: new THREE.Color(BG) },
        },
        extensions: { derivatives: true } as never,
      }),
    [],
  )
  useFrame((st) => {
    const t = nav.get().t
    const p = planePos(t)
    mat.uniforms.uPlane.value.set(p.x, 0, p.z)
    mat.uniforms.uTime.value = st.clock.elapsedTime
    // the flat region shows up as the aircraft approaches it, and stays visible afterwards
    // (when flying manually it is one of the zones, so it is always shown)
    mat.uniforms.uFlatK.value = manual.isOn() ? 1 : Math.min(1, Math.max(0, (t - (T.flat - 200)) / 200))
  })
  return <mesh geometry={geo} material={mat} />
}

// ---------------- Tracks ----------------
type TrackKey = 'ours' | 'truth' | 'insOnly' | 'fixed' | 'magIns'
function Track({ k, color, width, visible = true, opacity = 1, dashed = false }: { k: TrackKey; color: string; width: number; visible?: boolean; opacity?: number; dashed?: boolean }) {
  const pts = useMemo(() => REPLAY.map((s, i) => toV3(s[k], ALT[i] + (k === 'ours' ? 0 : -0.4))), [k])
  const ref = useRef<any>(null)
  useFrame(() => {
    const g = ref.current?.geometry
    if (g) g.instanceCount = Math.max(1, Math.floor(nav.get().t))
  })
  return (
    <Line ref={ref} points={pts} color={color} lineWidth={width} transparent opacity={opacity} visible={visible} dashed={dashed} dashSize={3} gapSize={2} toneMapped={false} />
  )
}

function SpoofTrack() {
  // fake GPS positions from the start of the spoof to the end of its fade-out
  const from = T.spoof, to = T.spoofEnd + 25
  const pts = useMemo(() => {
    const out: THREE.Vector3[] = []
    for (let t = from; t <= to; t++) {
      const s = REPLAY[t]
      if (s.gps) out.push(toV3(s.gps, ALT[t]))
    }
    return out
  }, [])
  const ref = useRef<any>(null)
  const group = useRef<THREE.Group>(null)
  const dot = useRef<THREE.Mesh>(null)
  const link = useRef<any>(null)
  useFrame((st) => {
    const t = nav.get().t
    const active = t >= T.spoof && t < T.spoofEnd + 25
    if (group.current) group.current.visible = active
    if (!active) return
    const n = Math.floor(t) - from
    if (ref.current) ref.current.geometry.instanceCount = Math.max(1, n)
    const s = stepAt(t)
    if (s.gps && dot.current) {
      const p = toV3(s.gps, altAt(t))
      dot.current.position.copy(p)
      dot.current.scale.setScalar(1 + 0.25 * Math.sin(st.clock.elapsedTime * 5))
      const o = lerpPos(t, 'ours')
      const a = toV3(o, altAt(t))
      if (link.current) link.current.geometry.setPositions([a.x, a.y, a.z, p.x, p.y, p.z])
    }
  })
  return (
    <group ref={group} visible={false}>
      <Line ref={ref} points={pts} color="#FF3D6E" lineWidth={3} dashed dashSize={2.5} gapSize={2} toneMapped={false} />
      <Line ref={link} points={[[0, 0, 0], [1, 0, 0]]} color="#ffffff" lineWidth={1} transparent opacity={0.45} dashed dashSize={1} gapSize={1.2} />
      <mesh ref={dot}>
        <sphereGeometry args={[0.9, 20, 20]} />
        <meshBasicMaterial color="#FF3D6E" toneMapped={false} />
      </mesh>
    </group>
  )
}

/** Positions the "Fake GPS" tag (a DOM element in NavView) over the fake GPS dot. */
function SpoofLabel() {
  const { camera, size } = useThree()
  const v = useMemo(() => new THREE.Vector3(), [])
  useFrame(() => {
    const el = document.getElementById('spoof-tag')
    if (!el) return
    const t = nav.get().t
    let gps: { x: number; y: number } | null
    let h: number
    let off: number
    if (manual.isOn()) {
      gps = manual.gps()
      h = manual.alt()
      off = manual.gpsOffM()
      if (off < 60) gps = null
    } else {
      const s = stepAt(t)
      gps = t >= T.spoof + 8 && t < T.spoofEnd + 20 ? s.gps : null
      h = altAt(t)
      off = gps ? Math.hypot(gps.x - s.truth.x, gps.y - s.truth.y) * UNIT_M : 0
    }
    if (!gps) {
      el.style.opacity = '0'
      return
    }
    v.copy(toV3(gps, h)).project(camera)
    const x = (v.x * 0.5 + 0.5) * size.width
    const y = (-v.y * 0.5 + 0.5) * size.height
    el.style.opacity = v.z < 1 ? '1' : '0'
    el.style.transform = `translate(${x + 16}px, ${y - 34}px)`
    el.textContent = `Fake GPS · ${off >= 1000 ? (off / 1000).toFixed(1) + ' km' : Math.round(off) + ' m'} off`
  })
  return null
}

// ---------------- Aircraft ----------------
function planeShape() {
  const s = new THREE.Shape()
  const P: [number, number][] = [
    [0, 34], [6, 10], [34, -4], [34, -10], [6, -4], [4, -24], [13, -31], [13, -35], [0, -31],
    [-13, -35], [-13, -31], [-4, -24], [-6, -4], [-34, -10], [-34, -4], [-6, 10],
  ]
  s.moveTo(P[0][0], P[0][1])
  P.slice(1).forEach(([x, y]) => s.lineTo(x, y))
  s.closePath()
  return s
}

function Aircraft() {
  const g = useRef<THREE.Group>(null)
  const ring = useRef<THREE.Mesh>(null)
  const ringMat = useRef<THREE.MeshBasicMaterial>(null)
  const halo = useRef<THREE.Mesh>(null)
  const drop = useRef<any>(null)
  const geo = useMemo(() => {
    const e = new THREE.ExtrudeGeometry(planeShape(), { depth: 2, bevelEnabled: false })
    e.scale(0.085, 0.085, 0.085)
    e.rotateX(-Math.PI / 2)
    return e
  }, [])
  const radiusNow = useRef(4)
  useFrame((st, dt) => {
    const t = nav.get().t
    const s = stepNow(t)
    const v = planePos(t)
    const h = v.y
    const p = { x: v.x, y: -v.z }
    if (g.current) {
      g.current.position.copy(v)
      // heading: 0 = north (-z). Smooth between samples
      g.current.rotation.set(0, -planeHeading(t), 0)
    }
    // confidence ring: radius exaggerated x10 so it reads at map scale
    const target = s.radiusM / 10
    radiusNow.current += (target - radiusNow.current) * Math.min(1, dt * 2.5)
    if (ring.current) ring.current.scale.setScalar(radiusNow.current)
    if (ringMat.current) {
      const col = s.status === 'SPOOF DETECTED' ? '#FF3D6E' : s.status === 'DEGRADED' ? '#FFB020' : '#22E5FF'
      ringMat.current.color.lerp(new THREE.Color(col), Math.min(1, dt * 3))
      ringMat.current.opacity = 0.55 + 0.2 * Math.sin(st.clock.elapsedTime * 2.2)
    }
    if (halo.current) halo.current.scale.setScalar(radiusNow.current * 1.9)
    if (drop.current) {
      const gh = heightAt(p.x, p.y)
      drop.current.geometry.setPositions([0, 0, 0, 0, gh - h, 0])
    }
  })
  return (
    <group ref={g}>
      <mesh geometry={geo} position={[0, 0.6, 0]}>
        <meshBasicMaterial color="#EAFBFF" toneMapped={false} />
      </mesh>
      <mesh ref={ring} rotation={[-Math.PI / 2, 0, 0]}>
        <ringGeometry args={[0.94, 1, 96]} />
        <meshBasicMaterial ref={ringMat} color={CYAN} transparent opacity={0.7} toneMapped={false} side={THREE.DoubleSide} />
      </mesh>
      <mesh ref={halo} rotation={[-Math.PI / 2, 0, 0]}>
        <circleGeometry args={[1, 64]} />
        <meshBasicMaterial color="#22E5FF" transparent opacity={0.06} depthWrite={false} />
      </mesh>
      <Line ref={drop} points={[[0, 0, 0], [0, -10, 0]]} color="#22E5FF" lineWidth={1} transparent opacity={0.35} dashed dashSize={0.8} gapSize={0.8} />
    </group>
  )
}

function Waypoint() {
  const end = REPLAY[REPLAY.length - 1].truth
  const ref = useRef<THREE.Mesh>(null)
  const h = ALT[ALT.length - 1]
  useFrame((st) => {
    if (ref.current) {
      const k = (st.clock.elapsedTime % 2) / 2
      ref.current.scale.setScalar(2 + k * 8)
      ;(ref.current.material as THREE.MeshBasicMaterial).opacity = 0.6 * (1 - k)
    }
  })
  return (
    <group position={toV3(end, h)}>
      <mesh>
        <octahedronGeometry args={[1.8]} />
        <meshBasicMaterial color="#3DFF9A" toneMapped={false} />
      </mesh>
      <mesh ref={ref} rotation={[-Math.PI / 2, 0, 0]}>
        <ringGeometry args={[0.9, 1, 64]} />
        <meshBasicMaterial color="#3DFF9A" transparent toneMapped={false} side={THREE.DoubleSide} />
      </mesh>
    </group>
  )
}

// ---------------- Camera rig ----------------
const PRESET_OFFSET = {
  chase: (hd: number) => new THREE.Vector3(-Math.sin(hd) * 78, 30, Math.cos(hd) * 78),
  top: () => new THREE.Vector3(0, 170, 0.01),
  orbit: () => new THREE.Vector3(80, 75, 95),
}

function CameraRig() {
  const controls = useRef<OrbitControlsImpl>(null)
  const { camera } = useThree()
  const prevP = useRef(new THREE.Vector3())
  const interacting = useRef(false)
  const wasFollow = useRef(true)
  const recentering = useRef(1)
  const lastInteract = useRef(0)
  const blend = useRef<{ from: THREE.Vector3; to: THREE.Vector3; k: number } | null>(null)
  const viewNonce = useNav((s) => s.viewNonce)
  const view = useNav((s) => s.view)

  const aircraftPos = planePos

  // initial placement
  useEffect(() => {
    const t = nav.get().t
    const p = aircraftPos(t)
    camera.position.copy(p.clone().add(PRESET_OFFSET.chase(planeHeading(t))))
    prevP.current.copy(p)
    controls.current?.target.copy(p)
  }, [camera])

  // apply a preset: animate the camera offset
  useEffect(() => {
    if (!viewNonce || !controls.current) return
    const t = nav.get().t
    const from = camera.position.clone().sub(controls.current.target)
    const to = PRESET_OFFSET[view](planeHeading(t))
    blend.current = { from, to, k: 0 }
  }, [viewNonce])

  useEffect(() => {
    camApi.zoom = (f: number) => {
      const c = controls.current
      if (!c) return
      const off = camera.position.clone().sub(c.target)
      const len = Math.min(420, Math.max(18, off.length() * f))
      blend.current = { from: off, to: off.clone().setLength(len), k: 0 }
    }
    camApi.northUp = () => {
      const c = controls.current
      if (!c) return
      const off = camera.position.clone().sub(c.target)
      const flat = Math.hypot(off.x, off.z)
      nav.set({ follow: true, view: 'orbit' })
      blend.current = { from: off, to: new THREE.Vector3(0, off.y, flat), k: 0 }
    }
  }, [camera])

  useEffect(() => {
    const c = controls.current
    if (!c) return
    const start = () => {
      interacting.current = true
      blend.current = null
      lastInteract.current = performance.now()
    }
    const end = () => {
      interacting.current = false
      lastInteract.current = performance.now()
    }
    c.addEventListener('start', start)
    c.addEventListener('end', end)
    return () => {
      c.removeEventListener('start', start)
      c.removeEventListener('end', end)
    }
  }, [])

  useFrame((_, dt) => {
    const c = controls.current
    if (!c) return
    const s = nav.get()
    const P = aircraftPos(s.t)

    if (s.follow && !wasFollow.current) recentering.current = 0 // just switched back on
    wasFollow.current = s.follow

    if (s.follow) {
      // carry the camera along with the aircraft
      const delta = P.clone().sub(prevP.current)
      camera.position.add(delta)
      c.target.add(delta)
      if (recentering.current < 1) {
        // recentre: glide from wherever the user left the camera back onto the aircraft
        recentering.current = Math.min(1, recentering.current + dt / 0.9)
        const k = 1 - Math.pow(1 - recentering.current, 3)
        const move = P.clone().sub(c.target).multiplyScalar(recentering.current >= 1 ? 1 : k * 0.25)
        c.target.add(move)
        camera.position.add(move)
      } else if (c.target.distanceTo(P) > 2.5) {
        // a pan moves the target away from the aircraft: that frees the camera
        nav.set({ follow: false })
      } else if (!interacting.current) c.target.copy(P)
    } else if (performance.now() - lastInteract.current > 10000 && !interacting.current) {
      // auto-recenter after 10 s idle
      nav.set({ follow: true })
    }

    if (!s.follow) {
      // free camera: leave it where the user put it
    } else if (blend.current) {
      const b = blend.current
      b.k = Math.min(1, b.k + dt / 1.2)
      const e = 1 - Math.pow(1 - b.k, 3)
      const off = b.from.clone().lerp(b.to, e)
      camera.position.copy(c.target).add(off)
      if (b.k >= 1) blend.current = null
    } else if (s.view === 'chase' && !interacting.current && performance.now() - lastInteract.current > 6000) {
      // slowly swing behind the aircraft
      const off = camera.position.clone().sub(c.target)
      const want = PRESET_OFFSET.chase(planeHeading(s.t)).setLength(off.length())
      want.y = off.y
      off.lerp(want, Math.min(1, dt * 0.4))
      camera.position.copy(c.target).add(off)
    }

    prevP.current.copy(P)
    c.update()

    const dir = c.target.clone().sub(camera.position)
    const az = Math.atan2(dir.x, -dir.z) // 0 when looking north
    if (Math.abs(az - s.azimuth) > 0.02) nav.set({ azimuth: az })
  })

  return (
    <OrbitControls
      ref={controls}
      makeDefault
      enableDamping
      dampingFactor={0.08}
      minDistance={18}
      maxDistance={420}
      maxPolarAngle={1.32}
      zoomSpeed={0.8}
      rotateSpeed={0.6}
    />
  )
}


function CompareTracks() {
  const tab = useNav((s) => s.tab)
  const on = tab === 'compare'
  return (
    <>
      <Track k="truth" color="#ffffff" width={1.4} opacity={0.55} visible={on} />
      <Track k="insOnly" color="#8A93A6" width={1.6} visible={on} dashed />
      <Track k="magIns" color="#8B6CFF" width={1.6} visible={on} />
      <Track k="fixed" color="#F0ABFC" width={2} visible={on} />
    </>
  )
}

// ---------------- Take control: live flight ----------------
const ZONE_COL: Record<Zone['kind'], string> = { jam: '#FFB020', spoof: '#FF3D6E', cloud: '#C9D3E6', flat: '#8B6CFF' }

// Zone labels fade out as they reach the top bar (76px tall), so they never show through it.
const TAG_HIDE_Y = 84
const TAG_FADE_PX = 40
const tagPos = new THREE.Vector3()

function ZoneMarker({ z }: { z: Zone }) {
  // ring at the height the aircraft flies at over this zone, plus a faint column down to the ground
  const top = useMemo(() => {
    let m = 0
    for (let a = 0; a < 16; a++) for (const k of [0, 0.5, 1]) m = Math.max(m, heightAt(z.c.x + Math.cos(a) * z.r * k, z.c.y + Math.sin(a) * z.r * k))
    return m + FLIGHT_AGL
  }, [z])
  const ring = useMemo(() => {
    const pts: [number, number, number][] = []
    for (let i = 0; i <= 96; i++) {
      const a = (i / 96) * Math.PI * 2
      pts.push([Math.cos(a) * z.r, 0, Math.sin(a) * z.r])
    }
    return pts
  }, [z])
  const col = ZONE_COL[z.kind]
  const tagRef = useRef<HTMLDivElement>(null)
  useFrame(({ camera, size }) => {
    const el = tagRef.current
    if (!el) return
    tagPos.set(z.c.x, top + 8, -z.c.y).project(camera)
    const y = ((1 - tagPos.y) / 2) * size.height
    const o = Math.min(1, Math.max(0, (y - TAG_HIDE_Y) / TAG_FADE_PX))
    const v = o.toFixed(2)
    if (el.style.opacity !== v) el.style.opacity = v
    el.style.visibility = o === 0 ? 'hidden' : 'visible'
  })
  return (
    <group position={[z.c.x, 0, -z.c.y]}>
      {z.kind !== 'flat' && (
        <mesh position={[0, top / 2, 0]}>
          <cylinderGeometry args={[z.r, z.r, top, 64, 1, true]} />
          <meshBasicMaterial color={col} transparent opacity={z.kind === 'cloud' ? 0.1 : 0.07} side={THREE.DoubleSide} depthWrite={false} />
        </mesh>
      )}
      <group position={[0, top, 0]}>
        <Line points={ring} color={col} lineWidth={1.6} transparent opacity={0.8} dashed={z.kind === 'flat'} dashSize={6} gapSize={4} />
      </group>
      <Html position={[0, top + 8, 0]} center zIndexRange={[1, 0]} style={{ pointerEvents: 'none' }}>
        <div ref={tagRef} className={`map-tag zone-tag zone-${z.kind}`}>{z.label}</div>
      </Html>
    </group>
  )
}

function Zones() {
  return (
    <>
      {ZONES.map((z) => (
        <ZoneMarker key={z.id} z={z} />
      ))}
    </>
  )
}

/** The path flown since taking control. */
function ManualTrail() {
  // rebuilt a few times a second as the trail grows
  const tick = useNav((s) => Math.floor(s.mt / 2))
  const pts = useMemo(() => {
    const tr = manual.isOn() ? manual.trail() : []
    const out: [number, number, number][] = tr.map((p) => [p.x, p.h, -p.y])
    while (out.length < 2) out.push(out[0] ?? [0, -999, 0])
    return out
  }, [tick])
  return <Line points={pts} color="#22E5FF" lineWidth={3.2} toneMapped={false} />
}

/** Fake GPS dot and tether while a spoofer is dragging GPS away. */
function ManualSpoof() {
  const group = useRef<THREE.Group>(null)
  const dot = useRef<THREE.Mesh>(null)
  const link = useRef<any>(null)
  useFrame((st) => {
    const gps = manual.isOn() ? manual.gps() : null
    const active = !!gps && manual.gpsOffM() > 60
    if (group.current) group.current.visible = active
    if (!active || !gps) return
    const p = toV3(gps, manual.alt())
    dot.current?.position.copy(p)
    dot.current?.scale.setScalar(1 + 0.25 * Math.sin(st.clock.elapsedTime * 5))
    const a = planePos(0)
    link.current?.geometry.setPositions([a.x, a.y, a.z, p.x, p.y, p.z])
  })
  return (
    <group ref={group} visible={false}>
      <Line ref={link} points={[[0, 0, 0], [1, 0, 0]]} color="#ffffff" lineWidth={1} transparent opacity={0.45} dashed dashSize={1} gapSize={1.2} />
      <mesh ref={dot}>
        <sphereGeometry args={[0.9, 20, 20]} />
        <meshBasicMaterial color="#FF3D6E" toneMapped={false} />
      </mesh>
    </group>
  )
}

export default function Scene() {
  const flying = useNav((s) => s.manual)
  return (
    <Canvas
      camera={{ fov: 42, near: 0.5, far: 3000 }}
      dpr={[1, 2]}
      gl={{ antialias: true, powerPreference: 'high-performance' }}
      onCreated={({ gl }) => gl.setClearColor(BG)}
    >
      <color attach="background" args={[BG]} />
      <Terrain />
      {flying ? (
        <>
          <Zones />
          <ManualTrail />
          <ManualSpoof />
        </>
      ) : (
        <>
          <CompareTracks />
          <Track k="ours" color="#22E5FF" width={3.2} />
          <SpoofTrack />
          <Waypoint />
        </>
      )}
      <SpoofLabel />
      <Aircraft />
      <CameraRig />
      <EffectComposer>
        <Bloom mipmapBlur intensity={0.9} luminanceThreshold={0.55} luminanceSmoothing={0.2} />
        <Vignette offset={0.25} darkness={0.75} />
      </EffectComposer>
    </Canvas>
  )
}
