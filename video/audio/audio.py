# Original score + sound design + voiceover mix for the TrueVector explainer (all synthesised here).
import json, math, wave, numpy as np
from scipy import signal
SR = 48000
TL = json.load(open('/home/user/prod/timeline.json')); SH = TL['shots']; TOTAL = TL['total'] + 1.0
N = int(TOTAL * SR); rng = np.random.default_rng(7)
def zeros(): return np.zeros((N, 2), np.float32)
def sec(t): return int(t * SR)
def mtof(m): return 440 * 2 ** ((m - 69) / 12)
def env_ad(n, a, r):
    e = np.ones(n, np.float32); na = max(1, int(a * SR)); nr = max(1, int(r * SR))
    e[:na] = np.linspace(0, 1, na) ** 2; e[-nr:] *= np.linspace(1, 0, nr) ** 2; return e
def put(buf, t, x, gain=1.0, pan=0.0):
    i = sec(t); x = np.asarray(x, np.float32)
    if x.ndim == 1: x = np.stack([x * math.cos((pan + 1) * math.pi / 4), x * math.sin((pan + 1) * math.pi / 4)], 1) * 1.414
    j = min(N, i + len(x));
    if j > i: buf[i:j] += x[: j - i] * gain
def lp(x, fc, order=2): return signal.sosfilt(signal.butter(order, fc, 'low', fs=SR, output='sos'), x, axis=0).astype(np.float32)
def hp(x, fc, order=2): return signal.sosfilt(signal.butter(order, fc, 'high', fs=SR, output='sos'), x, axis=0).astype(np.float32)
def bp(x, lo, hi, order=2): return signal.sosfilt(signal.butter(order, [lo, hi], 'band', fs=SR, output='sos'), x, axis=0).astype(np.float32)

# ---------------- music ----------------
def pad_voice(freq, dur, bright=1.0):
    n = int(dur * SR); t = np.arange(n) / SR; out = np.zeros((n, 2), np.float32)
    for d, pan in ((-0.0018, -0.6), (0.0, 0.0), (0.0021, 0.6)):
        f = freq * (1 + d); x = np.zeros(n, np.float32)
        nh = int(min(14, 5000 / f) * bright) + 1
        ph = rng.uniform(0, 2 * np.pi, nh + 1)
        for h in range(1, nh + 1): x += np.sin(2 * np.pi * f * h * t + ph[h]).astype(np.float32) / h ** 1.7
        vib = 1 + 0.08 * np.sin(2 * np.pi * (0.13 + 0.05 * pan) * t + pan)
        out[:, 0] += x * vib * math.cos((pan + 1) * math.pi / 4); out[:, 1] += x * vib * math.sin((pan + 1) * math.pi / 4)
    return out * 0.33

def pluck(freq, dur=1.6, dec=3.0):
    n = int(dur * SR); t = np.arange(n) / SR
    x = (np.sin(2 * np.pi * freq * t) + 0.35 * np.sin(4 * np.pi * freq * t) + 0.12 * np.sin(6 * np.pi * freq * t)) * np.exp(-dec * t)
    x[: int(0.004 * SR)] *= np.linspace(0, 1, int(0.004 * SR)); return x.astype(np.float32)

def bell(freq, dur=3.0):
    n = int(dur * SR); t = np.arange(n) / SR
    x = sum(a * np.sin(2 * np.pi * freq * r * t) * np.exp(-t * dcy) for r, a, dcy in ((1, 1, 1.4), (2.76, 0.35, 2.8), (5.4, 0.15, 5), (8.9, 0.06, 8)))
    x[: int(0.003 * SR)] *= np.linspace(0, 1, int(0.003 * SR)); return x.astype(np.float32)

