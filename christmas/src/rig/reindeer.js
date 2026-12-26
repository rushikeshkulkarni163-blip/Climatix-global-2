/* Procedural reindeer (Rangifer tarandus) — sculpted body, articulated limbs,
 * branching antlers, harness and bridle with sleigh bells.
 *
 * Local frame: +Z forward, +Y up, metres; origin at the torso centre.
 * Skeleton (Object3D hierarchy): root → body → neck → head (antlers, ears)
 *                                      body → 4 × shoulder/hip → knee/hock → fetlock
 * Gait: transverse gallop (HL 0, HR .10, FL .50, FR .60 of the stride) with
 * per-joint flex curves, torso pitch/heave and counter-phase head carriage.
 */
import * as THREE from '../../vendor/three/build/three.module.min.js';
import { loft, tubeAlong, displace, paint, bellGeometry, srgb, mix3, sstep, fbm3 } from './geometry.js';

const TAU = Math.PI * 2;
const cache = new Map();

const COAT = {
  back: srgb(0x3f2a1b), flank: srgb(0x74523a), belly: srgb(0xcdb89c),
  mane: srgb(0xd6c6ad), rump: srgb(0xd8cab2), leg: srgb(0x3a2a1e), sock: srgb(0x8f7e66)
};

function coatColor(variant) {
  const tint = variant === 1 ? 0.88 : 1.0;
  return (x, y, z, nx, ny) => {
    const n = 0.88 + 0.24 * fbm3(x * 9 + variant * 3, y * 9, z * 9);
    let c = mix3(COAT.flank, COAT.back, sstep(0.05, 0.6, ny));
    c = mix3(c, COAT.belly, sstep(-0.35, -0.8, ny));
    c = mix3(c, COAT.mane, sstep(0.36, 0.62, z) * sstep(0.1, -0.6, ny) * 0.85);   // pale chest blends into the mane
    c = mix3(c, COAT.rump, sstep(-0.52, -0.66, z) * sstep(0.35, -0.2, ny + 0.0));
    return [c[0] * n * tint, c[1] * n * tint, c[2] * n * tint];
  };
}

