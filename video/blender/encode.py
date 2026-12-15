# Encode a PNG sequence into MP4 chunks with Blender's own FFmpeg (no separate ffmpeg needed).
# blender -b -P encode.py -- PNG_DIR OUT_DIR FIRST LAST [CHUNK]
import bpy, sys, os
a = sys.argv[sys.argv.index('--') + 1:]
src, out, f0, f1 = a[0], a[1], int(a[2]), int(a[3]); chunk = int(a[4]) if len(a) > 4 else 150
os.makedirs(out, exist_ok=True)
for c0 in range(f0, f1 + 1, chunk):
    c1 = min(f1, c0 + chunk - 1)
    dst = os.path.join(out, f'c{c0:05d}_{c1:05d}.mp4')
    if os.path.exists(dst): continue
    files = [f'f{f:05d}.png' for f in range(c0, c1 + 1)]
    if not all(os.path.exists(os.path.join(src, x)) for x in files): print('missing frames for', dst); continue
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene; sc.render.resolution_x, sc.render.resolution_y = 1920, 1080; sc.render.fps = 30
    sc.frame_start, sc.frame_end = 1, len(files)
    sc.sequence_editor_create()
    st = sc.sequence_editor.strips.new_image('png', os.path.join(src, files[0]), 1, 1) if hasattr(sc.sequence_editor, 'strips') else sc.sequence_editor.sequences.new_image('png', os.path.join(src, files[0]), 1, 1)
    for x in files[1:]: st.elements.append(x)
    st.frame_final_duration = len(files)
    sc.view_settings.view_transform = 'Standard'
    r = sc.render
    if hasattr(r.image_settings, 'media_type'): r.image_settings.media_type = 'VIDEO'
    r.image_settings.file_format = 'FFMPEG'
    r.ffmpeg.format = 'MPEG4'; r.ffmpeg.codec = 'H264'; r.ffmpeg.constant_rate_factor = 'PERC_LOSSLESS'; r.ffmpeg.ffmpeg_preset = 'GOOD'
    r.filepath = dst; bpy.ops.render.render(animation=True)
    print('ENCODED', dst, os.path.getsize(dst) // 1024, 'KB', flush=True)
