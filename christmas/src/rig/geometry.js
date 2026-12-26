/* Procedural modelling toolkit for the built-in rig.
 *  loft()       — organic body sculpted from superelliptic cross-sections,
 *                 spline-interpolated along +Z (bodies, limbs, heads, cloth)
 *  tubeAlong()  — tapered tube along any 3D curve (antlers, runners, trim)
 *  displace()   — 3D-noise displacement along normals (fur clumps, beard)
 *  paint()      — per-vertex colour from position/normal (coat patterns)
 */
import * as THREE from '../../vendor/three/build/three.module.min.js';

/* ── Catmull-Rom scalar interpolation over keyed sections ── */
function cr(p0, p1, p2, p3, t) {
  const t2 = t * t, t3 = t2 * t;
  return 0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3);
}

const KEYS = ['z', 'x', 'y', 'rx', 'ryT', 'ryB', 'n', 'tilt'];

function normaliseSection(s) {
  return {
    z: s.z, x: s.x || 0, y: s.y || 0, rx: s.rx,
    ryT: s.ryT ?? s.ry ?? s.rx, ryB: s.ryB ?? s.ry ?? s.rx,
    n: s.n ?? 2, tilt: s.tilt || 0
  };
}

/**
 * @param {Array} sections keyed cross-sections ordered by z
 * @param {Object} o radial: segments around; sub: samples between keys; cap: close ends
 */
export function loft(sections, o = {}) {
  const radial = o.radial ?? 24;
  const sub = o.sub ?? 5;
  const S = sections.map(normaliseSection);
  const rings = [];
  for (let i = 0; i < S.length - 1; i++) {
    const a = S[Math.max(0, i - 1)], b = S[i], c = S[i + 1], d = S[Math.min(S.length - 1, i + 2)];
    for (let k = 0; k < sub; k++) {
      const t = k / sub;
      const r = {};
      for (const key of KEYS) r[key] = cr(a[key], b[key], c[key], d[key], t);
      rings.push(r);
    }
  }
  rings.push({ ...S[S.length - 1] });

  const pos = [], uv = [], idx = [];
  const ringCount = rings.length;
  for (let j = 0; j < ringCount; j++) {
    const r = rings[j];
    const v = j / (ringCount - 1);
    for (let i = 0; i < radial; i++) {
      const ang = -Math.PI / 2 + (i / radial) * Math.PI * 2;  // seam on the underside
      const ca = Math.cos(ang), sa = Math.sin(ang);
      const e = 2 / Math.max(0.5, r.n);
      let px = Math.max(0.0005, r.rx) * Math.sign(ca) * Math.pow(Math.abs(ca), e);
      let py = Math.max(0.0005, sa > 0 ? r.ryT : r.ryB) * Math.sign(sa) * Math.pow(Math.abs(sa), e);
      let pz = r.z;
      if (r.tilt) {                         // tilt the ring about X (e.g. collars, hems)
        const ct = Math.cos(r.tilt), st = Math.sin(r.tilt);
        const y2 = py * ct, z2 = py * st;
        py = y2; pz += z2;
      }
      pos.push(r.x + px, r.y + py, pz);
      uv.push(i / radial, v);
    }
  }
  for (let j = 0; j < ringCount - 1; j++) {
    for (let i = 0; i < radial; i++) {
      const a = j * radial + i, b = j * radial + (i + 1) % radial;
      const c = (j + 1) * radial + i, d = (j + 1) * radial + (i + 1) % radial;
      idx.push(a, b, c, b, d, c);
    }
  }
  if (o.cap !== false) {
    const first = rings[0], last = rings[ringCount - 1];
    const c0 = pos.length / 3; pos.push(first.x, first.y, first.z - (o.capBulge ?? 0) * first.rx); uv.push(0.5, 0);
    const c1 = pos.length / 3; pos.push(last.x, last.y, last.z + (o.capBulge ?? 0) * last.rx); uv.push(0.5, 1);
    const off = (ringCount - 1) * radial;
    for (let i = 0; i < radial; i++) {
      idx.push(c0, (i + 1) % radial, i);
      idx.push(c1, off + i, off + (i + 1) % radial);
    }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  g.setIndex(idx);
  g.computeVertexNormals();
  return g;
}

/** Tapered tube along a curve; radius(t) may be a number or function of t∈[0,1]. */
export function tubeAlong(curve, radius, segments = 32, radial = 10, cap = true) {
  const frames = curve.computeFrenetFrames(segments, false);
  const pos = [], uv = [], idx = [];
  const P = new THREE.Vector3();
  for (let j = 0; j <= segments; j++) {
    const t = j / segments;
    curve.getPointAt(t, P);
    const N = frames.normals[j], B = frames.binormals[j];
    const r = typeof radius === 'function' ? radius(t) : radius;
    for (let i = 0; i < radial; i++) {
      const a = (i / radial) * Math.PI * 2;
      const ca = Math.cos(a), sa = Math.sin(a);
      pos.push(P.x + r * (ca * N.x + sa * B.x), P.y + r * (ca * N.y + sa * B.y), P.z + r * (ca * N.z + sa * B.z));
      uv.push(i / radial, t);
    }
  }
  for (let j = 0; j < segments; j++) {
    for (let i = 0; i < radial; i++) {
      const a = j * radial + i, b = j * radial + (i + 1) % radial;
      const c = (j + 1) * radial + i, d = (j + 1) * radial + (i + 1) % radial;
      idx.push(a, b, c, b, d, c);
    }
  }
  if (cap) {
    const e0 = curve.getPointAt(0), e1 = curve.getPointAt(1);
    const c0 = pos.length / 3; pos.push(e0.x, e0.y, e0.z); uv.push(0.5, 0);
    const c1 = pos.length / 3; pos.push(e1.x, e1.y, e1.z); uv.push(0.5, 1);
    const off = segments * radial;
    for (let i = 0; i < radial; i++) {
      idx.push(c0, (i + 1) % radial, i);
      idx.push(c1, off + i, off + (i + 1) % radial);
    }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  g.setIndex(idx);
  g.computeVertexNormals();
  return g;
}

/* ── 3D value noise (deterministic) ── */
function h3(x, y, z) {
  let n = (x * 374761393 + y * 668265263 + z * 1274126177) | 0;
  n = (n ^ (n >>> 13)) * 1274126177 | 0;
  return ((n ^ (n >>> 16)) >>> 0) / 4294967295;
}
export function noise3(x, y, z) {
  const xi = Math.floor(x), yi = Math.floor(y), zi = Math.floor(z);
  const xf = x - xi, yf = y - yi, zf = z - zi;
  const u = xf * xf * (3 - 2 * xf), v = yf * yf * (3 - 2 * yf), w = zf * zf * (3 - 2 * zf);
  const l = (a, b, t) => a + (b - a) * t;
  return l(
    l(l(h3(xi, yi, zi), h3(xi + 1, yi, zi), u), l(h3(xi, yi + 1, zi), h3(xi + 1, yi + 1, zi), u), v),
    l(l(h3(xi, yi, zi + 1), h3(xi + 1, yi, zi + 1), u), l(h3(xi, yi + 1, zi + 1), h3(xi + 1, yi + 1, zi + 1), u), v), w);
}
export function fbm3(x, y, z, oct = 3) {
  let s = 0, a = 0.5, f = 1, norm = 0;
  for (let i = 0; i < oct; i++) { s += a * noise3(x * f, y * f, z * f); norm += a; a *= 0.5; f *= 2.07; }
  return s / norm;
}

/** Push vertices along their normals by fBm noise (in-place). */
export function displace(g, amp, freq, oct = 3, bias = 0.5) {
  const p = g.attributes.position, n = g.attributes.normal;
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i), y = p.getY(i), z = p.getZ(i);
    const d = (fbm3(x * freq + 11.3, y * freq + 5.1, z * freq + 2.7, oct) - bias) * amp;
    p.setXYZ(i, x + n.getX(i) * d, y + n.getY(i) * d, z + n.getZ(i) * d);
  }
  g.computeVertexNormals();
  return g;
}