function buildGeometry(variant, lod) {
  const key = variant + ':' + lod;
  if (cache.has(key)) return cache.get(key);
  const R = lod === 'low' ? 14 : 22;
  const g = {};

  g.body = loft([
    { z: -0.72, y: 0.05, rx: 0.04, ry: 0.05 },
    { z: -0.66, y: 0.045, rx: 0.15, ryT: 0.17, ryB: 0.15 },
    { z: -0.51, y: 0.03, rx: 0.21, ryT: 0.22, ryB: 0.22 },
    { z: -0.30, y: 0.0, rx: 0.205, ryT: 0.21, ryB: 0.245 },
    { z: -0.05, y: -0.01, rx: 0.22, ryT: 0.22, ryB: 0.27 },
    { z: 0.18, y: 0.0, rx: 0.22, ryT: 0.24, ryB: 0.275 },
    { z: 0.38, y: 0.035, rx: 0.20, ryT: 0.255, ryB: 0.255 },
    { z: 0.52, y: 0.065, rx: 0.15, ryT: 0.205, ryB: 0.225 },
    { z: 0.60, y: 0.10, rx: 0.08, ryT: 0.10, ryB: 0.12 },
    { z: 0.63, y: 0.12, rx: 0.02, ry: 0.02 }
  ], { radial: R + 6, sub: 5 });
  displace(g.body, 0.012, 7, 3);
  paint(g.body, coatColor(variant));

  g.neck = loft([
    { z: -0.10, rx: 0.13, ryT: 0.15, ryB: 0.20 },
    { z: 0.10, rx: 0.115, ryT: 0.125, ryB: 0.17 },
    { z: 0.28, rx: 0.088, ryT: 0.10, ryB: 0.12 },
    { z: 0.40, rx: 0.08, ryT: 0.088, ryB: 0.09 },
    { z: 0.46, rx: 0.04, ry: 0.04 }
  ], { radial: R, sub: 5 });
  displace(g.neck, 0.028, 11, 3, 0.45);     // shaggy mane
  paint(g.neck, (x, y, z, nx, ny) => {
    const n = 0.9 + 0.2 * fbm3(x * 14, y * 14, z * 14);
    const c = mix3(COAT.back, COAT.mane, sstep(0.45, -0.55, ny + (n - 1) * 1.5) * sstep(0.46, 0.05, z));
    return [c[0] * n, c[1] * n, c[2] * n];
  });

  g.head = loft([
    { z: -0.07, y: 0.0, rx: 0.07, ryT: 0.075, ryB: 0.07 },
    { z: 0.04, y: 0.0, rx: 0.086, ryT: 0.09, ryB: 0.085 },
    { z: 0.14, y: -0.016, rx: 0.07, ryT: 0.068, ryB: 0.076 },
    { z: 0.24, y: -0.03, rx: 0.056, ryT: 0.05, ryB: 0.062 },
    { z: 0.31, y: -0.034, rx: 0.051, ryT: 0.046, ryB: 0.052 },
    { z: 0.345, y: -0.036, rx: 0.034, ry: 0.03 },
    { z: 0.36, y: -0.036, rx: 0.01, ry: 0.01 }
  ], { radial: R, sub: 5 });
  displace(g.head, 0.004, 18, 2);
  paint(g.head, (x, y, z, nx, ny) => {
    let c = mix3(COAT.flank, COAT.back, sstep(-0.2, 0.7, ny));
    c = mix3(c, COAT.mane, sstep(-0.3, -0.85, ny) * 0.6);
    c = mix3(c, srgb(0x1a1210), sstep(0.30, 0.345, z));          // muzzle / nose pad
    return c;
  });

  g.ear = loft([
    { z: 0.0, rx: 0.018, ry: 0.006 }, { z: 0.03, rx: 0.034, ry: 0.009 },
    { z: 0.08, rx: 0.028, ry: 0.008 }, { z: 0.115, rx: 0.004, ry: 0.003 }
  ], { radial: 10, sub: 3 });
  paint(g.ear, () => COAT.flank);

  /* Antlers: main beam sweeping back then forward, brow + bez tines, palmate top. */
  const sx = variant === 1 ? 1.08 : 1.0;
  const beamPts = [[0.035, 0.07, -0.02], [0.10, 0.20, -0.09], [0.17 * sx, 0.36, -0.12], [0.20 * sx, 0.50, -0.05], [0.17 * sx, 0.61, 0.07]];
  const tines = [
    { from: 0.12, pts: [[0.075, 0.15, 0.05], [0.07, 0.19, 0.14]], r: 0.009 },                 // brow
    { from: 0.40, pts: [[0.19 * sx, 0.40, 0.03], [0.21 * sx, 0.44, 0.12]], r: 0.008 },         // bez
    { from: 0.80, pts: [[0.25 * sx, 0.60, 0.0], [0.29 * sx, 0.67, 0.03]], r: 0.006 },
    { from: 0.90, pts: [[0.14 * sx, 0.68, 0.06], [0.12 * sx, 0.74, 0.08]], r: 0.006 },
    { from: 0.65, pts: [[0.12 * sx, 0.52, -0.14], [0.09 * sx, 0.58, -0.20]], r: 0.006 }        // rear point
  ];
  const antler = [];
  const beam = new THREE.CatmullRomCurve3(beamPts.map((p) => new THREE.Vector3(...p)), false, 'centripetal');
  antler.push(tubeAlong(beam, (t) => 0.024 * (1 - t) + 0.008, lod === 'low' ? 16 : 28, lod === 'low' ? 6 : 9));
  for (const tn of tines) {
    const start = beam.getPointAt(tn.from);
    const c = new THREE.CatmullRomCurve3([start, ...tn.pts.map((p) => new THREE.Vector3(...p))]);
    antler.push(tubeAlong(c, (t) => tn.r * 1.35 * (1 - t * 0.7), 10, 7));
  }
  g.antlerR = antler;
  g.antlerL = antler.map((a) => { const m = a.clone(); m.scale(-1, 1, 1); flipWinding(m); return m; });

  /* Limbs (built along +Z then turned to hang along −Y). */
  const limb = (secs, rad) => { const lg = loft(secs, { radial: rad, sub: 4 }); lg.rotateX(Math.PI / 2); return lg; };
  g.foreUpper = limb([{ z: -0.07, rx: 0.07, ry: 0.10 }, { z: 0.05, rx: 0.074, ry: 0.085 }, { z: 0.18, rx: 0.05, ry: 0.056 }, { z: 0.30, rx: 0.034, ry: 0.04 }, { z: 0.345, rx: 0.03, ry: 0.032 }], R - 6);
  g.hindUpper = limb([{ z: -0.10, rx: 0.07, ry: 0.12 }, { z: 0.03, rx: 0.085, ry: 0.13 }, { z: 0.19, rx: 0.062, ry: 0.075 }, { z: 0.31, rx: 0.04, ry: 0.046 }, { z: 0.355, rx: 0.034, ry: 0.036 }], R - 6);
  g.cannon = limb([{ z: -0.03, rx: 0.031, ry: 0.036 }, { z: 0.12, rx: 0.026, ry: 0.031 }, { z: 0.25, rx: 0.024, ry: 0.028 }, { z: 0.30, rx: 0.03, ry: 0.032 }], 10);
  g.hindCannon = limb([{ z: -0.03, rx: 0.033, ry: 0.04 }, { z: 0.14, rx: 0.026, ry: 0.032 }, { z: 0.30, rx: 0.024, ry: 0.028 }, { z: 0.35, rx: 0.03, ry: 0.032 }], 10);
  g.pastern = limb([{ z: -0.02, rx: 0.03, ry: 0.032 }, { z: 0.05, rx: 0.034, ry: 0.036 }, { z: 0.08, rx: 0.03, ry: 0.03 }], 10);
  g.hoof = limb([{ z: 0.065, rx: 0.033, ry: 0.036 }, { z: 0.10, rx: 0.042, ry: 0.05 }, { z: 0.128, rx: 0.046, ry: 0.056 }, { z: 0.136, rx: 0.012, ry: 0.012 }], 10);
  for (const k of ['foreUpper', 'hindUpper']) {
    displace(g[k], 0.008, 10, 2);
    paint(g[k], (x, y) => mix3(COAT.leg, COAT.flank, sstep(-0.25, 0.0, y)));
  }
  for (const k of ['cannon', 'hindCannon']) paint(g[k], (x, y) => mix3(COAT.sock, COAT.leg, sstep(-0.30, -0.10, y)));
  paint(g.pastern, () => COAT.sock);

  g.tail = loft([{ z: 0, rx: 0.04, ry: 0.035 }, { z: 0.06, rx: 0.05, ry: 0.04 }, { z: 0.13, rx: 0.02, ry: 0.02 }], { radial: 10, sub: 3 });
  displace(g.tail, 0.015, 30, 2);
  paint(g.tail, (x, y, z, nx, ny) => mix3(COAT.flank, COAT.rump, sstep(0.3, -0.5, ny)));

  /* Harness: girth band, collar, back pad, bridle. */
  g.girth = new THREE.TorusGeometry(0.245, 0.017, 6, lod === 'low' ? 28 : 44); g.girth.scale(0.93, 1.13, 1.6);
  g.collar = new THREE.TorusGeometry(0.17, 0.026, 8, lod === 'low' ? 24 : 36); g.collar.scale(0.82, 1.08, 1.3);
  g.pad = new THREE.BoxGeometry(0.16, 0.035, 0.22, 1, 1, 1);
  g.noseband = new THREE.TorusGeometry(0.058, 0.008, 5, 20); g.noseband.scale(1, 0.95, 1);
  g.ring = new THREE.TorusGeometry(0.016, 0.004, 5, 12);
  g.bell = bellGeometry(0.03);
  g.buckle = new THREE.BoxGeometry(0.012, 0.05, 0.05);
  g.eye = new THREE.SphereGeometry(0.0145, 10, 8);

  cache.set(key, g);
  return g;
}

