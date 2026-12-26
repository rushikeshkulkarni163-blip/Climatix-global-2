/* Flight director — Santa circles the whole website, continuously.
 *
 * One endless centripetal Catmull-Rom path. Waypoints are authored in
 * viewport terms (nx, ny ∈ [-1, 1] at depth z), so the route hugs the
 * periphery on any aspect ratio. They are generated just ahead of the lead
 * reindeer and trimmed behind the sleigh. Both operations only touch spline
 * segments the team isn't on, and arc length is re-based exactly (fixed
 * samples per segment), so motion never jumps when a route is extended.
 *
 * The generator walks a rounded rectangle (top → right → bottom → left)
 * with a random walk in depth, and mixes in events:
 *   close pass + wave · dive into the distance (sometimes turning back)
 *   · brief swoop out of frame.
 * Speed is screen-space paced: world speed ∝ distance from the camera, so a
 * lap reads at a steady, unhurried rate whether near or far.
 */
import * as THREE from '../vendor/three/build/three.module.min.js';

/* Opening choreography (first visit): far sky top-right → across the top →
   round the top-left corner → close pass + wave → then joins the circuit. */
const INTRO = [
  { nx: 0.98, ny: 1.0, z: -320, sp: 1.25 },
  { nx: 0.80, ny: 0.97, z: -170, sp: 1.1 },
  { nx: 0.42, ny: 0.95, z: -90, sp: 1.0 },
  { nx: -0.05, ny: 0.93, z: -52, sp: 0.95 },
  { nx: -0.50, ny: 0.90, z: -28, sp: 0.85 },
  { nx: -0.85, ny: 0.78, z: -16, sp: 0.7 },
  { nx: -0.94, ny: 0.52, z: -7, sp: 0.6 },
  { nx: -0.86, ny: 0.28, z: 0, sp: 0.5 },
  { nx: -0.66, ny: 0.22, z: 5, sp: 0.42, wave: true },
  { nx: -0.80, ny: -0.10, z: -14, sp: 0.75 }
];
const INTRO_EXIT = { u: 2.95, dir: -1 };     // continue anticlockwise: down the left edge, along the bottom

const SEG_SAMPLES = 48;

export class FlightDirector {
  constructor({ camera, intro, compact, lapSeconds = 26, rng = Math.random }) {
    this.camera = camera;
    this.rng = rng;
    this.compact = compact;
    this.lapSeconds = lapSeconds;
    this.state = 'waiting';
    this.wait = intro ? 6.0 : 1.2;
    this.intro = !!intro;
    this.nyTop = 1;               // highest usable ny (below fixed headers); set by the host
    this.leadAhead = 16;          // arc length from sleigh to lead reindeer (set by the team)
    this.onWave = null;
    this.s = 0; this.speed = 0; this.effort = 1; this.length = 0;
    this.pts = [];
    this.curve = null;
    this.wpS = [];
    this.u = 0; this.dir = 1; this.z = -40;
    this.sinceEvent = 0; this.sinceWave = 0; this.id = 0;
  }

  get active() { return this.state === 'flying'; }

  /* Viewport → world at depth z (camera on +Z looking at the origin). */
  toWorld(nx, ny, z, out = new THREE.Vector3()) {
    const cam = this.camera;
    const halfH = (cam.position.z - z) * Math.tan(THREE.MathUtils.degToRad(cam.fov / 2));
    const y = ny > 0 ? ny * this.nyTop : ny;      // keep clear of the fixed header band
    return out.set(nx * halfH * cam.aspect, y * halfH, z);
  }

  _depthK(z) { return Math.max(0.12, (this.camera.position.z - z) / this.camera.position.z); }

  _push(w) {
    const p = this.toWorld(w.nx, w.ny, w.z);
    this.pts.push({ p, sp: w.sp, k: w.sp * this._depthK(w.z), wave: !!w.wave, fired: false, id: this.id++ });
  }

  /* Perimeter of the safe band, u ∈ [0, 4): top (L→R), right (T→B), bottom (R→L), left (B→T). */
  _perim(u) {
    const X = this.compact ? 0.80 : 0.86, YT = 0.90, YB = this.compact ? -0.78 : -0.80;
    const e = ((Math.floor(u) % 4) + 4) % 4, f = u - Math.floor(u);
    if (e === 0) return [-X + 2 * X * f, YT];
    if (e === 1) return [X, YT - (YT - YB) * f];
    if (e === 2) return [X - 2 * X * f, YB];
    return [-X, YB + (YT - YB) * f];
  }

  _generate() {
    const r = this.rng;
    this.sinceEvent++; this.sinceWave++;
    const roll = r();
    let [nx, ny] = this._perim(this.u);

    if (this.sinceWave > 7 && this.sinceEvent > 2 && roll < 0.2) {
      // Close pass: swing toward the viewer and wave.
      this.sinceWave = 0; this.sinceEvent = 0;
      this._push({ nx: nx * 0.9, ny: ny * 0.88, z: 3 + r() * 5, sp: 0.45, wave: true });
      this.z = -12;
    } else if (this.sinceEvent > 3 && roll < 0.32) {
      // Dive into the distance; half the time, come back the other way round.
      this.sinceEvent = 0;
      this._push({ nx: nx * 0.92, ny: ny * 0.95, z: -180 - r() * 120, sp: 1.15 });   // straight back in depth, same edge
      if (r() < 0.5) this.dir = -this.dir;
      this.z = -45;
    } else if (this.sinceEvent > 3 && roll < 0.42 && ny < 0.8) {
      // Swoop briefly out of frame beyond the nearest side/bottom edge.
      this.sinceEvent = 0;
      this._push({ nx: nx * 1.38, ny: ny < -0.5 ? ny * 1.35 : ny, z: -24, sp: 1.0 });
    } else {
      // Regular circuit point: depth random walk + slight wander off the band.
      this.z = THREE.MathUtils.clamp(this.z + (r() - 0.5) * 30, -55, -4);
      this._push({ nx: nx + (r() - 0.5) * 0.05, ny: ny + (r() - 0.5) * 0.05, z: this.z, sp: 0.9 + r() * 0.25 });
    }
    this.u += this.dir * (0.3 + r() * 0.16);
  }

