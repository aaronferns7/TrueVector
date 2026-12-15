# TrueVector explainer compositor.
#   python3 comp.py stills OUTDIR t1 t2 ...     test frames
#   python3 comp.py video OUT.mp4 [F0 F1]        pipes frames to ffmpeg
import sys, os, json, glob, math, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *

FPS = 30
PROD = '/home/user/prod'; FILM = '/home/user/film'
TL = json.load(open(f'{PROD}/timeline.json'))['shots']; TOTAL = json.load(open(f'{PROD}/timeline.json'))['total']
R = json.load(open(f'{PROD}/data/replay.json'))['R']
PJ12 = json.load(open(f'{PROD}/proj/p12.json')); PJ5 = json.load(open(f'{PROD}/proj/p5.json'))
def st(n): return TL[n - 1]['start']
T_P3, T_P4, T_P5, T_END = st(11), st(13), st(16), st(17)      # 104.0, 134.98, 172.72, 198.41
F_P3, F_P4, F_P5 = round(T_P3 * FPS), round(T_P4 * FPS), round(T_P5 * FPS)
NF = int(round(TOTAL * FPS))

def load_meta(d):
    m = {}
    for p in glob.glob(f'{d}/meta_*.json'): m.update({int(k): v for k, v in json.load(open(p)).items()})
    return m
META3 = load_meta(f'{FILM}/p3'); META4 = load_meta(f'{FILM}/p4')
def meta_near(M, f):
    if not M: return None
    if f in M: return M[f]
    k = min(M.keys(), key=lambda x: abs(x - f)); return M[k]

def replay(ts):
    i = int(clamp(math.floor(ts), 0, len(R) - 2)); k = ts - i; a, b = R[i], R[i + 1]
    tr = {s: a['trust'][s] + (b['trust'][s] - a['trust'][s]) * k for s in a['trust']}
    cx = {s: a['context'][s] + (b['context'][s] - a['context'][s]) * k for s in a['context']}
    cn = {s: a['consistency'][s] + (b['consistency'][s] - a['consistency'][s]) * k for s in a['consistency']}
    return tr, cx, cn, (a if k < 0.5 else b)

# ---------------- sources ----------------
def read_rgb(p, size=(W, H)):
    im = Image.open(p).convert('RGB')
    return im if im.size == size else im.resize(size, Image.LANCZOS)

def blender_frame(part, f):
    d = f'{FILM}/p12' if part == '12' else f'{FILM}/p5'
    for ext in ('jpg', 'png'):
        p = f'{d}/f{f:05d}.{ext}'
        if os.path.exists(p): return read_rgb(p)
    # preview fallback: nearest low-res still
    sd = f'{FILM}/stills{part}'
    c = sorted(glob.glob(f'{sd}/*.png'))
    if c:
        best = min(c, key=lambda p: abs(float(os.path.basename(p)[1:-4]) - f / FPS)); return read_rgb(best)
    return Image.new('RGB', (W, H), (10, 14, 24))

def proj(part, f, key):
    P = PJ12 if part == '12' else PJ5; fr = P['frames'].get(str(f))
    if not fr or key not in fr: return None
    v = fr[key]; return v if (v[2] > 0 and (len(v) < 4 or v[3])) else None

