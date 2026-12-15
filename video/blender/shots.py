# Per-frame state for every Blender shot. Scene(part).apply(t) sets everything for video time t (seconds).
import bpy, math, json, os, sys
from mathutils import Vector, Euler, Matrix, Quaternion
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import world as W, tvdata as D, fx
TLJ = json.load(open(os.path.join(HERE, '..', 'timeline.json')))
TL = {s['shot']: s for s in TLJ['shots']}
def st(n): return TL[n]['start']
P12_TS0 = 456.0              # replay second at video t = 0
P5_TS0 = 875.0               # replay second at the start of shot 16 (where the app capture hands over)
CYAN = (0.13, 0.9, 1.0); RED = (1.0, 0.24, 0.43); GREEN = (0.2, 0.83, 0.6); AMBER = (1.0, 0.69, 0.13); VIOLET = (0.55, 0.42, 1.0); BLUE = (0.38, 0.65, 0.98)
sm = W.smooth
def lerp(a, b, k): return a + (b - a) * k
def vlerp(a, b, k): return Vector(a).lerp(Vector(b), k)

def hermite(keys, t):
    """monotone C1 spline (PCHIP) through keys [(t, value)], value = tuple or float. No overshoot between equal keys."""
    if t <= keys[0][0]: return keys[0][1]
    if t >= keys[-1][0]: return keys[-1][1]
    T = [k[0] for k in keys]; Vs = [_v(k[1]) for k in keys]; n = len(keys)
    i = max(j for j in range(n - 1) if T[j] <= t)
    res = []
    for c in range(len(Vs[0])):
        y = [v[c] for v in Vs]
        d = [(y[j + 1] - y[j]) / (T[j + 1] - T[j]) for j in range(n - 1)]
        def m(j):
            if j == 0: return d[0] * 0.0
            if j == n - 1: return d[-1] * 0.0
            a, b = d[j - 1], d[j]
            if a * b <= 0: return 0.0
            w1 = 2 * (T[j + 1] - T[j]) + (T[j] - T[j - 1]); w2 = (T[j + 1] - T[j]) + 2 * (T[j] - T[j - 1])
            return (w1 + w2) / (w1 / a + w2 / b)
        h = T[i + 1] - T[i]; s_ = (t - T[i]) / h
        h00 = 2 * s_ ** 3 - 3 * s_ ** 2 + 1; h10 = s_ ** 3 - 2 * s_ ** 2 + s_; h01 = -2 * s_ ** 3 + 3 * s_ ** 2; h11 = s_ ** 3 - s_ ** 2
        res.append(h00 * y[i] + h10 * h * m(i) + h01 * y[i + 1] + h11 * h * m(i + 1))
    return res if isinstance(keys[0][1], (tuple, list)) else res[0]
def _v(x): return list(x) if isinstance(x, (tuple, list)) else [x]

def look(cam, loc, tgt, up=Vector((0, 0, 1))):
    f = (Vector(tgt) - Vector(loc)).normalized(); r = f.cross(up)
    if r.length < 1e-6: r = f.cross(Vector((0, 1, 0)))
    r.normalize(); u = r.cross(f)
    M = Matrix((r, u, -f)).transposed(); cam.location = loc; cam.rotation_mode = 'QUATERNION'; cam.rotation_quaternion = M.to_quaternion()

# ---------------- camera keys, jet-local (forward, left, up) in metres ----------------
CAM12 = [  # t, cam(f,l,u), target(f,l,u), lens
 (0.0,  (20, 13, -1.5),   (2, 0, 0.5),    50),
 (3.0,  (-14, 25, 3.5),   (0, 0, 0.5),    45),
 (6.2,  (-30, 30, 7),     (-2, 0, 0.6),   41),
 (8.27, (-46, 40, 11),    (300, 0, 450),  36),
 (10.6, (-95, 115, -10),  (250, -30, 150), 22),
 (12.2, (90, 39, 209),    (0, 0, 0),      30),
 (14.6, (9, 13, 46),      (0, 0, 0),      34),
 (17.0, (-40, 70, 110),   (0, 0, 0),      30),
 (21.5, (-52, 84, 128),   (0, 0, 0),      30),
 (24.5, (-30, 45, 210),   (0, 0, 0),      34),
 (29.5, (-2, 6, 300),     (0, 0, 0),      36),
 (36.5, (-1, 1.5, 285),   (0, 0, 0),      37),
 (40.0, (-1, 1.2, 275),   (0, 0, 0),      37),
 (44.0, (-130, 140, 90),  (0, 0, 8),      38),
 (47.5, (-42, 50, -12),   (0, 0, 10),     34),
 (51.0, (-27, 33, -6),    (0, 0, 6),      36),
 (52.6, (-1.0, 4.2, 0.6), (0.6, 0, 0),    30),
 (54.6, (1.6, 1.3, 0.55), (0.2, 0, -0.1), 26),
 (56.9, (2.6, 1.9, 0.9),  (0.2, 0, -0.1), 26),
 (58.7, (-14, 20, 6),     (120, 0, -4),   28),
 (62.06,(-30, 26, 4),     (22, -4, -16),  30),
 (67.5, (-42, 24, 2),     (30, -6, -24),  26),
 (71.0, (-4, 4, -7),      (1.4, 0, -40),  32),
 (72.9, (1.4, 0.02, -2.35),(1.4, 0.0, -60), 30),
 (79.2, (1.4, 0.02, -2.45),(1.4, 0.0, -60), 34),
 (81.0, (-14, 20, -4),    (0, 0, -3),     26),
 (84.3, (-160, 260, -1150), (0, 0, -99999), 30),
 (87.28,(-230, 330, -1500), (0, 0, -99999), 30),
 (88.7, (-170, 220, -520), (0, 0, 0),     30),
 (91.0, (-95, 75, 28),    (0, 0, 0),      32),
 (96.5, (-60, 28, 140),   (0, 0, 0),      34),
]
RISE0, RISE1 = 96.5, 103.6     # final rise to the webapp's top view (170 app units above the aircraft)
APP_TOP_H = 170 * W.U
def status_col(ts):
    st_ = D.data()['R'][int(ts)]['status']
    return W.lin((1.0, 0.239, 0.431)) if st_ == 'SPOOF DETECTED' else W.lin((1.0, 0.69, 0.125)) if st_ == 'DEGRADED' else CYAN
