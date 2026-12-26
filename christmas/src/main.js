/* Climactix Global — Seasonal Experience · orchestrator
 *
 * One fixed, transparent, pointer-events:none WebGL2 canvas over the page.
 * Render order: aurora (screen-space, behind) → Santa's team (lit PBR, depth-
 * tested) → trail → snowfall (screen-space, in front). All overlay layers
 * write premultiplied colour with alpha = emitted energy, so they composite
 * like light over dark sections and as a soft tint over light sections.
 *
 * Intro (first visit per session): 0–3 s snow + corner glow, 3–6 s aurora
 * unfolds, 6–18.5 s Santa's opening flight (close pass + wave at ~13–15 s).
 * Then ambient aurora + snow while Santa keeps circling the edges of the page.
 */
import * as THREE from '../vendor/three/build/three.module.min.js';
import { createNightEnvironment } from './environment.js';
import { createAurora, auroraLightAt } from './aurora.js';
import { createSnow } from './snow.js';
import { createTrail } from './trail.js';
import { createTeam } from './team.js';
import { FlightDirector } from './flight.js';

const sstep = (a, b, x) => { const k = Math.min(1, Math.max(0, (x - a) / (b - a))); return k * k * (3 - 2 * k); };
const CAM_Z = 63;
const FOV = 30;

function detectTier() {
  const w = window.innerWidth;
  const coarse = window.matchMedia && matchMedia('(pointer: coarse)').matches;
  const cores = navigator.hardwareConcurrency || 4;
  const mem = navigator.deviceMemory || 8;
  if (w < 700 || (coarse && w < 1100)) return 'low';
  if (coarse || cores <= 4 || mem <= 4) return 'medium';
  return 'high';
}