function flipWinding(geo) {
  const idx = geo.index.array;
  for (let i = 0; i < idx.length; i += 3) { const t = idx[i + 1]; idx[i + 1] = idx[i + 2]; idx[i + 2] = t; }
  geo.computeVertexNormals();
}

export function disposeReindeerCache() {
  for (const g of cache.values()) {
    for (const v of Object.values(g)) (Array.isArray(v) ? v : [v]).forEach((x) => x.dispose && x.dispose());
  }
  cache.clear();
}

export function createReindeer(M, { variant = 0, lod = 'high', seed = Math.random() } = {}) {
  const G = buildGeometry(variant, lod);
  const mesh = (geo, mat, parent) => { const m = new THREE.Mesh(geo, mat); parent.add(m); return m; };

  const root = new THREE.Group();
  const body = new THREE.Group(); root.add(body);
  mesh(G.body, M.reindeerFur, body);

  // Neck + head
  const neck = new THREE.Group(); neck.position.set(0, 0.13, 0.44); neck.rotation.x = -0.82; body.add(neck);
  mesh(G.neck, M.reindeerFur, neck);
  const head = new THREE.Group(); head.position.set(0, 0, 0.40); head.rotation.x = 1.12; neck.add(head);
  mesh(G.head, M.reindeerFur, head);
  for (const s of [-1, 1]) {
    const eye = mesh(G.eye, M.eye, head); eye.position.set(0.071 * s, 0.026, 0.07);
    const ear = new THREE.Group(); ear.position.set(0.062 * s, 0.062, -0.02);
    ear.rotation.set(-0.5, 0.95 * s, 0.25 * s); head.add(ear);
    mesh(G.ear, M.reindeerFur, ear);
    ear.userData.side = s;
    (head.userData.ears ||= []).push(ear);
  }
  const antlers = new THREE.Group(); head.add(antlers);
  antlers.position.set(0, 0.02, -0.02);
  for (const a of G.antlerR) mesh(a, M.antler, antlers);
  for (const a of G.antlerL) mesh(a, M.antler, antlers);

  // Bridle
  const nb = mesh(G.noseband, M.leather, head); nb.position.set(0, -0.022, 0.2); nb.rotation.x = 0.12;
  const brow = mesh(G.noseband, M.leather, head); brow.position.set(0, 0.0, 0.02); brow.scale.set(1.45, 1.55, 1);
  const bitL = new THREE.Object3D(), bitR = new THREE.Object3D();
  for (const [s, o] of [[-1, bitL], [1, bitR]]) {
    const r = mesh(G.ring, M.gold, head); r.position.set(0.058 * s, -0.04, 0.22); r.rotation.y = Math.PI / 2;
    o.position.copy(r.position); head.add(o);
  }

  // Tail
  const tail = new THREE.Group(); tail.position.set(0, 0.07, -0.68); tail.rotation.x = 2.6; body.add(tail);
  mesh(G.tail, M.reindeerFur, tail);

  // Harness
  // Torus lies in XY (ring around +Z) — already encircles the body.
  const girth = mesh(G.girth, M.leather, body); girth.position.set(0, -0.005, 0.24);
  const pad = mesh(G.pad, M.leather, body); pad.position.set(0, 0.255, 0.2); pad.rotation.x = 0.06;
  for (const s of [-1, 1]) { const b = mesh(G.buckle, M.gold, body); b.position.set(0.225 * s, -0.02, 0.24); }
  const collar = new THREE.Group(); neck.add(collar); collar.position.set(0, -0.005, 0.0);
  mesh(G.collar, M.leather, collar);
  const bells = [];
  for (let i = 0; i < 5; i++) {
    const a = -Math.PI / 2 + (i - 2) * 0.42;
    const hang = new THREE.Group();
    hang.position.set(Math.cos(a) * 0.14 * 0.82, Math.sin(a) * 0.17 * 1.08 - 0.02, 0.0);
    collar.add(hang);
    const b = mesh(G.bell, M.gold, hang); b.position.y = -0.03;
    bells.push({ hang, phase: Math.random() * TAU, vel: 0, ang: 0 });
  }

  const traceL = new THREE.Object3D(); traceL.position.set(-0.245, -0.02, 0.24); body.add(traceL);
  const traceR = new THREE.Object3D(); traceR.position.set(0.245, -0.02, 0.24); body.add(traceR);
  const traceBackL = new THREE.Object3D(); traceBackL.position.set(-0.22, -0.02, -0.35); body.add(traceBackL);
  const traceBackR = new THREE.Object3D(); traceBackR.position.set(0.22, -0.02, -0.35); body.add(traceBackR);

  // Legs
  const legs = [];
  const LEG = [
    { name: 'FL', x: -0.12, y: -0.10, z: 0.36, fore: true, off: 0.50 },
    { name: 'FR', x: 0.12, y: -0.10, z: 0.36, fore: true, off: 0.60 },
    { name: 'HL', x: -0.105, y: -0.06, z: -0.47, fore: false, off: 0.0 },
    { name: 'HR', x: 0.105, y: -0.06, z: -0.47, fore: false, off: 0.10 }
  ];
  for (const L of LEG) {
    const hip = new THREE.Group(); hip.position.set(L.x, L.y, L.z); body.add(hip);
    mesh(L.fore ? G.foreUpper : G.hindUpper, M.reindeerFur, hip);
    const knee = new THREE.Group(); knee.position.set(0, L.fore ? -0.32 : -0.33, 0); hip.add(knee);
    mesh(L.fore ? G.cannon : G.hindCannon, M.reindeerFur, knee);
    const fet = new THREE.Group(); fet.position.set(0, L.fore ? -0.29 : -0.34, 0); knee.add(fet);
    mesh(G.pastern, M.reindeerFur, fet);
    mesh(G.hoof, M.hoof, fet);
    legs.push({ ...L, hip, knee, fet, hoofTip: (() => { const o = new THREE.Object3D(); o.position.set(0, -0.13, 0); fet.add(o); return o; })() });
  }

  root.traverse((o) => { if (o.isMesh) { o.castShadow = false; o.receiveShadow = false; } });

  /* ── Animation state ── */
  const rnd = mulberry(Math.floor(seed * 1e9));
  const st = {
    phase: rnd(), freq: 1.55 + rnd() * 0.3, earT: 2 + rnd() * 4, earTarget: 0, earAng: 0,
    tailT: 1 + rnd() * 3, tailAng: 0, tailTarget: 0, headNoise: rnd() * 100
  };

  /**
   * @param dt seconds
   * @param c { speed: 0..1.5 relative gallop effort, bank, pitch, t }
   */
  function update(dt, c) {
    const effort = c.effort ?? 1;
    st.phase = (st.phase + dt * st.freq * (0.75 + 0.35 * effort)) % 1;
    const p = st.phase;
    const amp = 0.75 + 0.25 * effort;

    for (const L of legs) {
      const ph = TAU * (p + L.off);
      const s = Math.sin(ph), cph = Math.cos(ph);
      const rec = Math.max(0, -cph);                 // recovery (leg travelling forward)
      if (L.fore) {
        L.hip.rotation.x = (-0.35 + 0.78 * s) * amp;
        L.knee.rotation.x = 1.75 * Math.pow(rec, 1.2) * amp + 0.06;
        L.fet.rotation.x = 0.6 * Math.max(0, -Math.cos(ph + 0.5)) * amp - 0.12 * Math.max(0, s);
      } else {
        L.hip.rotation.x = (0.15 + 0.72 * s) * amp - 0.35;
        L.knee.rotation.x = 0.55 + 0.85 * rec * amp;
        L.fet.rotation.x = -0.35 - 0.5 * Math.max(0, cph) * amp + 0.25 * rec;
      }
    }
    const P = TAU * p;
    body.position.y = 0.04 * Math.sin(P + 0.4) * amp;
    body.rotation.x = 0.07 * Math.sin(P + 1.3) * amp + (c.pitch || 0) * 0.3;
    body.rotation.z = (c.bankLocal || 0) * 0.25;
    neck.rotation.x = -0.82 - 0.09 * Math.sin(P + 1.3) * amp;
    const hn = Math.sin(c.t * 0.7 + st.headNoise) * 0.04;
    head.rotation.x = 1.12 + 0.07 * Math.sin(P + 0.9) * amp + hn;
    head.rotation.y = Math.sin(c.t * 0.45 + st.headNoise * 2) * 0.05;

    // Ears: occasional independent flick.
    st.earT -= dt;
    if (st.earT < 0) { st.earTarget = (rnd() - 0.5) * 0.9; st.earT = 1.5 + rnd() * 4; }
    st.earAng += (st.earTarget - st.earAng) * Math.min(1, dt * 9);
    st.earTarget *= Math.exp(-dt * 2.5);
    for (const e of head.userData.ears) e.rotation.x = -0.5 + st.earAng * (e.userData.side > 0 ? 1 : 0.6) + 0.05 * Math.sin(P);

    // Tail flick
    st.tailT -= dt;
    if (st.tailT < 0) { st.tailTarget = 0.5 + rnd() * 0.4; st.tailT = 2 + rnd() * 5; }
    st.tailAng += (st.tailTarget - st.tailAng) * Math.min(1, dt * 12);
    st.tailTarget *= Math.exp(-dt * 6);
    tail.rotation.x = 2.6 - st.tailAng + 0.05 * Math.sin(P);

    // Bells: damped pendulums driven by torso heave and banking.
    const drive = Math.cos(P + 0.4) * 2.2 * amp + (c.bankLocal || 0) * 1.5;
    for (const b of bells) {
      const acc = -38 * b.ang - 4.5 * b.vel + drive * 3.0 + Math.sin(c.t * 7 + b.phase) * 1.2;
      b.vel += acc * dt; b.ang += b.vel * dt;
      b.hang.rotation.x = b.ang * 0.35;
      b.hang.rotation.z = b.ang * 0.2;
    }
  }

  return {
    group: root, body, head, legs,
    anchors: { traceL, traceR, traceBackL, traceBackR, bitL, bitR },
    update
  };
}

function mulberry(a) {
  return function () {
    a |= 0; a = a + 0x6D2B79F5 | 0;
    let t = Math.imul(a ^ a >>> 15, 1 | a);
    t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
    return ((t ^ t >>> 14) >>> 0) / 4294967296;
  };
}
