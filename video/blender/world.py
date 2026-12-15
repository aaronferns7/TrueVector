# TrueVector explainer: Blender world (terrain, sky, clouds, jet). Units: metres. App unit = 100 m.
import bpy, math, os, sys, numpy as np
from mathutils import Vector, Euler, Matrix
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import tvdata as D
U = 100.0
FPS = 30
DATA = os.path.join(HERE, '..', 'data')

def node(nt, kind, loc=(0, 0), **inputs):
    n = nt.nodes.new(kind); n.location = loc
    for k, v in inputs.items():
        if k in n.inputs: n.inputs[k].default_value = v
        else: setattr(n, k, v)
    return n
def link(nt, a, b): nt.links.new(a, b)
def lin(c):   # sRGB -> linear (the webapp writes its shader colours straight to the screen)
    return tuple((x / 12.92) if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)

def setup(res=(1920, 1080), samples=64, engine='CYCLES', gpu=False):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = res; sc.render.fps = FPS
    sc.render.engine = engine
    if engine == 'CYCLES':
        sc.cycles.samples = samples; sc.cycles.use_denoising = True; sc.cycles.max_bounces = 4
        sc.cycles.device = 'GPU' if gpu else 'CPU'
    sc.view_settings.view_transform = 'Standard'; sc.view_settings.look = 'None'
    sc.render.film_transparent = False
    sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_depth = '8'
    return sc

# ---------------- sky ----------------
def sky(sc, mode='dusk'):
    w = bpy.data.worlds.new('Sky'); sc.world = w; w.use_nodes = True; nt = w.node_tree; nt.nodes.clear()
    out = node(nt, 'ShaderNodeOutputWorld', (900, 0)); bg = node(nt, 'ShaderNodeBackground', (700, 0))
    tc = node(nt, 'ShaderNodeTexCoord', (-600, 0)); sep = node(nt, 'ShaderNodeSeparateXYZ', (-400, 0))
    link(nt, tc.outputs['Generated'], sep.inputs[0])
    ramp = node(nt, 'ShaderNodeValToRGB', (0, 0)); cr = ramp.color_ramp; cr.interpolation = 'EASE'
    # elevation (z of view direction) -0.2..1
    mr = node(nt, 'ShaderNodeMapRange', (-200, 0)); mr.inputs['From Min'].default_value = -0.05; mr.inputs['From Max'].default_value = 0.6
    link(nt, sep.outputs['Z'], mr.inputs['Value']); link(nt, mr.outputs['Result'], ramp.inputs['Fac'])
    if mode == 'dusk':
        cols = [(0.0, (0.045, 0.075, 0.15)), (0.12, (0.03, 0.055, 0.12)), (0.45, (0.012, 0.024, 0.058)), (1.0, (0.006, 0.012, 0.03))]
    else:  # dawn: warm thin band on the horizon
        cols = [(0.0, (0.30, 0.17, 0.08)), (0.08, (0.14, 0.12, 0.16)), (0.3, (0.03, 0.06, 0.14)), (1.0, (0.004, 0.008, 0.025))]
    cr.elements[0].position, cr.elements[0].color = cols[0][0], (*cols[0][1], 1)
    cr.elements[1].position, cr.elements[1].color = cols[-1][0], (*cols[-1][1], 1)
    for p, c in cols[1:-1]:
        e = cr.elements.new(p); e.color = (*c, 1)
    link(nt, ramp.outputs['Color'], bg.inputs['Color']); bg.inputs['Strength'].default_value = 1.0
    link(nt, bg.outputs[0], out.inputs[0])
    w['ramp'] = ramp.name
    return w

def key_light(mode='dusk'):
    bpy.ops.object.light_add(type='SUN'); s = bpy.context.object; s.name = 'Key'
    if mode == 'dusk':
        s.data.energy = 1.6; s.data.color = (0.70, 0.80, 1.0); s.rotation_euler = Euler((math.radians(62), 0, math.radians(200)))
    else:
        s.data.energy = 3.0; s.data.color = (1.0, 0.78, 0.55); s.rotation_euler = Euler((math.radians(84), 0, math.radians(60)))
    s.data.angle = math.radians(2.0)
    return s