/** Per-vertex colour: fn(x, y, z, nx, ny, nz) → [r, g, b] (linear). */
export function paint(g, fn) {
  const p = g.attributes.position, n = g.attributes.normal;
  const c = new Float32Array(p.count * 3);
  for (let i = 0; i < p.count; i++) {
    const rgb = fn(p.getX(i), p.getY(i), p.getZ(i), n.getX(i), n.getY(i), n.getZ(i));
    c[i * 3] = rgb[0]; c[i * 3 + 1] = rgb[1]; c[i * 3 + 2] = rgb[2];
  }
  g.setAttribute('color', new THREE.BufferAttribute(c, 3));
  return g;
}

/** Sleigh bell: lathe profile with a slot, mouth opening down (−Y). */
export function bellGeometry(r = 0.035) {
  const pts = [];
  const prof = [[0, 1.0], [0.35, 0.98], [0.62, 0.9], [0.86, 0.72], [0.98, 0.46], [1.0, 0.22], [0.92, 0.05], [0.7, 0.0]];
  for (const [x, y] of prof) pts.push(new THREE.Vector2(x * r, (y - 0.5) * 2 * r));
  const g = new THREE.LatheGeometry(pts, 14);
  g.computeVertexNormals();
  return g;
}

/** Shift a geometry so a given local point becomes the origin (pivot). */
export function pivot(g, x, y, z) { g.translate(-x, -y, -z); return g; }

export const srgb = (hex) => { const c = new THREE.Color(hex); return [c.r, c.g, c.b]; };
export const mix3 = (a, b, t) => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];
export const sstep = (a, b, x) => { const k = Math.min(1, Math.max(0, (x - a) / (b - a))); return k * k * (3 - 2 * k); };

/** Collapse a node's direct, childless, static mesh children into one mesh per
 * material (transforms baked). Cuts draw calls without touching animated parts. */
export function mergeStatic(parent, mergeGeometries) {
  const buckets = new Map();
  for (const c of [...parent.children]) {
    if (!c.isMesh || c.children.length || c.userData.keep) continue;
    const g = c.geometry;
    const sig = c.material.uuid + '|' + (g.index ? 'i' : 'n') + '|' + Object.keys(g.attributes).sort().join(',');
    if (!buckets.has(sig)) buckets.set(sig, []);
    buckets.get(sig).push(c);
  }
  const created = [];
  for (const list of buckets.values()) {
    if (list.length < 2) continue;
    const geos = list.map((m) => { m.updateMatrix(); return m.geometry.clone().applyMatrix4(m.matrix); });
    const merged = mergeGeometries(geos, false);
    geos.forEach((g) => g.dispose());
    if (!merged) continue;
    const mesh = new THREE.Mesh(merged, list[0].material);
    parent.add(mesh);
    for (const m of list) parent.remove(m);
    created.push(merged);
  }
  return created;
}
