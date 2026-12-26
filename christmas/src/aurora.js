/* Aurora borealis + celestial field — procedural GLSL, screen space.
 *
 * Model: N stacked curtains at increasing depth. Each curtain is a sheet
 * hanging from a baseline that meanders with domain-warped fBm (the
 * magnetic-field-aligned folds). Emission profile per curtain follows the
 * real altitude structure: a sharp lower border (≈100 km, green 557.7 nm
 * oxygen line), exponential fall-off upward through teal into faint violet
 * (N2+ / 630 nm red-violet at altitude). Vertical striations ("rays") are
 * high-frequency noise stretched along the field lines, drifting slowly.
 * Layers are composited front-to-back with depth attenuation, which reads
 * as volumetric light. The whole field is masked to the upper corners and
 * upper side edges so the reading area stays clean.
 */
import * as THREE from '../vendor/three/build/three.module.min.js';

const vert = /* glsl */`
  out vec2 vUv;
  void main() {
    vUv = position.xy * 0.5 + 0.5;
    gl_Position = vec4(position.xy, 0.0, 1.0);
  }
`;

const frag = /* glsl */`
  precision highp float;
  in vec2 vUv;
  out vec4 outColor;

  uniform float uTime;
  uniform vec2  uRes;
  uniform float uGlow;       // 0..1 corner atmospheric glow (intro 0-3 s)
  uniform float uCurtain;    // 0..1 curtain emergence (intro 3-6 s)
  uniform float uIntensity;  // config multiplier × scroll attenuation
  uniform float uLight;      // 0 dark page … 1 light page
  uniform float uStars;      // star field visibility
  uniform float uTop;        // fraction of the viewport covered by fixed top bars

  float hash12(vec2 p) {
    vec3 p3 = fract(vec3(p.xyx) * 0.1031);
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.x + p3.y) * p3.z);
  }
  float vnoise(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    vec2 u = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash12(i), hash12(i + vec2(1, 0)), u.x),
               mix(hash12(i + vec2(0, 1)), hash12(i + vec2(1, 1)), u.x), u.y);
  }
  float fbm(vec2 p) {
    float a = 0.5, s = 0.0;
    mat2 r = mat2(0.8, -0.6, 0.6, 0.8);
    for (int i = 0; i < 3; i++) { s += a * vnoise(p); p = r * p * 2.03 + 11.7; a *= 0.5; }
    return s / 0.875;
  }

  void main() {
    vec2 uv = vUv;
    float aspect = uRes.x / uRes.y;
    float t = uTime;

    /* ── Placement mask: upper band, weighted to corners, spilling down the side edges ── */
    float band   = smoothstep(0.26, 0.76, uv.y);
    float cL     = exp(-pow(uv.x / 0.30, 2.0));
    float cR     = exp(-pow((1.0 - uv.x) / 0.30, 2.0));
    float corner = max(cL, cR);
    float sideL  = exp(-pow(uv.x / 0.10, 2.0));
    float sideR  = exp(-pow((1.0 - uv.x) / 0.10, 2.0));
    float side   = max(sideL, sideR) * smoothstep(0.22, 0.75, uv.y);
    float mask   = max(band * (0.32 + 0.68 * corner), side * 0.85);
    if (mask < 0.004 && uStars < 0.01) { outColor = vec4(0.0); return; }

    vec3 green  = vec3(0.10, 0.92, 0.48);
    vec3 teal   = vec3(0.08, 0.78, 0.74);
    vec3 violet = vec3(0.46, 0.26, 0.78);
    vec3 fringe = vec3(0.62, 0.30, 0.62);

    vec3 acc = vec3(0.0);
    float haze = 0.0;

    if (uCurtain > 0.001 && mask > 0.004) {
      float px = uv.x * aspect;
      for (int i = 0; i < 5; i++) {
        float fi = float(i);
        float d  = fi / 4.0;                               // 0 front … 1 back
        float x  = px * (1.05 + d * 0.55) + fi * 7.31;

        // Meandering baseline (fold structure), slow drift.
        float warp = fbm(vec2(x * 0.32 + t * 0.018, fi * 3.17 + t * 0.011));
        // Auroral arc in perspective: highest overhead, bowing down toward the side horizons.
        float ex = abs(uv.x * 2.0 - 1.0);
        float base = 0.84 - uTop - 0.24 * ex * ex + d * 0.06 + (warp - 0.5) * 0.20
                   + 0.03 * sin(x * 1.3 + t * 0.07 + fi * 1.7);

        // Folds bend the ray direction horizontally.
        float fold = fbm(vec2(x * 0.75 - t * 0.022, fi * 1.9 + 4.0)) * 1.6;
        float h    = uv.y - base;

        // Altitude emission profile: sharp lower border, long decay upward.
        float lower = smoothstep(-0.012, 0.010, h);
        float decay = exp(-max(h, 0.0) / (0.13 + 0.08 * d));
        float under = exp(-max(-h, 0.0) * 70.0) * 0.12;
        float prof  = lower * decay + under * (1.0 - lower);

        // Field-aligned rays.
        float r1 = vnoise(vec2((x + fold) * 21.0, h * 1.4 - t * 0.21 + fi * 9.0));
        float r2 = vnoise(vec2((x + fold) * 57.0, h * 0.8 - t * 0.33 + fi * 3.0));
        float rays = 0.14 + 1.45 * r1 * r1 * r1 + 0.55 * r2 * r2;

        // Brightness patches travelling along the arc; breathing intensity.
        float patchv = smoothstep(0.30, 0.78, fbm(vec2(x * 0.42 + t * 0.035, fi * 5.3 + t * 0.017)));
        float breath = 0.75 + 0.25 * sin(t * 0.21 + fi * 2.1 + x * 0.4);

        float I = prof * rays * patchv * breath * (1.0 - d * 0.55);

        vec3 col = mix(green, teal, smoothstep(0.015, 0.09, h));
        col = mix(col, violet, smoothstep(0.09, 0.26, h));
        col = mix(mix(col, fringe, 0.35), col, smoothstep(-0.004, 0.003, h));   // hint of magenta at the very lower border

        acc  += col * I * (0.86 - d * 0.10);
        haze += patchv * exp(-abs(h) * 7.0) * (1.0 - d * 0.6);
      }
      acc  *= uCurtain;
      haze *= uCurtain;
    }

    // Diffuse atmospheric scattering below/around the curtains + intro corner glow.
    vec3 glowCol = mix(vec3(0.05, 0.42, 0.30), vec3(0.06, 0.32, 0.40), uv.x);
    vec3 diffuse = glowCol * (haze * 0.03 + uGlow * 0.11 * corner * smoothstep(0.35, 1.0, uv.y));
    vec3 aur = (acc + diffuse) * mask * uIntensity;

    /* ── Faint celestial field (dark pages only) ── */
    vec3 stars = vec3(0.0);
    if (uStars > 0.01) {
      vec2 g = gl_FragCoord.xy / 2.6;
      vec2 cell = floor(g);
      float h1 = hash12(cell);
      if (h1 > 0.9965) {
        vec2 c = cell + vec2(hash12(cell + 7.1), hash12(cell + 3.9));
        float dd = length(g - c);
        float tw = 0.65 + 0.35 * sin(t * (0.6 + h1 * 2.0) + h1 * 60.0);
        float mag = (h1 - 0.9965) / 0.0035;
        stars = vec3(0.82, 0.88, 1.0) * smoothstep(0.9, 0.0, dd) * tw * (0.25 + 0.75 * mag);
      }
      float starMask = smoothstep(0.50, 0.95, uv.y) * (0.35 + 0.65 * corner);
      stars *= starMask * uStars * 0.55 * (1.0 - clamp(length(aur) * 2.0, 0.0, 0.8));
    }

    vec3 emit = aur + stars;
    emit += (hash12(gl_FragCoord.xy + t) - 0.5) / 255.0;    // dither against banding

    // Dark page: emissive light, composited "screen"-like (rgb, a = max rgb).
    // Light page: translucent ink of the same hue so the aurora still reads on white.
    float m = max(emit.r, max(emit.g, emit.b));
    vec3 darkRGB = max(emit, 0.0);
    float darkA = clamp(m, 0.0, 1.0);
    vec3 hue = emit / max(m, 1e-4);
    float inkA = clamp(m * 0.55, 0.0, 0.32);
    vec3 inkRGB = hue * vec3(0.30, 0.55, 0.50) * inkA;
    outColor = vec4(mix(darkRGB, inkRGB, uLight), mix(darkA, inkA, uLight));
  }
`;