# chords as MIDI notes: (start, end, notes, brightness)
D = 50
CH = [
    (0.0, 8.3, [D, D + 7, D + 12, D + 16 - 1 + 1 - 1 + 0 + 2], 0.7),   # Dm(add9)
    (8.3, 15.0, [46, 53, 58, 62], 0.8),                              # Bb
    (15.0, 23.0, [D, D + 7, D + 13, D + 15], 0.6),                    # tension (Dm b9)
    (23.0, 30.0, [46, 52, 58, 61], 0.6),                              # Bb dim colour
    (30.0, 37.2, [45, 52, 57, 61], 0.7),                              # A (dominant)
    (37.2, 46.6, [D, 57, 62, 65, 69], 1.0),                           # Dm
    (46.6, 55.0, [53, 57, 60, 65], 1.0),                              # F
    (55.0, 62.0, [48, 55, 60, 64], 1.0),                              # C
    (62.0, 71.7, [46, 53, 58, 62, 65], 1.0),                          # Bb
    (71.7, 79.6, [D, 57, 62, 65], 1.0),                               # Dm
    (79.6, 87.3, [48, 55, 60, 64, 67], 1.0),                          # C
    (87.3, 95.5, [46, 53, 58, 62, 65], 1.1),                          # Bb
    (95.5, 104.0, [45, 52, 57, 61, 64], 1.1),                         # A
    (104.0, 113.1, [D, 57, 62, 65, 69], 1.0),                         # Dm
    (113.1, 120.0, [D, 57, 63, 65], 0.8),                             # Dm b9 colour (drift)
    (120.0, 126.8, [46, 52, 58, 61], 0.8),                            # tension
    (126.8, 135.0, [53, 57, 60, 65, 69], 1.0),                        # F (relief)
    (135.0, 143.0, [46, 53, 58, 62], 1.0),                            # Bb
    (143.0, 151.0, [53, 57, 60, 65], 1.0),                            # F
    (151.0, 158.0, [48, 55, 60, 64], 1.0),                            # C
    (158.0, 165.5, [D, 57, 62, 65], 1.0),                             # Dm
    (165.5, 172.8, [46, 53, 58, 62, 67], 1.0),                        # Bb add9
    (172.8, 180.0, [46, 53, 58, 62, 65], 1.1),                        # Bb
    (180.0, 186.5, [53, 57, 60, 65, 69], 1.1),                        # F
    (186.5, 193.0, [48, 55, 60, 64, 67], 1.1),                        # C
    (193.0, 199.3, [45, 52, 57, 61, 64], 1.0),                        # A
    (199.3, TOTAL, [D, 57, 62, 66, 69, 74], 1.2),                     # D major (end card)
]
CH[0] = (0.0, 8.3, [D, 57, 62, 64], 0.7)
music = zeros(); arp = zeros(); bass = zeros()
for a, b, notes, br in CH:
    dur = b - a + 2.5
    for k, m in enumerate(notes):
        v = pad_voice(mtof(m), dur, br) * env_ad(int(dur * SR), 1.6, 2.4)[:, None] * (0.75 if k else 1.0)
        put(music, max(0, a - 0.6), v, 0.06)
    # bass note
    bn = notes[0] - 12; n = int(dur * SR); t = np.arange(n) / SR
    bx = (np.sin(2 * np.pi * mtof(bn) * t) + 0.2 * np.sin(4 * np.pi * mtof(bn) * t)) * env_ad(n, 1.2, 2.2)
    put(bass, max(0, a - 0.4), bx, 0.11)
# arpeggios: Part 2 and Part 4 (momentum), sparse in Part 5
BEAT = 60 / 96 / 2
def arp_section(a, b, gain, oct_=12):
    tt = a; i = 0
    while tt < b:
        cur = [c for c in CH if c[0] <= tt < c[1]]
        if cur:
            notes = cur[0][2]; m = notes[[1, 2, 3, 2, 1, 3, 2, 3][i % 8] % len(notes)] + oct_
            put(arp, tt, pluck(mtof(m), 1.2, 4.5), gain * (0.8 if i % 2 else 1.0), pan=0.35 * math.sin(i * 0.7))
        tt += BEAT; i += 1
arp_section(38.0, 103.6, 0.045)
arp_section(135.5, 172.4, 0.04, 24)
arp_section(176.0, 197.8, 0.03)
# Part 3 pulse (heartbeat of the trust engine)
for k in range(int((134.5 - 104.5) / (BEAT * 2))):
    tt = 104.5 + k * BEAT * 2; n = int(0.5 * SR); t = np.arange(n) / SR
    put(bass, tt, np.sin(2 * np.pi * 55 * t * (1 + 0.3 * np.exp(-t * 30))) * np.exp(-t * 9), 0.10)
# Part 1 low tension drone under jamming / spoofing
n = sec(22.0); t = np.arange(n) / SR
dr = (np.sin(2 * np.pi * 36.7 * t) + 0.5 * np.sin(2 * np.pi * 73.6 * t)) * env_ad(n, 3, 3) * (0.7 + 0.3 * np.sin(2 * np.pi * 0.25 * t))
put(bass, 15.0, dr, 0.10)
music += arp + bass
music = lp(music, 7000)