# ---------------- Parts 1-2 overlays ----------------
COLS5 = [CYAN, BLUE, VIOLET, OK, AMBER]
def overlay12(img, t, f):
    cap = lambda txt, a, b, **k: text_line(img, txt, t, a, b, W / 2, 960, size=36, **k)
    cap('Timing signals become a precise position', 9.95, 14.1)
    jet = proj('12', f, 'Jet')
    if jet: tag(img, 'No signal', t, 19.3, 22.2, jet[0], jet[1] + 30, 70, 80, RED)
    gh = proj('12', f, 'Ghost')
    if jet: tag(img, 'True position', t, 25.3, 35.9, jet[0], jet[1], 90, -70, CYAN)
    if gh: tag(img, 'Fake position', t, 26.6, 35.9, gh[0], gh[1], -90, -70, RED)
    text_line(img, 'GPS · INS · MagNav · Vision · Terrain', t, 42.45, 46.3, W / 2, 104, size=40, stagger=0.2,
              colors=[CYAN, TEXT3, BLUE, TEXT3, VIOLET, TEXT3, OK, TEXT3, AMBER])
    cap('GPS: a precise fix from space', 47.3, 51.6, colors=[CYAN] + [TEXT] * 5)
    cap('INS: senses every movement from inside the aircraft', 53.0, 57.6, colors=[BLUE] + [TEXT] * 7)
    cap("It can't be jammed, but it slowly drifts", 58.6, 61.7, colors=[TEXT] * 6 + [AMBER, AMBER])
    cap('MagNav: Earth’s magnetic field, matched to a magnetic map', 64.4, 71.0, colors=[VIOLET] + [TEXT] * 8)
    cap('Vision: landmarks matched to a stored map', 74.2, 79.5, colors=[OK] + [TEXT] * 6)
    if 74.0 < t < 80.2:      # feature markers on the ground features the camera sees
        d = ImageDraw.Draw(img); fr = PJ12['frames'].get(str(f))
        for i, p in enumerate(fr['feat'] if fr else []):
            if p[2] <= 0 or not (40 < p[0] < W - 40 and 40 < p[1] < H - 140): continue
            k = eoc(74.4 + 0.25 * i, 74.95 + 0.25 * i, t); u = eie(79.3, 79.8, t) if t > 79.3 else 0
            s = 18 * k * (1 - u)
            if s < 1: continue
            x, y = p[0], p[1]
            d.polygon([(x, y - s), (x + s, y), (x, y + s), (x - s, y)], outline=OK + (255,), width=3)
            if k > 0.95 and u == 0:
                lk = eoc(75.6 + 0.25 * i, 76.3 + 0.25 * i, t)
                for a in (0, 90, 180, 270):
                    ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
                    d.line([(x + ca * 20, y + sa * 20), (x + ca * (20 + 10 * lk), y + sa * (20 + 10 * lk))], fill=OK + (220,), width=2)
    cap('Terrain: measured ground profile matched to a terrain map', 81.9, 86.8, colors=[AMBER] + [TEXT] * 8)
    cap('Five sources, one fused position', 90.4, 93.5)
    cap('The ring shows how confident the position is', 94.9, 97.0)
    cap('Check every source · choose a primary · adapt', 97.3, 101.6, stagger=0.12,
        colors=[TEXT, TEXT, CYAN, TEXT3, TEXT, TEXT, CYAN, TEXT3, CYAN])

# ---------------- Part 3: trust columns over the app's own 3D view ----------------
SRC = ['gps', 'ins', 'magnav', 'vision', 'terrain']; NAMES = ['GPS', 'INS', 'MagNav', 'Vision', 'Terrain']
def sev_col(v): return OK if v >= 0.7 else AMBER if v >= 0.3 else RED

