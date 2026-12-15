import json, bisect
_T = {int(k): v for k, v in json.load(open('/home/user/cap/ts.json')).items()}
_F = sorted(_T)
def ts_of_film(t):
    f = t * 30; a = int(f); k = f - a
    if a not in _T or a + 1 not in _T: return _T.get(a, 560)
    return _T[a] + (_T[a + 1] - _T[a]) * k
def film_of_ts(ts):
    # Part 3 range only (monotone there)
    for f in range(3120, 4050):
        if _T[f] >= ts: return f / 30
    return 134.98
