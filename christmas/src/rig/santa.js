/* Procedural Santa, seated — velvet coat (sheen BRDF), fur trim, leather belt
 * with gold buckle, flowing beard, drooping hat with spring-driven tip,
 * articulated arms (shoulder → elbow → wrist) for rein-holding and waving.
 * Local frame: +Z forward, +Y up; origin on the seat at the pelvis.
 */
import * as THREE from '../../vendor/three/build/three.module.min.js';
import { loft, tubeAlong, displace, paint, srgb, mix3, sstep } from './geometry.js';

const up = (g) => { g.rotateX(-Math.PI / 2); return g; };      // loft +Z → +Y (ryT → back, ryB → front)
const down = (g) => { g.rotateX(Math.PI / 2); return g; };     // loft +Z → −Y (ryT → front)

export function createSanta(M, { lod = 'high' } = {}) {
  const R = lod === 'low' ? 16 : 26;
  const root = new THREE.Group();
  const geos = [];
  const add = (geo, mat, parent) => { geos.push(geo); const m = new THREE.Mesh(geo, mat); parent.add(m); return m; };

  const torso = new THREE.Group(); root.add(torso);

  // Coat body
  add(up(loft([
    { z: 0.0, rx: 0.26, ryT: 0.20, ryB: 0.25 },
    { z: 0.10, rx: 0.27, ryT: 0.19, ryB: 0.28 },
    { z: 0.22, rx: 0.28, ryT: 0.18, ryB: 0.31 },
    { z: 0.36, rx: 0.27, ryT: 0.17, ryB: 0.27 },
    { z: 0.48, rx: 0.27, ryT: 0.165, ryB: 0.21 },
    { z: 0.57, rx: 0.265, ryT: 0.15, ryB: 0.16, n: 2.4 },
    { z: 0.63, rx: 0.17, ryT: 0.11, ryB: 0.11 },
    { z: 0.68, rx: 0.07, ry: 0.07 }
  ], { radial: R + 4, sub: 5 })), M.velvet, torso);

  // Fur hem, front placket
  const hem = up(loft([
    { z: -0.02, rx: 0.285, ryT: 0.22, ryB: 0.28 }, { z: 0.03, rx: 0.30, ryT: 0.23, ryB: 0.30 }, { z: 0.08, rx: 0.288, ryT: 0.215, ryB: 0.29 }
  ], { radial: R + 6, sub: 3, cap: false }));
  displace(hem, 0.022, 22, 3);
  add(hem, M.whiteFur, torso);
  const plack = tubeAlong(new THREE.CatmullRomCurve3([
    [0, 0.06, 0.29], [0, 0.20, 0.315], [0, 0.36, 0.28], [0, 0.50, 0.205], [0, 0.60, 0.15]
  ].map((p) => new THREE.Vector3(...p))), 0.032, 30, 8);
  plack.scale(1.25, 1, 0.55);
  displace(plack, 0.012, 30, 2);
  add(plack, M.whiteFur, torso);

  // Belt + buckle
  const beltGeo = new THREE.TorusGeometry(1, 0.06, 6, 40); beltGeo.rotateX(Math.PI / 2);
  const belt = add(beltGeo, M.belt, torso); belt.scale.set(0.287, 0.55, 0.245); belt.position.set(0, 0.23, 0.065);
  const buckle = new THREE.Group(); buckle.position.set(0, 0.23, 0.318); torso.add(buckle);
  const frame = add(new THREE.TorusGeometry(0.045, 0.009, 6, 4), M.gold, buckle); frame.rotation.z = Math.PI / 4; frame.scale.set(1.15, 1, 1);

  // Seated legs: thighs forward, shins down, glossy boots.
  for (const s of [-1, 1]) {
    const thigh = add(loft([
      { z: -0.05, rx: 0.12, ry: 0.11 }, { z: 0.15, rx: 0.115, ry: 0.105 }, { z: 0.40, rx: 0.10, ry: 0.095 }, { z: 0.47, rx: 0.06, ry: 0.06 }
    ], { radial: R - 8, sub: 3 }), M.velvet, torso);
    thigh.position.set(0.13 * s, 0.09, 0.0);
    const shin = add(down(loft([
      { z: -0.05, rx: 0.095, ry: 0.09 }, { z: 0.15, rx: 0.08, ry: 0.075 }, { z: 0.27, rx: 0.075, ry: 0.07 }
    ], { radial: R - 10, sub: 3 })), M.velvet, torso);
    shin.position.set(0.13 * s, 0.09, 0.43);
    const boot = add(loft([
      { z: -0.08, rx: 0.08, ry: 0.10 }, { z: 0.02, rx: 0.08, ry: 0.09 }, { z: 0.12, rx: 0.065, ryT: 0.045, ryB: 0.05 }, { z: 0.17, rx: 0.04, ry: 0.035 }
    ], { radial: R - 10, sub: 3 }), M.boot, torso);
    boot.position.set(0.13 * s, -0.26, 0.48);
    const cuff = add(new THREE.TorusGeometry(0.085, 0.025, 6, 16), M.whiteFur, torso);
    cuff.rotation.x = Math.PI / 2; cuff.position.set(0.13 * s, -0.17, 0.44);
  }

  // Head
  const head = new THREE.Group(); head.position.set(0, 0.66, 0.03); head.scale.setScalar(1.16); torso.add(head);
  const headGeo = up(loft([
    { z: 0.0, rx: 0.07, ry: 0.07 }, { z: 0.05, rx: 0.095, ryT: 0.10, ryB: 0.098 }, { z: 0.13, rx: 0.108, ryT: 0.112, ryB: 0.112 },
    { z: 0.21, rx: 0.104, ryT: 0.108, ryB: 0.104 }, { z: 0.27, rx: 0.075, ry: 0.08 }, { z: 0.30, rx: 0.02, ry: 0.02 }
  ], { radial: R, sub: 4 }));
  paint(headGeo, (x, y, z) => {
    const base = srgb(0xe2ae92), rose = srgb(0xd9786a);
    return mix3(base, rose, sstep(0.05, 0.075, Math.abs(x)) * sstep(0.04, 0.09, z) * sstep(0.18, 0.11, y) * 0.6);
  });
  add(headGeo, M.skin, head);
  const noseGeo = new THREE.SphereGeometry(0.024, 12, 10);
  paint(noseGeo, () => srgb(0xd98a78));
  const nose = add(noseGeo, M.skin, head); nose.position.set(0, 0.125, 0.112); nose.scale.set(1, 0.9, 1.1);
  for (const s of [-1, 1]) {
    const eye = add(new THREE.SphereGeometry(0.0105, 10, 8), M.eye, head); eye.position.set(0.038 * s, 0.158, 0.098);
    const brow = add(tubeAlong(new THREE.CatmullRomCurve3([
      new THREE.Vector3(0.012 * s, 0.183, 0.108), new THREE.Vector3(0.04 * s, 0.19, 0.104), new THREE.Vector3(0.066 * s, 0.18, 0.088)
    ]), (t) => 0.012 * (1 - t * 0.4), 10, 6), M.beard, head);
    const mus = add(tubeAlong(new THREE.CatmullRomCurve3([
      new THREE.Vector3(0.004 * s, 0.108, 0.126), new THREE.Vector3(0.04 * s, 0.098, 0.118), new THREE.Vector3(0.08 * s, 0.098, 0.088), new THREE.Vector3(0.1 * s, 0.112, 0.07)
    ]), (t) => 0.022 * (1 - t * 0.7), 14, 8), M.beard, head);
    displace(mus.geometry, 0.006, 60, 2);
  }

  // Beard on its own pivot (secondary motion)
  const beardPivot = new THREE.Group(); beardPivot.position.set(0, 0.12, 0.03); head.add(beardPivot);
  const beardGeo = down(loft([
    { z: -0.03, y: 0.035, rx: 0.112, ryT: 0.085, ryB: 0.05 },
    { z: 0.05, y: 0.055, rx: 0.13, ryT: 0.095, ryB: 0.06 },
    { z: 0.15, y: 0.08, rx: 0.125, ryT: 0.08, ryB: 0.06 },
    { z: 0.25, y: 0.10, rx: 0.095, ryT: 0.06, ryB: 0.05 },
    { z: 0.33, y: 0.11, rx: 0.055, ryT: 0.04, ryB: 0.035 },
    { z: 0.38, y: 0.115, rx: 0.012, ry: 0.012 }
  ], { radial: R, sub: 4 }));
  // Strand-like displacement: stretched noise along the fall direction.
  {
    const p = beardGeo.attributes.position, n = beardGeo.attributes.normal;
    for (let i = 0; i < p.count; i++) {
      const x = p.getX(i), y = p.getY(i), z = p.getZ(i);
      const a = Math.atan2(z, x);
      const d = (Math.sin(a * 23 + y * 3) * 0.5 + Math.sin(a * 41 - y * 5) * 0.3) * 0.008 + (Math.random() - 0.5) * 0.004;
      p.setXYZ(i, x + n.getX(i) * d, y + n.getY(i) * d, z + n.getZ(i) * d);
    }
    beardGeo.computeVertexNormals();
  }
  add(beardGeo, M.beard, beardPivot);
  const hairGeo = up(loft([
    { z: 0.06, y: -0.03, rx: 0.118, ryT: 0.12, ryB: 0.06 }, { z: 0.14, y: -0.03, rx: 0.122, ryT: 0.125, ryB: 0.07 }, { z: 0.2, y: -0.02, rx: 0.115, ryT: 0.118, ryB: 0.06 }
  ], { radial: R, sub: 3, cap: false }));
  displace(hairGeo, 0.02, 30, 3);
  add(hairGeo, M.beard, head);

  // Hat: brim + drooping velvet cone on a spring pivot + pompom
  const brim = new THREE.TorusGeometry(0.112, 0.034, 8, 28); brim.rotateX(Math.PI / 2);
  displace(brim, 0.014, 34, 2);
  const brimM = add(brim, M.whiteFur, head); brimM.position.set(0, 0.215, -0.005); brimM.rotation.x = -0.12;
  const hatPivot = new THREE.Group(); hatPivot.position.set(0, 0.225, -0.01); hatPivot.rotation.x = -0.12; head.add(hatPivot);
  const hatCurve = new THREE.CatmullRomCurve3([
    new THREE.Vector3(0, 0, 0), new THREE.Vector3(0, 0.13, -0.025), new THREE.Vector3(0.02, 0.22, -0.1),
    new THREE.Vector3(0.05, 0.22, -0.2), new THREE.Vector3(0.07, 0.15, -0.27)
  ], false, 'centripetal');
  add(tubeAlong(hatCurve, (t) => 0.106 * Math.pow(1 - t, 0.85) + 0.012, 30, R - 6), M.velvet, hatPivot);
  const pom = new THREE.SphereGeometry(0.042, 14, 12); displace(pom, 0.018, 40, 2);
  const pomM = add(pom, M.whiteFur, hatPivot); pomM.position.copy(hatCurve.getPointAt(1));

  // Arms
  const arms = [];
  for (const s of [-1, 1]) {
    const shoulder = new THREE.Group(); shoulder.position.set(0.27 * s, 0.55, 0.0); torso.add(shoulder);
    add(down(loft([{ z: -0.05, rx: 0.085, ry: 0.085 }, { z: 0.12, rx: 0.075, ry: 0.078 }, { z: 0.29, rx: 0.066, ry: 0.068 }], { radial: R - 10, sub: 3 })), M.velvet, shoulder);
    const elbow = new THREE.Group(); elbow.position.set(0, -0.28, 0); shoulder.add(elbow);
    add(down(loft([{ z: -0.04, rx: 0.068, ry: 0.07 }, { z: 0.14, rx: 0.064, ry: 0.064 }, { z: 0.25, rx: 0.07, ry: 0.07 }], { radial: R - 10, sub: 3 })), M.velvet, elbow);
    const cuffG = new THREE.TorusGeometry(0.068, 0.026, 6, 16); cuffG.rotateX(Math.PI / 2); displace(cuffG, 0.01, 40, 2);
    const cuff = add(cuffG, M.whiteFur, elbow); cuff.position.y = -0.235;
    const wrist = new THREE.Group(); wrist.position.set(0, -0.27, 0); elbow.add(wrist);
    const mitt = add(down(loft([{ z: -0.02, rx: 0.045, ry: 0.035 }, { z: 0.05, rx: 0.052, ry: 0.04 }, { z: 0.11, rx: 0.04, ry: 0.032 }, { z: 0.13, rx: 0.01, ry: 0.01 }], { radial: 12, sub: 3 })), M.glove, wrist);
    const thumb = add(down(loft([{ z: 0, rx: 0.016, ry: 0.016 }, { z: 0.05, rx: 0.014, ry: 0.014 }, { z: 0.06, rx: 0.004, ry: 0.004 }], { radial: 8, sub: 2 })), M.glove, wrist);
    thumb.position.set(-0.035 * s, -0.02, 0.02); thumb.rotation.z = 0.6 * s;
    const hand = new THREE.Object3D(); hand.position.set(0, -0.08, 0.01); wrist.add(hand);
    arms.push({ s, shoulder, elbow, wrist, hand });
  }

  /* ── Animation ── */
  const st = {
    t: 0, wave: 0, waveT: -1, beardV: new THREE.Vector2(), beardA: new THREE.Vector2(),
    hatV: new THREE.Vector2(), hatA: new THREE.Vector2()
  };
  const WAVE_LEN = 2.9;

  let waveSide = 1;
  function wave(side = 1) { if (st.waveT < 0) { st.waveT = 0; waveSide = side >= 0 ? 1 : -1; } }
  const reinHand = new THREE.Object3D(); root.add(reinHand);
  const _hp = new THREE.Vector3();

  /** c: { t, bank, accelLocal: Vector3 (sleigh frame, m/s²), lean } */
  function update(dt, c) {
    st.t += dt;
    if (st.waveT >= 0) { st.waveT += dt; if (st.waveT > WAVE_LEN) st.waveT = -1; }
    const w = st.waveT < 0 ? 0 : sstep(0, 0.55, st.waveT) * sstep(WAVE_LEN, WAVE_LEN - 0.6, st.waveT);

    const breathe = Math.sin(st.t * 1.6) * 0.008;
    torso.position.y = breathe * 0.5;
    torso.rotation.z = -(c.bank || 0) * 0.28;               // lean into the turn
    torso.rotation.x = 0.06 - (c.accelLocal ? c.accelLocal.z * 0.006 : 0);
    head.rotation.y = Math.sin(st.t * 0.37) * 0.12 + w * 0.32 * waveSide;   // turns toward the viewer while waving
    head.rotation.x = Math.sin(st.t * 0.53) * 0.03 - w * 0.06;

    // Reins gathered in one hand; the arm facing the viewer waves.
    for (const A of arms) {
      const rest = { sx: -0.82, sz: 0.12 * A.s, ex: -0.75, wx: 0.25 };
      if (A.s !== waveSide) {
        A.shoulder.rotation.set(rest.sx + Math.sin(st.t * 1.9) * 0.02, 0, rest.sz);
        A.elbow.rotation.set(rest.ex, 0, 0);
        A.wrist.rotation.set(rest.wx, 0, 0);
      } else {
        const wv = Math.sin(st.waveT * 9.5) * 0.42 * w;
        A.shoulder.rotation.set(rest.sx * (1 - w) + -2.55 * w, 0.0, rest.sz * (1 - w) + 0.38 * w * A.s);
        A.elbow.rotation.set(rest.ex * (1 - w) + -0.55 * w, 0, wv);
        A.wrist.rotation.set(rest.wx * (1 - w) + -0.2 * w, wv * 0.5, 0);
      }
    }

    // Secondary motion: beard and hat tip are damped springs driven by frame acceleration.
    const ax = c.accelLocal ? c.accelLocal.x : 0, az = c.accelLocal ? c.accelLocal.z : 0, ay = c.accelLocal ? c.accelLocal.y : 0;
    spring(st.beardA, st.beardV, -az * 0.012 + 0.05 * Math.sin(st.t * 2.3), ax * 0.01, 60, 7, dt);
    beardPivot.rotation.x = st.beardA.x; beardPivot.rotation.z = st.beardA.y;
    spring(st.hatA, st.hatV, -az * 0.02 - ay * 0.01 + 0.06 * Math.sin(st.t * 3.1), ax * 0.02 + 0.04 * Math.sin(st.t * 2.2), 34, 4.5, dt);
    hatPivot.rotation.x = -0.12 + st.hatA.x; hatPivot.rotation.z = st.hatA.y;

    // Rein proxy follows the holding hand (eases across when the waving side changes).
    const holder = arms.find((A) => A.s !== waveSide) || arms[0];
    root.updateMatrixWorld(true);
    holder.hand.getWorldPosition(_hp);
    root.worldToLocal(_hp);
    reinHand.position.lerp(_hp, reinHand.userData.init ? Math.min(1, dt * 8) : 1);
    reinHand.userData.init = true;
  }

  return {
    group: root, wave, update,
    anchors: { leftHand: reinHand, rightHand: reinHand, hands: arms.map((a) => a.hand) },
    get waving() { return st.waveT >= 0; },
    dispose() { geos.forEach((g) => g.dispose()); }
  };
}

function spring(a, v, tx, ty, k, d, dt) {
  const h = Math.min(dt, 1 / 30);
  v.x += (-(a.x - tx) * k - v.x * d) * h; a.x += v.x * h;
  v.y += (-(a.y - ty) * k - v.y * d) * h; a.y += v.y * h;
}
