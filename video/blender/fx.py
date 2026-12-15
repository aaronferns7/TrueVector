# Effect objects whose look is driven by custom properties read in their shaders.
import bpy, math, numpy as np
from mathutils import Vector, Matrix
import world as W
node, link = W.node, W.link

def prop_attr(nt, name, loc):
    a = W.node(nt, 'ShaderNodeAttribute', loc); a.attribute_type = 'OBJECT'; a.attribute_name = name; return a

def glow_mat(name, dashed=False, period=40.0):
    """Emission line. Object props: col (rgb), str, reach (0..1 along gen z), phase, dash (0/1), noise (0..1)."""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = node(nt, 'ShaderNodeOutputMaterial', (1400, 0))
    tc = node(nt, 'ShaderNodeTexCoord', (-1200, 0)); sp = node(nt, 'ShaderNodeSeparateXYZ', (-1000, 0)); link(nt, tc.outputs['UV'], sp.inputs[0])
    col = prop_attr(nt, 'col', (-200, 300)); strn = prop_attr(nt, 'str', (-200, 150)); reach = prop_attr(nt, 'reach', (-1000, -300))
    phase = prop_attr(nt, 'phase', (-1000, -500)); dash = prop_attr(nt, 'dash', (-600, -700)); length = prop_attr(nt, 'len', (-1200, -400)); noi = prop_attr(nt, 'noise', (-600, -900))
    # reach mask (soft 2% edge)
    r1 = node(nt, 'ShaderNodeMath', (-800, -300), operation='SUBTRACT'); link(nt, reach.outputs['Fac'], r1.inputs[0]); link(nt, sp.outputs['Y'], r1.inputs[1])
    r2 = node(nt, 'ShaderNodeMath', (-650, -300), operation='MULTIPLY', use_clamp=True); link(nt, r1.outputs[0], r2.inputs[0]); r2.inputs[1].default_value = 60
    # dashes: fract(z*len/period - phase)
    d0 = node(nt, 'ShaderNodeMath', (-1000, -400), operation='MULTIPLY'); link(nt, sp.outputs['Y'], d0.inputs[0]); link(nt, length.outputs['Fac'], d0.inputs[1])
    d1 = node(nt, 'ShaderNodeMath', (-850, -450), operation='DIVIDE'); link(nt, d0.outputs[0], d1.inputs[0]); d1.inputs[1].default_value = 1.0
    d2 = node(nt, 'ShaderNodeMath', (-700, -450), operation='SUBTRACT'); link(nt, d1.outputs[0], d2.inputs[0]); link(nt, phase.outputs['Fac'], d2.inputs[1])
    d3 = node(nt, 'ShaderNodeMath', (-550, -450), operation='FRACT'); link(nt, d2.outputs[0], d3.inputs[0])
    d4 = node(nt, 'ShaderNodeMath', (-400, -450), operation='LESS_THAN'); link(nt, d3.outputs[0], d4.inputs[0]); d4.inputs[1].default_value = 0.45
    dm = node(nt, 'ShaderNodeMix', (-250, -500)); dm.data_type = 'FLOAT'; link(nt, dash.outputs['Fac'], dm.inputs['Factor']); dm.inputs['A'].default_value = 1.0; link(nt, d4.outputs[0], dm.inputs['B'])
    # noise breakup (jamming static)
    nz = node(nt, 'ShaderNodeTexNoise', (-600, -1100)); nz.inputs['Scale'].default_value = 40; link(nt, tc.outputs['UV'], nz.inputs['Vector'])
    nw = node(nt, 'ShaderNodeTexWhiteNoise', (-600, -1300)); nw.noise_dimensions = '4D'; qz = node(nt, 'ShaderNodeVectorMath', (-800, -1300), operation='SNAP'); qz.inputs[1].default_value = (1, 0.004, 1); link(nt, tc.outputs['UV'], qz.inputs[0]); link(nt, qz.outputs[0], nw.inputs['Vector']); link(nt, phase.outputs['Fac'], nw.inputs['W'])
    nm = node(nt, 'ShaderNodeMath', (-400, -1150), operation='GREATER_THAN'); link(nt, nw.outputs['Value'], nm.inputs[0]); link(nt, noi.outputs['Fac'], nm.inputs[1])
    nmix = node(nt, 'ShaderNodeMix', (-250, -1000)); nmix.data_type = 'FLOAT'; link(nt, noi.outputs['Fac'], nmix.inputs['Factor']); nmix.inputs['A'].default_value = 1; link(nt, nm.outputs[0], nmix.inputs['B'])
    k1 = node(nt, 'ShaderNodeMath', (0, -400), operation='MULTIPLY'); link(nt, r2.outputs[0], k1.inputs[0]); link(nt, dm.outputs['Result'], k1.inputs[1])
    k2a = node(nt, 'ShaderNodeMath', (150, -400), operation='MULTIPLY'); link(nt, k1.outputs[0], k2a.inputs[0]); link(nt, nmix.outputs['Result'], k2a.inputs[1])
    vis = prop_attr(nt, 'vis', (0, -600))
    k2 = node(nt, 'ShaderNodeMath', (300, -400), operation='MULTIPLY'); link(nt, k2a.outputs[0], k2.inputs[0]); link(nt, vis.outputs['Fac'], k2.inputs[1])
    em = node(nt, 'ShaderNodeEmission', (300, 200)); link(nt, col.outputs['Color'], em.inputs['Color']); link(nt, strn.outputs['Fac'], em.inputs['Strength'])
    tr = node(nt, 'ShaderNodeBsdfTransparent', (300, 0))
    mx = node(nt, 'ShaderNodeMixShader', (800, 0)); link(nt, k2.outputs[0], mx.inputs['Fac']); link(nt, tr.outputs[0], mx.inputs[1]); link(nt, em.outputs[0], mx.inputs[2])
    link(nt, mx.outputs[0], out.inputs['Surface'])
    return m

