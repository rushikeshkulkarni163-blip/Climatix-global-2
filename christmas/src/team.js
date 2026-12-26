/* Santa's team — assembles the rig (procedural or licensed glTF assets) and
 * places every member on the flight spline each frame.
 *
 * The sleigh rides at arc length s; each reindeer pair rides further ahead on
 * the same spline, so the team snakes through turns like a real hitch. Each
 * member gets its own banking (from the spline's lateral acceleration, low-
 * pass filtered), its own gait frequency and a small independent wander, and
 * the reins/traces are simulated ropes strung between the moving anchors.
 */
import * as THREE from '../vendor/three/build/three.module.min.js';
import { createMaterials } from './rig/materials.js';
import { createReindeer, disposeReindeerCache } from './rig/reindeer.js';
import { createSleigh } from './rig/sleigh.js';
import { createSanta } from './rig/santa.js';
import { RopeSet } from './rig/rope.js';
import { mergeStatic } from './rig/geometry.js';
import { mergeGeometries } from '../vendor/three/examples/jsm/utils/BufferGeometryUtils.js';

const PAIR_GAP = 2.35;        // metres between reindeer pairs
const FIRST_GAP = 3.0;        // sleigh centre → wheel pair centre
const LATERAL = 0.62;         // half spacing within a pair
const BANK_GAIN = 0.022;      // lateral-accel → roll (cinematic, not literal)
const MAX_BANK = 0.62;

const _p = new THREE.Vector3(), _t = new THREE.Vector3(), _a = new THREE.Vector3();
const _x = new THREE.Vector3(), _y = new THREE.Vector3(), _up = new THREE.Vector3(0, 1, 0);
const _m = new THREE.Matrix4(), _q = new THREE.Quaternion(), _qr = new THREE.Quaternion();

