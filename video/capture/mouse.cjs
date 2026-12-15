// cursor path for Part 4 (CSS px). Writes mouse.json: frame -> [x, y, pressed]
const W = [ // [arrive time, x, y, click?]
  [150.0, 1990, 640, 0], [152.35, 1842, 390, 0], [152.6, 1842, 390, 1], [157.55, 1836, 396, 0], [158.3, 1806, 1030, 0], [158.5, 1806, 1030, 1],
  [159.15, 452, 1025, 0], [159.3, 452, 1025, 1], [160.85, 814, 1025, 0], [161.0, 814, 1025, 1], [161.95, 1032, 1025, 0], [162.1, 1032, 1025, 1],
  [163.25, 1205, 1025, 0], [163.4, 1205, 1025, 1], [165.4, 1000, 38, 0], [165.6, 1000, 38, 1], [168.7, 968.7, 1025, 0], [168.9, 968.7, 1025, 1],
  [170.4, 738, 38, 0], [170.6, 738, 38, 1], [171.9, 640, -60, 0],
];
const eio = (k) => 0.5 - 0.5 * Math.cos(Math.PI * Math.max(0, Math.min(1, k)));
const out = {};
for (let f = Math.round(149 * 30); f <= Math.round(173 * 30); f++) {
  const t = f / 30; let x, y, down = 0;
  if (t <= W[0][0]) { x = W[0][1]; y = W[0][2]; }
  else if (t >= W[W.length - 1][0]) { x = W[W.length - 1][1]; y = W[W.length - 1][2]; }
  else { let i = 0; while (W[i + 1][0] < t) i++; const a = W[i], b = W[i + 1];
    // moves take the time before the arrival (the 0.2 s click holds stay put)
    const dur = b[0] - a[0]; const k = eio((t - a[0]) / dur); x = a[1] + (b[1] - a[1]) * k; y = a[2] + (b[2] - a[2]) * k; }
  for (const w of W) if (w[3] && t >= w[0] && t < w[0] + 0.12) down = 1;
  out[f] = [Math.round(x * 10) / 10, Math.round(y * 10) / 10, down];
}
require('fs').writeFileSync('mouse.json', JSON.stringify(out)); console.log(Object.keys(out).length);
