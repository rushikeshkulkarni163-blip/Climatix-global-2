# Seasonal experience (aurora · snowfall · Santa)

A temporary overlay for the homepage: a fixed, transparent, `pointer-events: none` WebGL2 canvas (z-index 180, below the site header) that renders an aurora, layered snowfall and Santa's sleigh team circling the page continuously along all four edges. The pace is set by `lapSeconds` in the config.

## Turn it off or remove it

- **Off:** set `enabled: false` in `xmas-config.js`. The page then loads only the config file and the loader. There is no canvas, no WebGL context and no Three.js download.
- **Season window:** `window: { start: '12-01', end: '01-06' }`. Outside it nothing runs. `?xmas=1` previews out of season; `?xmas=preview` replays the intro on every load; `?xmas=0` forces it off.
- **Remove:** delete the two `christmas/` script tags at the end of `index.html`, then delete this folder.

Visitors can switch it off with the snowflake button (bottom-right, above the chat bubble). The choice is stored in `localStorage` under `cx-xmas`. With `prefers-reduced-motion`, only a single static aurora frame renders.

## Using licensed 3D models

The built-in sleigh, Santa and reindeer are modelled procedurally in code (`src/rig/`). They read well at the sizes the flight uses, but they are not photoreal. For a photoreal result, buy licensed, rigged glTF/GLB assets and set their paths in `models` in `xmas-config.js`:

| key | expects |
|---|---|
| `reindeer` | one rigged reindeer, forward +Z, up +Y, with a looping gallop clip. It is cloned 8×, and each copy runs its own phase and speed. |
| `santaSleigh` | Santa seated in the sleigh, forward +Z. Optional `wave` and `idle` clips. |

Clip names are matched case-insensitively against `models.clips`. Models are rescaled automatically: a reindeer to about 1.8 m long, the sleigh to about 2.6 m. If a model fails to load, the built-in rig is used and a warning is logged.

## Structure

- `xmas-loader.js`: gates on the flag, season window, WebGL2 support and stored preference. It builds the toggle and lazy-imports `src/main.js` after `load` plus an idle slot.
- `src/main.js`: sets up the renderer and lighting, and runs the intro timeline. It also handles theme sensing (light or dark section under the overlay), header avoidance, adaptive pixel ratio, pausing when the tab is hidden, and disposal.
- `src/aurora.js`: procedural curtain shader, rendered at half resolution, with crisp stars added at full resolution.
- `src/snow.js`: stateless GPU snowfall in three depth layers, with wind, gusts, a cursor wake and scroll parallax.
- `src/flight.js`: one endless Catmull-Rom path, extended ahead of the team and trimmed behind it without jumps. It circles the page edges, mixed with close passes and waves, dives into the distance (sometimes turning back) and brief swoops out of frame.
- `src/team.js`: places the team on the spline (banking, independent motion, ropes) and swaps in GLB models when configured.
- `src/rig/*`: the procedural models, materials, verlet reins and the night-sky environment map (`src/environment.js`).
- `vendor/three`: Three.js r184 (MIT), self-hosted. The add-ons' `'three'` imports are rewritten to relative paths, so no import map is needed.

## QA hooks

`window.__cxXmas.api.debug` exposes:

- `flyNow()`: start a flight immediately.
- `probe()`: screen position of the sleigh and the lead reindeer.
- `fps`, `pixelRatio`, and `lockPr(v)`: frame rate, current pixel ratio, and a way to lock it.
- the `director`, `team`, `aurora`, `snow` and `trail` objects.