def columns(img, t, f, ts):
    global PRIM_IV
    if PRIM_IV is None: PRIM_IV = _prim_iv()
    if t < 104.6 or t > 134.0: return
    m = meta_near(META3, f)
    tr, cx, cn, row = replay(ts)
    d = ImageDraw.Draw(img)
    grow = eoe(104.7, 106.2, t)
    split = eoc(105.9, 106.7, t) * (1 - eio(128.6, 129.6, t))
    flat = eio(130.4, 133.2, t)              # columns become the source chain dots
    base_y, maxh, gap = 905, 215, 158
    chain = (m or {}).get('chain') or []
    excl = row['gpsState'] == 'excluded'
    lay = Image.new('RGBA', img.size, (0, 0, 0, 0)); dl = ImageDraw.Draw(lay)
    for i, s in enumerate(SRC):
        x = W / 2 + (i - 2) * gap; v = tr[s]; col = sev_col(v)
        h = maxh * v * grow
        cw = 44
        # target: chain dot
        if flat > 0 and i < len(chain):
            r = chain[i]; tx, ty, tw = r[0] + r[2] / 2, r[1] + r[3] / 2, r[2]
        else: tx, ty, tw = x, base_y, cw
        cxp = lerp(x, tx, flat); hh = lerp(h, tw, flat); ww = lerp(cw, tw, flat); bot = lerp(base_y, ty + tw / 2, flat)
        rad = lerp(6, tw / 2, flat)
        # track (empty column)
        if flat < 0.98:
            dl.rounded_rectangle([x - cw / 2, base_y - maxh * grow, x + cw / 2, base_y], radius=6, fill=(11, 18, 32, int(150 * (1 - flat))), outline=(255, 255, 255, int(28 * (1 - flat))))
        if hh > 1:
            dl.rounded_rectangle([cxp - ww / 2, bot - hh, cxp + ww / 2, bot], radius=rad, fill=col + (230,))
        # context (left) and agreement (right) thin bars
        if split > 0.01:
            for side, val in ((-1, cx[s]), (1, cn[s])):
                bx = x + side * (cw / 2 + 6 + 8 * split); bh = maxh * val * grow
                dl.rounded_rectangle([bx - 4, base_y - bh, bx + 4, base_y], radius=3, fill=(sev_col(val) if True else col) + (int(200 * split),))
        # labels
        if flat < 0.6:
            text_line(lay, NAMES[i], t, 104.9 + 0.08 * i, 130.2, x, base_y + 26, size=24, weight='Medium', color=TEXT)
            if t > 105.4 and t < 130.6:
                fnt = font(22, 'Regular', 'mono'); txt = f'{v:.2f}'; w_ = fnt.getlength(txt)
                ky = eoc(105.4 + 0.08 * i, 106.0 + 0.08 * i, t)
                dl.text((x - w_ / 2, base_y + 44 + (1 - ky) * 8), txt, font=fnt, fill=TEXT2 + (int(255 * ky * (1 - sm(129.8, 130.4, t))),))
        if s == 'gps' and excl and flat < 0.5:
            k = eoc(124.4, 124.9, t)
            if k > 0:
                y0 = base_y - maxh * 0.5
                dl.line([(x - 40, y0 + 40), (x - 40 + 80 * k, y0 + 40 - 80 * k)], fill=RED + (255,), width=4)
    img.alpha_composite(lay)
    # split legend
    lx = W / 2 - 2 * gap
    text_line(img, 'conditions', t, 106.0, 112.0, lx - 34, base_y - maxh - 26, size=22, weight='Regular', color=TEXT2, align='right')
    text_line(img, 'agreement', t, 108.3, 112.0, lx + 34, base_y - maxh - 26, size=22, weight='Regular', color=TEXT2, align='left')
    if t < 112.4:
        hl_l = eoc(106.0, 106.5, t) * (1 - eie(107.6, 108.0, t)); hl_r = eoc(108.3, 108.8, t) * (1 - eie(111.6, 112.0, t))
        for side, k in ((-1, hl_l), (1, hl_r)):
            if k > 0.01:
                for i in range(5):
                    bx = W / 2 + (i - 2) * gap + side * (44 / 2 + 6 + 8 * split)
                    d.rounded_rectangle([bx - 9, base_y - maxh - 6, bx + 9, base_y + 6], radius=8, outline=CYAN + (int(220 * k),), width=2)
    # primary tags (each enters when the source becomes primary and leaves when it stops)
    for i, src in enumerate(SRC):
        for (a_, b_) in PRIM_IV.get(src, []):
            if a_ - 0.1 <= t <= b_ + 0.6:
                x = W / 2 + (i - 2) * gap; y = base_y - maxh * tr[src] * grow - 26
                text_line(img, 'PRIMARY', t, max(105.4, a_), min(b_, 130.0), x, y, size=18, weight='Bold', color=CYAN, grad=False)
    text_line(img, 'Every second, a trust score for every source', t, 104.9, 112.3, W / 2, 120, size=38)
    text_line(img, 'GPS drifts away from the others', t, 114.9, 121.4, W / 2, 120, size=38, colors=[RED] + [TEXT] * 5)
    text_line(img, 'Flagged and excluded', t, 122.3, 126.5, W / 2, 120, size=38, colors=[AMBER, AMBER, RED])
    text_line(img, 'MagNav and Vision take over', t, 126.9, 130.6, W / 2, 120, size=38, colors=[VIOLET, TEXT, OK, TEXT, TEXT])

