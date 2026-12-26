/* Reins and traces — verlet ropes rendered as camera-facing ribbons.
 * Each frame the rope is first carried with its anchors (so fast flight
 * never stretches it), then integrated with gravity + drag and relaxed
 * against distance constraints. Residual motion therefore comes only from
 * relative anchor motion and acceleration: lines sag, swing on banking and
 * snap taut as the team surges.
 */
import * as THREE from '../../vendor/three/build/three.module.min.js';

export class RopeSet {
  constructor(material, { segments = 12 } = {}) {
    this.segments = segments;
    this.ropes = [];
    this.material = material;
    this.group = new THREE.Group();
    this._a = new THREE.Vector3(); this._b = new THREE.Vector3();
    this._t = new THREE.Vector3(); this._side = new THREE.Vector3(); this._view = new THREE.Vector3();
  }

  /** a, b: Object3D anchors; slack: extra length ratio; width in metres. */
  add(a, b, { slack = 1.04, width = 0.018 } = {}) {
    const n = this.segments + 1;
    const pts = Array.from({ length: n }, () => new THREE.Vector3());
    const prev = Array.from({ length: n }, () => new THREE.Vector3());
    const geo = new THREE.BufferGeometry();
    const pos = new Float32Array(n * 2 * 3);
    const idx = [];
    for (let i = 0; i < n - 1; i++) { const k = i * 2; idx.push(k, k + 1, k + 2, k + 1, k + 3, k + 2); }
    geo.setAttribute('position', new THREE.BufferAttribute(pos, 3).setUsage(THREE.DynamicDrawUsage));
    geo.setIndex(idx);
    const mesh = new THREE.Mesh(geo, this.material);
    mesh.frustumCulled = false;
    this.group.add(mesh);
    const rope = { a, b, pts, prev, slack, width, geo, mesh, init: false, lastA: new THREE.Vector3(), lastB: new THREE.Vector3() };
    this.ropes.push(rope);
    return rope;
  }

  update(dt, camera, gravity = 9.8) {
    const h = Math.min(dt, 1 / 30);
    const { _a: A, _b: B } = this;
    for (const r of this.ropes) {
      r.a.getWorldPosition(A); r.b.getWorldPosition(B);
      const n = r.pts.length;
      if (!r.init) {
        for (let i = 0; i < n; i++) { r.pts[i].lerpVectors(A, B, i / (n - 1)); r.prev[i].copy(r.pts[i]); }
        r.lastA.copy(A); r.lastB.copy(B); r.init = true;
      }
      // Carry with anchors (interpolated rigid follow), preserving relative velocity.
      for (let i = 0; i < n; i++) {
        const t = i / (n - 1);
        const dx = (A.x - r.lastA.x) * (1 - t) + (B.x - r.lastB.x) * t;
        const dy = (A.y - r.lastA.y) * (1 - t) + (B.y - r.lastB.y) * t;
        const dz = (A.z - r.lastA.z) * (1 - t) + (B.z - r.lastB.z) * t;
        r.pts[i].x += dx; r.pts[i].y += dy; r.pts[i].z += dz;
        r.prev[i].x += dx; r.prev[i].y += dy; r.prev[i].z += dz;
      }
      r.lastA.copy(A); r.lastB.copy(B);

      // Verlet with drag
      for (let i = 1; i < n - 1; i++) {
        const p = r.pts[i], q = r.prev[i];
        const vx = (p.x - q.x) * 0.94, vy = (p.y - q.y) * 0.94, vz = (p.z - q.z) * 0.94;
        q.copy(p);
        p.x += vx; p.y += vy - gravity * h * h; p.z += vz;
      }
      r.pts[0].copy(A); r.pts[n - 1].copy(B);
      const seg = (A.distanceTo(B) * r.slack) / (n - 1);
      for (let it = 0; it < 4; it++) {
        for (let i = 0; i < n - 1; i++) {
          const p = r.pts[i], q = r.pts[i + 1];
          const dx = q.x - p.x, dy = q.y - p.y, dz = q.z - p.z;
          const d = Math.hypot(dx, dy, dz) || 1e-6;
          const diff = (d - seg) / d * 0.5;
          const pinP = i === 0, pinQ = i + 1 === n - 1;
          const wp = pinP ? 0 : pinQ ? 1 : 0.5, wq = pinQ ? 0 : pinP ? 1 : 0.5;
          p.x += dx * diff * 2 * wp; p.y += dy * diff * 2 * wp; p.z += dz * diff * 2 * wp;
          q.x -= dx * diff * 2 * wq; q.y -= dy * diff * 2 * wq; q.z -= dz * diff * 2 * wq;
        }
      }

      // Ribbon facing the camera
      const pos = r.geo.attributes.position.array;
      for (let i = 0; i < n; i++) {
        const p = r.pts[i];
        const p0 = r.pts[Math.max(0, i - 1)], p1 = r.pts[Math.min(n - 1, i + 1)];
        this._t.subVectors(p1, p0).normalize();
        this._view.subVectors(camera.position, p).normalize();
        this._side.crossVectors(this._t, this._view).normalize().multiplyScalar(r.width * 0.5);
        const k = i * 6;
        pos[k] = p.x - this._side.x; pos[k + 1] = p.y - this._side.y; pos[k + 2] = p.z - this._side.z;
        pos[k + 3] = p.x + this._side.x; pos[k + 4] = p.y + this._side.y; pos[k + 5] = p.z + this._side.z;
      }
      r.geo.attributes.position.needsUpdate = true;
    }
  }

  dispose() { for (const r of this.ropes) r.geo.dispose(); }
}
