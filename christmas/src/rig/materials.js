/* PBR material library for the rig. Micro-detail is generated procedurally
 * (no texture downloads): strand-direction fur normals, velvet pile, leather
 * grain. Sheen lobes give fur and velvet their characteristic soft rim. */
import * as THREE from '../../vendor/three/build/three.module.min.js';

function heightToNormal(h, size, strength) {
  const data = new Uint8Array(size * size * 4);
  const at = (x, y) => h[((y + size) % size) * size + ((x + size) % size)];
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const dx = (at(x + 1, y) - at(x - 1, y)) * strength;
      const dy = (at(x, y + 1) - at(x, y - 1)) * strength;
      const len = Math.hypot(dx, dy, 1);
      const i = (y * size + x) * 4;
      data[i] = ((-dx / len) * 0.5 + 0.5) * 255;
      data[i + 1] = ((-dy / len) * 0.5 + 0.5) * 255;
      data[i + 2] = ((1 / len) * 0.5 + 0.5) * 255;
      data[i + 3] = 255;
    }
  }
  const t = new THREE.DataTexture(data, size, size, THREE.RGBAFormat);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.generateMipmaps = true;
  t.minFilter = THREE.LinearMipmapLinearFilter;
  t.magFilter = THREE.LinearFilter;
  t.needsUpdate = true;
  return t;
}

/* Fur: thousands of short strokes aligned with V (hair flow), random length/brightness. */
function furNormal(size = 256, strands = 9000, seed = 1) {
  const h = new Float32Array(size * size);
  let s = seed;
  const rnd = () => (s = (s * 16807) % 2147483647) / 2147483647;
  for (let n = 0; n < strands; n++) {
    let x = rnd() * size, y = rnd() * size;
    const len = 6 + rnd() * 14, ang = (rnd() - 0.5) * 0.5, v = 0.4 + rnd() * 0.6;
    for (let k = 0; k < len; k++) {
      const xi = Math.floor(x + Math.sin(ang) * k + size) % size;
      const yi = Math.floor(y + Math.cos(ang) * k + size) % size;
      const w = v * (1 - k / len);
      h[yi * size + xi] = Math.max(h[yi * size + xi], w);
    }
  }
  return heightToNormal(h, size, 1.6);
}

/* Velvet / leather: isotropic fine grain via summed noise blobs. */
function grainNormal(size = 128, blobs = 2600, strength = 0.9, seed = 7) {
  const h = new Float32Array(size * size);
  let s = seed;
  const rnd = () => (s = (s * 16807) % 2147483647) / 2147483647;
  for (let n = 0; n < blobs; n++) {
    const cx = rnd() * size, cy = rnd() * size, r = 1 + rnd() * 2.5, a = rnd();
    for (let y = -4; y <= 4; y++) for (let x = -4; x <= 4; x++) {
      const d = (x * x + y * y) / (r * r);
      if (d > 1) continue;
      const xi = (Math.floor(cx) + x + size) % size, yi = (Math.floor(cy) + y + size) % size;
      h[yi * size + xi] += a * (1 - d);
    }
  }
  return heightToNormal(h, size, strength);
}

