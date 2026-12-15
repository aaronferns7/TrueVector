# TrueVector explainer: Blender production files

- `blender/`: scene builders (`world.py`, `fx.py`, `shots.py`), `still.py` for test stills, `render.py` for GPU frame renders, `encode.py` to turn PNG frames into MP4 chunks with Blender's own FFmpeg.
- `data/`: replay data exported from the webapp, the jet model, the Space Grotesk font.
- `timeline.json`, `script.json`: shot timing and narration.

Render (Windows, Blender 5.3):

    "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" -b -P video\blender\render.py -- 12 render_out\p12 0 3125
    "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" -b -P video\blender\render.py -- 5 render_out\p5 5180 6010
    "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" -b -P video\blender\encode.py -- render_out\p12 render_out\mp4_p12 0 3125
    "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" -b -P video\blender\encode.py -- render_out\p5 render_out\mp4_p5 5180 6010