APP_FOV = math.radians(42)

class Scene:
    def __init__(s, part='12'):
        s.part = part; s.sc = bpy.context.scene
        mode = 'dusk' if part == '12' else 'dawn'
        s.ts0 = P12_TS0 if part == '12' else P5_TS0
        cx, cy = D.pos(s.ts0 + (50 if part == '12' else 15))
        s.tmat = W.terrain(cx, cy); s.mapness = s.tmat.node_tree.nodes['mapness']
        W.sky(s.sc, mode); s.key = W.key_light(mode)
        s.cloud = W.clouds(cx, cy, 4300)
        s.jet = W.jet(); s.jm = s.sc.objects['JetMesh']
        s._xray_material()
        s.cam = W.camera('Cam', 50); s.cam.data.dof.use_dof = True; s.cam.data.dof.aperture_fstop = 2.8
        s.cam.data.angle_y = APP_FOV
        lm = fx.glow_mat('LineMat'); s.lm = lm; sh = fx.shell_mat('ShellMat')
        # satellites + their signal lines (jet-local anchors)
        s.sat_local = [(700, -250, 650), (350, 120, 800), (900, 350, 500)]
        s.sats = [fx.satellite(f'Sat{i}') for i in range(3)]
        for o in s.sats: o.scale = (4.0, 4.0, 4.0)
        s.sig = [fx.line(f'Signal{i}', lm, 0.55) for i in range(3)]
        s.marker = fx.path_tube('Marker', lm, 96)
        # jamming
        s.waves = [fx.sphere(f'Wave{i}', sh) for i in range(4)]
        s.jammer = s._jammer()
        # spoofing
        s.ghost = s._ghost(); s.fmark = fx.path_tube('FakeMarker', lm, 96)
        s.true_trk = fx.path_tube('TrueTrack', lm, 60)
        s.fake_trk = fx.path_tube('FakeTrack', lm, 60)
        # five reference rings
        s.rings = [fx.path_tube(f'Ref{i}', lm, 128) for i in range(5)]
        s.beam = fx.line('GpsBeam', lm, 0.8)
        # INS
        s.imu = s._imu(); s.cone = s._cone(sh); s.pred = fx.line('Predicted', lm, 0.35)
        # MagNav trace
        s.trace = fx.path_tube('MagTrace', lm, 120)
        # Vision: lens and ground features
        s.lens = s._lens(); s.features = s._features()
        # Terrain: altimeter beam and profiles
        s.alt_beam = s._alt_beam(sh)
        s.prof_ground = fx.path_tube('ProfileGround', lm, 120)
        s.prof_meas = fx.path_tube('ProfileMeasured', lm, 120)
        # fusion
        s.flines = [fx.line(f'Fuse{i}', lm, 0.7) for i in range(5)]
        s.fring = fx.path_tube('FusedRing', lm, 128)
        s.halo = s._halo()
        s.trails = [fx.path_tube(f'Trail{i}', lm, 48) for i in range(5)]
        s.icon = fx.icon('Icon'); s.ours_trk = fx.path_tube('OursTrack', lm, 160)
        s.all_fx = [o for o in s.sc.objects if o.name.startswith(('Sat', 'Signal', 'Marker', 'Wave', 'Jammer', 'Ghost', 'FakeMarker', 'TrueTrack', 'FakeTrack', 'Ref', 'GpsBeam', 'Imu', 'Cone', 'Predicted', 'MagTrace', 'Road', 'River', 'AltBeam', 'Profile', 'Fuse', 'Halo', 'Icon', 'OursTrack', 'Trail'))]

    # ---------- builders ----------
    def _xray_material(s):
        mt = s.jm.data.materials[0]; nt = mt.node_tree; b = nt.nodes['Principled BSDF']; out = nt.nodes['Material Output']
        lw = W.node(nt, 'ShaderNodeLayerWeight', (0, -500)); lw.inputs['Blend'].default_value = 0.35
        pw = W.node(nt, 'ShaderNodeMath', (100, -500), operation='POWER'); W.link(nt, lw.outputs['Facing'], pw.inputs[0]); pw.inputs[1].default_value = 4.0
        em = W.node(nt, 'ShaderNodeEmission', (200, -500)); em.inputs['Color'].default_value = (*CYAN, 1); em.inputs['Strength'].default_value = 0.9
        tr = W.node(nt, 'ShaderNodeBsdfTransparent', (200, -650))
        xm = W.node(nt, 'ShaderNodeMixShader', (400, -550)); W.link(nt, pw.outputs[0], xm.inputs['Fac']); W.link(nt, tr.outputs[0], xm.inputs[1]); W.link(nt, em.outputs[0], xm.inputs[2])
        xa = fx.prop_attr(nt, 'xray', (400, -300))
        mx = W.node(nt, 'ShaderNodeMixShader', (700, 0)); W.link(nt, xa.outputs['Fac'], mx.inputs['Fac']); W.link(nt, b.outputs[0], mx.inputs[1]); W.link(nt, xm.outputs[0], mx.inputs[2])
        W.link(nt, mx.outputs[0], out.inputs['Surface']); s.jm['xray'] = 0.0
    def _jammer(s):
        bpy.ops.mesh.primitive_cylinder_add(radius=6, depth=60); o = bpy.context.object; o.name = 'Jammer'
        o.data.materials.append(fx.emissive('JamRed', RED, 4)); return o
    def _ghost(s):
        g = s.jm.copy(); g.data = s.jm.data.copy(); g.name = 'Ghost'; s.sc.collection.objects.link(g); g.parent = None
        m = fx.emissive('GhostMat', RED, 2.0); g.data.materials.clear(); g.data.materials.append(m)
        w = g.modifiers.new('wire', 'WIREFRAME'); w.thickness = 0.004; return g
    def _imu(s):
        root = bpy.data.objects.new('Imu', None); s.sc.collection.objects.link(root); root.parent = s.jet; root.location = (0.4, 0, -0.15)
        bpy.ops.mesh.primitive_cube_add(size=0.42); c = bpy.context.object; c.name = 'ImuBox'; c.parent = root
        c.data.materials.append(fx.emissive('ImuDark', (0.02, 0.05, 0.09), 0.2))
        w = c.copy(); w.data = c.data.copy(); w.name = 'ImuWire'; s.sc.collection.objects.link(w); w.parent = root; w.modifiers.new('w', 'WIREFRAME').thickness = 0.012
        w.data.materials.clear(); w.data.materials.append(fx.emissive('ImuEdge', CYAN, 2.5))
        s.axes = []
        for i, (col, rot) in enumerate(((CYAN, (0, math.pi / 2, 0)), (GREEN, (-math.pi / 2, 0, 0)), ((0.9, 0.95, 1.0), (0, 0, 0)))):
            bpy.ops.mesh.primitive_cylinder_add(radius=0.012, depth=0.5, location=(0, 0, 0.25)); a = bpy.context.object; a.name = f'ImuAxis{i}'
            bpy.ops.mesh.primitive_cone_add(radius1=0.035, depth=0.09, location=(0, 0, 0.52)); h = bpy.context.object; h.name = f'ImuHead{i}'
            piv = bpy.data.objects.new(f'ImuPivot{i}', None); s.sc.collection.objects.link(piv); piv.parent = root; piv.rotation_euler = rot
            m = fx.emissive(f'Axis{i}', col, 2.5)
            for o in (a, h): o.parent = piv; o.data.materials.append(m)
            s.axes.append(piv)
        return root
    def _cone(s, sh):
        bpy.ops.mesh.primitive_cone_add(vertices=64, radius1=1.0, radius2=0.0, depth=1.0, end_fill_type='NOTHING'); c = bpy.context.object; c.name = 'Cone'
        c.data.materials.append(sh); fx.set_props(c, col=CYAN, strength=0.0); c.rotation_mode = 'QUATERNION'; return c
    def _lens(s):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=0.16, location=(1.4, 0, -2.06)); l = bpy.context.object; l.name = 'Lens'; l.scale = (1, 1, 0.55); l.parent = s.jet
        m = bpy.data.materials.new('LensGlass'); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (0.01, 0.015, 0.03, 1); b.inputs['Roughness'].default_value = 0.03; b.inputs['Coat Weight'].default_value = 1
        l.data.materials.append(m); bpy.ops.object.shade_smooth(); return l
    def _features(s):
        """Roads and a river on the ground under the aircraft during the Vision shot."""
        import numpy as np
        t_mid = st(8) + 3.5; ts = s.ts0 + t_mid; gx, gy = D.pos(ts); hd = D.heading(ts)
        fw = (math.sin(hd), math.cos(hd)); lf = (-fw[1], fw[0])
        def gpt(f, l):  # app units
            x = gx + fw[0] * f + lf[0] * l; y = gy + fw[1] * f + lf[1] * l; return (x * W.U, y * W.U, float(D.height(x, y)) * W.U + 4)
        feats = {}
        river = [gpt(f, 6 * math.sin(f / 7.0) - 2) for f in np.linspace(-30, 30, 300)]
        roadA = [gpt(f, -0.4 * f + 3) for f in np.linspace(-30, 30, 80)]
        roadB = [gpt(0.3 * l + 4, l) for l in np.linspace(-30, 30, 80)]
        rm = bpy.data.materials.new('RiverMat'); rm.use_nodes = True; _b = rm.node_tree.nodes['Principled BSDF']; _b.inputs['Base Color'].default_value = (0.01, 0.02, 0.035, 1); _b.inputs['Roughness'].default_value = 0.08; _b.inputs['Emission Color'].default_value = (0.05, 0.09, 0.16, 1); _b.inputs['Emission Strength'].default_value = 0.5; dm = fx.emissive('RoadMat', (1.0, 0.62, 0.28), 1.2)
        fx.ribbon('River', river, 70, rm); fx.ribbon('RoadA', roadA, 14, dm); fx.ribbon('RoadB', roadB, 14, dm)
        # feature points used for the on-screen markers (exported for the compositor)
        s.feature_pts = [gpt(f, l) for f, l in ((4.0 + 0.3 * -1.6, -1.6), (-9, 6 * math.sin(-9 / 7.0) - 2), (8, 6 * math.sin(8 / 7.0) - 2), (-12, 7.8), (14, -2.6), (2, 6 * math.sin(2 / 7.0) - 2), (10, 7.0))]
        return feats
    def _alt_beam(s, sh):
        bpy.ops.mesh.primitive_cone_add(vertices=48, radius1=1.0, radius2=0.0, depth=1.0, end_fill_type='NOTHING'); c = bpy.context.object; c.name = 'AltBeam'
        c.data.materials.append(sh); fx.set_props(c, col=AMBER, strength=0.0); c.rotation_mode = 'QUATERNION'; return c
    def _halo(s):
        bpy.ops.mesh.primitive_circle_add(vertices=96, radius=1.0, fill_type='NGON'); h = bpy.context.object; h.name = 'Halo'
        m = bpy.data.materials.new('HaloMat'); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
        out = W.node(nt, 'ShaderNodeOutputMaterial', (600, 0)); em = W.node(nt, 'ShaderNodeEmission', (0, 100)); em.inputs['Color'].default_value = (0.08, 0.55, 0.65, 1); em.inputs['Strength'].default_value = 0.5
        tr = W.node(nt, 'ShaderNodeBsdfTransparent', (0, -100)); a = fx.prop_attr(nt, 'str', (0, 300))
        mx = W.node(nt, 'ShaderNodeMixShader', (300, 0)); W.link(nt, a.outputs['Fac'], mx.inputs['Fac']); W.link(nt, tr.outputs[0], mx.inputs[1]); W.link(nt, em.outputs[0], mx.inputs[2]); W.link(nt, mx.outputs[0], out.inputs['Surface'])
        h.data.materials.append(m); h['str'] = 0.0; return h

    # ---------- helpers ----------
    def ground_target(s, ts, t, g):
        # keys whose target z is -99999 aim at the ground under the aircraft (blended smoothly with neighbours)
        def resolve(v):
            if v[2] < -90000:
                p = s.L(ts, (0, 0, 0)); return Vector((p.x, p.y, float(D.height(p.x / W.U, p.y / W.U)) * W.U + 30))
            return s.L(ts, v)
        keys = [(k[0], k[2]) for k in CAM12]
        i = max([j for j in range(len(keys)) if keys[j][0] <= t] or [0]); j = min(len(keys) - 1, i + 1)
        a, b = resolve(keys[i][1]), resolve(keys[j][1])
        if keys[i][1][2] < -90000 or keys[j][1][2] < -90000:
            k = 0 if keys[j][0] == keys[i][0] else sm(keys[i][0], keys[j][0], t); return a.lerp(b, k)
        return s.L(ts, g)
    def frame(s, ts):
        p, r = W.jet_pose(ts); fw = W.fwd_vec(ts); lf = Vector((-fw.y, fw.x, 0)); return p, fw, lf
    def L(s, ts, v):
        p, fw, lf = s.frame(ts); return p + fw * v[0] + lf * v[1] + Vector((0, 0, v[2]))
    def hide(s, o, h):
        o.hide_render = h
        for c in o.children_recursive: c.hide_render = h

    # ---------- per-frame ----------
    def apply(s, t):
        for o in s.all_fx: o.hide_render = True
        s.jm['xray'] = 0.0; s.mapness.outputs[0].default_value = 0.0; s.cloud.hide_render = False
        s.tmat.node_tree.nodes['magness'].outputs[0].default_value = 0.0
        s.jm.scale = (8.5, 8.5, 8.5); s.jm.hide_render = False
        for o in s.jet.children: o.hide_render = False
        s.imu.hide_render = True
        for c in s.imu.children_recursive: c.hide_render = True
        s.lens.hide_render = True
        if s.part == '12': s.apply12(t)
        else: s.apply5(t)
        nt = s.tmat.node_tree; nt.nodes['utime'].outputs[0].default_value = t
        ts_ = s.ts0 + (t if s.part == '12' else t - st(16)); x_, y_ = D.pos(ts_, 'ours'); pp = nt.nodes['planepos']
        pp.inputs[0].default_value = x_ * W.U; pp.inputs[1].default_value = y_ * W.U

    def apply12(s, t):
        ts = s.ts0 + t; p, r = W.jet_pose(ts); s.jet.location = p; s.jet.rotation_euler = r
        # ---- camera
        if t < RISE0:
            k = hermite([(k[0], k[1]) for k in CAM12], t); g = hermite([(k[0], k[2]) for k in CAM12], t); lens = hermite([(k[0], k[3]) for k in CAM12], t)
            loc = s.L(ts, k); tgt = s.ground_target(ts, t, g)
            up = Vector((0, 0, 1))
            if 25 < t < 44:   # top-down: heading-up view
                up = s.frame(ts)[1]
            look(s.cam, loc, tgt, up); s.cam.data.lens = lens
            s.cam.data.dof.focus_distance = max(1.0, (s.L(ts, (0, 0, 0)) - loc).length)
            if 72.5 < t < 79.6: s.cam.data.dof.focus_distance = 3000
        else:
            s.rise(t, ts)
        s.cam.data.sensor_fit = 'VERTICAL'
        fx.CAM[0] = s.cam.location.copy()
        s.shot_fx(t, ts)

    def rise(s, t, ts):
        """camera climbs from the last key to the webapp's top view: 170 app units above the aircraft, north up."""
        k0 = CAM12[-1]; loc0 = s.L(ts, k0[1]); jetp = s.jet.location.copy()
        x, y = D.pos(ts, 'ours'); app_target = Vector((x * W.U, y * W.U, D.alt(ts) * W.U))
        u = sm(RISE0, RISE1, t)
        h0 = (loc0 - jetp).length; h = math.exp(math.log(h0) + (math.log(APP_TOP_H) - math.log(h0)) * u)
        tgt = jetp.lerp(app_target, u)
        above = tgt + Vector((0, 0, h))
        d0 = (loc0 - jetp).normalized(); d1 = Vector((0, -0.0001, 1)).normalized()
        dirv = d0.lerp(d1, sm(0.0, 0.75, u)).normalized()
        loc = tgt + dirv * h
        up = Vector((0, 0, 1)).lerp(Vector((0, 1, 0)), sm(0.3, 0.9, u)).normalized()
        look(s.cam, loc, tgt, up)
        s.cam.data.angle_y = APP_FOV * 1.0 if u > 0.999 else None or s.cam.data.angle_y
        lens0 = k0[3]; s.cam.data.lens = lens0
        fov_end = APP_FOV; fov0 = 2 * math.atan(12 / lens0)
        s.cam.data.angle_y = fov0 + (fov_end - fov0) * sm(0.2, 1.0, u)
        s.cam.data.dof.focus_distance = h

    def shot_fx(s, t, ts):
        p, fw, lf = s.frame(ts)
        jet = s.jet.location
        # ---------- satellites & signal lines (shots 1-4) ----------
        if 6.0 < t < 37.2 or 44.0 < t < 52.0 or 87.5 < t < 94:
            for i, sat in enumerate(s.sats):
                drift = (1 - W.ease_out_expo((t - 6.0) / 4.0)) * 120 if t < 12 else 0
                sp = s.L(ts, (s.sat_local[i][0], s.sat_local[i][1], s.sat_local[i][2] + drift)); sat.location = sp
                sat.rotation_euler = (0.3, 0.2 * i, t * 0.05 + i)
                s.hide(sat, False)
        # signal lines
        if 8.4 < t < 37.2:
            for i, ln in enumerate(s.sig):
                a = s.sats[i].location; b = jet + Vector((0, 0, 1.0)); fx.place_line(ln, a, b, 0.55 + 0.25 * (i == 1))
                grow = sm(8.6 + 0.35 * i, 10.0 + 0.35 * i, t)
                reach = grow
                col = CYAN; noise = 0.0; dash = 1.0; strength = 7.0
                phase = t * 1.4 + i * 0.3
                if t > 16.6: noise = sm(16.6, 18.5, t) * 0.75
                if t > 19.0: reach = 1 - sm(19.0, 20.4, t)                 # signals drop out
                if t > 22.6:                                               # re-form for the spoofing beat
                    reach = sm(22.8 + 0.3 * i, 24.0 + 0.3 * i, t); noise = 0.0
                    if i == 1: col = tuple(lerp(c1, c2, sm(24.2, 25.4, t)) for c1, c2 in zip(CYAN, RED))
                    if t > 35.2: reach = 1 - sm(35.2, 36.8, t)
                fx.set_props(ln, col=col, strength=strength, reach=reach, phase=phase, dash=dash, noise=noise, length=ln['len'])
                ln.hide_render = reach <= 0.001
        # position marker
        if 11.0 < t < 21.2 or 24.0 < t < 36.0:
            m = s.marker; m.hide_render = False
            if t < 21.2:
                lock = sm(11.0, 12.9, t); rad = lerp(70, 13, lock)
                vis = 1.0
                if t > 19.3:   # flicker then gone
                    vis = (1.0 if math.sin(t * 38) > 0 else 0.15) * (1 - sm(20.4, 21.1, t))
                fx.set_props(m, col=CYAN, strength=6 * vis, reach=1, length=1)
            else:
                rad = 13; fx.set_props(m, col=CYAN, strength=6 * sm(24.0, 25.0, t) * (1 - sm(35.0, 36.0, t)), reach=1, length=1)
            fx.place_path(m, fx.circle_pts(jet + Vector((0, 0, 0.3)), rad), width_scale=1.3)
        # ---------- jamming ----------
        if 13.8 < t < 25.0:
            j0 = s.ts0 + 17; jp, jfw, jlf = s.frame(j0)
            depth = jp.z - float(D.height(jp.x / W.U, jp.y / W.U)) * W.U
            hdir = (jfw * 0.5 + jlf * -0.87).normalized(); g = jp + hdir * depth * 0.733
            g.z = float(D.height(g.x / W.U, g.y / W.U)) * W.U
            s.jammer.location = g + Vector((0, 0, 30)); s.jammer.hide_render = t > 22.4; s.jammer.scale = (1.5, 1.5, 1.5)
            dist_cam = (jet - g).length
            for i, wv in enumerate(s.waves):
                age = t - (13.9 + i * 1.6)
                if age <= 0 or t > 19.0 + i * 1.6 and t > 21.5: wv.hide_render = True; continue
                rad = 900 + age * 1400
                wv.location = g; wv.scale = (rad, rad, rad); wv.hide_render = rad > dist_cam * 2.2
                wv['col'] = list(RED); wv['str'] = 1.4 * (1 - sm(19.5, 21.5, t))
        # ---------- spoofing ----------
        if 24.5 < t < 37.0:
            drift = sm(25.8, 33.0, t) * (1 - sm(35.3, 36.9, t))
            off = lf * (110 * drift) + fw * (-10 * drift)
            s.ghost.hide_render = drift < 0.01; s.ghost.location = s.jm.matrix_world.translation + off if False else jet + off
            s.ghost.rotation_euler = s.jet.rotation_euler; s.ghost.rotation_euler.z += math.radians(-12 * drift); s.ghost.scale = (8.5, 8.5, 8.5)
            s.ghost.rotation_mode = 'XYZ'; s.ghost.rotation_euler.z = s.jet.rotation_euler.z + math.pi / 2 - math.radians(12 * drift)
            s.fmark.hide_render = drift < 0.01; fx.place_path(s.fmark, fx.circle_pts(jet + off + Vector((0, 0, 0.3)), 13), width_scale=1.3)
            fx.set_props(s.fmark, col=RED, strength=6, reach=1, length=1)
            # tracks: last 60 m.. behind
            n = 40; tp = []; fp = []
            for j in range(n):
                back = (n - 1 - j) / (n - 1) * 420
                q = jet - fw * back + Vector((0, 0, 0.5)); tp.append(q)
                dj = drift * max(0, 1 - back / 420) ** 1.6
                fp.append(q + lf * 110 * dj - fw * 10 * dj)
            fx.place_path(s.true_trk, tp, width_scale=1.4); fx.place_path(s.fake_trk, fp, width_scale=1.4)
            s.true_trk.hide_render = False; s.fake_trk.hide_render = drift < 0.01
            fx.set_props(s.true_trk, col=CYAN, strength=5 * sm(25.0, 26.0, t) * (1 - sm(36.0, 37.0, t)), reach=1, length=1)
            fx.set_props(s.fake_trk, col=RED, strength=4, reach=1, dash=1, phase=-t * 0.8, length=16)
        # ---------- five reference rings ----------
        cols5 = [CYAN, BLUE, VIOLET, GREEN, AMBER]
        if 36.9 < t < 47.0:
            for i, rg in enumerate(s.rings):
                k = W.ease_out_expo((t - (37.2 + 0.32 * i)) / 2.2)
                rad = lerp(4, 24 + i * 13, k)
                if i == 0: rad = rad * (1 - sm(44.4, 45.6, t)) + 0.01
                rg.hide_render = k <= 0.001 or rad < 0.05
                if not rg.hide_render: fx.place_path(rg, fx.circle_pts(jet + Vector((0, 0, 0.2)), rad, 129), width_scale=1.2)
                fx.set_props(rg, col=cols5[i], strength=5 * (1 - sm(45.2, 46.6, t) * (i > 0)), reach=1, length=1)
        # GPS beam (shot 5 end -> shot 6)
        if 44.4 < t < 52.2:
            top = s.L(ts, s.sat_local[1]); fx.place_line(s.beam, jet + Vector((0, 0, 1)), top, 0.9)
            reach = sm(44.6, 46.4, t) * (1 - sm(51.4, 52.2, t))
            fx.set_props(s.beam, col=CYAN, strength=8, reach=reach, dash=1, phase=t * 1.6, length=s.beam['len'])
            s.beam.hide_render = reach <= 0.001
            # precise fix ring at the aircraft
            m = s.marker; m.hide_render = False; rad = lerp(40, 11, sm(46.6, 48.0, t)); fx.place_path(m, fx.circle_pts(jet + Vector((0, 0, 0.3)), rad), width_scale=1.3)
            fx.set_props(m, col=CYAN, strength=6 * sm(46.4, 47.2, t) * (1 - sm(51.0, 51.8, t)), reach=1, length=1)
        # ---------- INS ----------
        if 51.2 < t < 62.5:
            s.jm['xray'] = sm(51.6, 52.6, t) * (1 - sm(57.4, 58.4, t))
            if s.jm['xray'] > 0.01 or 52 < t < 58.4:
                for c in [s.imu] + list(s.imu.children_recursive): c.hide_render = False
                for i, a in enumerate(s.axes):
                    a.rotation_euler = [((0, math.pi / 2, 0)), ((-math.pi / 2, 0, 0)), ((0, 0, 0))][i]
            # drift cone ahead of the nose
            g = sm(57.8, 60.5, t) * (1 - sm(61.6, 62.4, t))
            if g > 0.001:
                nose = s.L(ts, (9, 0, 0)); length = 900 * sm(57.8, 60.8, t); rad = 4 + 55 * sm(58.6, 61.2, t)
                s.cone.hide_render = False; s.cone.location = nose + fw * (length / 2)
                s.cone.rotation_quaternion = (-fw).to_track_quat('Z', 'Y'); s.cone.scale = (rad, rad, max(1, length))
                s.cone['col'] = list(CYAN); s.cone['str'] = 0.35 * g
                fx.place_line(s.pred, nose, nose + fw * length, 0.35)
                fx.set_props(s.pred, col=CYAN, strength=6 * g, reach=1, dash=1, phase=-t, length=s.pred['len']); s.pred.hide_render = False
        # ---------- MagNav ----------
        if 61.6 < t < 72.4:
            mg = sm(62.0, 64.2, t) * (1 - sm(71.2, 72.3, t))
            gpt = Vector((jet.x, jet.y, float(D.height(jet.x / W.U, jet.y / W.U)) * W.U))
            nt = s.tmat.node_tree; nt.nodes['magness'].outputs[0].default_value = mg
            mp = nt.nodes['magpos']; mp.inputs[0].default_value, mp.inputs[1].default_value, mp.inputs[2].default_value = gpt.x, gpt.y, gpt.z
            # trace: field reading drawn behind the aircraft, 45 m below it
            pts = []
            for j in range(60):
                back = (59 - j) / 59 * 9.0 * sm(62.5, 66.0, t)
                q = s.L(ts - back, (0, 0, 0)); v = math.sin((ts - back) * 1.7) * 0.6 + math.sin((ts - back) * 3.1 + 1) * 0.4
                pts.append(q + Vector((0, 0, -45 + 14 * v)))
            fx.place_path(s.trace, pts, width_scale=1.3); s.trace.hide_render = mg < 0.01
            fx.set_props(s.trace, col=VIOLET, strength=7 * mg, reach=1, length=1)
        # ---------- Vision ----------
        if 70.5 < t < 82.0:
            s.lens.hide_render = False
            for nm in ('River', 'RoadA', 'RoadB'): s.sc.objects[nm].hide_render = False
        # ---------- Terrain ----------
        if 79.8 < t < 88.0:
            b = sm(80.4, 81.6, t) * (1 - sm(87.0, 88.0, t))
            belly = s.L(ts, (1.0, 0, -2.2)); gx, gy = belly.x / W.U, belly.y / W.U; gz = float(D.height(gx, gy)) * W.U
            sweep = math.sin(t * 0.9) * 0.08
            down = Vector((0, 0, -1)) + fw * sweep; down.normalize(); length = (belly.z - gz) / max(0.2, -down.z)
            s.alt_beam.hide_render = b < 0.01; s.alt_beam.location = belly + down * (length / 2)
            s.alt_beam.rotation_quaternion = (-down).to_track_quat('Z', 'Y'); s.alt_beam.scale = (45, 45, length)
            s.alt_beam['col'] = list(AMBER); s.alt_beam['str'] = 0.3 * b
            # profiles: ground ridge under the track from 14 s behind to 6 s ahead
            pg = []; pm = []
            drop = sm(83.6, 86.2, t)
            for j in range(80):
                tt = ts - 14 + 20 * j / 79; x, y = D.pos(tt); z = float(D.height(x, y)) * W.U
                pg.append(Vector((x * W.U, y * W.U, z + 25))); pm.append(Vector((x * W.U, y * W.U, z + 25 + 900 * (1 - drop))))
            fx.place_path(s.prof_ground, pg, width_scale=1.5); fx.place_path(s.prof_meas, pm, width_scale=1.5)
            s.prof_ground.hide_render = b < 0.01; s.prof_meas.hide_render = sm(81.8, 82.6, t) < 0.01
            fx.set_props(s.prof_ground, col=AMBER, strength=3 * b, reach=1, dash=1, phase=0, length=40)
            fx.set_props(s.prof_meas, col=AMBER, strength=9 * sm(81.8, 82.8, t) * (1 - sm(87.0, 88.0, t)), reach=1, length=1)
        # ---------- Fusion (shot 10) ----------
        if 87.6 < t < RISE1 + 0.5:
            gz = float(D.height(jet.x / W.U, jet.y / W.U)) * W.U
            anchors = [s.L(ts, s.sat_local[1]), s.L(ts, (-900, 0, 40)), Vector((jet.x, jet.y, gz)), s.L(ts, (1800, 300, 0)), s.L(ts, (-1500, -200, 0))]
            anchors[3].z = float(D.height(anchors[3].x / W.U, anchors[3].y / W.U)) * W.U; anchors[4].z = float(D.height(anchors[4].x / W.U, anchors[4].y / W.U)) * W.U
            cols5 = [CYAN, BLUE, VIOLET, GREEN, AMBER]
            for i, ln in enumerate(s.flines):
                fx.place_line(ln, anchors[i], jet, 1.2 + 0.0 * i)
                reach = sm(88.2 + 0.4 * i, 90.6 + 0.4 * i, t); fade = 1 - sm(98.0, 100.0, t)
                fx.set_props(ln, col=cols5[i], strength=6 * fade, reach=reach, dash=1, phase=t * 1.2, length=ln['len'])
                ln.hide_render = reach < 0.001 or fade < 0.01
        if 91.0 < t:
            ring_r_app = D.data()['R'][int(ts)]['radiusM'] / 10 * W.U    # the app's ring: radius (m)/10 in app units
            k = W.ease_out_expo((t - 91.0) / 2.0); u = sm(98.0, 103.0, t)
            rad = lerp(30, ring_r_app, u) * k
            s.fring.hide_render = rad < 0.1
            if not s.fring.hide_render: fx.place_path(s.fring, fx.circle_pts(jet + Vector((0, 0, 0.5)), rad, 129), width_scale=lerp(1.4, 1.0, sm(100.5, 103.0, t)))
            kc = sm(100.5, 103.0, t)   # the ring takes the app's status colour as it becomes the app's ring
            fx.set_props(s.fring, col=tuple(vlerp(CYAN, status_col(ts), kc)), strength=6, reach=1, length=1, vis=lerp(1.0, 0.5, kc))
            s.halo.hide_render = u < 0.01; s.halo.location = jet + Vector((0, 0, 0.3)); hr = ring_r_app * 1.9 * max(u, 0.01); s.halo.scale = (hr, hr, 1); s.halo['str'] = 0.12 * u
        # ---------- rise to the map ----------
        if t > 97.0:
            u = sm(RISE0, RISE1, t)
            s.mapness.outputs[0].default_value = sm(98.5, 102.5, t)
            s.cloud.hide_render = sm(98.5, 102.5, t) > 0.35
            grow = math.exp(math.log(36.0) * sm(98.0, 103.0, t))
            flat = sm(100.8, 102.6, t)
            sc8 = 8.5 * grow; s.jm.scale = (sc8, sc8, sc8 * lerp(1, 0.04, flat))
            s.jet.rotation_euler = (lerp(s.jet.rotation_euler.x, 0, sm(98, 101, t)), lerp(s.jet.rotation_euler.y, 0, sm(98, 101, t)), s.jet.rotation_euler.z)
            sw = t > 102.6
            s.jm.hide_render = sw
            for c in s.jet.children:
                if c.name.startswith(('Nav', 'Beacon')): c.hide_render = sw or flat > 0.5
            # webapp icon + track at the app's positions
            x, y = D.pos(ts, 'ours'); ap = Vector((x * W.U, y * W.U, D.alt(ts) * W.U))
            s.icon.hide_render = not sw; s.icon.location = ap; s.icon.rotation_euler = (0, 0, math.pi / 2 - D.heading(ts))
            pts = []
            for j in range(120):
                tt = ts - 400 + 400 * j / 119; xx, yy = D.pos(tt, 'ours'); pts.append(Vector((xx * W.U, yy * W.U, D.alt(tt) * W.U)))
            fx.place_path(s.ours_trk, pts, width_scale=1.25); s.ours_trk.hide_render = u < 0.05
            fx.set_props(s.ours_trk, col=CYAN, strength=6, reach=1, length=1)
            s.jet.location = s.jet.location.lerp(ap, u)

    def apply5(s, t):
        T0 = st(16); ts = s.ts0 + (t - T0); p, r = W.jet_pose(ts); s.jet.location = p; s.jet.rotation_euler = r
        D0, D1 = T0, T0 + 5.6                     # descent from the webapp's top view into a chase shot
        chase = [(D1, (-42, 26, -2), (0, 0, 1), 40), (186.0, (-35, 18, -4), (0, 0, 1), 44), (193.0, (-31, 12, -4), (6, 0, 1), 46)]
        x, y = D.pos(ts, 'ours'); ap = Vector((x * W.U, y * W.U, D.alt(ts) * W.U))
        u = sm(D0, D1, t)                          # 0 = map, 1 = real
        fx.CAM[0] = Vector((0, 0, 0))
        if t < D1:
            c1 = s.L(ts, chase[0][1]); jetp = p.lerp(ap, 1 - sm(D0, D0 + 4.0, t))
            h1 = (c1 - p).length; h = math.exp(math.log(APP_TOP_H) + (math.log(h1) - math.log(APP_TOP_H)) * u)
            d1 = (c1 - p).normalized(); dtop = Vector((0, -0.0001, 1)).normalized()
            dirv = dtop.lerp(d1, sm(0.25, 1.0, u)).normalized(); loc = jetp + dirv * h
            up = Vector((0, 1, 0)).lerp(Vector((0, 0, 1)), sm(0.1, 0.7, u)).normalized()
            look(s.cam, loc, jetp, up)
            fov1 = 2 * math.atan(12 / chase[0][3]); s.cam.data.angle_y = APP_FOV + (fov1 - APP_FOV) * sm(0.0, 0.8, u)
            s.cam.data.dof.focus_distance = h
        elif t < 193.0:
            k = hermite([(c[0], c[1]) for c in chase], t); g = hermite([(c[0], c[2]) for c in chase], t); lens = hermite([(c[0], c[3]) for c in chase], t)
            loc = s.L(ts, k); look(s.cam, loc, s.L(ts, g)); s.cam.data.lens = lens; s.cam.data.dof.focus_distance = (loc - p).length
        else:
            k = (t - 193.0) / 5.4; e = k * k * (3 - 2 * k) if k < 1 else 1 + (k - 1) * 0.3
            loc = s.L(ts, (-31 - 330 * e, 12 - 12 * e, -4 + 2 * e)); look(s.cam, loc, s.L(ts, (6, 0, 1))); s.cam.data.lens = 46 + 10 * min(1, k)
            s.cam.data.dof.focus_distance = (loc - p).length
        s.cam.data.sensor_fit = 'VERTICAL'; fx.CAM[0] = s.cam.location.copy()
        # map -> real ground
        m = 1 - sm(D0 + 0.8, D0 + 4.4, t); s.mapness.outputs[0].default_value = m; s.cloud.hide_render = m > 0.35
        # icon -> jet
        flat = 1 - sm(D0 + 0.6, D0 + 2.2, t); grow = math.exp(math.log(36.0) * (1 - sm(D0 + 0.4, D0 + 5.0, t)))
        sw = flat > 0.999
        s.icon.hide_render = not sw; s.icon.location = ap; s.icon.rotation_euler = (0, 0, math.pi / 2 - D.heading(ts))
        s.jm.hide_render = sw; sc8 = 8.5 * grow; s.jm.scale = (sc8, sc8, sc8 * lerp(1, 0.04, flat))
        for c in s.jet.children:
            if c.name.startswith(('Nav', 'Beacon')): c.hide_render = flat > 0.3
        if t < D0 + 4.5:
            s.jet.location = p.lerp(ap, 1 - sm(D0, D0 + 4.0, t))
            s.jet.rotation_euler = (r.x * sm(D0, D0 + 4, t), r.y * sm(D0, D0 + 4, t), r.z)
        # ring, halo and track retract into the aircraft
        rr = 1 - sm(D0 + 0.3, D0 + 2.6, t)
        ring_r_app = D.data()['R'][int(ts)]['radiusM'] / 10 * W.U
        if rr > 0.001:
            s.fring.hide_render = False; fx.place_path(s.fring, fx.circle_pts(s.jet.location + Vector((0, 0, 0.5)), ring_r_app * rr, 129), width_scale=1.0); fx.set_props(s.fring, col=status_col(ts), strength=6, reach=1, length=1, vis=0.5)
            s.halo.hide_render = False; s.halo.location = s.jet.location; hr = ring_r_app * 1.9 * rr; s.halo.scale = (hr, hr, 1); s.halo['str'] = 0.12
        tr = 1 - sm(D0 + 0.5, D0 + 3.4, t)
        if tr > 0.001:
            pts = [Vector((D.pos(ts - 400 * (1 - j / 119) * tr, 'ours')[0] * W.U, D.pos(ts - 400 * (1 - j / 119) * tr, 'ours')[1] * W.U, D.alt(ts) * W.U)) for j in range(120)]
            fx.place_path(s.ours_trk, pts, width_scale=1.25); s.ours_trk.hide_render = False; fx.set_props(s.ours_trk, col=CYAN, strength=6, reach=1, length=1)
        # five faint reference lines trailing the aircraft
        cols5 = [CYAN, BLUE, VIOLET, GREEN, AMBER]
        if t > D0 + 4.0:
            g = sm(D0 + 4.0, D0 + 7.0, t)
            for i, ln in enumerate(s.flines):
                off = (i - 2) * 2.2; pts = [s.L(ts - b, (-8, off * 0.6, 0.4 + 0.15 * abs(i - 2))) for b in [x * 0.05 * g for x in range(48, -1, -1)]]
                if not isinstance(ln.get('ns'), int): pass
                fx.place_path(s.trails[i], pts, width_scale=0.55); s.trails[i].hide_render = False
                fx.set_props(s.trails[i], col=cols5[i], strength=3, reach=1, length=1, vis=0.4 * g)
