# Compositor helpers: easing, fonts, word-by-word text, tags, highlight outlines, cursor, vignette, bloom.
import math, numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1920, 1080
CYAN = (34, 229, 255); OK = (61, 255, 154); AMBER = (255, 176, 32); RED = (255, 61, 110)
VIOLET = (139, 108, 255); BLUE = (97, 166, 250); TEXT = (238, 243, 251); TEXT2 = (185, 195, 214); TEXT3 = (125, 138, 163)
BG = (5, 8, 15)

def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def sm(a, b, x): k = clamp((x - a) / (b - a)); return k * k * (3 - 2 * k)
def eio(a, b, x): k = clamp((x - a) / (b - a)); return 0.5 - 0.5 * math.cos(math.pi * k)
def eoe(a, b, x): k = clamp((x - a) / (b - a)); return 1.0 if k >= 1 else 1 - 2 ** (-9 * k)
def eie(a, b, x): k = clamp((x - a) / (b - a)); return 0.0 if k <= 0 else (1.0 if k >= 1 else 2 ** (9 * (k - 1)))
def eoc(a, b, x): k = clamp((x - a) / (b - a)); return 1 - (1 - k) ** 3
def lerp(a, b, k): return a + (b - a) * k

_F = {}
def font(size, weight='Medium', fam='sg'):
    key = (size, weight, fam)
    if key not in _F:
        if fam == 'sg':
            f = ImageFont.truetype('/home/user/prod/data/SpaceGrotesk.ttf', size); f.set_variation_by_name(weight)
        elif fam == 'mono':
            f = ImageFont.truetype(f'/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-{weight}.ttf', size)
        else:
            f = ImageFont.truetype(f'/usr/share/fonts/opentype/inter/Inter-{weight}.otf', size)
        _F[key] = f
    return _F[key]

