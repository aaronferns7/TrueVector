# blender -b -P still.py -- out_dir width samples t1 t2 ...
import bpy, sys, os
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
a = sys.argv[sys.argv.index('--') + 1:]
out, w, smp = a[0], int(a[1]), int(a[2]); times = [float(x) for x in a[3:]]
import world as W
W.setup((w, w * 9 // 16), smp)
import shots
S = shots.Scene(os.environ.get('PART', '12'))
os.makedirs(out, exist_ok=True)
for t in times:
    S.apply(t); bpy.context.scene.render.filepath = os.path.join(out, f't{t:07.2f}.png'); bpy.ops.render.render(write_still=True)