  _rebuild() {
    const pts = this.pts.map((q) => q.p);
    const n = pts.length;
    const curve = new THREE.CatmullRomCurve3(pts, false, 'centripetal', 0.5);
    curve.arcLengthDivisions = (n - 1) * SEG_SAMPLES;          // fixed samples per segment → exact re-basing
    const lengths = curve.getLengths();
    this.wpS = pts.map((_, i) => lengths[i * SEG_SAMPLES]);
    this.length = lengths[lengths.length - 1];
    this.curve = curve;
  }

  _segmentAt(s) {
    const w = this.wpS;
    let i = 0;
    while (i < w.length - 2 && w[i + 1] <= s) i++;
    return i;
  }

  _start() {
    this.pts = [];
    if (this.intro) {
      INTRO.forEach((w) => this._push(w));
      this.u = INTRO_EXIT.u; this.dir = INTRO_EXIT.dir; this.z = -20;
      this.sinceWave = 0;
    } else {
      // Enter from the distant sky at a random top corner, then join the circuit.
      const side = this.rng() < 0.5 ? 1 : -1;
      this._push({ nx: 0.95 * side, ny: 1.0, z: -380, sp: 1.25 });
      this._push({ nx: 0.85 * side, ny: 0.94, z: -150, sp: 1.1 });
      this.u = side > 0 ? 1.0 : 0.0;
      this.dir = side > 0 ? -1 : 1;
      this.sinceWave = 5;
    }
    for (let i = 0; i < 4; i++) this._generate();
    this._rebuild();
    this.s = 0;
    // Nominal circuit speed: one lap of the band at z = 0 in `lapSeconds`.
    const cam = this.camera;
    const halfH0 = cam.position.z * Math.tan(THREE.MathUtils.degToRad(cam.fov / 2));
    this.v0 = (2 * (1.72 * halfH0 * cam.aspect + 1.7 * halfH0)) / this.lapSeconds;
  }

  /* Interpolated (speed factor, effort) at arc length s. */
  _profile(s) {
    const w = this.wpS, P = this.pts;
    const i = this._segmentAt(s);
    const kk = THREE.MathUtils.clamp((s - w[i]) / Math.max(1e-6, w[i + 1] - w[i]), 0, 1);
    const e = kk * kk * (3 - 2 * kk);
    return [P[i].k + (P[i + 1].k - P[i].k) * e, P[i].sp + (P[i + 1].sp - P[i].sp) * e];
  }

  update(dt) {
    if (this.state === 'waiting') {
      this.wait -= dt;
      if (this.wait <= 0) { this._start(); this.state = 'flying'; }
      return false;
    }
    const [k, sp] = this._profile(this.s);
    this.speed = this.v0 * k;
    this.effort = THREE.MathUtils.clamp(sp, 0.4, 1.5);
    const prevS = this.s;
    this.s += this.speed * dt;

    // Waves fire just before the sleigh reaches a wave waypoint.
    this.pts.forEach((q, i) => {
      if (q.wave && !q.fired && this.s >= this.wpS[i] - 4) { q.fired = true; if (prevS < this.wpS[i] && this.onWave) this.onWave(); }
    });

    // Extend ahead of the lead reindeer (≥ 3 untouched segments).
    let changed = false;
    while (this._segmentAt(this.s + this.leadAhead) >= this.pts.length - 4) {
      this._generate(); this._rebuild(); changed = true;
    }
    // Trim behind the sleigh once it is two segments past the first point.
    let j = this._segmentAt(this.s);
    while (j >= 3 && this.pts.length > 8) {
      const within = this.s - this.wpS[j];
      this.pts.shift();
      this._rebuild();
      j -= 1;
      this.s = this.wpS[j] + within;       // segment j is unchanged in shape → exact
      changed = true;
    }
    return changed || true;
  }

  /** Point + tangent at arc length s, linearly extrapolated beyond the ends. */
  sample(s, outP, outT) {
    const L = this.length;
    if (s <= 0) {
      this.curve.getTangentAt(0, outT);
      this.curve.getPointAt(0, outP).addScaledVector(outT, s);
    } else if (s >= L) {
      this.curve.getTangentAt(1, outT);
      this.curve.getPointAt(1, outP).addScaledVector(outT, s - L);
    } else {
      const u = s / L;
      this.curve.getPointAt(u, outP);
      this.curve.getTangentAt(u, outT);
    }
  }

  /** Lateral acceleration vector at arc length s (v² κ n̂), world units/s². */
  lateralAccel(s, out, ds = 1.5) {
    const a = new THREE.Vector3(), b = new THREE.Vector3(), p = new THREE.Vector3();
    this.sample(s - ds, p, a);
    this.sample(s + ds, p, b);
    out.subVectors(b, a).divideScalar(2 * ds);
    return out.multiplyScalar(this.speed * this.speed);
  }
}