/* Full-resolution composite: upsamples the half-resolution aurora (soft by
 * nature) and adds the crisp star field at native resolution. */
const compVert = /* glsl */`
  out vec2 vUv;
  void main() { vUv = position.xy * 0.5 + 0.5; gl_Position = vec4(position.xy, 0.0, 1.0); }
`;
const compFrag = /* glsl */`
  precision highp float;
  in vec2 vUv;
  out vec4 outColor;
  uniform sampler2D uTex;
  uniform float uTime;
  uniform float uDpr;
  uniform float uStars;
  float hash12(vec2 p) {
    vec3 p3 = fract(vec3(p.xyx) * 0.1031);
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.x + p3.y) * p3.z);
  }
  void main() {
    vec4 a = texture(uTex, vUv);
    vec3 stars = vec3(0.0);
    if (uStars > 0.01 && vUv.y > 0.45) {
      vec2 g = gl_FragCoord.xy / (2.6 * uDpr);
      vec2 cell = floor(g);
      float h1 = hash12(cell);
      if (h1 > 0.9965) {
        vec2 c = cell + vec2(hash12(cell + 7.1), hash12(cell + 3.9));
        float dd = length(g - c) * uDpr;
        float tw = 0.65 + 0.35 * sin(uTime * (0.6 + h1 * 2.0) + h1 * 60.0);
        float mag = (h1 - 0.9965) / 0.0035;
        stars = vec3(0.82, 0.88, 1.0) * smoothstep(1.1, 0.0, dd) * tw * (0.25 + 0.75 * mag);
      }
      float corner = max(exp(-pow(vUv.x / 0.30, 2.0)), exp(-pow((1.0 - vUv.x) / 0.30, 2.0)));
      stars *= smoothstep(0.50, 0.95, vUv.y) * (0.35 + 0.65 * corner) * uStars * 0.55 * (1.0 - clamp(a.a * 2.0, 0.0, 0.8));
    }
    float sm = max(stars.r, max(stars.g, stars.b));
    outColor = vec4(a.rgb + stars, clamp(a.a + sm * (1.0 - a.a), 0.0, 1.0));
  }
`;

