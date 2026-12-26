/* Cinematic snowfall — GPU particles in screen space, stateless simulation.
 *
 * Three depth layers:
 *   0  far    tiny crisp specks, slow, faint        (atmospheric depth)
 *   1  mid    drifting flakes, tumbling, glints      (the readable layer)
 *   2  near   rare, large, defocused bokeh discs     (foreground parallax)
 * Each flake's position is a closed-form function of (seed, time, integrated
 * wind, scroll), so there is no CPU work per particle per frame. Gravity is a
 * per-flake terminal velocity; sway is a 2-frequency pendulum (falling-leaf
 * motion); wind is integrated on the CPU and fed as a drift offset so gusts
 * accelerate flakes smoothly rather than teleporting them. The cursor opens a
 * soft wake in the mid/near layers.
 */
import * as THREE from '../vendor/three/build/three.module.min.js';

const vert = /* glsl */`
  in vec4 aSeed;     // x: column, y: phase, z: size jitter, w: misc
  in float aLayer;

  uniform float uTime;
  uniform vec2  uRes;
  uniform float uDpr;
  uniform float uDrift;     // integrated wind displacement (screen widths)
  uniform float uGust;      // 0..1 instantaneous gust
  uniform float uScroll;    // page scroll in viewport heights
  uniform vec2  uMouse;     // px, y up
  uniform vec2  uMouseVel;  // px/s
  uniform float uMouseOn;
  uniform float uScale;     // global size scale (device tier)

  out float vAlpha;
  out float vRot;
  out float vLayer;
  out float vGlint;

  void main() {
    float L = aLayer;
    float speed  = L < 0.5 ? 0.030 : (L < 1.5 ? 0.062 : 0.115);   // screen heights / s
    float size   = L < 0.5 ? 1.6   : (L < 1.5 ? 4.2   : 26.0);    // CSS px
    float alpha  = L < 0.5 ? 0.42  : (L < 1.5 ? 0.62  : 0.09);
    float parall = L < 0.5 ? 0.12  : (L < 1.5 ? 0.35  : 0.9);     // scroll parallax
    float windK  = L < 0.5 ? 0.45  : (L < 1.5 ? 1.0   : 1.6);

    float sp = speed * (0.75 + 0.5 * aSeed.z);
    float fall = aSeed.y * 1.25 + uTime * sp + uScroll * parall;
    float y = 1.12 - mod(fall, 1.25);

    float swayF = 0.35 + aSeed.w * 0.5;
    float sway = sin(uTime * swayF + aSeed.y * 40.0) * 0.010 + sin(uTime * swayF * 2.3 + aSeed.x * 17.0) * 0.004;
    sway *= (L < 0.5 ? 0.5 : 1.0 + L * 0.4);
    float x = aSeed.x * 1.2 - 0.1 + uDrift * windK * (0.8 + 0.4 * aSeed.w) + sway;
    x = mod(x + 0.1, 1.2) - 0.1;

    vec2 p = vec2(x, y) * uRes;

    // Cursor wake: displace radially + entrain along the pointer's motion.
    if (uMouseOn > 0.001 && L > 0.5) {
      vec2 d = p - uMouse;
      float r = L < 1.5 ? 110.0 : 180.0;
      float f = exp(-dot(d, d) / (r * r)) * uMouseOn;
      p += normalize(d + 1e-3) * f * 26.0 + uMouseVel * f * 0.06;
    }

    gl_Position = vec4(p / uRes * 2.0 - 1.0, 0.0, 1.0);
    float s = size * (0.65 + 0.7 * aSeed.z) * uScale;
    gl_PointSize = max(s * uDpr, 1.0);

    vRot = uTime * (0.6 + aSeed.w * 1.8) * (aSeed.z > 0.5 ? 1.0 : -1.0) + aSeed.x * 6.28;
    vGlint = L > 0.5 && L < 1.5 ? pow(max(0.0, sin(vRot * 1.7 + aSeed.y * 9.0)), 24.0) : 0.0;
    vAlpha = alpha * (0.6 + 0.4 * aSeed.z) * smoothstep(-0.10, 0.03, y) * (1.0 + uGust * 0.15);
    vLayer = L;
  }
`;

