# Per-frame camera + key object positions (screen space, 1920x1080) for the compositor overlays.
# python proj.py -- PART FIRST LAST OUT.json
import bpy, sys, os, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from bpy_extras.object_utils import world_to_camera_view
a = sys.argv[sys.argv.index('--') + 1:]; part, f0, f1, out = a[0], int(a[1]), int(a[2]), a[3]
os.environ['PART'] = part
import world as W
sc = W.setup((1920, 1080), 1)
import shots
S = shots.Scene(part)
names = ['Jet', 'JetMesh', 'Ghost', 'Jammer', 'Sat0', 'Sat1', 'Sat2', 'Icon', 'Lens']
res = {'frames': {}, 'features': [list(p) for p in getattr(S, 'feature_pts', [])]}
def P(v):
    c = world_to_camera_view(sc, S.cam, v); return [round(c.x * 1920, 1), round((1 - c.y) * 1080, 1), round(c.z, 1)]
from mathutils import Vector
for f in range(f0, f1 + 1):
    S.apply(f / 30.0); bpy.context.view_layer.update()
    d = {'cam': [list(r) for r in S.cam.matrix_world], 'fov': S.cam.data.angle_y}
    for n in names:
        o = sc.objects.get(n)
        if o: d[n] = P(o.matrix_world.translation) + [0 if o.hide_render else 1]
    d['feat'] = [P(Vector(p)) for p in res['features']]
    res['frames'][f] = d
json.dump(res, open(out, 'w'))
print('OK', len(res['frames']))