def set_props(o, col=(0.13, 0.9, 1.0), strength=6.0, reach=1.0, phase=0.0, dash=0.0, noise=0.0, length=None, vis=None):
    o['vis'] = (min(1.0, strength / 4.0) if vis is None else vis); o['col'] = list(col); o['str'] = 1.6 if strength > 0 else 0.0; o['reach'] = reach; o['phase'] = phase; o['dash'] = dash; o['noise'] = noise
    if length is not None: o['len'] = length

def unit_cyl(name, r=1.0, verts=12):
    """cylinder from z=0 to z=1, radius r"""
    me = bpy.data.meshes.new(name); V = []; F = []
    for z in (0.0, 1.0):
        for i in range(verts):
            a = 2 * math.pi * i / verts; V.append((r * math.cos(a), r * math.sin(a), z))
    for i in range(verts): F.append((i, (i + 1) % verts, verts + (i + 1) % verts, verts + i))
    me.from_pydata(V, [], F); me.update(); o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o)
    for p in me.polygons: p.use_smooth = True
    return o

CAM = [Vector((0, 0, 0))]
PX = 0.0011          # line radius per metre of distance to the camera (about 3 px wide at 1080p)
NV, NS = 8, 24       # verts round, segments along
def line(name, mat, radius=0.5):
    me = bpy.data.meshes.new(name); V = [(0, 0, 0)] * (NV * (NS + 1)); F = []
    for j in range(NS):
        for i in range(NV): F.append((j * NV + i, j * NV + (i + 1) % NV, (j + 1) * NV + (i + 1) % NV, (j + 1) * NV + i))
    me.from_pydata(V, [], F); uv = me.uv_layers.new(name='UVMap')
    for p in me.polygons:
        p.use_smooth = True
        for li in p.loop_indices:
            vi = me.loops[li].vertex_index; uv.data[li].uv = ((vi % NV) / NV, (vi // NV) / NS)
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o); o.data.materials.append(mat); o['radius'] = radius; set_props(o, length=1); o['ndash'] = 30
    return o

def place_line(o, a, b, radius=None, px=None):
    """rebuild the tube from a to b; its radius follows the distance to the camera so it reads as a thin, even line"""
    a = Vector(a); b = Vector(b); d = b - a; L = max(d.length, 1e-3); ax = d / L
    r0 = Vector((1, 0, 0)) if abs(ax.x) < 0.9 else Vector((0, 1, 0)); u = ax.cross(r0).normalized(); v = ax.cross(u)
    k = PX if px is None else px; cam = CAM[0]; co = []
    for j in range(NS + 1):
        p = a + d * (j / NS); rr = max(0.02, k * (p - cam).length)
        if radius is not None and radius < 0: rr = -radius
        for i in range(NV):
            ang = 2 * math.pi * i / NV; co.append(p + (u * math.cos(ang) + v * math.sin(ang)) * rr)
    me = o.data
    for vi, c in enumerate(co): me.vertices[vi].co = c
    me.update(); o.location = (0, 0, 0); o.rotation_euler = (0, 0, 0); o.scale = (1, 1, 1); o['len'] = o.get('ndash', 30)

def ring(name, mat, major=1.0, minor=0.02, seg=128):
    bpy.ops.mesh.primitive_torus_add(major_segments=seg, minor_segments=8, major_radius=major, minor_radius=minor)
    o = bpy.context.object; o.name = name; o.data.materials.append(mat); set_props(o, length=1); bpy.ops.object.shade_smooth(); return o

def shell_mat(name):
    """Expanding wavefront: emissive rim (fresnel) with props col/str."""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = node(nt, 'ShaderNodeOutputMaterial', (900, 0)); lw = node(nt, 'ShaderNodeLayerWeight', (-400, 0)); lw.inputs['Blend'].default_value = 0.12
    pw = node(nt, 'ShaderNodeMath', (-200, 0), operation='POWER'); link(nt, lw.outputs['Facing'], pw.inputs[0]); pw.inputs[1].default_value = 3.0
    col = prop_attr(nt, 'col', (-200, 300)); strn = prop_attr(nt, 'str', (-200, 200))
    k = node(nt, 'ShaderNodeMath', (0, 0), operation='MULTIPLY', use_clamp=True); link(nt, pw.outputs[0], k.inputs[0]); link(nt, strn.outputs['Fac'], k.inputs[1])
    em = node(nt, 'ShaderNodeEmission', (200, 200)); link(nt, col.outputs['Color'], em.inputs['Color']); em.inputs['Strength'].default_value = 4.0
    tr = node(nt, 'ShaderNodeBsdfTransparent', (200, 0))
    mx = node(nt, 'ShaderNodeMixShader', (600, 0)); link(nt, k.outputs[0], mx.inputs['Fac']); link(nt, tr.outputs[0], mx.inputs[1]); link(nt, em.outputs[0], mx.inputs[2])
    link(nt, mx.outputs[0], out.inputs['Surface']); return m

def sphere(name, mat, seg=96):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=seg // 2, radius=1.0); o = bpy.context.object; o.name = name
    o.data.materials.append(mat); bpy.ops.object.shade_smooth(); o.visible_shadow = False; return o

def satellite(name):
    root = bpy.data.objects.new(name, None); bpy.context.collection.objects.link(root)
    gold = bpy.data.materials.new(name + 'Body'); gold.use_nodes = True; b = gold.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (0.8, 0.62, 0.3, 1); b.inputs['Metallic'].default_value = 1; b.inputs['Roughness'].default_value = 0.35; b.inputs['Emission Color'].default_value = (0.8, 0.62, 0.3, 1); b.inputs['Emission Strength'].default_value = 0.15
    pan = bpy.data.materials.new(name + 'Panel'); pan.use_nodes = True; p = pan.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = (0.05, 0.12, 0.3, 1); p.inputs['Metallic'].default_value = 0.6; p.inputs['Roughness'].default_value = 0.25; p.inputs['Emission Color'].default_value = (0.1, 0.25, 0.6, 1); p.inputs['Emission Strength'].default_value = 0.25
    bpy.ops.mesh.primitive_cube_add(size=1); bd = bpy.context.object; bd.scale = (3, 3, 4); bd.data.materials.append(gold); bd.parent = root
    for s in (1, -1):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(s * 9.5, 0, 0)); pn = bpy.context.object; pn.scale = (14, 4.2, 0.2); pn.data.materials.append(pan); pn.parent = root
        bpy.ops.mesh.primitive_cylinder_add(radius=0.15, depth=2.5, location=(s * 2.2, 0, 0), rotation=(0, math.pi / 2, 0)); a = bpy.context.object; a.data.materials.append(gold); a.parent = root
    bpy.ops.mesh.primitive_cone_add(radius1=1.4, radius2=0.3, depth=1.6, location=(0, 0, -2.8), rotation=(math.pi, 0, 0)); an = bpy.context.object; an.data.materials.append(gold); an.parent = root
    return root