const frag = /* glsl */`
  precision highp float;
  in float vAlpha;
  in float vRot;
  in float vLayer;
  in float vGlint;
  out vec4 outColor;
  uniform float uFade;
  uniform float uLight;

  void main() {
    vec2 c = gl_PointCoord * 2.0 - 1.0;
    float a;
    if (vLayer < 0.5) {
      a = smoothstep(1.0, 0.25, length(c));
    } else if (vLayer < 1.5) {
      // Tumbling, slightly irregular flake: rotated anisotropic gaussian + a lobe.
      float cs = cos(vRot), sn = sin(vRot);
      vec2 q = vec2(cs * c.x - sn * c.y, sn * c.x + cs * c.y);
      q.y *= 1.0 + 0.45 * abs(sin(vRot * 0.5));            // edge-on foreshortening
      float core = exp(-dot(q, q) * 5.0);
      float lobe = exp(-dot(q - vec2(0.28, 0.1), q - vec2(0.28, 0.1)) * 14.0) * 0.35;
      a = clamp(core + lobe, 0.0, 1.0);
    } else {
      // Defocused foreground flake (bokeh): flat soft disc, faint rim.
      float r = length(c);
      a = smoothstep(1.0, 0.15, r) * (0.9 + 0.1 * smoothstep(0.4, 0.85, r));
    }
    a *= vAlpha * uFade;
    if (a < 0.002) discard;

    vec3 snowCol = vec3(0.92, 0.95, 1.0) + vGlint * 0.6;
    vec3 ink = vec3(0.50, 0.58, 0.68);
    float A = mix(a * (1.0 + vGlint), a * 0.9, uLight);
    vec3 col = mix(snowCol, ink, uLight);
    outColor = vec4(col * A, A);
  }
`;

export function createSnow({ tier, density = 1 }) {
  const k = tier === 'high' ? 1 : tier === 'medium' ? 0.65 : 0.4;
  const counts = [Math.round(900 * k * density), Math.round(300 * k * density), Math.round((tier === 'low' ? 6 : 14) * density)];
  const total = counts[0] + counts[1] + counts[2];

  const seeds = new Float32Array(total * 4);
  const layers = new Float32Array(total);
  const pos = new Float32Array(total * 3);
  let i = 0;
  for (let L = 0; L < 3; L++) {
    for (let n = 0; n < counts[L]; n++, i++) {
      seeds[i * 4] = Math.random();
      seeds[i * 4 + 1] = Math.random();
      seeds[i * 4 + 2] = Math.random();
      seeds[i * 4 + 3] = Math.random();
      layers[i] = L;
    }
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  geo.setAttribute('aSeed', new THREE.BufferAttribute(seeds, 4));
  geo.setAttribute('aLayer', new THREE.BufferAttribute(layers, 1));

  const uniforms = {
    uTime: { value: 0 }, uRes: { value: new THREE.Vector2(1, 1) }, uDpr: { value: 1 },
    uDrift: { value: 0 }, uGust: { value: 0 }, uScroll: { value: 0 },
    uMouse: { value: new THREE.Vector2(-9999, -9999) }, uMouseVel: { value: new THREE.Vector2() },
    uMouseOn: { value: 0 }, uScale: { value: tier === 'low' ? 0.85 : 1 },
    uFade: { value: 0 }, uLight: { value: 0 }
  };
  const mat = new THREE.ShaderMaterial({
    glslVersion: THREE.GLSL3,
    vertexShader: vert, fragmentShader: frag, uniforms,
    depthTest: false, depthWrite: false, transparent: true,
    blending: THREE.CustomBlending,
    blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor,
    blendSrcAlpha: THREE.OneFactor, blendDstAlpha: THREE.OneMinusSrcAlphaFactor
  });
  const points = new THREE.Points(geo, mat);
  points.frustumCulled = false;
  points.renderOrder = 100;

  // Wind: slow base breeze + occasional gusts, integrated into a drift offset.
  let drift = 0, gust = 0, gustTarget = 0, nextGust = 6 + Math.random() * 10, t = 0;
  function update(dt, time) {
    t += dt;
    if (t > nextGust) { gustTarget = 0.6 + Math.random() * 0.4; nextGust = t + 9 + Math.random() * 14; }
    gustTarget *= Math.exp(-dt / 2.5);
    gust += (gustTarget - gust) * Math.min(1, dt * 1.2);
    const breeze = 0.006 + 0.004 * Math.sin(time * 0.05) + 0.003 * Math.sin(time * 0.013 + 1.3);
    drift += (breeze + gust * 0.03) * dt;
    uniforms.uDrift.value = drift;
    uniforms.uGust.value = gust;
    uniforms.uTime.value = time;
  }

  return { points, uniforms, update, dispose() { geo.dispose(); mat.dispose(); } };
}
