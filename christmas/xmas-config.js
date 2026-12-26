/* ═══════════════════════════════════════════════════════════════════
   Climactix Global — Seasonal Experience · configuration
   ───────────────────────────────────────────────────────────────────
   SINGLE KILL SWITCH: set `enabled: false` and nothing loads — no
   canvas, no WebGL context, no network requests, no toggle button.
   To remove the feature completely, delete the two <script> tags that
   reference /christmas/ in index.html and the /christmas/ folder.
   ═══════════════════════════════════════════════════════════════════ */
window.CX_XMAS_CONFIG = {
  enabled: true,

  /* Active window (inclusive, month-day, wraps across New Year).
     Outside it the experience stays dormant even when enabled.
     Preview at any time with ?xmas=1 ; force off with ?xmas=0. */
  window: { start: '12-01', end: '01-06' },

  /* Folder that contains xmas-loader.js (relative to the page). */
  base: 'christmas/',

  /* Cinematic intro on first visit of a browser session (seconds). */
  intro: true,

  /* Santa circles the page continuously; seconds for one lap of the edges
     (close passes, dives and swoops vary the route around this pace). */
  lapSeconds: 26,

  /* Optional production 3D assets (licensed, rigged glTF/GLB).
     Leave null to use the built-in procedural rig.
     - reindeer:    one rigged reindeer; cloned ×8. Needs a looping
                    gallop clip (name matched case-insensitively).
     - santaSleigh: Santa seated in the sleigh, forward = +Z, up = +Y.
                    Optional "wave" clip; an "idle"/"ride" clip loops.
     Units: metres. A reindeer ≈ 1.8 m nose-to-tail.                    */
  models: {
    reindeer: null,          // e.g. 'christmas/assets/reindeer.glb'
    santaSleigh: null,       // e.g. 'christmas/assets/santa-sleigh.glb'
    clips: { gallop: 'gallop', wave: 'wave', idle: 'idle' }
  },

  /* Snow density multiplier (1 = default, gentle). */
  snowDensity: 1,

  /* Aurora intensity multiplier (1 = default, restrained). */
  auroraIntensity: 1,

  /* Show the discreet on/off control, and where (px from the bottom-right corner;
     default sits above the chat bubble). */
  showToggle: true,
  toggleOffset: { right: 24, bottom: 96 }
};