export function createTeam({ scene, tier, models }) {
  const lod = tier === 'low' ? 'low' : 'high';
  const M = createMaterials({ tier });
  const root = new THREE.Group();
  root.visible = false;
  scene.add(root);

  /* ── Procedural rig ── */
  const sleigh = createSleigh(M, { lod });
  const santa = createSanta(M, { lod });
  sleigh.anchors.seatAnchor.add(santa.group);
  santa.group.scale.setScalar(1.1);          // Santa a touch larger in the sleigh: the hero of the shot
  const mergedGeos = [];
  // Static sub-assemblies → one draw call per material.
  const mergeTree = (root) => {
    const groups = [];
    root.traverse((o) => { if (o.isGroup || o === root) groups.push(o); });   // collect first: merging mutates children
    for (const g of groups) mergedGeos.push(...mergeStatic(g, mergeGeometries));
  };
  mergeTree(sleigh.group);
  const sleighNode = new THREE.Group();
  sleighNode.add(sleigh.group);
  root.add(sleighNode);

  const deer = [];
  for (let k = 0; k < 4; k++) {
    for (const side of [-1, 1]) {
      const r = createReindeer(M, { variant: (k + (side > 0 ? 1 : 0)) % 2, lod, seed: Math.random() });
      mergeTree(r.group);
      const node = new THREE.Group();
      node.add(r.group);
      const sc = 0.95 + Math.random() * 0.08;
      r.group.scale.setScalar(sc);
      root.add(node);
      deer.push({ rig: r, node, k, side, bank: 0, wander: Math.random() * 100, mixer: null });
    }
  }

  const ropeMat = new THREE.MeshStandardMaterial({ color: 0x2a1a10, roughness: 0.55, side: THREE.DoubleSide });
  const ropes = new RopeSet(ropeMat, { segments: tier === 'low' ? 8 : 12 });
  root.add(ropes.group);
  function stringRopes() {
    ropes.group.clear();
    ropes.ropes.length = 0;
    const col = (side) => deer.filter((d) => d.side === side).sort((a, b) => a.k - b.k);
    for (const side of [-1, 1]) {
      const c = col(side);
      ropes.add(side < 0 ? sleigh.anchors.traceL : sleigh.anchors.traceR, side < 0 ? c[0].rig.anchors.traceL : c[0].rig.anchors.traceR, { slack: 1.03, width: 0.022 });
      for (let i = 0; i < c.length - 1; i++) {
        const a = side < 0 ? c[i].rig.anchors.traceL : c[i].rig.anchors.traceR;
        const b = side < 0 ? c[i + 1].rig.anchors.traceBackL : c[i + 1].rig.anchors.traceBackR;
        ropes.add(a, b, { slack: 1.05, width: 0.02 });
      }
    }
    const wheelL = deer.find((d) => d.k === 0 && d.side < 0), wheelR = deer.find((d) => d.k === 0 && d.side > 0);
    ropes.add(santaAnchors().leftHand, wheelL.rig.anchors.bitL, { slack: 1.06, width: 0.012 });
    ropes.add(santaAnchors().leftHand, wheelR.rig.anchors.bitR, { slack: 1.06, width: 0.012 });
  }
  let santaAnchors = () => santa.anchors;
  stringRopes();

  /* ── Optional licensed glTF assets replace the procedural meshes ── */
  let waveAction = null, sleighMixer = null;
  if (models && (models.reindeer || models.santaSleigh)) {
    import('../vendor/three/examples/jsm/loaders/GLTFLoader.js').then(async ({ GLTFLoader }) => {
      const { clone } = await import('../vendor/three/examples/jsm/utils/SkeletonUtils.js');
      const loader = new GLTFLoader();
      const url = (u) => new URL(u, document.baseURI).href;
      const clipNames = models.clips || {};
      const find = (clips, name) => clips.find((c) => c.name.toLowerCase().includes((name || '').toLowerCase()));
      if (models.reindeer) {
        try {
          const g = await loader.loadAsync(url(models.reindeer));
          const box = new THREE.Box3().setFromObject(g.scene);
          const size = box.getSize(new THREE.Vector3());
          const s = 1.8 / Math.max(size.z, size.x, 1e-3);
          const gallop = find(g.animations, clipNames.gallop) || g.animations[0];
          for (const d of deer) {
            const inst = clone(g.scene);
            inst.scale.setScalar(s);
            inst.position.y = -(box.min.y + size.y * 0.55) * s;
            d.rig.group.visible = false;
            d.node.add(inst);
            if (gallop) {
              d.mixer = new THREE.AnimationMixer(inst);
              const act = d.mixer.clipAction(gallop);
              act.play(); act.time = Math.random() * gallop.duration; act.timeScale = 0.9 + Math.random() * 0.2;
            }
          }
        } catch (e) { console.warn('[cx-xmas] reindeer model failed, using built-in rig:', e.message); }
      }
      if (models.santaSleigh) {
        try {
          const g = await loader.loadAsync(url(models.santaSleigh));
          const box = new THREE.Box3().setFromObject(g.scene);
          const size = box.getSize(new THREE.Vector3());
          const s = 2.6 / Math.max(size.z, 1e-3);
          g.scene.scale.setScalar(s);
          g.scene.position.y = -box.min.y * s - 0.4;
          sleigh.group.visible = false;
          sleighNode.add(g.scene);
          if (g.animations.length) {
            sleighMixer = new THREE.AnimationMixer(g.scene);
            const idle = find(g.animations, clipNames.idle);
            if (idle) sleighMixer.clipAction(idle).play();
            const wv = find(g.animations, clipNames.wave);
            if (wv) { waveAction = sleighMixer.clipAction(wv); waveAction.setLoop(THREE.LoopOnce, 1); waveAction.clampWhenFinished = false; }
          }
          // Reins now leave from the front of the model's seat area.
          const hand = new THREE.Object3D(); hand.position.set(0, 0.55, 0.2); sleighNode.add(hand);
          santaAnchors = () => ({ leftHand: hand, rightHand: hand });
          stringRopes();
        } catch (e) { console.warn('[cx-xmas] sleigh model failed, using built-in rig:', e.message); }
      }
    }).catch((e) => console.warn('[cx-xmas] glTF loader unavailable:', e.message));
  }

  /* ── Per-frame placement ── */
  let scale = 1;
  const sleighState = { bank: 0, prevVel: new THREE.Vector3(), vel: new THREE.Vector3(), prevPos: new THREE.Vector3(), accelLocal: new THREE.Vector3(), init: false };

  function orient(node, director, s, lateral, bankState, dt, wander, t) {
    director.sample(s, _p, _t);
    // Bank from lateral acceleration projected onto the member's right axis.
    _x.crossVectors(_up, _t).normalize();                  // left-handed "right" for +Z forward
    director.lateralAccel(s, _a);
    const target = THREE.MathUtils.clamp(-_a.dot(_x) * BANK_GAIN, -MAX_BANK, MAX_BANK);
    bankState.bank += (target - bankState.bank) * Math.min(1, dt * 3.2);

    _y.crossVectors(_t, _x).normalize();
    _m.makeBasis(_x, _y, _t);
    _q.setFromRotationMatrix(_m);
    _qr.setFromAxisAngle(_t, bankState.bank);
    node.quaternion.copy(_qr.multiply(_q));

    // Lateral slot offset + small independent wander (turbulence feel).
    const wx = Math.sin(t * 0.9 + wander) * 0.06 + Math.sin(t * 2.3 + wander * 1.7) * 0.025;
    const wy = Math.sin(t * 1.1 + wander * 0.7) * 0.07 + Math.sin(t * 2.9 + wander) * 0.02;
    node.position.copy(_p)
      .addScaledVector(_x, (lateral + wx) * scale)
      .addScaledVector(_y, wy * scale);
    node.scale.setScalar(scale);
    return node;
  }

  /**
   * ctx: { dt, t, director, camera, turbulence: Vector3, auroraTint }
   * Returns the sleigh world position (for lighting / trail).
   */
  function update(ctx) {
    const { dt, t, director } = ctx;
    lastCamera = ctx.camera;
    if (!director.active) { root.visible = false; sleighState.init = false; return null; }
    root.visible = true;
    const s = director.s;

    orient(sleighNode, director, s, 0, sleighState, dt, 0, t);
    sleighNode.position.add(ctx.turbulence);

    // Sleigh-frame acceleration drives Santa's secondary motion.
    if (!sleighState.init) { sleighState.prevPos.copy(sleighNode.position); sleighState.prevVel.set(0, 0, 0); sleighState.init = true; }
    sleighState.vel.subVectors(sleighNode.position, sleighState.prevPos).divideScalar(Math.max(dt, 1e-3));
    const acc = _a.subVectors(sleighState.vel, sleighState.prevVel).divideScalar(Math.max(dt, 1e-3));
    sleighState.prevPos.copy(sleighNode.position); sleighState.prevVel.copy(sleighState.vel);
    sleighState.accelLocal.copy(acc).applyQuaternion(_q.copy(sleighNode.quaternion).invert()).multiplyScalar(0.05 / Math.max(scale, 0.3));
    sleighState.accelLocal.clampLength(0, 15);

    santa.update(dt, { t, bank: sleighState.bank, accelLocal: sleighState.accelLocal });
    sleigh.update(dt, t, 1);
    if (sleighMixer) sleighMixer.update(dt);

    const effort = director.effort ?? 1;
    director.leadAhead = (FIRST_GAP + PAIR_GAP * 3) * scale + 2;
    for (const d of deer) {
      const ahead = (FIRST_GAP + PAIR_GAP * d.k) * scale;
      // Turbulence reaches the leaders slightly earlier than the sleigh.
      orient(d.node, director, s + ahead, d.side * LATERAL, d, dt, d.wander, t + d.k * 0.08);
      d.node.position.addScaledVector(ctx.turbulence, 1.0 + d.k * 0.05);
      if (d.mixer) d.mixer.update(dt * (0.8 + 0.3 * effort));
      else d.rig.update(dt, { t, effort, bankLocal: d.bank });
    }
    root.updateMatrixWorld(true);
    ropes.update(dt, ctx.camera, 9.8 * scale);
    return sleighNode;
  }

  let lastCamera = null;
  function wave() {
    if (waveAction) { waveAction.reset().play(); return; }
    // Wave with the arm on the camera-facing side of the sleigh.
    let side = 1;
    if (lastCamera) {
      const xw = new THREE.Vector3(1, 0, 0).applyQuaternion(sleighNode.quaternion);
      const toCam = new THREE.Vector3().subVectors(lastCamera.position, sleighNode.position);
      side = Math.sign(xw.dot(toCam)) || 1;
    }
    santa.wave(side);
  }

  /* Emitters (world space) for the sparkle trail. */
  const emitters = {
    runners: [sleigh.anchors.runnerL, sleigh.anchors.runnerR],
    lantern: sleigh.anchors.lantern,
    hooves: deer.filter((d) => d.k === 3).flatMap((d) => d.rig.legs.map((l) => l.hoofTip)).slice(0, 4)
  };

  return {
    root, update, wave, emitters,
    get velocity() { return sleighState.vel; },
    setScale(v) { scale = v; },
    dispose() {
      scene.remove(root);
      sleigh.dispose(); santa.dispose(); ropes.dispose(); ropeMat.dispose();
      disposeReindeerCache(); M.dispose();
      mergedGeos.forEach((g) => g.dispose());
      root.traverse((o) => { if (o.isMesh && o.geometry && !o.geometry.disposed) o.geometry.dispose(); });
    }
  };
}