# ---------------- sound design ----------------
sfx = zeros()
def noise(n): return rng.standard_normal(n).astype(np.float32)
def whoosh(t0, dur=1.4, gain=0.25, f0=300, f1=2400, pan0=-0.6, pan1=0.6):
    n = int(dur * SR); x = noise(n); out = np.zeros(n, np.float32); blk = 512; zi = None
    for i in range(0, n, blk):
        k = i / n; fc = f0 * (f1 / f0) ** (math.sin(math.pi * k) ** 1.2)
        sos = signal.butter(2, [fc * 0.6, min(SR / 2 - 100, fc * 1.6)], 'band', fs=SR, output='sos')
        if zi is None: zi = signal.sosfilt_zi(sos) * 0
        y, zi = signal.sosfilt(sos, x[i:i + blk], zi=zi); out[i:i + blk] = y
    e = np.sin(np.pi * np.linspace(0, 1, n)) ** 2.2
    tt = np.linspace(0, 1, n); pan = pan0 + (pan1 - pan0) * tt
    st = np.stack([out * e * np.cos((pan + 1) * np.pi / 4), out * e * np.sin((pan + 1) * np.pi / 4)], 1) * 1.414
    put(sfx, t0, st, gain)
for t0, d, g, p0, p1 in [(7.7, 1.6, 0.20, -0.5, 0.5), (11.6, 1.4, 0.18, 0.5, -0.4), (14.2, 1.5, 0.22, -0.3, 0.4), (22.2, 1.4, 0.16, 0.4, -0.4),
                         (43.6, 1.6, 0.20, -0.6, 0.6), (51.8, 1.5, 0.24, 0.3, -0.3), (57.9, 1.6, 0.2, -0.3, 0.5), (70.4, 1.6, 0.22, 0.5, -0.2),
                         (80.4, 1.5, 0.2, -0.2, 0.5), (83.6, 2.0, 0.24, 0.4, -0.5), (87.9, 1.6, 0.2, -0.4, 0.3), (96.4, 2.4, 0.22, -0.5, 0.5),
                         (104.4, 2.4, 0.16, 0.5, -0.4), (172.7, 2.6, 0.22, -0.5, 0.5), (178.2, 1.6, 0.12, 0.4, -0.3)]:
    whoosh(t0, d, g, pan0=p0, pan1=p1)
# jet engine bed (exterior shots), louder close up
def jetbed(a, b, gain):
    n = sec(b - a); x = noise(n)
    rumble = lp(np.cumsum(x) / 200, 220, 2); rumble -= np.mean(rumble); rumble /= (np.std(rumble) + 1e-9)
    whine = bp(noise(n), 2800, 4200) * 0.25 + 0.04 * np.sin(2 * np.pi * 3550 * np.arange(n) / SR)
    roar = bp(x, 400, 1500) * 0.5
    y = (rumble * 0.6 + roar + whine) * env_ad(n, 1.5, 1.5)
    st = np.stack([y, np.roll(y, 240)], 1); put(sfx, a, st, gain)
jetbed(0.0, 9.0, 0.05); jetbed(44.0, 52.0, 0.035); jetbed(58.0, 72.0, 0.04); jetbed(172.7, 199.0, 0.045)
# satellite timing pulses
for k, tt in enumerate(np.arange(8.9, 14.3, 0.55)):
    put(sfx, tt, bell(1568 if k % 2 else 1318, 0.8) * 0.5, 0.05, pan=0.4 * math.sin(k))
# jamming static
n = sec(5.0); st = bp(noise(n), 900, 6000) * (rng.random(n) < 0.35) * env_ad(n, 0.6, 1.4)
st = lp(st, 5000); put(sfx, 16.9, st, 0.06)
# low hits: spoof reveal, GPS drift, exclusion
def hit(t0, gain=0.4, f=48):
    n = sec(2.2); t = np.arange(n) / SR
    x = np.sin(2 * np.pi * f * t * (1 + 0.6 * np.exp(-t * 6))) * np.exp(-t * 2.6) + lp(noise(n), 300) * np.exp(-t * 14) * 0.6
    put(sfx, t0, x, gain)
