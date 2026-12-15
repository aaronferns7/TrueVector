# Port of the webapp's terrain (src/nav/terrain.ts) plus the exported replay (data/replay.json).
import math, json, os, numpy as np
def _hash(x, y):
    s = np.sin(x * 127.1 + y * 311.7) * 43758.5453
    return s - np.floor(s)
def _vnoise(x, y):
    xi = np.floor(x); yi = np.floor(y); xf = x - xi; yf = y - yi
    u = xf * xf * (3 - 2 * xf); v = yf * yf * (3 - 2 * yf)
    a = _hash(xi, yi); b = _hash(xi + 1, yi); c = _hash(xi, yi + 1); d = _hash(xi + 1, yi + 1)
    return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v
def height(x, y):
    """app units (1 = 100 m); x east, y north"""
    x = np.asarray(x, float); y = np.asarray(y, float)
    f = 0; amp = 1.0; freq = 1 / 150; norm = 0
    for o in range(5):
        f = f + _vnoise(x * freq + o * 17.3, y * freq - o * 9.1) * amp; norm += amp; amp *= 0.5; freq *= 2.05
    f = f / norm; ridge = 1 - np.abs(2 * f - 1)
    return 6 + 60 * np.power(f, 1.7) + 16 * ridge * ridge
HERE = os.path.dirname(os.path.abspath(__file__))
_D = None
def data():
    global _D
    if _D is None: _D = json.load(open(os.path.join(HERE, '..', 'data', 'replay.json')))
    return _D
def _interp(t, key):
    R = data()['R']; i = int(max(0, min(len(R) - 2, math.floor(t)))); k = min(1, max(0, t - i))
    a, b = R[i][key], R[i + 1][key]; return (a['x'] + (b['x'] - a['x']) * k, a['y'] + (b['y'] - a['y']) * k)
def pos(t, key='truth'): return _interp(t, key)
def alt(t):
    A = data()['ALT']; i = int(max(0, min(len(A) - 2, math.floor(t)))); k = min(1, max(0, t - i)); return A[i] + (A[i + 1] - A[i]) * k
def heading(t):
    return math.pi / 4 + 0.38 * math.sin(t / 170) + 0.22 * math.sin(t / 61 + 1.3) + 0.12 * math.sin(t / 23 + 0.4)
