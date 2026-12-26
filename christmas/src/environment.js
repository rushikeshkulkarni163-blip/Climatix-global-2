/* Night-sky HDR environment for image-based lighting.
 * A procedural sky dome (deep navy zenith → faint horizon), an emissive
 * aurora band behind and above the camera, a cool moon disc and a low warm
 * glow, prefiltered with PMREM. Clear-coat lacquer, gold and eyes therefore
 * reflect an actual Arctic night — including green aurora streaks — rather
 * than a studio. */
import * as THREE from '../vendor/three/build/three.module.min.js';

export function createNightEnvironment(renderer) {
  const scene = new THREE.Scene();
  const sky = new THREE.Mesh(
    new THREE.SphereGeometry(50, 48, 24),
    new THREE.ShaderMaterial({
      side: THREE.BackSide,
      depthWrite: false,
      vertexShader: `varying vec3 vDir; void main(){ vDir = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }`,
      fragmentShader: `
        varying vec3 vDir;
        void main(){
          vec3 d = normalize(vDir);
          float h = d.y;
          vec3 zen = vec3(0.004, 0.008, 0.022), hor = vec3(0.030, 0.045, 0.075), gnd = vec3(0.006, 0.006, 0.010);
          vec3 c = h > 0.0 ? mix(hor, zen, pow(h, 0.6)) : mix(hor, gnd, pow(-h, 0.4));
          // Aurora arc: band at 25–55° elevation, strongest behind the subject (−Z), wrapping round.
          float az = atan(d.x, -d.z);
          float band = smoothstep(0.30, 0.48, h) * smoothstep(0.92, 0.62, h);
          float curtain = 0.55 + 0.45 * sin(az * 5.0 + 1.3) * sin(az * 2.0);
          c += vec3(0.10, 0.80, 0.50) * band * curtain * 1.0 * (0.45 + 0.55 * smoothstep(1.6, 0.0, abs(az)));
          c += vec3(0.30, 0.20, 0.65) * smoothstep(0.62, 0.85, h) * band * 0.3;
          // Moon (upper-left-front) and warm low glow (lantern bounce / distant lights).
          float moon = pow(max(dot(d, normalize(vec3(-0.45, 0.62, 0.65))), 0.0), 900.0);
          c += vec3(2.6, 2.7, 3.0) * moon;
          c += vec3(0.20, 0.12, 0.05) * pow(max(dot(d, vec3(0.0, -0.2, 0.98)), 0.0), 6.0) * 0.6;
          gl_FragColor = vec4(c, 1.0);
        }`
    })
  );
  scene.add(sky);
  const pmrem = new THREE.PMREMGenerator(renderer);
  const rt = pmrem.fromScene(scene, 0.02);
  sky.geometry.dispose(); sky.material.dispose();
  pmrem.dispose();
  return rt.texture;
}