# ---------------- terrain ----------------
def terrain_mesh(name, cx, cy, half, step):
    n = int(2 * half / step) + 1
    xs = cx + np.linspace(-half, half, n); ys = cy + np.linspace(-half, half, n)
    X, Y = np.meshgrid(xs, ys, indexing='xy'); Z = D.height(X, Y)
    V = np.stack([X.ravel() * U, Y.ravel() * U, Z.ravel() * U], 1)
    i = np.arange(n - 1); I, J = np.meshgrid(i, i, indexing='xy')
    a = (J * n + I).ravel(); F = np.stack([a, a + 1, a + n + 1, a + n], 1)
    me = bpy.data.meshes.new(name); me.vertices.add(len(V)); me.vertices.foreach_set('co', V.astype(np.float32).ravel())
    me.loops.add(F.size); me.loops.foreach_set('vertex_index', F.astype(np.int32).ravel())
    me.polygons.add(len(F)); me.polygons.foreach_set('loop_start', (np.arange(len(F)) * 4).astype(np.int32)); me.polygons.foreach_set('loop_total', np.full(len(F), 4, np.int32))
    me.update(); me.validate()
    me.polygons.foreach_set('use_smooth', np.ones(len(F), bool))
    ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob)
    return ob

def terrain_material():
    """Realistic night ground blended with the webapp's contour-map look by the 'mapness' value (0..1)."""
    m = bpy.data.materials.new('Terrain'); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = node(nt, 'ShaderNodeOutputMaterial', (1600, 0))
    geo = node(nt, 'ShaderNodeNewGeometry', (-1400, 0)); sep = node(nt, 'ShaderNodeSeparateXYZ', (-1200, 0)); link(nt, geo.outputs['Position'], sep.inputs[0])
    sn = node(nt, 'ShaderNodeSeparateXYZ', (-1200, -300)); link(nt, geo.outputs['Normal'], sn.inputs[0])
    hu = node(nt, 'ShaderNodeMath', (-1000, 0), operation='DIVIDE'); link(nt, sep.outputs['Z'], hu.inputs[0]); hu.inputs[1].default_value = U   # height in app units
    # --- realistic: rock colour by height and slope, faint snow on high ridges
    noise = node(nt, 'ShaderNodeTexNoise', (-1000, 400)); noise.inputs['Scale'].default_value = 0.004; noise.inputs['Detail'].default_value = 8
    link(nt, geo.outputs['Position'], noise.inputs['Vector'])
    hr = node(nt, 'ShaderNodeValToRGB', (-700, 300)); link(nt, hu.outputs[0], hr.inputs['Fac'])
    cr = hr.color_ramp; cr.elements[0].position = 0.0; cr.elements[0].color = (0.010, 0.014, 0.020, 1); cr.elements[1].position = 1.0; cr.elements[1].color = (0.05, 0.055, 0.06, 1)
    # Fac expects 0..1: scale height
    hmr = node(nt, 'ShaderNodeMapRange', (-850, 300)); hmr.inputs['From Min'].default_value = 8; hmr.inputs['From Max'].default_value = 80
    link(nt, hu.outputs[0], hmr.inputs['Value']); link(nt, hmr.outputs['Result'], hr.inputs['Fac'])
    snow = node(nt, 'ShaderNodeMapRange', (-700, 600)); snow.inputs['From Min'].default_value = 62; snow.inputs['From Max'].default_value = 70
    link(nt, hu.outputs[0], snow.inputs['Value'])
    flat = node(nt, 'ShaderNodeMapRange', (-700, 800)); flat.inputs['From Min'].default_value = 0.55; flat.inputs['From Max'].default_value = 0.85
    link(nt, sn.outputs['Z'], flat.inputs['Value'])
    sm = node(nt, 'ShaderNodeMath', (-500, 650), operation='MULTIPLY'); link(nt, snow.outputs['Result'], sm.inputs[0]); link(nt, flat.outputs['Result'], sm.inputs[1])
    nmul = node(nt, 'ShaderNodeMath', (-350, 650), operation='MULTIPLY'); link(nt, sm.outputs[0], nmul.inputs[0]); link(nt, noise.outputs['Fac'], nmul.inputs[1])
    nmul2 = node(nt, 'ShaderNodeMath', (-200, 650), operation='MULTIPLY', use_clamp=True); link(nt, nmul.outputs[0], nmul2.inputs[0]); nmul2.inputs[1].default_value = 1.8
    snowcol = node(nt, 'ShaderNodeMix', (0, 400), data_type='RGBA'); link(nt, nmul2.outputs[0], snowcol.inputs['Factor']); link(nt, hr.outputs['Color'], snowcol.inputs['A']); snowcol.inputs['B'].default_value = (0.45, 0.5, 0.58, 1)
    bsdf = node(nt, 'ShaderNodeBsdfPrincipled', (300, 300)); link(nt, snowcol.outputs['Result'], bsdf.inputs['Base Color']); bsdf.inputs['Roughness'].default_value = 0.9
    bn = node(nt, 'ShaderNodeTexNoise', (-300, 900)); bn.inputs['Scale'].default_value = 0.0035; bn.inputs['Detail'].default_value = 12; bn.inputs['Roughness'].default_value = 0.6
    link(nt, geo.outputs['Position'], bn.inputs['Vector'])
    bmp = node(nt, 'ShaderNodeBump', (100, 900)); bmp.inputs['Strength'].default_value = 0.6; bmp.inputs['Distance'].default_value = 60
    link(nt, bn.outputs['Fac'], bmp.inputs['Height']); link(nt, bmp.outputs['Normal'], bsdf.inputs['Normal'])
    # magnetic anomaly contours (violet), shown around 'magpos' when 'magness' > 0
    mg = node(nt, 'ShaderNodeTexNoise', (-300, 1300)); mg.inputs['Scale'].default_value = 0.00022; mg.inputs['Detail'].default_value = 3; mg.inputs['Roughness'].default_value = 0.45
    link(nt, geo.outputs['Position'], mg.inputs['Vector'])
    mgs = node(nt, 'ShaderNodeMath', (-100, 1300), operation='MULTIPLY'); link(nt, mg.outputs['Fac'], mgs.inputs[0]); mgs.inputs[1].default_value = 26
    mgf = node(nt, 'ShaderNodeMath', (50, 1300), operation='FRACT'); link(nt, mgs.outputs[0], mgf.inputs[0])
    mgd = node(nt, 'ShaderNodeMath', (200, 1300), operation='SUBTRACT'); link(nt, mgf.outputs[0], mgd.inputs[0]); mgd.inputs[1].default_value = 0.5
    mga = node(nt, 'ShaderNodeMath', (350, 1300), operation='ABSOLUTE'); link(nt, mgd.outputs[0], mga.inputs[0])
    mgl = node(nt, 'ShaderNodeMapRange', (500, 1300)); mgl.inputs['From Min'].default_value = 0.465; mgl.inputs['From Max'].default_value = 0.5; link(nt, mga.outputs[0], mgl.inputs['Value'])
    magpos = node(nt, 'ShaderNodeCombineXYZ', (0, 1600)); magpos.name = 'magpos'
    dvec = node(nt, 'ShaderNodeVectorMath', (200, 1600), operation='DISTANCE'); link(nt, geo.outputs['Position'], dvec.inputs[0]); link(nt, magpos.outputs[0], dvec.inputs[1])
    mfall = node(nt, 'ShaderNodeMapRange', (400, 1600)); mfall.inputs['From Min'].default_value = 9000; mfall.inputs['From Max'].default_value = 1500; link(nt, dvec.outputs['Value'], mfall.inputs['Value'])
    magness = node(nt, 'ShaderNodeValue', (400, 1800)); magness.name = 'magness'; magness.outputs[0].default_value = 0.0
    mm1 = node(nt, 'ShaderNodeMath', (650, 1450), operation='MULTIPLY'); link(nt, mgl.outputs['Result'], mm1.inputs[0]); link(nt, mfall.outputs['Result'], mm1.inputs[1])
    mm2 = node(nt, 'ShaderNodeMath', (800, 1450), operation='MULTIPLY'); link(nt, mm1.outputs[0], mm2.inputs[0]); link(nt, magness.outputs[0], mm2.inputs[1])
    mm3 = node(nt, 'ShaderNodeMath', (950, 1450), operation='MULTIPLY'); link(nt, mm2.outputs[0], mm3.inputs[0]); mm3.inputs[1].default_value = 1.6
    link(nt, mm3.outputs[0], bsdf.inputs['Emission Strength']); bsdf.inputs['Emission Color'].default_value = (0.55, 0.40, 1.0, 1)
    # distance haze toward the horizon colour
    cam = node(nt, 'ShaderNodeCameraData', (-700, -700))
    hz = node(nt, 'ShaderNodeMapRange', (-500, -700)); hz.inputs['From Min'].default_value = 4000; hz.inputs['From Max'].default_value = 45000
    link(nt, cam.outputs['View Distance'], hz.inputs['Value'])
    hzc = node(nt, 'ShaderNodeEmission', (300, 0)); hzc.inputs['Color'].default_value = (0.035, 0.06, 0.12, 1); hzc.inputs['Strength'].default_value = 1.0
    real = node(nt, 'ShaderNodeMixShader', (600, 200)); link(nt, hz.outputs['Result'], real.inputs['Fac']); link(nt, bsdf.outputs[0], real.inputs[1]); link(nt, hzc.outputs[0], real.inputs[2])
    # --- contour map (port of the app's terrain shader)
    def line(div, width_px, x):
        # |fract(h/div - 0.5) - 0.5| / (grad_h_per_px/div * w)
        d0 = node(nt, 'ShaderNodeMath', (x, -1200), operation='DIVIDE'); link(nt, hu.outputs[0], d0.inputs[0]); d0.inputs[1].default_value = div
        s0 = node(nt, 'ShaderNodeMath', (x + 150, -1200), operation='SUBTRACT'); link(nt, d0.outputs[0], s0.inputs[0]); s0.inputs[1].default_value = 0.5
        fr = node(nt, 'ShaderNodeMath', (x + 300, -1200), operation='FRACT'); link(nt, s0.outputs[0], fr.inputs[0])
        s1 = node(nt, 'ShaderNodeMath', (x + 450, -1200), operation='SUBTRACT'); link(nt, fr.outputs[0], s1.inputs[0]); s1.inputs[1].default_value = 0.5
        ab = node(nt, 'ShaderNodeMath', (x + 600, -1200), operation='ABSOLUTE'); link(nt, s1.outputs[0], ab.inputs[0])
        wd = node(nt, 'ShaderNodeMath', (x + 600, -1400), operation='MULTIPLY'); link(nt, gpx.outputs[0], wd.inputs[0]); wd.inputs[1].default_value = width_px / div
        q = node(nt, 'ShaderNodeMath', (x + 750, -1200), operation='DIVIDE'); link(nt, ab.outputs[0], q.inputs[0]); link(nt, wd.outputs[0], q.inputs[1])
        cl = node(nt, 'ShaderNodeMath', (x + 900, -1200), operation='MINIMUM'); link(nt, q.outputs[0], cl.inputs[0]); cl.inputs[1].default_value = 1
        inv = node(nt, 'ShaderNodeMath', (x + 1050, -1200), operation='SUBTRACT'); inv.inputs[0].default_value = 1; link(nt, cl.outputs[0], inv.inputs[1])
        return inv
    # gradient of height per pixel (app units): tan(slope) * metres-per-pixel / U
    ac = node(nt, 'ShaderNodeMath', (-1000, -1500), operation='ARCCOSINE'); link(nt, sn.outputs['Z'], ac.inputs[0])
    tn = node(nt, 'ShaderNodeMath', (-850, -1500), operation='TANGENT'); link(nt, ac.outputs[0], tn.inputs[0])
    # metres per pixel ~ view distance * 2*tan(fov/2) / height_px  (fov 42 deg vertical, 1080 px)
    mpp = node(nt, 'ShaderNodeMath', (-850, -1700), operation='MULTIPLY'); link(nt, cam.outputs['View Distance'], mpp.inputs[0]); mpp.inputs[1].default_value = 2 * math.tan(math.radians(21)) / 1080 / U
    gp = node(nt, 'ShaderNodeMath', (-700, -1500), operation='MULTIPLY'); link(nt, tn.outputs[0], gp.inputs[0]); link(nt, mpp.outputs[0], gp.inputs[1])
    gpx = node(nt, 'ShaderNodeMath', (-550, -1500), operation='MAXIMUM'); link(nt, gp.outputs[0], gpx.inputs[0]); gpx.inputs[1].default_value = 1e-5
    minor = line(2.0, 1.0, -400); major = line(11.0, 1.6, 900)
    # spot: brighter around the aircraft, 0.35 + 0.9 exp(-d^2 / 9000) (app units)
    planepos = node(nt, 'ShaderNodeCombineXYZ', (1800, -2000)); planepos.name = 'planepos'
    pxy = node(nt, 'ShaderNodeVectorMath', (1800, -2200), operation='MULTIPLY'); link(nt, geo.outputs['Position'], pxy.inputs[0]); pxy.inputs[1].default_value = (1, 1, 0)
    qxy = node(nt, 'ShaderNodeVectorMath', (1800, -2400), operation='MULTIPLY'); link(nt, planepos.outputs[0], qxy.inputs[0]); qxy.inputs[1].default_value = (1, 1, 0)
    dpl = node(nt, 'ShaderNodeVectorMath', (2000, -2200), operation='DISTANCE'); link(nt, pxy.outputs[0], dpl.inputs[0]); link(nt, qxy.outputs[0], dpl.inputs[1])
    dpu = node(nt, 'ShaderNodeMath', (2150, -2200), operation='DIVIDE'); link(nt, dpl.outputs['Value'], dpu.inputs[0]); dpu.inputs[1].default_value = U
    dp2 = node(nt, 'ShaderNodeMath', (2300, -2200), operation='MULTIPLY'); link(nt, dpu.outputs[0], dp2.inputs[0]); link(nt, dpu.outputs[0], dp2.inputs[1])
    dpe = node(nt, 'ShaderNodeMath', (2450, -2200), operation='MULTIPLY'); link(nt, dp2.outputs[0], dpe.inputs[0]); dpe.inputs[1].default_value = -1 / 9000
    dpx = node(nt, 'ShaderNodeMath', (2600, -2200), operation='EXPONENT'); link(nt, dpe.outputs[0], dpx.inputs[0])
    spot = node(nt, 'ShaderNodeMath', (2750, -2200), operation='MULTIPLY_ADD'); link(nt, dpx.outputs[0], spot.inputs[0]); spot.inputs[1].default_value = 0.9; spot.inputs[2].default_value = 0.35
    # shimmer 0.75 + 0.25 sin(h*0.9 - time*1.6 + x*0.01)
    utime = node(nt, 'ShaderNodeValue', (1800, -2600)); utime.name = 'utime'; utime.outputs[0].default_value = 0.0
    sh1 = node(nt, 'ShaderNodeMath', (2000, -2600), operation='MULTIPLY'); link(nt, hu.outputs[0], sh1.inputs[0]); sh1.inputs[1].default_value = 0.9
    sh2 = node(nt, 'ShaderNodeMath', (2150, -2600), operation='MULTIPLY_ADD'); link(nt, utime.outputs[0], sh2.inputs[0]); sh2.inputs[1].default_value = -1.6; link(nt, sh1.outputs[0], sh2.inputs[2])
    sxu = node(nt, 'ShaderNodeMath', (2150, -2800), operation='MULTIPLY'); link(nt, sep.outputs['X'], sxu.inputs[0]); sxu.inputs[1].default_value = 0.01 / U
    sh3 = node(nt, 'ShaderNodeMath', (2300, -2600), operation='ADD'); link(nt, sh2.outputs[0], sh3.inputs[0]); link(nt, sxu.outputs[0], sh3.inputs[1])
    sh4 = node(nt, 'ShaderNodeMath', (2450, -2600), operation='SINE'); link(nt, sh3.outputs[0], sh4.inputs[0])
    shim = node(nt, 'ShaderNodeMath', (2600, -2600), operation='MULTIPLY_ADD'); link(nt, sh4.outputs[0], shim.inputs[0]); shim.inputs[1].default_value = 0.25; shim.inputs[2].default_value = 0.75
    c1 = node(nt, 'ShaderNodeMath', (2200, -1200), operation='MULTIPLY'); link(nt, minor.outputs[0], c1.inputs[0]); c1.inputs[1].default_value = 0.45
    c2 = node(nt, 'ShaderNodeMath', (2200, -1350), operation='MULTIPLY'); link(nt, major.outputs[0], c2.inputs[0]); c2.inputs[1].default_value = 0.95
    cs0 = node(nt, 'ShaderNodeMath', (2350, -1250), operation='ADD'); link(nt, c1.outputs[0], cs0.inputs[0]); link(nt, c2.outputs[0], cs0.inputs[1])
    cs1 = node(nt, 'ShaderNodeMath', (2450, -1250), operation='MULTIPLY'); link(nt, cs0.outputs[0], cs1.inputs[0]); link(nt, shim.outputs[0], cs1.inputs[1])
    cs = node(nt, 'ShaderNodeMath', (2550, -1250), operation='MULTIPLY'); link(nt, cs1.outputs[0], cs.inputs[0]); link(nt, spot.outputs[0], cs.inputs[1])
    lc = node(nt, 'ShaderNodeMapRange', (2200, -1600)); lc.inputs['From Min'].default_value = 5; lc.inputs['From Max'].default_value = 70; lc.interpolation_type = 'SMOOTHSTEP'
    link(nt, hu.outputs[0], lc.inputs['Value'])
    lcol = node(nt, 'ShaderNodeMix', (2400, -1600), data_type='RGBA'); link(nt, lc.outputs['Result'], lcol.inputs['Factor'])
    # the app's ShaderMaterial values are linear (the post-processing pass converts to sRGB), so they go in as they are
    lcol.inputs['A'].default_value = (0.20, 0.30, 0.95, 1); lcol.inputs['B'].default_value = (0.56, 0.40, 1.0, 1)
    lmul = node(nt, 'ShaderNodeMix', (2600, -1400), data_type='RGBA', blend_type='MULTIPLY'); lmul.inputs['Factor'].default_value = 1
    link(nt, lcol.outputs['Result'], lmul.inputs['A'])
    csr = node(nt, 'ShaderNodeCombineXYZ', (2650, -1250)); link(nt, cs.outputs[0], csr.inputs[0]); link(nt, cs.outputs[0], csr.inputs[1]); link(nt, cs.outputs[0], csr.inputs[2])
    link(nt, csr.outputs[0], lmul.inputs['B'])
    # grid every 10 app units: max(lineAA(x/10, .8), lineAA(y/10, .8)) * 0.10 * spot, colour (0.3, 0.45, 1)
    def gline(comp, x):
        d0 = node(nt, 'ShaderNodeMath', (x, -3000), operation='DIVIDE'); link(nt, sep.outputs[comp], d0.inputs[0]); d0.inputs[1].default_value = 10 * U
        s0 = node(nt, 'ShaderNodeMath', (x + 150, -3000), operation='SUBTRACT'); link(nt, d0.outputs[0], s0.inputs[0]); s0.inputs[1].default_value = 0.5
        fr = node(nt, 'ShaderNodeMath', (x + 300, -3000), operation='FRACT'); link(nt, s0.outputs[0], fr.inputs[0])
        s1 = node(nt, 'ShaderNodeMath', (x + 450, -3000), operation='SUBTRACT'); link(nt, fr.outputs[0], s1.inputs[0]); s1.inputs[1].default_value = 0.5
        ab = node(nt, 'ShaderNodeMath', (x + 600, -3000), operation='ABSOLUTE'); link(nt, s1.outputs[0], ab.inputs[0])
        wd = node(nt, 'ShaderNodeMath', (x + 600, -3200), operation='MULTIPLY'); link(nt, mpp.outputs[0], wd.inputs[0]); wd.inputs[1].default_value = 0.8 / 10
        q = node(nt, 'ShaderNodeMath', (x + 750, -3000), operation='DIVIDE'); link(nt, ab.outputs[0], q.inputs[0]); link(nt, wd.outputs[0], q.inputs[1])
        cl = node(nt, 'ShaderNodeMath', (x + 900, -3000), operation='MINIMUM'); link(nt, q.outputs[0], cl.inputs[0]); cl.inputs[1].default_value = 1
        inv = node(nt, 'ShaderNodeMath', (x + 1050, -3000), operation='SUBTRACT'); inv.inputs[0].default_value = 1; link(nt, cl.outputs[0], inv.inputs[1])
        return inv
    gx = gline('X', 800); gy = gline('Y', 800 + 1300)
    gm = node(nt, 'ShaderNodeMath', (3400, -3000), operation='MAXIMUM'); link(nt, gx.outputs[0], gm.inputs[0]); link(nt, gy.outputs[0], gm.inputs[1])
    gs = node(nt, 'ShaderNodeMath', (3550, -3000), operation='MULTIPLY'); link(nt, gm.outputs[0], gs.inputs[0]); link(nt, spot.outputs[0], gs.inputs[1])
    gs2 = node(nt, 'ShaderNodeMath', (3700, -3000), operation='MULTIPLY'); link(nt, gs.outputs[0], gs2.inputs[0]); gs2.inputs[1].default_value = 0.10
    gcol = node(nt, 'ShaderNodeMix', (3850, -3000), data_type='RGBA', blend_type='MULTIPLY'); gcol.inputs['Factor'].default_value = 1; gcol.inputs['A'].default_value = (0.3, 0.45, 1.0, 1)
    gcr = node(nt, 'ShaderNodeCombineXYZ', (3700, -3200)); link(nt, gs2.outputs[0], gcr.inputs[0]); link(nt, gs2.outputs[0], gcr.inputs[1]); link(nt, gs2.outputs[0], gcr.inputs[2]); link(nt, gcr.outputs[0], gcol.inputs['B'])
    # base = (0.012, 0.022, 0.05) + (0.01, 0.015, 0.04) * smoothstep(0, 50, h)
    bh = node(nt, 'ShaderNodeMapRange', (2600, -1800)); bh.inputs['From Min'].default_value = 0; bh.inputs['From Max'].default_value = 50; bh.interpolation_type = 'SMOOTHSTEP'; link(nt, hu.outputs[0], bh.inputs['Value'])
    bcol = node(nt, 'ShaderNodeMix', (2800, -1800), data_type='RGBA'); link(nt, bh.outputs['Result'], bcol.inputs['Factor']); bcol.inputs['A'].default_value = (0.012, 0.022, 0.05, 1); bcol.inputs['B'].default_value = (0.022, 0.037, 0.09, 1)
    base0 = node(nt, 'ShaderNodeMix', (2900, -1500), data_type='RGBA', blend_type='ADD'); base0.inputs['Factor'].default_value = 1
    link(nt, bcol.outputs['Result'], base0.inputs['A']); link(nt, lmul.outputs['Result'], base0.inputs['B'])
    base = node(nt, 'ShaderNodeMix', (3000, -1500), data_type='RGBA', blend_type='ADD'); base.inputs['Factor'].default_value = 1
    link(nt, base0.outputs['Result'], base.inputs['A']); link(nt, gcol.outputs['Result'], base.inputs['B'])
    mapem = node(nt, 'ShaderNodeEmission', (3000, -1300)); link(nt, base.outputs['Result'], mapem.inputs['Color']); mapem.inputs['Strength'].default_value = 1.0
    mapness = node(nt, 'ShaderNodeValue', (1000, 600)); mapness.name = 'mapness'; mapness.outputs[0].default_value = 0.0
    mix = node(nt, 'ShaderNodeMixShader', (1300, 0)); link(nt, mapness.outputs[0], mix.inputs['Fac']); link(nt, real.outputs[0], mix.inputs[1]); link(nt, mapem.outputs[0], mix.inputs[2])
    link(nt, mix.outputs[0], out.inputs['Surface'])
    return m

