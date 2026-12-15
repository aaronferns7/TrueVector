// Film plan for Parts 3-4 (app captures). Film frame f -> app state, camera offset, UI layout, mouse.
const R = require('/home/user/prod/data/replay.json').R;
const FPS = 30;
const clamp = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
const sm = (a, b, x) => { const k = clamp((x - a) / (b - a)); return k * k * (3 - 2 * k); };
const eio = (a, b, x) => { const k = clamp((x - a) / (b - a)); return 0.5 - 0.5 * Math.cos(Math.PI * k); };
const eoe = (a, b, x) => { const k = clamp((x - a) / (b - a)); return k >= 1 ? 1 : 1 - Math.pow(2, -9 * k); };
const eie = (a, b, x) => { const k = clamp((x - a) / (b - a)); return k <= 0 ? 0 : Math.pow(2, 9 * (k - 1)) * (k < 1 ? 1 : 1); };
// monotone cubic (PCHIP) through knots
function pchip(K) {
  const n = K.length, h = [], d = [], m = [];
  for (let i = 0; i < n - 1; i++) { h[i] = K[i + 1][0] - K[i][0]; d[i] = (K[i + 1][1] - K[i][1]) / h[i]; }
  m[0] = d[0]; m[n - 1] = d[n - 2];
  for (let i = 1; i < n - 1; i++) m[i] = d[i - 1] * d[i] <= 0 ? 0 : (3 * (h[i - 1] + h[i])) / ((2 * h[i] + h[i - 1]) / d[i - 1] + (h[i] + 2 * h[i - 1]) / d[i]);
  return (x) => {
    if (x <= K[0][0]) return K[0][1] + m[0] * (x - K[0][0]);
    if (x >= K[n - 1][0]) return K[n - 1][1] + m[n - 1] * (x - K[n - 1][0]);
    let i = 0; while (K[i + 1][0] < x) i++;
    const t = (x - K[i][0]) / h[i], t2 = t * t, t3 = t2 * t;
    return (2 * t3 - 3 * t2 + 1) * K[i][1] + (t3 - 2 * t2 + t) * h[i] * m[i] + (-2 * t3 + 3 * t2) * K[i + 1][1] + (t3 - t2) * h[i] * m[i + 1];
  };
}
// Part 3: replay time is retimed (the app UI is hidden); Part 4 plays at genuine 1x / 10x with real clicks.
const ts3 = pchip([[103, 559], [104, 560], [105, 561], [110, 600], [113.06, 622], [115, 632], [118, 648], [120.5, 663], [123, 670], [124.6, 675], [128, 705], [131, 726], [134.98, 731], [136, 732]]);
// clicks (film time, target, action)
const CLICKS = [
  { t: 152.6, el: 'why', act: { whyOpen: true } },
  { t: 158.5, el: 'speed10', act: { speed: 10 } },
  { t: 159.3, el: 'mk:Jam', seek: 300 - 15 },
  { t: 161.0, el: 'mk:Spoof', seek: 675 - 15 },
  { t: 162.1, el: 'mk:Night', seek: 900 - 15 },
  { t: 163.4, el: 'mk:Flat map', seek: 1080 - 15 },
  { t: 165.6, el: 'tab:compare', act: { tab: 'compare' } },
  { t: 168.9, el: 'scrub@836.7', seek: 836.67 },
  { t: 170.6, el: 'tab:navigation', act: { tab: 'navigation' } },
];
function ts(t) {
  if (t < 134.98) return ts3(t);
  // genuine playback: 1x until the 10x click, then 10x; seeks from marker / scrub clicks
  let cur = ts3(134.98), tt = 134.98, speed = 1;
  for (const c of CLICKS) {
    if (c.t > t) break;
    cur += (c.t - tt) * speed; tt = c.t;
    if (c.act && c.act.speed) speed = c.act.speed;
    if (c.seek !== undefined) cur = c.seek;
  }
  return cur + (t - tt) * speed;
}
function ui(t) {
  const s = { tab: 'navigation', whyOpen: false, speed: t < 134.98 ? 1 : 1, focus: false };
  for (const c of CLICKS) if (c.t <= t && c.act) Object.assign(s, c.act);
  if (s.tab !== 'navigation' && t >= 170.6) s.tab = 'navigation';
  return s;
}
// heading (replay, per second) with wrap-aware interpolation
const wrap = (a) => Math.atan2(Math.sin(a), Math.cos(a));
function heading(x) { const i = clamp(Math.floor(x), 0, R.length - 2), k = x - i; return R[i].heading + wrap(R[i + 1].heading - R[i].heading) * k; }
// chase azimuth: like the app, swings slowly behind the aircraft (0.4/s), simulated frame by frame
const F0 = Math.round(103 * FPS), F1 = Math.round(174 * FPS);
const AZ = {}; { let az = heading(ts(124)); for (let f = Math.round(124 * FPS); f <= F1; f++) { const t = f / FPS; const want = heading(ts(t)); az += wrap(want - az) * Math.min(1, 0.4 / FPS); AZ[f] = az; } }
function camOffset(f) {
  const t = f / FPS;
  const top = { th: 0.0001, dist: 170, az: 0 };
  const chase = (ff) => ({ th: Math.atan2(78, 30), dist: Math.hypot(78, 30), az: AZ[Math.max(ff, Math.round(124 * FPS))] });
  let p;
  if (t < 104.3) p = top;
  else if (t < 124) {
    const c = chase(Math.round(124 * FPS)); const k = eio(104.3, 124, t); const kt = eio(104.3, 121, t);
    p = { th: top.th + (c.th - top.th) * kt, dist: Math.exp(Math.log(170) + (Math.log(c.dist) - Math.log(170)) * k), az: c.az * k };
    // azimuth: rotate from north-up to behind the aircraft along the shortest way
    p.az = wrap(c.az) * k;
  } else if (t < 170.6) p = chase(f);
  else {
    const c = chase(f); const k = eio(170.6, 171.9, t);
    p = { th: c.th + (top.th - c.th) * k, dist: Math.exp(Math.log(c.dist) + (Math.log(170) - Math.log(c.dist)) * k), az: wrap(c.az) * (1 - k) };
  }
  // app chase offset: (-sin hd * r, y, cos hd * r)
  const r = Math.sin(p.th) * p.dist, y = Math.cos(p.th) * p.dist;
  return [-Math.sin(p.az) * r, y, Math.cos(p.az) * r + (p.th < 0.001 ? 0.01 : 0)];
}
// panel layout: 0 = hidden off-screen, 1 = in place
function panels(t) {
  if (t < 130.6) return 0;
  if (t < 134.98) return eoe(130.6, 134.4, t);
  if (t < 171.3) return 1;
  return 1 - eie(171.3, 172.6, t);
}
function frame(f) {
  const t = f / FPS;
  return { f, t, ts: ts(t), ui: ui(t), off: camOffset(f), panels: panels(t) };
}
module.exports = { frame, CLICKS, FPS };
if (require.main === module) for (const t of [104, 110, 113.06, 120, 124.6, 130, 134.98, 150, 159.3, 160.8, 163, 165, 168.9, 170.6, 172.72]) { const fr = frame(Math.round(t * FPS)); console.log(t, fr.ts.toFixed(1), JSON.stringify(fr.ui), fr.off.map((x) => x.toFixed(1)).join(','), fr.panels.toFixed(2)); }