def curve_tube(name, pts, mat, bevel=1.0):
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'; sp = cu.splines.new('POLY'); sp.points.add(len(pts) - 1)
    for i, p in enumerate(pts): sp.points[i].co = (p[0], p[1], p[2], 1)
    cu.bevel_depth = bevel; cu.bevel_resolution = 2; cu.use_fill_caps = True
    o = bpy.data.objects.new(name, cu); bpy.context.collection.objects.link(o); o.data.materials.append(mat); set_props(o, length=1)
    return o

def set_curve_pts(o, pts):
    sp = o.data.splines[0]
    if len(sp.points) != len(pts):
        o.data.splines.clear(); sp = o.data.splines.new('POLY'); sp.points.add(len(pts) - 1)
    for i, p in enumerate(pts): sp.points[i].co = (p[0], p[1], p[2], 1)

def emissive(name, col, strength):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Emission Color'].default_value = (*col, 1); b.inputs['Emission Strength'].default_value = strength
    return m

def icon(name):
    """The webapp's aircraft icon (planeShape scaled 0.085), in metres, nose +X, white emissive."""
    P = [(0, 34), (6, 10), (34, -4), (34, -10), (6, -4), (4, -24), (13, -31), (13, -35), (0, -31), (-13, -35), (-13, -31), (-4, -24), (-6, -4), (-34, -10), (-34, -4), (-6, 10)]
    s = 0.085 * 100
    V = [(y * s, -x * s, 0) for x, y in P]   # icon y (nose) -> +X, icon x (right) -> -Y
    me = bpy.data.meshes.new(name); me.from_pydata(V, [], [list(range(len(V)))]); me.update()
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o)
    sol = o.modifiers.new('s', 'SOLIDIFY'); sol.thickness = 2 * s
    o.data.materials.append(emissive('IconWhite', (0.82, 0.96, 1.0), 1.0)); return o

