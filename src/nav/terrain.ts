// Procedural terrain used by the navigation view. Heights are in world units (1 unit = 100 m),
// exaggerated for readability. A real DEM tile can replace heightAt() later.

function hash(x: number, y: number) {
  const s = Math.sin(x * 127.1 + y * 311.7) * 43758.5453
  return s - Math.floor(s)
}
function vnoise(x: number, y: number) {
  const xi = Math.floor(x), yi = Math.floor(y)
  const xf = x - xi, yf = y - yi
  const u = xf * xf * (3 - 2 * xf), v = yf * yf * (3 - 2 * yf)
  const a = hash(xi, yi), b = hash(xi + 1, yi), c = hash(xi, yi + 1), d = hash(xi + 1, yi + 1)
  return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v
}

export function heightAt(x: number, y: number) {
  let f = 0, amp = 1, freq = 1 / 150, norm = 0
  for (let o = 0; o < 5; o++) {
    f += vnoise(x * freq + o * 17.3, y * freq - o * 9.1) * amp
    norm += amp
    amp *= 0.5
    freq *= 2.05
  }
  f /= norm
  // ridges: sharpen the mid band
  const ridge = 1 - Math.abs(2 * f - 1)
  return 6 + 60 * Math.pow(f, 1.7) + 16 * ridge * ridge
}

export const FLIGHT_AGL = 22 // aircraft height above local terrain, world units (exaggerated)
export const TERRAIN_SIZE = 2600