hit(25.2, 0.35); hit(114.9, 0.22, 44); hit(124.45, 0.38)
# five reference rings: a chime each
for i, m in enumerate([74, 77, 81, 84, 86]):
    put(sfx, 38.9 + 0.55 * i, bell(mtof(m), 2.5), 0.05, pan=-0.5 + 0.25 * i)
# fused ring lock
put(sfx, 91.1, bell(mtof(86), 3), 0.06)
# trust columns rising (soft ticks)
for i in range(5): put(sfx, 104.8 + 0.12 * i, pluck(mtof(81 + 2 * i), 0.4, 14), 0.06, pan=-0.6 + 0.3 * i)
# UI clicks in Part 4
def click(t0, gain=0.12):
    n = sec(0.05); t = np.arange(n) / SR
    x = hp(noise(n), 2500) * np.exp(-t * 220) + 0.6 * np.sin(2 * np.pi * 2100 * t) * np.exp(-t * 160)
    put(sfx, t0, x, gain)
for c in (152.6, 158.5, 159.3, 161.0, 162.1, 163.4, 165.6, 168.9, 170.6): click(c)
# riser into the logo, then a soft boom and shimmer
n = sec(1.9); t = np.arange(n) / SR
rs = bp(noise(n), 500, 6000) * (t / t[-1]) ** 2.2 + 0.25 * np.sin(2 * np.pi * (200 * t + 300 * t ** 2)) * (t / t[-1]) ** 2
put(sfx, 197.45, rs, 0.12)
hit(199.3, 0.32, 41)
for i, m in enumerate([86, 90, 93, 98]): put(sfx, 199.35 + 0.08 * i, bell(mtof(m), 3.5), 0.035, pan=-0.3 + 0.2 * i)

# ---------------- voiceover ----------------
def read_wav(p):
    w = wave.open(p); sr = w.getframerate(); x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
    if w.getnchannels() == 2: x = x.reshape(-1, 2).mean(1)
    return signal.resample_poly(x, SR, sr).astype(np.float32)
vo = np.zeros(N, np.float32)
for i, s in enumerate(SH[:16]):
    x = read_wav(f'/home/user/prod/vo/vo_{i + 1:02d}.wav')
    x = hp(x, 80); i0 = sec(s['vo']); vo[i0:i0 + len(x)] += x[: N - i0]
vo = vo / (np.max(np.abs(vo)) + 1e-9) * 0.62
# gentle presence lift
vo = vo + 0.18 * bp(vo, 2500, 6000)
# ducking envelope
ev = np.abs(vo); win = int(0.03 * SR)
ev = np.convolve(ev, np.ones(win) / win, 'same')
duck = np.clip(ev / 0.04, 0, 1)
# smooth: fast attack, slow release
d2 = np.zeros_like(duck); a, r = math.exp(-1 / (0.05 * SR)), math.exp(-1 / (0.6 * SR)); y = 0.0
step = 64
for i in range(0, N, step):
    v = duck[i:i + step].max(); y = a * y + (1 - a) * v if v > y else r * y + (1 - r) * v; d2[i:i + step] = y
tt_ = np.arange(N) / SR; gain_music = (1.0 - 0.55 * d2) * (1 + 1.3 * np.clip((tt_ - 198.4) / 1.1, 0, 1)); gain_sfx = 1.0 - 0.35 * d2
mix = music * gain_music[:, None] * 0.28 + sfx * gain_sfx[:, None] + np.stack([vo, vo], 1)
# end fade only after the picture ends (tail)
mix[sec(TOTAL - 0.8):] *= np.linspace(1, 0, N - sec(TOTAL - 0.8))[:, None]
pk = np.max(np.abs(mix)); mix = mix / pk * 0.89
print('peak before norm', pk, 'sfx rms', float(np.sqrt(np.mean(sfx ** 2))), 'music rms', float(np.sqrt(np.mean(music ** 2))), 'vo rms', float(np.sqrt(np.mean(vo[vo != 0] ** 2))))
out = (mix * 32767).astype(np.int16)
with wave.open('/home/user/prod/audio/mix.wav', 'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(out.tobytes())
# stems for checking
for name, x in (('music', music), ('sfx', sfx)):
    y = (x / (np.max(np.abs(x)) + 1e-9) * 0.8 * 32767).astype(np.int16)
    with wave.open(f'/home/user/prod/audio/{name}.wav', 'wb') as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(y.tobytes())