def path_tube(name, mat, ns=96):
    """tube along a polyline of ns+1 points; UV.y runs 0..1 along it; radius follows camera distance"""
    me = bpy.data.meshes.new(name); V = [(0, 0, 0)] * (NV * (ns + 1)); F = []
    for j in range(ns):
        for i in range(NV): F.append((j * NV + i, j * NV + (i + 1) % NV, (j + 1) * NV + (i + 1) % NV, (j + 1) * NV + i))
    me.from_pydata(V, [], F); uv = me.uv_layers.new(name='UVMap')
    for p in me.polygons:
        p.use_smooth = True
        for li in p.loop_indices:
            vi = me.loops[li].vertex_index; uv.data[li].uv = ((vi % NV) / NV, (vi // NV) / ns)
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o); o.data.materials.append(mat); o['ns'] = ns; set_props(o, length=1); o['ndash'] = 30
    return o

def resample(pts, n):
    pts = [Vector(p) for p in pts]; seg = [(pts[i + 1] - pts[i]).length for i in range(len(pts) - 1)]; tot = sum(seg) or 1e-6
    out = []; acc = 0; j = 0
    for k in range(n):
        d = tot * k / (n - 1)
        while j < len(seg) - 1 and acc + seg[j] < d: acc += seg[j]; j += 1
        f = 0 if seg[j] == 0 else (d - acc) / seg[j]; out.append(pts[j].lerp(pts[j + 1], min(1, max(0, f))))
    return out, tot

def place_path(o, pts, px=None, width_scale=1.0, closed=False):
    ns = o['ns']; P, tot = resample(list(pts) + ([pts[0]] if closed else []), ns + 1); k = (PX if px is None else px) * width_scale; cam = CAM[0]; co = []
    for j in range(ns + 1):
        a = P[max(0, j - 1)]; b = P[min(ns, j + 1)]; ax = (b - a); ax = ax.normalized() if ax.length > 1e-9 else Vector((1, 0, 0))
        r0 = Vector((0, 0, 1)) if abs(ax.z) < 0.9 else Vector((1, 0, 0)); u = ax.cross(r0).normalized(); v = ax.cross(u)
        rr = max(0.02, k * (P[j] - cam).length)
        for i in range(NV):
            ang = 2 * math.pi * i / NV; co.append(P[j] + (u * math.cos(ang) + v * math.sin(ang)) * rr)
    me = o.data
    for vi, c in enumerate(co): me.vertices[vi].co = c
    me.update(); o.location = (0, 0, 0); o.rotation_euler = (0, 0, 0); o.scale = (1, 1, 1); o['plen'] = tot

def circle_pts(c, r, n=97, normal=None):
    c = Vector(c); return [c + Vector((r * math.cos(2 * math.pi * i / (n - 1)), r * math.sin(2 * math.pi * i / (n - 1)), 0)) for i in range(n)]

def ribbon(name, pts, width, mat, lift=3.0):
    """flat strip draped on the ground along pts (world metres)"""
    P = [Vector(p) for p in pts]; V = []; F = []
    for j, p in enumerate(P):
        a = P[max(0, j - 1)]; b = P[min(len(P) - 1, j + 1)]; d = (b - a); d.z = 0; d = d.normalized() if d.length else Vector((1, 0, 0))
        n = Vector((-d.y, d.x, 0)); V += [p + n * width / 2 + Vector((0, 0, lift)), p - n * width / 2 + Vector((0, 0, lift))]
        if j: F.append((2 * j - 2, 2 * j - 1, 2 * j + 1, 2 * j))
    me = bpy.data.meshes.new(name); me.from_pydata(V, [], F); me.update(); o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o); o.data.materials.append(mat); return o