def terrain(cx, cy):
    mat = terrain_material()
    near = terrain_mesh('TerrainNear', cx, cy, 200, 0.6); near.data.materials.append(mat)
    far = terrain_mesh('TerrainFar', cx, cy, 700, 5.0); far.location.z = -30; far.data.materials.append(mat)   # sits just under the near tile
    return mat

# ---------------- clouds: soft valley layers ----------------
def clouds(cx, cy, z_m, name='Cloud', density=1.0):
    bpy.ops.mesh.primitive_plane_add(size=1, location=(cx * U, cy * U, z_m)); o = bpy.context.object; o.name = name; o.scale = (60000, 60000, 1)
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); m.blend_method = 'BLEND' if hasattr(m, 'blend_method') else None
    out = node(nt, 'ShaderNodeOutputMaterial', (800, 0))
    geo = node(nt, 'ShaderNodeNewGeometry', (-800, 0))
    n1 = node(nt, 'ShaderNodeTexNoise', (-600, 0)); n1.inputs['Scale'].default_value = 0.00012; n1.inputs['Detail'].default_value = 10; n1.inputs['Roughness'].default_value = 0.62
    link(nt, geo.outputs['Position'], n1.inputs['Vector'])
    r = node(nt, 'ShaderNodeMapRange', (-350, 0)); r.inputs['From Min'].default_value = 0.52; r.inputs['From Max'].default_value = 0.75; link(nt, n1.outputs['Fac'], r.inputs['Value'])
    dm = node(nt, 'ShaderNodeMath', (-150, 0), operation='MULTIPLY'); link(nt, r.outputs['Result'], dm.inputs[0]); dm.inputs[1].default_value = 0.85 * density
    tr = node(nt, 'ShaderNodeBsdfTransparent', (100, -150)); df = node(nt, 'ShaderNodeBsdfDiffuse', (100, 100)); df.inputs['Color'].default_value = (0.55, 0.6, 0.7, 1)
    mx = node(nt, 'ShaderNodeMixShader', (400, 0)); link(nt, dm.outputs[0], mx.inputs['Fac']); link(nt, tr.outputs[0], mx.inputs[1]); link(nt, df.outputs[0], mx.inputs[2])
    link(nt, mx.outputs[0], out.inputs['Surface']); o.data.materials.append(m)
    o.visible_shadow = False
    return o

