/* Sleigh trail — ice crystals + golden dust, world-space GPU particles.
 * Ring buffer: the CPU writes only newly emitted particles (birth position,
 * inherited velocity, birth time); the vertex shader integrates drag, a
 * light gravity and curl-like swirl, and fades each particle by age.
 */
import * as THREE from '../vendor/three/build/three.module.min.js';

const vert = /* glsl */`
  in vec3 aVel;
  in vec4 aInfo;            // x: birth time, y: life, z: kind (0 ice, 1 gold), w: size
  uniform float uTime;
  uniform float uPxPerUnit;
  uniform float uDpr;
  out float vA;
  out float vKind;
  out float vTw;
  void main() {
    float age = uTime - aInfo.x;
    float life = aInfo.y;
    float k = clamp(age / life, 0.0, 1.0);
    // Exponential drag on inherited velocity, then settle slowly.
    float dragT = (1.0 - exp(-age * 1.6)) / 1.6;
    vec3 p = position + aVel * dragT + vec3(0.0, -0.18, 0.0) * age * age;
    p.x += sin(age * 2.1 + aInfo.x * 13.0) * 0.06 * age;
    p.z += cos(age * 1.7 + aInfo.x * 7.0) * 0.06 * age;
    vec4 mv = modelViewMatrix * vec4(p, 1.0);
    gl_Position = projectionMatrix * mv;
    float alive = step(0.0, age) * step(age, life);
    gl_PointSize = alive * max(aInfo.w * uPxPerUnit / max(-mv.z, 0.1) * uDpr * (1.0 - 0.5 * k), 0.0);
    vA = alive * (1.0 - k) * (1.0 - k) * smoothstep(0.0, 0.08, age);
    vKind = aInfo.z;
    vTw = 0.6 + 0.4 * sin(uTime * 9.0 + aInfo.x * 91.0);
  }
`;

const frag = /* glsl */`
  precision highp float;
  in float vA;
  in float vKind;
  in float vTw;
  out vec4 outColor;
  uniform float uLight;
  void main() {
    vec2 c = gl_PointCoord * 2.0 - 1.0;
    float r2 = dot(c, c);
    float core = exp(-r2 * 9.0);
    float halo = exp(-r2 * 2.2) * 0.35;
    float a = (core + halo) * vA * (vKind > 0.5 ? vTw : 1.0);
    if (a < 0.003) discard;
    vec3 gold = vec3(1.0, 0.80, 0.46);
    vec3 ice  = vec3(0.80, 0.92, 1.0);
    vec3 col = mix(ice, gold, vKind);
    // On light pages, glints render as a soft warm/cool tint.
    vec3 inkCol = mix(vec3(0.45, 0.58, 0.72), vec3(0.72, 0.55, 0.22), vKind);
    float A = mix(min(a, 1.0), min(a * 0.6, 0.6), uLight);
    outColor = vec4(mix(col, inkCol, uLight) * A, A);
  }
`;

export function createTrail({ tier }) {
  const MAX = tier === 'high' ? 2400 : tier === 'medium' ? 1400 : 700;
  const pos = new Float32Array(MAX * 3);
  const vel = new Float32Array(MAX * 3);
  const info = new Float32Array(MAX * 4);
  for (let i = 0; i < MAX; i++) info[i * 4] = -1000;   // dead

  const geo = new THREE.BufferGeometry();
  const aPos = new THREE.BufferAttribute(pos, 3).setUsage(THREE.DynamicDrawUsage);
  const aVel = new THREE.BufferAttribute(vel, 3).setUsage(THREE.DynamicDrawUsage);
  const aInfo = new THREE.BufferAttribute(info, 4).setUsage(THREE.DynamicDrawUsage);
  geo.setAttribute('position', aPos);
  geo.setAttribute('aVel', aVel);
  geo.setAttribute('aInfo', aInfo);

  const uniforms = { uTime: { value: 0 }, uPxPerUnit: { value: 800 }, uDpr: { value: 1 }, uLight: { value: 0 } };
  const mat = new THREE.ShaderMaterial({
    glslVersion: THREE.GLSL3, vertexShader: vert, fragmentShader: frag, uniforms,
    depthTest: true, depthWrite: false, transparent: true,
    blending: THREE.CustomBlending,
    blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor,
    blendSrcAlpha: THREE.OneFactor, blendDstAlpha: THREE.OneMinusSrcAlphaFactor
  });
  const points = new THREE.Points(geo, mat);
  points.frustumCulled = false;
  points.renderOrder = 50;

  let head = 0;
  let dirtyFrom = -1, dirtyCount = 0;
  const carry = new Map();

  function markDirty(i) {
    if (dirtyFrom < 0) { dirtyFrom = i; dirtyCount = 1; return; }
    const end = dirtyFrom + dirtyCount;
    if (i === end) dirtyCount++;
    else { dirtyFrom = 0; dirtyCount = MAX; }   // wrapped: upload all (rare)
  }

  /* Emit from a world-space source. rate = particles/s; v = source velocity. */
  function emit(key, p, v, rate, dt, time, opts = {}) {
    let acc = (carry.get(key) || 0) + rate * dt;
    const n = Math.floor(acc);
    carry.set(key, acc - n);
    const spread = opts.spread ?? 0.12;
    const goldRatio = opts.gold ?? 0.45;
    const size = opts.size ?? 0.09;
    for (let j = 0; j < n; j++) {
      const i = head; head = (head + 1) % MAX;
      pos[i * 3] = p.x + (Math.random() - 0.5) * spread;
      pos[i * 3 + 1] = p.y + (Math.random() - 0.5) * spread;
      pos[i * 3 + 2] = p.z + (Math.random() - 0.5) * spread;
      // Inherit a fraction of the source velocity (particles lag behind).
      vel[i * 3] = v.x * 0.25 + (Math.random() - 0.5) * 0.35;
      vel[i * 3 + 1] = v.y * 0.25 + (Math.random() - 0.5) * 0.35;
      vel[i * 3 + 2] = v.z * 0.25 + (Math.random() - 0.5) * 0.35;
      const gold = Math.random() < goldRatio;
      info[i * 4] = time - Math.random() * dt;
      info[i * 4 + 1] = (gold ? 2.2 : 1.6) + Math.random() * 1.3;
      info[i * 4 + 2] = gold ? 1 : 0;
      info[i * 4 + 3] = size * (0.5 + Math.random() * (gold ? 0.8 : 1.1));
      markDirty(i);
    }
  }

  function update(time) {
    uniforms.uTime.value = time;
    if (dirtyFrom >= 0) {
      for (const a of [aPos, aVel, aInfo]) {
        a.clearUpdateRanges();
        a.addUpdateRange(dirtyFrom * a.itemSize, dirtyCount * a.itemSize);
        a.needsUpdate = true;
      }
      dirtyFrom = -1; dirtyCount = 0;
    }
  }

  return { points, uniforms, emit, update, dispose() { geo.dispose(); mat.dispose(); } };
}
