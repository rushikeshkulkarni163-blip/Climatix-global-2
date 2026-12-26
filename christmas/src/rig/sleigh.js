/* Procedural sleigh — swan-scroll side panels in burgundy clear-coat lacquer,
 * gold-leaf trim, curled runners, quilted seat, cargo of wrapped gifts and a
 * sack, front lantern with warm practical light.
 * Local frame: +Z forward, +Y up; origin at floor centre (metres).
 */
import * as THREE from '../../vendor/three/build/three.module.min.js';
import { loft, tubeAlong, displace } from './geometry.js';

function sideShape() {
  const s = new THREE.Shape();
  s.moveTo(-1.08, 0.0);
  s.lineTo(-1.14, 0.52);
  s.bezierCurveTo(-1.12, 0.66, -0.98, 0.70, -0.86, 0.72);       // low cargo rail
  s.bezierCurveTo(-0.72, 0.74, -0.66, 0.90, -0.58, 1.02);       // rising to seat-back wing
  s.bezierCurveTo(-0.52, 1.10, -0.40, 1.08, -0.38, 0.98);
  s.bezierCurveTo(-0.36, 0.84, -0.30, 0.66, -0.18, 0.62);       // armrest
  s.bezierCurveTo(0.10, 0.56, 0.38, 0.44, 0.58, 0.46);          // waist dip
  s.bezierCurveTo(0.82, 0.48, 0.98, 0.70, 1.06, 0.92);          // front swan neck
  s.bezierCurveTo(1.12, 1.08, 1.04, 1.20, 0.92, 1.16);
  s.bezierCurveTo(0.84, 1.12, 0.86, 1.02, 0.94, 1.02);          // scroll curl
  s.bezierCurveTo(0.98, 0.80, 0.98, 0.40, 0.92, 0.18);
  s.bezierCurveTo(0.88, 0.06, 0.80, 0.0, 0.70, 0.0);
  s.lineTo(-1.08, 0.0);
  return s;
}

const TOP_EDGE = [
  [-1.14, 0.52], [-1.0, 0.70], [-0.80, 0.73], [-0.66, 0.88], [-0.56, 1.05], [-0.42, 1.06], [-0.36, 0.86],
  [-0.22, 0.63], [0.10, 0.56], [0.38, 0.46], [0.60, 0.46], [0.86, 0.56], [1.02, 0.80], [1.08, 1.02], [1.0, 1.17], [0.88, 1.10], [0.93, 1.02]
];