# ---------------- jet ----------------
def jet():
    bpy.ops.import_scene.gltf(filepath=os.path.join(DATA, 'jet.glb'))
    me = [o for o in bpy.context.selected_objects if o.type == 'MESH'][0]; me.name = 'JetMesh'
    me.rotation_mode = 'XYZ'; me.rotation_euler = (0, 0, math.pi / 2); me.scale = (8.5, 8.5, 8.5)
    sm = me.modifiers.new('smooth', 'CORRECTIVE_SMOOTH'); sm.factor = 0.5; sm.iterations = 8; sm.smooth_type = 'LENGTH_WEIGHTED'; sm.rest_source = 'ORCO'
    mt = me.data.materials[0]; nt = mt.node_tree; b = nt.nodes['Principled BSDF']
    for l in list(nt.links):
        if l.to_node == b and l.to_socket.name == 'Normal': nt.links.remove(l)
    b.inputs['Coat Weight'].default_value = 0.5
    rig = bpy.data.objects.new('Jet', None); bpy.context.collection.objects.link(rig); me.parent = rig
    # nav lights at the wingtips (model coords -> rig coords: (x, y) -> (-y, x)) and a tail beacon
    def lamp(nm, p, col, strength=60, r=0.09):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=r, location=p); o = bpy.context.object; o.name = nm; o.parent = rig
        mm = bpy.data.materials.new(nm); mm.use_nodes = True; e = mm.node_tree.nodes['Principled BSDF']; e.inputs['Emission Color'].default_value = (*col, 1); e.inputs['Emission Strength'].default_value = strength; e.inputs['Base Color'].default_value = (*col, 1)
        o.data.materials.append(mm); return o
    s = 8.5
    lamp('NavLeft', (-0.262 * s, 0.945 * s, -0.06 * s), (1, 0.06, 0.04))
    lamp('NavRight', (-0.268 * s, -0.945 * s, -0.06 * s), (0.08, 1, 0.25))
    lamp('Beacon', (-0.70 * s, 0.0, 0.272 * s), (1, 0.1, 0.06), 40, 0.07)
    return rig