export function createAurora() {
  const uniforms = {
    uTime: { value: 0 },
    uRes: { value: new THREE.Vector2(1, 1) },
    uGlow: { value: 0 },
    uCurtain: { value: 0 },
    uIntensity: { value: 1 },
    uLight: { value: 0 },
    uStars: { value: 0 },
    uTop: { value: 0 }
  };
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 3, -1, 0, -1, 3, 0], 3));
  const mat = new THREE.ShaderMaterial({
    glslVersion: THREE.GLSL3,
    vertexShader: vert,
    fragmentShader: frag,
    uniforms,
    depthTest: false,
    depthWrite: false,
    transparent: true,
    blending: THREE.CustomBlending,
    blendEquation: THREE.AddEquation,
    blendSrc: THREE.OneFactor,
    blendDst: THREE.OneMinusSrcAlphaFactor,
    blendSrcAlpha: THREE.OneFactor,
    blendDstAlpha: THREE.OneMinusSrcAlphaFactor
  });
  const pass = new THREE.Mesh(geo, mat);
  pass.frustumCulled = false;
  const passScene = new THREE.Scene();
  passScene.add(pass);
  const passCam = new THREE.Camera();

  const rt = new THREE.WebGLRenderTarget(4, 4, {
    type: THREE.HalfFloatType, depthBuffer: false, stencilBuffer: false,
    minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter
  });
  const compUniforms = { uTex: { value: rt.texture }, uTime: uniforms.uTime, uDpr: { value: 1 }, uStars: { value: 0 } };
  const comp = new THREE.ShaderMaterial({
    glslVersion: THREE.GLSL3, vertexShader: compVert, fragmentShader: compFrag, uniforms: compUniforms,
    depthTest: false, depthWrite: false, transparent: true,
    blending: THREE.CustomBlending, blendEquation: THREE.AddEquation,
    blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor,
    blendSrcAlpha: THREE.OneFactor, blendDstAlpha: THREE.OneMinusSrcAlphaFactor
  });
  const mesh = new THREE.Mesh(geo, comp);
  mesh.frustumCulled = false;
  mesh.renderOrder = -100;

  /** Resolution: CSS size × pixel ratio; the aurora pass runs at ≤ ~0.45 Mpx. */
  function setSize(w, h, pr) {
    const k = Math.min(0.75, Math.sqrt(8.5e5 / Math.max(1, w * h)));
    const rw = Math.max(64, Math.round(w * k)), rh = Math.max(64, Math.round(h * k));
    rt.setSize(rw, rh);
    uniforms.uRes.value.set(rw, rh);
    compUniforms.uDpr.value = pr;
  }
  const _clear = new THREE.Color();
  function render(renderer) {
    // Stars are drawn crisp in the composite; the pass renders light only.
    compUniforms.uStars.value = uniforms.uStars.value;
    const stars = uniforms.uStars.value; uniforms.uStars.value = 0;
    const prevRT = renderer.getRenderTarget();
    renderer.getClearColor(_clear); const prevA = renderer.getClearAlpha();
    renderer.setRenderTarget(rt);
    renderer.setClearColor(0x000000, 0);
    renderer.clear(true, false, false);
    renderer.render(passScene, passCam);
    renderer.setRenderTarget(prevRT);
    renderer.setClearColor(_clear, prevA);
    uniforms.uStars.value = stars;
  }
  function dispose() { geo.dispose(); mat.dispose(); comp.dispose(); rt.dispose(); }
  return { mesh, uniforms, setSize, render, dispose };
}

/* CPU twin of the placement mask + a slow intensity envelope: how much aurora
 * light falls on an object at normalised screen position (0..1, y up). Used to
 * tint the rig's key light as it flies through the curtains. */
export function auroraLightAt(u, v, t) {
  const band = smooth(0.26, 0.76, v);
  const corner = Math.max(Math.exp(-((u / 0.30) ** 2)), Math.exp(-(((1 - u) / 0.30) ** 2)));
  const side = Math.max(Math.exp(-((u / 0.10) ** 2)), Math.exp(-(((1 - u) / 0.10) ** 2))) * smooth(0.22, 0.75, v);
  const mask = Math.max(band * (0.32 + 0.68 * corner), side * 0.85);
  const breath = 0.8 + 0.2 * Math.sin(t * 0.21 + u * 3.0);
  return mask * breath;
}

function smooth(a, b, x) {
  const k = Math.min(1, Math.max(0, (x - a) / (b - a)));
  return k * k * (3 - 2 * k);
}