def _prim_iv():
    from plan_ts import ts_of_film
    iv = {}; cur = {}
    for f in range(3120, 4050):
        t = f / 30; pr = set(R[int(round(ts_of_film(t)))]['primary'])
        for s_ in SRC:
            if s_ in pr and s_ not in cur: cur[s_] = t
            if s_ not in pr and s_ in cur: iv.setdefault(s_, []).append((cur.pop(s_), t))
    for s_, a_ in cur.items(): iv.setdefault(s_, []).append((a_, 135.0))
    return iv
PRIM_IV = None
_LC = {}
def last_change(ts, s):
    """film time when source s last became primary (for the PRIMARY tag entrance)."""
    from plan_ts import film_of_ts
    i = int(ts)
    while i > 0 and s in R[i - 1]['primary']: i -= 1
    return film_of_ts(i)

# ---------------- Part 4: virtual camera over genuine captures ----------------
# keys: (time, centre x, centre y, zoom) in CSS px of the 1920x1080 app
VCAM = [(134.98, 960, 540, 1.0), (136.2, 960, 540, 1.0), (142.4, 945, 560, 1.06), (144.0, 560, 330, 1.62), (145.3, 560, 330, 1.66),
        (146.6, 1360, 330, 1.62), (150.3, 1360, 350, 1.66), (151.9, 1360, 430, 1.66), (153.2, 1400, 470, 1.85), (157.4, 1400, 480, 1.92),
        (158.6, 1100, 760, 1.35), (164.9, 960, 760, 1.35), (166.6, 960, 540, 1.0), (172.8, 960, 540, 1.0)]
def vcam(t):
    for i in range(len(VCAM) - 1):
        a, b = VCAM[i], VCAM[i + 1]
        if a[0] <= t <= b[0]:
            k = eio(a[0], b[0], t)
            z = math.exp(lerp(math.log(a[3]), math.log(b[3]), k))
            return lerp(a[1], b[1], k), lerp(a[2], b[2], k), z
    return 960, 540, 1.0
def crop_view(img_src, cx, cy, z, scale=1.5):
    w, h = W / z, H / z; cx = clamp(cx, w / 2, W - w / 2); cy = clamp(cy, h / 2, H - h / 2)
    box = ((cx - w / 2) * scale, (cy - h / 2) * scale, (cx + w / 2) * scale, (cy + h / 2) * scale)
    out = img_src.resize((W, H), Image.LANCZOS, box=box)
    return out, (cx - w / 2, cy - h / 2, z)
def tf(rect, T):
    if rect is None: return None
    x0, y0, z = T; return ((rect[0] - x0) * z, (rect[1] - y0) * z, rect[2] * z, rect[3] * z)
def tp(x, y, T): x0, y0, z = T; return (x - x0) * z, (y - y0) * z

MOUSE = json.load(open('/home/user/cap/mouse.json')) if os.path.exists('/home/user/cap/mouse.json') else {}
def sec(m, name):
    for c, r in (m or {}).get('secs', []):
        if name in c: return r
def overlay4(img, t, f, T):
    m = meta_near(META4, f)
    if not m: return
    # sensor trust panel, GPS row
    st_ = sec(m, 'p-trust')
    if st_: highlight(img, tf(st_, T), t, 143.6, 145.3, CYAN)
    if st_: highlight(img, tf((st_[0] + 8, st_[1] + 34, st_[2] - 16, 40), T), t, 144.2, 145.3, RED, pad=2, width=2)
    ps = sec(m, 'p-status')
    if ps:
        highlight(img, tf((ps[0] + 8, ps[1] + 36, ps[2] - 16, 48), T), t, 145.6, 146.5, CYAN, pad=2)        # status
        highlight(img, tf((ps[0] + 8, ps[1] + 100, ps[2] - 16, 58), T), t, 146.5, 147.9, CYAN, pad=2)       # primary source
        highlight(img, tf((ps[0] + 8, ps[1] + 168, ps[2] - 16, 66), T), t, 148.1, 150.4, CYAN, pad=2)       # confidence
    pa = sec(m, 'p-alert')
    if pa: highlight(img, tf(pa, T), t, 150.8, 152.3, RED)
    if pa: highlight(img, tf((pa[0] + 8, pa[1] + 110, pa[2] - 16, pa[3] - 118), T), t, 153.4, 157.2, CYAN, pad=4)
    # timeline markers as they are replayed
    for name, a, b in (('Jam', 159.3, 160.9), ('Spoof', 161.0, 162.0), ('Night', 162.1, 163.3), ('Flat map', 163.4, 165.2)):
        for mk in m.get('markers', []):
            if mk[0] == name:
                r = mk[1]; x, y = tp(r[0] + r[2] / 2, r[1] + r[3] / 2, T); ring_mark(img, x, y, 22 * T[2], t, a, b, AMBER if name != 'Spoof' else RED)
    pc = sec(m, 'p-compare')
    if pc: highlight(img, tf(pc, T), t, 166.8, 170.4, CYAN)
    mm = MOUSE.get(str(f))
    if mm and t < 172.2:
        x, y = tp(mm[0], mm[1], T)
        pr = 0
        for c in (152.6, 158.5, 159.3, 161.0, 162.1, 163.4, 165.6, 168.9, 170.6):
            if c <= t < c + 0.4: pr = (t - c) / 0.4
        cursor(img, x, y, scale=1.0 + 0.25 * (T[2] - 1), pressed=pr)
    text_line(img, 'Compare: how far each approach drifts from the true path', t, 166.9, 171.0, W / 2, 140, size=34, colors=[CYAN] + [TEXT] * 9)