# ---------------- text ----------------
_SPR = {}
def word_sprite(word, size, weight, color, fam='sg', grad=True):
    key = (word, size, weight, color, fam, grad)
    if key in _SPR: return _SPR[key]
    f = font(size, weight, fam); pad = int(size * 0.6)
    bb = f.getbbox(word); w = bb[2] - bb[0] + 2 * pad; h = int(size * 1.35) + 2 * pad
    m = Image.new('L', (w, h), 0); ImageDraw.Draw(m).text((pad - bb[0], pad), word, font=f, fill=255)
    col = np.zeros((h, w, 4), np.uint8); col[..., 0], col[..., 1], col[..., 2] = color
    if grad:   # subtle darker lower half of the letters
        g = np.linspace(1, 0.82, h)[:, None]; g[: h // 2] = 1
        for c in range(3): col[..., c] = (col[..., c] * g).astype(np.uint8)
    col[..., 3] = np.asarray(m)
    im = Image.fromarray(col, 'RGBA')
    # soft dark shadow for legibility over bright ground
    sh = Image.new('RGBA', (w, h), (0, 0, 0, 0)); a = m.filter(ImageFilter.GaussianBlur(size * 0.18)).point(lambda v: int(v * 0.55))
    sh.putalpha(a)
    out = Image.alpha_composite(sh, im); _SPR[key] = (out, pad, f.getlength(word), f.getlength(' '))
    return _SPR[key]

def text_line(img, text, t, t_in, t_out, cx, cy, size=34, weight='Medium', color=TEXT, align='center', stagger=0.075, fam='sg', colors=None, rise=16, grad=True):
    """Word-by-word: each word rises a little and sharpens from blurred. Exit: the line slides down behind its own edge."""
    if t < t_in or t > t_out + 0.6: return
    words = text.split()
    sprites = [word_sprite(w, size, weight, (colors[i] if colors and i < len(colors) else color), fam, grad) for i, w in enumerate(words)]
    total = sum(s[2] for s in sprites) + sum(s[3] for s in sprites[:-1])
    x = cx - total / 2 if align == 'center' else (cx if align == 'left' else cx - total)
    lh = size * 1.35; top = cy - lh / 2
    u = eie(t_out, t_out + 0.5, t) if t > t_out else 0.0
    dy_out = u * lh * 1.25
    for i, (sp, pad, wl, spw) in enumerate(sprites):
        k = eoc(t_in + i * stagger, t_in + i * stagger + 0.55, t)
        if k > 0:
            s = sp
            b = (1 - k) * size * 0.22
            if b > 0.3: s = sp.filter(ImageFilter.GaussianBlur(b))
            if k < 1: s = s.copy(); s.putalpha(s.getchannel('A').point(lambda v, k=k: int(v * k)))
            px, py = int(round(x - pad)), int(round(top - pad + (1 - k) * rise + dy_out))
            if u > 0:   # clip at the line's bottom edge
                clip_y = int(top + lh + size * 0.1) - py
                if clip_y <= 0: x += wl + spw; continue
                s = s.crop((0, 0, s.width, min(s.height, clip_y)))
            img.alpha_composite(s, (max(0, px), max(0, py)), (max(0, -px), max(0, -py)))
        x += wl + spw

def tag(img, text, t, t_in, t_out, ax, ay, dx, dy, color, size=24):
    """A label with a leader line from an anchor point (the line draws first, then the words)."""
    if t < t_in or t > t_out + 0.6: return
    d = ImageDraw.Draw(img)
    k = eoc(t_in, t_in + 0.45, t); u = eie(t_out, t_out + 0.45, t) if t > t_out else 0
    ex, ey = ax + dx, ay + dy
    sx, sy = lerp(ax, ex, u), lerp(ay, ey, u)
    if k > u: d.line([(sx, sy), (lerp(ax, ex, k), lerp(ay, ey, k))], fill=color + (200,), width=2)
    d.ellipse([ax - 4, ay - 4, ax + 4, ay + 4], outline=color + (230,), width=2) if u < 0.5 else None
    tx = ex + (10 if dx >= 0 else -10)
    text_line(img, text, t, t_in + 0.25, t_out, tx, ey, size=size, weight='Medium', color=color, align='left' if dx >= 0 else 'right', rise=8)

def rrect_path(x, y, w, h, r, n=200):
    pts = []
    segs = [((x + r, y), (x + w - r, y)), None, ((x + w, y + r), (x + w, y + h - r)), None, ((x + w - r, y + h), (x + r, y + h)), None, ((x, y + h - r), (x, y + r)), None]
    corners = [(x + w - r, y + r, -90), (x + w - r, y + h - r, 0), (x + r, y + h - r, 90), (x + r, y + r, 180)]
    for i in range(4):
        a, b = segs[2 * i]; pts += [a, b]
        cx, cy, a0 = corners[i]
        for j in range(1, 9): ang = math.radians(a0 + 90 * j / 8); pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    # resample by length
    L = [0]
    for i in range(1, len(pts)): L.append(L[-1] + math.dist(pts[i - 1], pts[i]))
    return pts, L

def partial(pts, L, a, b):
    tot = L[-1]; A, B = a * tot, b * tot; out = []
    for i in range(1, len(pts)):
        if L[i] < A or L[i - 1] > B: continue
        p0, p1 = pts[i - 1], pts[i]; l0, l1 = L[i - 1], L[i]
        k0 = clamp((A - l0) / max(1e-6, l1 - l0)); k1 = clamp((B - l0) / max(1e-6, l1 - l0))
        q0 = (lerp(p0[0], p1[0], k0), lerp(p0[1], p1[1], k0)); q1 = (lerp(p0[0], p1[0], k1), lerp(p0[1], p1[1], k1))
        if not out: out.append(q0)
        out.append(q1)
    return out

def highlight(img, rect, t, t_in, t_out, color=CYAN, r=14, width=3, pad=8):
    """Outline that draws itself around a rectangle (from the top-left corner), glows, then retracts."""
    if t < t_in or t > t_out + 0.5 or rect is None: return
    x, y, w, h = rect; x -= pad; y -= pad; w += 2 * pad; h += 2 * pad
    k = eoc(t_in, t_in + 0.6, t); u = eie(t_out, t_out + 0.45, t) if t > t_out else 0
    pts, L = rrect_path(x, y, w, h, r)
    seg = partial(pts, L, u, k)
    if len(seg) < 2: return
    lay = Image.new('RGBA', img.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.line(seg, fill=color + (255,), width=width + 4, joint='curve')
    glow = lay.filter(ImageFilter.GaussianBlur(7))
    img.alpha_composite(glow); img.alpha_composite(glow)
    d2 = ImageDraw.Draw(img); d2.line(seg, fill=color + (255,), width=width, joint='curve')

def ring_mark(img, cx, cy, r, t, t_in, t_out, color=CYAN, width=3):
    """Circle that draws itself (used to point at small things)."""
    if t < t_in or t > t_out + 0.5: return
    k = eoc(t_in, t_in + 0.55, t); u = eie(t_out, t_out + 0.45, t) if t > t_out else 0
    a0, a1 = -90 + 360 * u, -90 + 360 * k
    if a1 <= a0: return
    lay = Image.new('RGBA', img.size, (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.arc([cx - r, cy - r, cx + r, cy + r], a0, a1, fill=color + (255,), width=width + 4)
    img.alpha_composite(lay.filter(ImageFilter.GaussianBlur(6)))
    ImageDraw.Draw(img).arc([cx - r, cy - r, cx + r, cy + r], a0, a1, fill=color + (255,), width=width)

_CUR = {}
def cursor(img, x, y, scale=1.0, pressed=0.0):
    s = round(scale, 2)
    if s not in _CUR:
        P = [(0, 0), (0, 25), (6.5, 19.2), (10.8, 28.5), (14.6, 26.8), (10.4, 17.8), (18.5, 17.8)]
        n = 3; sz = int(40 * s * n)
        m = Image.new('RGBA', (sz, sz), (0, 0, 0, 0)); d = ImageDraw.Draw(m)
        o = 4 * n
        Q = [(o + px * s * n, o + py * s * n) for px, py in P]
        d.polygon(Q, fill=(0, 0, 0, 255)); d.line(Q + [Q[0]], fill=(0, 0, 0, 255), width=int(4 * s * n))
        Q2 = [(o + px * s * n, o + py * s * n) for px, py in P]
        d.polygon(Q2, fill=(255, 255, 255, 255)); d.line(Q2 + [Q2[0]], fill=(20, 24, 32, 255), width=int(1.6 * s * n))
        m = m.resize((sz // n, sz // n), Image.LANCZOS)
        sh = Image.new('RGBA', m.size, (0, 0, 0, 0)); sh.putalpha(m.getchannel('A').filter(ImageFilter.GaussianBlur(3)).point(lambda v: int(v * 0.45)))
        _CUR[s] = (sh, m, 4 * s)
    sh, m, o = _CUR[s]
    if pressed > 0:
        rr = 10 + 22 * pressed; d = ImageDraw.Draw(img)
        d.ellipse([x - rr, y - rr, x + rr, y + rr], outline=CYAN + (int(220 * (1 - pressed)),), width=3)
    img.alpha_composite(sh, (int(x - o + 2), int(y - o + 4))); img.alpha_composite(m, (int(x - o), int(y - o)))

# ---------------- grading ----------------
_V = None
def vignette_mask():
    global _V
    if _V is None:
        yy, xx = np.mgrid[0:H, 0:W]; u = xx / (W - 1); v = yy / (H - 1)
        d = np.hypot(u - 0.5, v - 0.5)
        # postprocessing Vignette (offset .25, darkness .75): smoothstep(0.8, offset * 0.799, d * (darkness + offset))
        e0, e1 = 0.8, 0.25 * 0.799; x = np.clip((d * 1.0 - e0) / (e1 - e0), 0, 1); _V = (x * x * (3 - 2 * x)).astype(np.float32)
    return _V

def app_grade(rgb, w):
    """Bloom + vignette like the webapp's post-processing, weighted by w (0..1). rgb: uint8 HxWx3."""
    if w <= 0.001: return rgb
    f = rgb.astype(np.float32) / 255
    small = Image.fromarray(rgb).resize((W // 4, H // 4), Image.BILINEAR)
    s = np.asarray(small).astype(np.float32) / 255
    lum = s @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    bright = s * np.clip((lum - 0.55) / 0.2, 0, 1)[..., None]
    b1 = np.asarray(Image.fromarray((bright * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(6))).astype(np.float32) / 255
    b2 = np.asarray(Image.fromarray((bright * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(18))).astype(np.float32) / 255
    bl = np.asarray(Image.fromarray(((b1 + b2) * 0.5 * 255).clip(0, 255).astype(np.uint8)).resize((W, H), Image.BILINEAR)).astype(np.float32) / 255
    f = f + bl * 0.9 * w
    V = vignette_mask(); f = f * (1 - w + w * V[..., None])
    return (f.clip(0, 1) * 255).astype(np.uint8)
