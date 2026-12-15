# Render a frame range of the explainer on the GPU, skipping frames already on disk (safe to stop and restart).
# blender -b -P render.py -- PART OUT_DIR FIRST LAST [SAMPLES] [STEP]
#   PART 12 = Parts 1-2 (frames 0-3125), PART 5 = Part 5 (frames 5180-6010). Frame f is t = f / 30 s on the film timeline.
import bpy, sys, os, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
a = sys.argv[sys.argv.index('--') + 1:]
part, out, f0, f1 = a[0], a[1], int(a[2]), int(a[3])
smp = int(a[4]) if len(a) > 4 else 48
step = int(a[5]) if len(a) > 5 else 1
os.environ['PART'] = part
import world as W
sc = W.setup((1920, 1080), smp, gpu=True)
# GPU: OptiX if present, else CUDA
prefs = bpy.context.preferences.addons['cycles'].preferences
for kind in ('OPTIX', 'CUDA'):
    try:
        prefs.compute_device_type = kind; prefs.get_devices()
        devs = [d for d in prefs.devices if d.type == kind]
        if devs:
            for d in prefs.devices: d.use = d.type == kind
            print('GPU', kind, [d.name for d in devs]); break
    except Exception as e: print('no', kind, e)
sc.cycles.device = 'GPU'
sc.cycles.denoiser = 'OPTIX' if prefs.compute_device_type == 'OPTIX' else 'OPENIMAGEDENOISE'
sc.cycles.use_adaptive_sampling = True; sc.cycles.adaptive_threshold = 0.02
sc.render.use_persistent_data = True
import shots
S = shots.Scene(part)
os.makedirs(out, exist_ok=True)
t_start = time.time(); n = 0
for f in range(f0, f1 + 1, step):
    p = os.path.join(out, f'f{f:05d}.png')
    if os.path.exists(p) and os.path.getsize(p) > 1000: continue
    t0 = time.time()
    S.apply(f / 30.0); sc.render.filepath = p + '.tmp.png'
    bpy.ops.render.render(write_still=True)
    os.replace(p + '.tmp.png', p); n += 1
    print(f'FRAME {f} {time.time() - t0:.1f}s  ({n} done, avg {(time.time() - t_start) / n:.1f}s)', flush=True)
print('DONE', part, f0, f1, n, 'frames', f'{time.time() - t_start:.0f}s')