# ---------------- Part 5 + end card ----------------
def overlay5(img, t, f):
    def block(lines, a, b, y0, size=38):
        n = sum(len(l.split(' ')) for l in lines); stg = (b - a) / n; i0 = 0
        for j, l in enumerate(lines):
            text_line(img, l, t, a + i0 * stg, OUTS[a], W / 2, y0 + j * size * 1.4, size=size, weight='Regular', stagger=stg)
            i0 += len(l.split(' '))
    OUTS = {173.4: 177.9, 178.1: 190.9, 191.4: 197.6}
    block(['Navigation should never depend on a single point of failure.'], 173.4, 176.6, 940)
    block(['By combining multiple navigation technologies with continuous sensor monitoring',
           'and adaptive trust-based selection, our system aims to provide',
           'a more resilient approach to aircraft navigation.'], 178.1, 189.0, 880, size=34)
    block(['Because when GPS cannot be trusted,', 'navigation must still find a way forward.'], 191.4, 196.0, 910)

def mark_layer(scale, ring_k=1.0, arrow_k=1.0, cx=W / 2, cy=H / 2, rot=0.0):
    """The TrueVector mark (ring r58 stroke 10 + arrowhead), drawn at 4x and reduced for clean edges."""
    S = 4; size = int(150 * scale * S) + 8
    lay = Image.new('RGBA', (size, size), (0, 0, 0, 0)); d = ImageDraw.Draw(lay); c = size / 2; k = scale * S
    if ring_k > 0:
        d.arc([c - 58 * k, c - 58 * k, c + 58 * k, c + 58 * k], 90, 90 + 360 * ring_k, fill=CYAN + (255,), width=max(1, int(10 * k)))
    if arrow_k > 0:
        P = [(0, -36), (30, 30), (0, 14), (-30, 30)]
        a = arrow_k; P = [(c + x * k * a, c + y * k * a) for x, y in P]
        d.polygon(P, fill=CYAN + (255,))
    lay = lay.resize((size // S, size // S), Image.LANCZOS)
    return lay, (int(cx - lay.width / 2), int(cy - lay.height / 2))

def endcard(img, t):
    if t < 197.9: return img
    jx, jy = 960, 546
    # 1) a cyan line rises from below and curls into the ring around the receding aircraft
    k_line = eio(197.9, 198.9, t)
    lay = Image.new('RGBA', img.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    r_mark = 58 * 0.9
    if k_line > 0 and t < 199.6:
        pts = [(jx + 40 * math.sin(i / 40 * 1.2), H + 20 - (H + 20 - (jy + r_mark)) * i / 40) for i in range(41)]
        arc = [(jx + r_mark * math.sin(math.radians(a)), jy + r_mark * math.cos(math.radians(a))) for a in range(0, 361, 6)]
        path = pts + arc; n = int(len(path) * k_line); tail = int(len(pts) * eio(198.5, 199.4, t))
        seg = path[tail:max(tail + 2, n)]
        if len(seg) > 1:
            d.line(seg, fill=CYAN + (255,), width=6, joint='curve')
            img.alpha_composite(lay.filter(ImageFilter.GaussianBlur(6))); img.alpha_composite(lay)
    # 2) the ring floods outward with the end-card navy; the mark stays
    flood = eie(199.3, 200.3, t)
    if flood > 0:
        R_ = r_mark + (math.hypot(W, H) / 2 + 40) * flood
        m = Image.new('L', img.size, 0); ImageDraw.Draw(m).ellipse([jx - R_, jy - R_, jx + R_, jy + R_], fill=255)
        bg = Image.new('RGBA', img.size, (6, 10, 19, 255))
        g = np.zeros((H, W, 4), np.uint8); yy, xx = np.mgrid[0:H, 0:W]
        img.paste(bg, (0, 0), m)
    sc = (0.9 + 0.55 * eoe(200.0, 201.3, t)) * (1 + 0.035 * eio(200.8, 203.4, t))
    up = eoe(200.0, 201.3, t) * 90
    ring_k = 1.0 if t > 198.9 else 0
    arrow_k = eoe(198.6, 199.4, t)
    if ring_k > 0 or arrow_k > 0:
        lay2, pos = mark_layer(sc, ring_k, arrow_k, jx, jy - up)
        glow = lay2.filter(ImageFilter.GaussianBlur(8)); img.alpha_composite(glow, pos); img.alpha_composite(lay2, pos)
    text_line(img, 'TrueVector', t, 200.6, 999, W / 2, jy - up + 150, size=96, weight='Bold', stagger=0.0)
    text_line(img, 'When GPS lies, TrueVector doesn’t.', t, 201.2, 999, W / 2, jy - up + 232, size=36, weight='Regular', color=TEXT2, stagger=0.09)
    return img

# ---------------- frame ----------------
def frame(f):
    t = f / FPS
    if f < F_P3:
        base = blender_frame('12', f)
        rgb = np.asarray(base)
        pov = sm(72.4, 73.2, t) * (1 - sm(79.4, 80.3, t))
        if pov > 0: rgb = np.clip(rgb.astype(np.float32) * (1 + 0.9 * pov) + 10 * pov, 0, 255).astype(np.uint8)
        rgb = app_grade(rgb, sm(98.5, 103.0, t))
        img = Image.fromarray(rgb).convert('RGBA'); overlay12(img, t, f)
    elif f < F_P4:
        p = f'{FILM}/p3/a{f:05d}.jpg'
        img = (read_rgb(p) if os.path.exists(p) else Image.new('RGB', (W, H), (20, 30, 50))).convert('RGBA')
        from plan_ts import ts_of_film
        columns(img, t, f, ts_of_film(t))
    elif f < F_P5:
        p = f'{FILM}/p4/a{f:05d}.jpg'
        src = Image.open(p).convert('RGB') if os.path.exists(p) else Image.new('RGB', (2880, 1620), (20, 30, 50))
        cx, cy, z = vcam(t); out, T = crop_view(src, cx, cy, z, src.width / W)
        img = out.convert('RGBA'); overlay4(img, t, f, T)
    else:
        base = blender_frame('5', min(f, 6010))
        rgb = app_grade(np.asarray(base), 1 - sm(T_P5 + 0.8, T_P5 + 4.4, t))
        img = Image.fromarray(rgb).convert('RGBA'); overlay5(img, t, f); img = endcard(img, t)
    return img.convert('RGB')

if __name__ == '__main__':
    mode = sys.argv[1]
    if mode == 'stills':
        out = sys.argv[2]; os.makedirs(out, exist_ok=True)
        for a in sys.argv[3:]:
            f = round(float(a) * FPS); frame(f).save(f'{out}/c{float(a):07.2f}.jpg', quality=90)
    else:
        out = sys.argv[2]; f0 = int(sys.argv[3]) if len(sys.argv) > 3 else 0; f1 = int(sys.argv[4]) if len(sys.argv) > 4 else NF - 1
        ff = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                               '-c:v', 'libx264', '-preset', 'slow', '-crf', '15', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', out], stdin=subprocess.PIPE)
        for f in range(f0, f1 + 1):
            ff.stdin.write(frame(f).tobytes())
            if f % 150 == 0: print('frame', f, flush=True)
        ff.stdin.close(); ff.wait()