def jet_pose(ts):
    """Jet transform at replay time ts (seconds): location (m), rotation (Euler)."""
    x, y = D.pos(ts); z = D.alt(ts)
    hd = D.heading(ts); dh = (D.heading(ts + 0.5) - D.heading(ts - 0.5))
    bank = math.atan(120 * dh / 9.81)
    climb = (D.alt(ts + 2) - D.alt(ts - 2)) / 4 * U / 120
    yaw = math.pi / 2 - hd
    return Vector((x * U, y * U, z * U)), Euler((bank, -math.atan(climb) * 0.6, yaw), 'XYZ')

def fwd_vec(ts):
    hd = D.heading(ts); return Vector((math.sin(hd), math.cos(hd), 0))

# ---------------- camera helpers ----------------
def camera(name='Cam', lens=50):
    bpy.ops.object.camera_add(); c = bpy.context.object; c.name = name; c.data.lens = lens; c.data.clip_start = 0.5; c.data.clip_end = 400000
    c.data.sensor_fit = 'VERTICAL'
    bpy.context.scene.camera = c; return c
def aim(c, loc, tgt, roll=0.0):
    c.location = loc; q = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y'); e = q.to_euler(); c.rotation_euler = e
    if roll: c.rotation_euler.rotate_axis('Z', roll)

def smooth(a, b, x):
    k = min(1, max(0, (x - a) / (b - a))); return k * k * (3 - 2 * k)
def ease_out_expo(k): k = min(1, max(0, k)); return 1 - pow(2, -9 * k) if k < 1 else 1
