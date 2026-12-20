# TrueVector

**When GPS lies, TrueVector doesn't.**

Web prototype for an adaptive-trust navigation system. It fuses GPS, INS, magnetic (MagNav), vision and terrain fixes, notices when a source stops agreeing with the others (jamming, spoofing, night, flat magnetic ground), and shows the pilot what changed and how sure it is.

The app has two parts:

- **Landing page** (`/`): the product story, with a scroll-driven cockpit in the hero and a pinned "one flight" section that replays the demo scenario as you scroll.
- **Navigation view** (`/#fly`): a full-screen 3D contour terrain map with the aircraft, its confidence ring and track, and floating panels for sensor trust, navigation status, alerts, active mode, the source chain and trust over time.

## Run it

```bash
npm install
npm run dev      # http://localhost:5173
npm run build    # static site in dist/
```

The build uses relative paths and hash routing, so `dist/` can be hosted anywhere static.

## Deploy (Vercel)

`vercel.json` pins the settings (Vite, `npm run build`, output `dist`). Import this repo in Vercel once; after that every push to `main` deploys to production, and every other branch or pull request gets its own preview link.

## Working on it as a team

1. Get added as a collaborator on the GitHub repo (write access).
2. Create a branch, make changes, run `npm run dev` to check them.
3. Push the branch and open a pull request: Vercel posts a preview link on it.
4. Merge to `main` to update the live site.

## Navigation view controls

| Action | Mouse / touch | Keyboard |
|---|---|---|
| Rotate | drag | |
| Zoom | scroll / pinch | |
| Pan (frees the camera) | right-drag / two fingers | |
| Recenter on aircraft | Recenter button (or 10 s idle) | R |
| Play / pause | play button | Space |
| Seek | timeline, or click an event marker | ← / → (15 s) |
| Focus mode | Focus button | F |
| Tabs: Navigation, Sensors, Compare | top bar | 1, 2, 3 |

### Take control (fly it yourself)

The **Take control** button in the top bar hands you the aircraft from wherever the replay is. Steer with **A / D** or **← / →**, change speed with **W / S** or **↑ / ↓**, pause with **Space**, and hand back with **Esc** or **Back to replay**. On touch screens, hold the on-screen W/A/S/D keys in the flight bar.

The map shows zones along the demo route: **GPS jamming** (amber), **GPS spoofing** (red), **Cloud cover** (grey, Vision unavailable) and the **flat magnetic map** (violet). Fly into one and the trust engine reacts live: GPS gets jammed, or dragged away and then down-weighted and excluded, Vision drops out under cloud, MagNav weakens over flat ground, and the panels, alerts and confidence ring all follow. The logic lives in `src/nav/manual.ts`.

View presets: **Chase** (behind the aircraft), **Top** (map view), **3D** (oblique). The compass turns the map north-up.

**Compare** shows the four tracks (true path, INS only, MagNav + INS, fixed weights) and a four-way error chart. **Sensors** breaks each source's trust into context and consistency.

## Data

All replay data is **simulated** and generated in the browser by `src/data/scenario.ts`, following the demo scenario in the prototype plan:

| Minute | Event |
|---|---|
| 0–5 | Normal flight |
| 5 | GPS jammed |
| 10 | GPS returns, then is slowly spoofed; excluded at ~11 min |
| 15 | Night: Vision unavailable |
| 18–22 | Flat magnetic region: MagNav weakens, confidence ring grows |
| 25 | End |

To plug in the team's real results, export `results/demo.parquet` to JSON with the same fields as the `Step` type in `scenario.ts` and replace `REPLAY`.

## Stack

Vite, React, TypeScript, three.js via React Three Fiber (terrain shader, tracks, camera), GSAP ScrollTrigger and Lenis (scroll motion), d3-contour (landing contour map). Fonts: Space Grotesk, Inter, JetBrains Mono (self-hosted via Fontsource).

## Layout

```
src/
  data/scenario.ts     simulated replay of the demo flight
  nav/                 navigation view: Scene.tsx (3D), NavView.tsx (panels), store.ts (playback state)
  landing/             landing page: Cockpit, FlightStory, Results
  ui/icons.tsx         source icons and the TrueVector mark
```