export function createSleigh(M, { lod = 'high' } = {}) {
  const root = new THREE.Group();
  const geos = [];
  const add = (geo, mat, parent = root) => { geos.push(geo); const m = new THREE.Mesh(geo, mat); parent.add(m); return m; };
  const W = 0.62;

  // Side panels
  const side = new THREE.ExtrudeGeometry(sideShape(), {
    depth: 0.05, bevelEnabled: true, bevelThickness: 0.014, bevelSize: 0.014, bevelSegments: lod === 'low' ? 1 : 3,
    curveSegments: lod === 'low' ? 10 : 22
  });
  side.rotateY(-Math.PI / 2);
  side.computeVertexNormals();
  for (const s of [-1, 1]) {
    const m = add(side, M.lacquer);
    m.position.x = s > 0 ? W + 0.05 : -W;
  }

  // Gold-leaf trim along the top edge, both sides, plus a lower moulding line.
  const trimCurve = (x) => new THREE.CatmullRomCurve3(TOP_EDGE.map(([z, y]) => new THREE.Vector3(x, y + 0.006, z)), false, 'centripetal');
  for (const s of [-1, 1]) {
    add(tubeAlong(trimCurve(s * (W + 0.03)), 0.016, lod === 'low' ? 60 : 140, 8), M.gold);
    const mould = new THREE.CatmullRomCurve3([[-1.05, 0.12], [-0.2, 0.1], [0.6, 0.1], [0.86, 0.16]].map(([z, y]) => new THREE.Vector3(s * (W + 0.065), y, z)));
    add(tubeAlong(mould, 0.009, 40, 6), M.brushedGold);
  }

  // Floor, front dash, seat back, rear wall
  const floor = add(new THREE.BoxGeometry(2 * W, 0.05, 1.95), M.lacquer); floor.position.set(0, 0.02, -0.12);
  const dash = add(new THREE.BoxGeometry(2 * W, 0.34, 0.05), M.lacquer); dash.position.set(0, 0.19, 0.9); dash.rotation.x = -0.28;
  const back = add(new THREE.BoxGeometry(2 * W, 0.80, 0.06), M.lacquer); back.position.set(0, 0.41, -0.46); back.rotation.x = -0.1;
  const rear = add(new THREE.BoxGeometry(2 * W, 0.56, 0.05), M.lacquer); rear.position.set(0, 0.28, -1.1);
  add(tubeAlong(new THREE.LineCurve3(new THREE.Vector3(-W, 0.355, 0.95), new THREE.Vector3(W, 0.355, 0.95)), 0.012, 4, 8), M.gold);

  // Quilted seat + backrest (lofted cushions with a slight tuft displacement)
  const cushion = loft([
    { z: -0.30, rx: W - 0.03, ry: 0.01, n: 5 }, { z: -0.26, rx: W - 0.02, ry: 0.07, n: 5 },
    { z: 0.15, rx: W - 0.02, ry: 0.075, n: 5 }, { z: 0.2, rx: W - 0.03, ry: 0.01, n: 5 }
  ], { radial: 28, sub: 3 });
  displace(cushion, 0.012, 14, 2);
  const seat = add(cushion, M.upholstery); seat.position.set(0, 0.26, -0.14);
  const backrest = add(cushion.clone(), M.upholstery); geos.push(backrest.geometry);
  backrest.position.set(0, 0.56, -0.41); backrest.rotation.x = -Math.PI / 2 + 0.1; backrest.scale.set(1, 1, 1.05);
  const seatBase = add(new THREE.BoxGeometry(2 * W - 0.04, 0.22, 0.52), M.lacquer); seatBase.position.set(0, 0.13, -0.18);

  // Runners: long skid curling up into a front spiral, slight lift at the tail.
  const runnerPts = [[-1.32, -0.28], [-1.22, -0.37], [-0.9, -0.40], [0.4, -0.40], [0.95, -0.37], [1.3, -0.24], [1.5, 0.04], [1.5, 0.34], [1.36, 0.48], [1.22, 0.42], [1.2, 0.3], [1.28, 0.24]];
  for (const s of [-1, 1]) {
    const x = s * (W - 0.04);
    const c = new THREE.CatmullRomCurve3(runnerPts.map(([z, y]) => new THREE.Vector3(x, y, z)), false, 'centripetal');
    add(tubeAlong(c, (t) => 0.026 - t * 0.008, lod === 'low' ? 60 : 120, 9), M.gold);
    for (const z of [-0.85, -0.1, 0.62]) {
      const strut = new THREE.CatmullRomCurve3([new THREE.Vector3(x, -0.39, z), new THREE.Vector3(x * 1.02, -0.2, z + 0.04), new THREE.Vector3(x * 1.04, 0.02, z)]);
      add(tubeAlong(strut, 0.013, 10, 6), M.brushedGold);
    }
  }
  for (const z of [-0.85, 0.62]) {
    add(tubeAlong(new THREE.LineCurve3(new THREE.Vector3(-(W - 0.04), -0.3, z), new THREE.Vector3(W - 0.04, -0.3, z)), 0.01, 4, 6), M.brushedGold);
  }

  // Cargo: wrapped gifts with ribbon crosses and bows, and a sack.
  const cargo = new THREE.Group(); root.add(cargo);
  const deck = add(new THREE.BoxGeometry(2 * W, 0.26, 0.62), M.lacquer, cargo); deck.position.set(0, 0.17, -0.8);
  const gifts = [
    [0.30, 0.24, 0.28, -0.34, -0.80, 0.10], [0.24, 0.30, 0.24, 0.02, -0.86, -0.12], [0.34, 0.20, 0.26, 0.30, -0.78, 0.05],
    [0.20, 0.18, 0.20, -0.12, -0.70, 0.3], [0.22, 0.22, 0.22, 0.20, -0.96, 0.2], [0.18, 0.26, 0.18, -0.36, -1.0, -0.15]
  ];
  const box = new THREE.BoxGeometry(1, 1, 1); geos.push(box);
  const bowGeo = new THREE.TorusGeometry(0.035, 0.009, 6, 14); geos.push(bowGeo);
  const stackY = {};
  gifts.forEach(([w, h, d, x, z, rot], i) => {
    const key = Math.round(x * 4) + ':' + Math.round(z * 4);
    const y0 = (stackY[key] || 0.3);
    stackY[key] = y0 + h * 0.92;
    const g = new THREE.Group(); g.position.set(x, y0 + h / 2, z); g.rotation.y = rot; cargo.add(g);
    const b = new THREE.Mesh(box, M.wraps[i % M.wraps.length]); b.scale.set(w, h, d); g.add(b);
    const rib = M.ribbons[i % M.ribbons.length];
    const r1 = new THREE.Mesh(box, rib); r1.scale.set(w + 0.004, h + 0.004, 0.03); g.add(r1);
    const r2 = new THREE.Mesh(box, rib); r2.scale.set(0.03, h + 0.004, d + 0.004); g.add(r2);
    for (const s of [-1, 1]) {
      const bow = new THREE.Mesh(bowGeo, rib); bow.position.set(s * 0.03, h / 2 + 0.025, 0); bow.rotation.set(0, Math.PI / 2, s * 0.6); g.add(bow);
    }
  });
  const sackGeo = loft([
    { z: -0.30, rx: 0.02, ry: 0.02 }, { z: -0.24, rx: 0.24, ry: 0.22 }, { z: -0.02, rx: 0.30, ry: 0.28 },
    { z: 0.20, rx: 0.22, ry: 0.22 }, { z: 0.32, rx: 0.07, ry: 0.07 }, { z: 0.36, rx: 0.06, ry: 0.06 }, { z: 0.44, rx: 0.11, ry: 0.10 }, { z: 0.47, rx: 0.02, ry: 0.02 }
  ], { radial: 22, sub: 4 });
  displace(sackGeo, 0.05, 6, 3);
  sackGeo.rotateX(-Math.PI / 2 + 0.35);
  const sack = add(sackGeo, M.sack, cargo); sack.position.set(-0.12, 0.52, -0.66);
  const tie = add(new THREE.TorusGeometry(0.065, 0.012, 6, 16), M.brushedGold, cargo); tie.position.set(-0.12, 0.84, -0.54); tie.rotation.x = Math.PI / 2 - 0.35;

  // Lantern on a short gold post at the front centre.
  const lantern = new THREE.Group(); lantern.position.set(0, 0.38, 0.97); root.add(lantern);
  add(tubeAlong(new THREE.LineCurve3(new THREE.Vector3(0, 0, 0), new THREE.Vector3(0, 0.2, 0.02)), 0.012, 4, 6), M.gold, lantern);
  const glass = add(new THREE.CylinderGeometry(0.045, 0.045, 0.1, 12), M.lanternGlass, lantern); glass.position.y = 0.26;
  const capTop = add(new THREE.ConeGeometry(0.065, 0.06, 12), M.gold, lantern); capTop.position.y = 0.34;
  const capBot = add(new THREE.CylinderGeometry(0.055, 0.04, 0.025, 12), M.gold, lantern); capBot.position.y = 0.2;
  for (let i = 0; i < 4; i++) {
    const a = (i / 4) * Math.PI * 2 + Math.PI / 4;
    const bar = add(new THREE.CylinderGeometry(0.005, 0.005, 0.11, 4), M.gold, lantern); bar.position.set(Math.cos(a) * 0.05, 0.26, Math.sin(a) * 0.05);
  }
  const light = new THREE.PointLight(0xffb062, 3.0, 7, 1.6);
  light.position.set(0, 0.26, 0.02); lantern.add(light);

  // Soft additive glow around the lantern (camera-facing).
  const glowTex = radialTexture();
  const glow = new THREE.Sprite(new THREE.SpriteMaterial({
    map: glowTex, color: 0xffb46a, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, opacity: 0.55
  }));
  glow.scale.set(0.9, 0.9, 1); glow.position.y = 0.26; lantern.add(glow);
  const wash = new THREE.Sprite(new THREE.SpriteMaterial({
    map: glowTex, color: 0xffa04a, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, opacity: 0.16
  }));
  wash.scale.set(3.6, 2.6, 1); wash.position.set(0, -0.1, -0.5); root.add(wash);

  // Attachment points
  const traceL = new THREE.Object3D(); traceL.position.set(-W + 0.05, 0.1, 1.0); root.add(traceL);
  const traceR = new THREE.Object3D(); traceR.position.set(W - 0.05, 0.1, 1.0); root.add(traceR);
  const seatAnchor = new THREE.Object3D(); seatAnchor.position.set(0, 0.33, -0.18); root.add(seatAnchor);
  const runnerL = new THREE.Object3D(); runnerL.position.set(-(W - 0.04), -0.4, -1.2); root.add(runnerL);
  const runnerR = new THREE.Object3D(); runnerR.position.set(W - 0.04, -0.4, -1.2); root.add(runnerR);

  function update(dt, t, light01 = 1) {
    const f = 0.92 + 0.05 * Math.sin(t * 13.1) + 0.03 * Math.sin(t * 29.7 + 1.3);
    light.intensity = 3.0 * f * light01;
    glow.material.opacity = 0.5 * f * light01;
    wash.material.opacity = 0.14 * f * light01;
    M.lanternGlass.emissiveIntensity = 3.2 * f;
  }

  return {
    group: root,
    anchors: { traceL, traceR, seatAnchor, runnerL, runnerR, lantern },
    update,
    dispose() { geos.forEach((g) => g.dispose()); glowTex.dispose(); glow.material.dispose(); wash.material.dispose(); }
  };
}

function radialTexture() {
  const c = document.createElement('canvas'); c.width = c.height = 128;
  const x = c.getContext('2d');
  const g = x.createRadialGradient(64, 64, 0, 64, 64, 64);
  g.addColorStop(0, 'rgba(255,255,255,1)');
  g.addColorStop(0.18, 'rgba(255,255,255,0.55)');
  g.addColorStop(0.45, 'rgba(255,255,255,0.14)');
  g.addColorStop(1, 'rgba(255,255,255,0)');
  x.fillStyle = g; x.fillRect(0, 0, 128, 128);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}