export function createSeasonalExperience(opts) {
  const tier = opts.tier || detectTier();
  const still = !!opts.still;
  const compact = window.innerWidth < 700;

  /* ── Canvas + renderer ── */
  const canvas = document.createElement('canvas');
  canvas.className = 'cx-xmas-canvas';
  canvas.setAttribute('aria-hidden', 'true');
  canvas.setAttribute('role', 'presentation');
  document.body.appendChild(canvas);

  const renderer = new THREE.WebGLRenderer({
    // MSAA only where pixels are large; on high-density screens it costs bandwidth for no visible gain.
    canvas, alpha: true, premultipliedAlpha: true,
    antialias: opts.antialias === true || (opts.antialias !== false && tier !== 'low' && (window.devicePixelRatio || 1) < 1.5),
    powerPreference: tier === 'low' ? 'low-power' : 'high-performance', stencil: false
  });
  renderer.setClearColor(0x000000, 0);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.15;

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(FOV, 1, 0.5, 3000);
  camera.position.set(0, 0, CAM_Z);
  camera.lookAt(0, 0, 0);

  /* ── Lighting: moonlit night, cool rim, aurora fill, warm lantern (in sleigh) ── */
  const envTex = createNightEnvironment(renderer);
  scene.environment = envTex;
  scene.environmentIntensity = 1.0;
  const hemi = new THREE.HemisphereLight(0x3a5878, 0x0b0b14, 0.7);
  const moon = new THREE.DirectionalLight(0xc4d2ff, 1.7); moon.position.set(-30, 40, 50);
  const fill = new THREE.DirectionalLight(0xffe2c4, 0.7); fill.position.set(10, 5, 80);    // soft front fill so Santa reads against bright video
  const rim = new THREE.DirectionalLight(0x9fc0ff, 1.9); rim.position.set(10, 25, -60);
  const auroraLight = new THREE.DirectionalLight(0x46e0a6, 0.0); auroraLight.position.set(0, 60, -20);
  scene.add(hemi, moon, fill, rim, auroraLight);

  /* ── Layers ── */
  const aurora = createAurora();
  scene.add(aurora.mesh);
  const snow = still ? null : createSnow({ tier, density: opts.snowDensity ?? 1 });
  if (snow) scene.add(snow.points);
  const trail = still ? null : createTrail({ tier });
  if (trail) scene.add(trail.points);
  const team = still ? null : createTeam({ scene, tier, models: opts.models });
  const director = still ? null : new FlightDirector({
    camera, intro: !!opts.intro, lapSeconds: opts.lapSeconds, compact
  });
  if (director) director.onWave = () => team.wave();

  /* ── Viewport, resolution budget ── */
  const maxPrForTier = tier === 'high' ? 2 : tier === 'medium' ? 1.5 : 1.25;
  let pr = null;
  let vw = window.innerWidth, vh = window.innerHeight;
  function resize() {
    vw = window.innerWidth; vh = window.innerHeight;
    const budget = Math.sqrt(8.3e6 / (vw * vh));                    // ≤ 4K worth of pixels
    const maxPr = Math.min(window.devicePixelRatio || 1, maxPrForTier, budget);
    pr = pr === null ? maxPr : Math.min(pr, maxPr);
    resize.maxPr = maxPr;
    renderer.setPixelRatio(pr);
    renderer.setSize(vw, vh, false);
    camera.aspect = vw / vh;
    camera.updateProjectionMatrix();
    aurora.setSize(vw, vh, pr);
    if (snow) { snow.uniforms.uRes.value.set(vw, vh); snow.uniforms.uDpr.value = pr; }
    if (trail) {
      trail.uniforms.uPxPerUnit.value = vh / (2 * Math.tan(THREE.MathUtils.degToRad(FOV / 2)));
      trail.uniforms.uDpr.value = pr;
    }
    if (team) {
      const widthUnits = 2 * CAM_Z * Math.tan(THREE.MathUtils.degToRad(FOV / 2)) * camera.aspect;
      team.setScale(THREE.MathUtils.clamp(widthUnits / 38, 0.45, 1.6));
    }
    if (typeof measureTop === 'function') measureTop();
    if (still) renderStill();
  }

  /* ── Page context: scroll, pointer, light/dark section under the overlay ── */
  let scrollY = window.scrollY;
  const onScroll = () => { scrollY = window.scrollY; };
  const mouse = { x: -9999, y: -9999, vx: 0, vy: 0, last: 0, on: 0 };
  const onPointer = (e) => {
    if (e.pointerType === 'touch') return;
    const now = performance.now();
    const x = e.clientX, y = vh - e.clientY;
    const dtm = Math.max(1, now - (mouse.last || now - 16)) / 1000;
    if (mouse.last) { mouse.vx = (x - mouse.x) / dtm; mouse.vy = (y - mouse.y) / dtm; }
    mouse.x = x; mouse.y = y; mouse.last = now;
  };
  window.addEventListener('scroll', onScroll, { passive: true });
  window.addEventListener('pointermove', onPointer, { passive: true });

  /* Fixed bars at the top of the viewport (header, ticker): routes and the
     aurora's bright lower border stay beneath them. */
  const avoidSel = (opts.avoidTop || ['.site-header', '.cx-util-bar', '#cx-live-metrics', 'header', '[data-xmas-avoid]']).join(',');
  function measureTop() {
    // Bars stack (utility bar → header → ticker): chain any bar that starts where the previous ends.
    const rects = [];
    for (const el of document.querySelectorAll(avoidSel)) {
      const cs = getComputedStyle(el);
      if (cs.display === 'none' || cs.visibility === 'hidden' || +cs.opacity === 0) continue;
      const r = el.getBoundingClientRect();
      if (r.height > 0 && r.bottom > 0 && r.bottom < vh * 0.4) rects.push(r);
    }
    rects.sort((a, b) => a.top - b.top);
    let inset = 0;
    for (const r of rects) if (r.top <= inset + 8) inset = Math.max(inset, r.bottom);
    aurora.uniforms.uTop.value = inset / Math.max(1, vh);
    if (director) director.nyTop = Math.max(0.2, 1 - 2 * (inset + 28) / Math.max(1, vh));
  }

  let lightTarget = 0, light = 0;
  function sampleTheme() {
    measureTop();
    const pts = [[0.12, 0.18], [0.88, 0.18], [0.5, 0.35], [0.08, 0.6], [0.92, 0.6]];
    let sum = 0;
    for (const [px, py] of pts) sum += luminanceAt(px * vw, py * vh);
    lightTarget = sstep(0.42, 0.68, sum / pts.length);
  }
  sampleTheme();
  light = lightTarget;
  const themeTimer = setInterval(sampleTheme, 700);

  /* ── Timeline ── */
  const intro = !!opts.intro && !still;
  const auroraGain = opts.auroraIntensity ?? 1;
  let t0 = performance.now(), last = t0, raf = 0, running = false, disposed = false;
  let frameEMA = 16, slowFor = 0, fastFor = 0, prLocked = false;
  const turb = new THREE.Vector3();
  const tmpV = new THREE.Vector3(), proj = new THREE.Vector3();

  function introCurves(t) {
    if (!intro) return { glow: Math.min(1, t / 1.2), curtain: sstep(0, 2.2, t), snow: sstep(0, 1.8, t) };
    return { glow: sstep(0, 3, t), curtain: sstep(3, 6.2, t), snow: sstep(0, 3, t) };
  }

  function frame(now) {
    raf = requestAnimationFrame(frame);
    const dt = Math.min(0.05, (now - last) / 1000);
    last = now;
    const t = (now - t0) / 1000;

    // Adaptive resolution: hold ~60 fps by trading pixel ratio (never below 0.6).
    frameEMA += (dt * 1000 - frameEMA) * 0.08;
    if (frameEMA > 21) { slowFor += dt; fastFor = 0; } else if (frameEMA < 14) { fastFor += dt; slowFor = 0; } else { slowFor = fastFor = 0; }
    if (prLocked) { /* QA: fixed resolution */ } else if (slowFor > 1.2 && pr > 0.6) { pr = Math.max(0.6, pr - 0.15); slowFor = 0; applyPr(); }
    if (!prLocked && fastFor > 5 && pr < resize.maxPr) { pr = Math.min(resize.maxPr, pr + 0.1); fastFor = 0; applyPr(); }

    light += (lightTarget - light) * Math.min(1, dt * 2.5);
    const ic = introCurves(t);
    const scrollAtten = 1 - 0.35 * sstep(0, vh * 0.9, scrollY);

    const au = aurora.uniforms;
    au.uTime.value = t;
    au.uGlow.value = ic.glow;
    au.uCurtain.value = ic.curtain;
    au.uIntensity.value = auroraGain * scrollAtten * (1 - 0.35 * light);
    au.uLight.value = light;
    au.uStars.value = ic.glow * (1 - light);

    if (snow) {
      snow.update(dt, t);
      const su = snow.uniforms;
      su.uFade.value = ic.snow;
      su.uLight.value = light;
      su.uScroll.value = scrollY / Math.max(1, vh);
      const idle = (performance.now() - mouse.last) / 1000;
      mouse.on += ((mouse.last && idle < 1.2 ? 1 : 0) - mouse.on) * Math.min(1, dt * 3);
      su.uMouse.value.set(mouse.x, mouse.y);
      su.uMouseVel.value.set(mouse.vx, mouse.vy).multiplyScalar(Math.max(0, 1 - idle * 2));
      su.uMouseOn.value = mouse.on;
    }

    if (director) {
      director.update(dt);
      // Low-frequency turbulence (world units, scaled with the team).
      const k = 0.35;
      turb.set(
        (Math.sin(t * 0.83) + Math.sin(t * 1.97 + 1.3) * 0.5) * 0.12 * k,
        (Math.sin(t * 1.13 + 0.7) + Math.sin(t * 2.71) * 0.4) * 0.22 * k,
        0
      );
      const sleighNode = team.update({ dt, t, director, camera, turbulence: turb });
      if (sleighNode) {
        // Aurora light falls on the team where it flies through the curtains.
        proj.copy(sleighNode.position).project(camera);
        const a = auroraLightAt(proj.x * 0.5 + 0.5, proj.y * 0.5 + 0.5, t) * ic.curtain * (1 - light);
        auroraLight.intensity = 1.1 * a;
        hemi.color.setRGB(0.2 + 0.05 * a, 0.32 + 0.25 * a, 0.45 + 0.08 * a);

        // Trail: runners (gold + ice), lantern (gold), rear hooves (ice).
        const v = team.velocity;
        const speedK = THREE.MathUtils.clamp(v.length() / 30, 0.2, 1.2);
        const tScale = tier === 'low' ? 0.5 : 1;
        for (const [i, r] of team.emitters.runners.entries()) {
          r.getWorldPosition(tmpV);
          trail.emit('run' + i, tmpV, v, 22 * speedK * tScale, dt, t, { gold: 0.5, size: 0.24, spread: 0.12 });
        }
        team.emitters.lantern.getWorldPosition(tmpV);
        trail.emit('lan', tmpV, v, 7 * speedK * tScale, dt, t, { gold: 0.9, size: 0.2, spread: 0.2 });
        team.emitters.hooves.forEach((h, i) => {
          h.getWorldPosition(tmpV);
          trail.emit('hoof' + i, tmpV, v, 3 * speedK * tScale, dt, t, { gold: 0.15, size: 0.16, spread: 0.08 });
        });
      } else {
        auroraLight.intensity = 0;
      }
    }
    if (trail) { trail.update(t); trail.uniforms.uLight.value = light; }

    // Light pages: lift exposure so the team reads in daylight context.
    hemi.intensity = 0.7 + 1.1 * light;
    scene.environmentIntensity = 1.0 + 1.5 * light;
    if (aurora.mesh.visible) aurora.render(renderer);
    renderer.render(scene, camera);
  }

  function applyPr() {
    renderer.setPixelRatio(pr);
    renderer.setSize(vw, vh, false);
    aurora.setSize(vw, vh, pr);
    if (snow) snow.uniforms.uDpr.value = pr;
    if (trail) trail.uniforms.uDpr.value = pr;
  }

  function renderStill() {
    const au = aurora.uniforms;
    au.uTime.value = 42; au.uGlow.value = 1; au.uCurtain.value = 1;
    au.uIntensity.value = auroraGain * 0.85 * (1 - 0.35 * light);
    au.uLight.value = light; au.uStars.value = 1 - light;
    aurora.render(renderer);
    renderer.render(scene, camera);
  }

  function start() {
    if (running || disposed || still) return;
    running = true;
    last = performance.now();
    raf = requestAnimationFrame(frame);
  }
  function stop() {
    running = false;
    cancelAnimationFrame(raf);
  }

  // Pause when the tab is hidden; resume without a time jump in the choreography.
  let hiddenAt = 0;
  const onVis = () => {
    if (document.hidden) { hiddenAt = performance.now(); stop(); }
    else { if (hiddenAt) t0 += performance.now() - hiddenAt; hiddenAt = 0; start(); }
  };
  document.addEventListener('visibilitychange', onVis);
  const onResize = () => resize();
  window.addEventListener('resize', onResize, { passive: true });

  resize();
  requestAnimationFrame(() => canvas.classList.add('is-on'));
  if (still) renderStill(); else if (!document.hidden) start();

  function dispose() {
    if (disposed) return;
    disposed = true;
    stop();
    clearInterval(themeTimer);
    document.removeEventListener('visibilitychange', onVis);
    window.removeEventListener('resize', onResize);
    window.removeEventListener('scroll', onScroll);
    window.removeEventListener('pointermove', onPointer);
    canvas.classList.remove('is-on');
    setTimeout(() => {
      if (team) team.dispose();
      if (snow) snow.dispose();
      if (trail) trail.dispose();
      aurora.dispose();
      envTex.dispose();
      renderer.dispose();
      renderer.forceContextLoss();
      canvas.remove();
    }, 650);
  }

  return {
    dispose,
    /* QA hooks */
    debug: {
      tier, director, team, renderer, scene, aurora, snow, trail,
      lockPr(v) { prLocked = v != null; if (v != null) { pr = v; applyPr(); } },
      flyNow() { if (director && !director.active) director.wait = 0; },
      probe() {
        if (!team || !director.active) return null;
        const out = {};
        const px = (o) => { const v = o.getWorldPosition(new THREE.Vector3()).project(camera); return [Math.round((v.x * 0.5 + 0.5) * vw), Math.round((0.5 - v.y * 0.5) * vh)]; };
        out.sleigh = px(team.root.children[0]);
        out.lead = px(team.root.children[team.root.children.length - 2]);
        out.z = +team.root.children[0].getWorldPosition(new THREE.Vector3()).z.toFixed(1);
        return out;
      },
      get pixelRatio() { return pr; },
      get fps() { return 1000 / frameEMA; }
    }
  };
}

/* Relative luminance of the page painted at a viewport point (the overlay is
 * pointer-events:none, so elementFromPoint sees through it). Media (video,
 * canvas, img) is treated as dark imagery. */
function luminanceAt(x, y) {
  let el = document.elementFromPoint(x, y);
  while (el && el !== document.documentElement) {
    const tag = el.tagName;
    if (tag === 'VIDEO' || tag === 'CANVAS' || tag === 'IMG') return 0.08;
    const bg = getComputedStyle(el).backgroundColor;
    const m = bg && bg.match(/rgba?\(([^)]+)\)/);
    if (m) {
      const [r, g, b, a = 1] = m[1].split(',').map((v) => parseFloat(v));
      if (a > 0.5) return (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255;
    }
    el = el.parentElement;
  }
  const rootBg = getComputedStyle(document.body).backgroundColor.match(/rgba?\(([^)]+)\)/);
  if (rootBg) { const [r, g, b] = rootBg[1].split(',').map(parseFloat); return (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255; }
  return 0;
}