export function createMaterials({ tier }) {
  const furN = furNormal(tier === 'low' ? 128 : 256, tier === 'low' ? 3000 : 9000);
  const furN2 = furN.clone(); furN2.needsUpdate = true; furN2.repeat.set(3, 6);
  furN.repeat.set(6, 10);
  const grainN = grainNormal();
  grainN.repeat.set(8, 8);

  const M = {
    /* Reindeer coat: vertex colour carries the pattern (dark back, pale belly,
       cream neck mane); sheen gives the backlit fur halo. */
    reindeerFur: new THREE.MeshPhysicalMaterial({
      color: 0xffffff, vertexColors: true, roughness: 0.86, metalness: 0,
      sheen: 0.55, sheenColor: new THREE.Color(0x9c7a55), sheenRoughness: 0.5,
      normalMap: furN, normalScale: new THREE.Vector2(0.55, 0.55)
    }),
    hoof: new THREE.MeshPhysicalMaterial({ color: 0x14100d, roughness: 0.32, clearcoat: 0.6, clearcoatRoughness: 0.3 }),
    antler: new THREE.MeshPhysicalMaterial({
      color: 0xb69a78, roughness: 0.62, sheen: 0.3, sheenColor: new THREE.Color(0xe8d8c0),
      normalMap: grainN, normalScale: new THREE.Vector2(0.6, 0.6)
    }),
    eye: new THREE.MeshPhysicalMaterial({ color: 0x050302, roughness: 0.05, clearcoat: 1, clearcoatRoughness: 0.02 }),
    nose: new THREE.MeshPhysicalMaterial({ color: 0x1a1210, roughness: 0.38, clearcoat: 0.5, clearcoatRoughness: 0.25 }),

    leather: new THREE.MeshPhysicalMaterial({
      color: 0x2a170e, roughness: 0.48, clearcoat: 0.35, clearcoatRoughness: 0.4,
      normalMap: grainN, normalScale: new THREE.Vector2(0.35, 0.35)
    }),
    gold: new THREE.MeshPhysicalMaterial({ color: 0xd2a856, metalness: 1, roughness: 0.22 }),
    brushedGold: new THREE.MeshPhysicalMaterial({ color: 0xc19a4e, metalness: 1, roughness: 0.34 }),

    /* Santa */
    velvet: new THREE.MeshPhysicalMaterial({
      color: 0x7a0b14, roughness: 0.62, sheen: 1, sheenColor: new THREE.Color(0xff5a5a), sheenRoughness: 0.32,
      normalMap: grainN, normalScale: new THREE.Vector2(0.25, 0.25)
    }),
    whiteFur: new THREE.MeshPhysicalMaterial({
      color: 0xf2eee7, roughness: 0.95, sheen: 1, sheenColor: new THREE.Color(0xffffff), sheenRoughness: 0.6,
      normalMap: furN2, normalScale: new THREE.Vector2(0.8, 0.8)
    }),
    beard: new THREE.MeshPhysicalMaterial({
      color: 0xefebe4, roughness: 0.9, sheen: 1, sheenColor: new THREE.Color(0xffffff), sheenRoughness: 0.5,
      normalMap: furN, normalScale: new THREE.Vector2(0.9, 0.9)
    }),
    skin: new THREE.MeshPhysicalMaterial({
      color: 0xffffff, vertexColors: true, roughness: 0.55, sheen: 0.35, sheenColor: new THREE.Color(0xffc0a8), sheenRoughness: 0.5
    }),
    boot: new THREE.MeshPhysicalMaterial({ color: 0x0b0b0c, roughness: 0.25, clearcoat: 0.9, clearcoatRoughness: 0.12 }),
    belt: new THREE.MeshPhysicalMaterial({ color: 0x0d0c0b, roughness: 0.3, clearcoat: 0.7, clearcoatRoughness: 0.2 }),
    glove: new THREE.MeshPhysicalMaterial({
      color: 0x1d130d, roughness: 0.5, clearcoat: 0.3, normalMap: grainN, normalScale: new THREE.Vector2(0.3, 0.3)
    }),

    /* Sleigh: deep burgundy lacquer with a hard clear coat over gold leaf trim. */
    lacquer: new THREE.MeshPhysicalMaterial({
      color: 0x4a0a16, roughness: 0.38, metalness: 0.05, clearcoat: 1, clearcoatRoughness: 0.06
    }),
    upholstery: new THREE.MeshPhysicalMaterial({
      color: 0x2c0a10, roughness: 0.7, sheen: 1, sheenColor: new THREE.Color(0x9e3040), sheenRoughness: 0.4,
      normalMap: grainN, normalScale: new THREE.Vector2(0.4, 0.4)
    }),
    sack: new THREE.MeshPhysicalMaterial({
      color: 0x5a3b26, roughness: 0.85, sheen: 0.6, sheenColor: new THREE.Color(0xb48a5e),
      normalMap: grainN, normalScale: new THREE.Vector2(0.8, 0.8)
    }),
    lanternGlass: new THREE.MeshPhysicalMaterial({
      color: 0x1a0f05, emissive: new THREE.Color(0xffb35c), emissiveIntensity: 3.2, roughness: 0.2
    })
  };

  /* Gift wrap: restrained palette — ivory, gold, midnight, burgundy, forest. */
  M.wraps = [0xe9e1cf, 0x1b2540, 0x5c1020, 0x1f3a2c, 0xcaa25a].map((c, i) =>
    new THREE.MeshPhysicalMaterial({
      color: c, roughness: i === 4 ? 0.3 : 0.45, metalness: i === 4 ? 0.6 : 0,
      clearcoat: 0.6, clearcoatRoughness: 0.25, sheen: 0.2
    }));
  M.ribbons = [0xc9a24a, 0xd8cdb4, 0x8c1c2c].map((c) =>
    new THREE.MeshPhysicalMaterial({ color: c, roughness: 0.25, metalness: c === 0xc9a24a ? 0.8 : 0.1, sheen: 0.8, sheenColor: new THREE.Color(0xffffff) }));

  M.dispose = () => {
    for (const k of Object.keys(M)) {
      const v = M[k];
      if (Array.isArray(v)) v.forEach((m) => m.dispose());
      else if (v && v.isMaterial) v.dispose();
    }
    furN.dispose(); furN2.dispose(); grainN.dispose();
  };
  return M;
}
