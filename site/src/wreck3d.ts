import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';

export interface Grid { nx: number; ny: number; res: number; zmin: number; zmax: number; q: number[] }

// height above the local seabed: subtract a least-squares plane fitted to the outer 15 % border of the window
function relief(z: Float32Array, nx: number, ny: number) {
  const bx = Math.max(2, Math.round(nx * 0.15)), by = Math.max(2, Math.round(ny * 0.15));
  let n = 0, sx = 0, sy = 0, sz = 0, sxx = 0, syy = 0, sxy = 0, sxz = 0, syz = 0;
  for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) {
    if (i >= bx && i < nx - bx && j >= by && j < ny - by) continue;
    const v = z[j * nx + i];
    n++; sx += i; sy += j; sz += v; sxx += i * i; syy += j * j; sxy += i * j; sxz += i * v; syz += j * v;
  }
  // solve [sxx sxy sx; sxy syy sy; sx sy n] [a b c] = [sxz syz sz]
  const M = [[sxx, sxy, sx, sxz], [sxy, syy, sy, syz], [sx, sy, n, sz]];
  for (let c = 0; c < 3; c++) {
    const p = M[c][c];
    for (let k = c; k < 4; k++) M[c][k] /= p;
    for (let r = 0; r < 3; r++) if (r !== c) { const f = M[r][c]; for (let k = c; k < 4; k++) M[r][k] -= f * M[c][k]; }
  }
  const [a, b, c] = [M[0][3], M[1][3], M[2][3]];
  const out = new Float32Array(z.length);
  for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) out[j * nx + i] = z[j * nx + i] - (a * i + b * j + c);
  return out;
}

// sequential blue -> warm ramp for relief (0 = seabed)
const STOPS: [number, THREE.Color][] = [[-1, new THREE.Color('#0e3d7e')], [0, new THREE.Color('#2370cd')], [1, new THREE.Color('#6aabf1')],
  [3, new THREE.Color('#cce3fd')], [6, new THREE.Color('#f7a06f')], [10, new THREE.Color('#f47230')]];
function ramp(v: number, out: THREE.Color) {
  if (v <= STOPS[0][0]) return out.copy(STOPS[0][1]);
  for (let i = 1; i < STOPS.length; i++) if (v <= STOPS[i][0]) {
    const [a, ca] = STOPS[i - 1], [b, cb] = STOPS[i];
    return out.copy(ca).lerp(cb, (v - a) / (b - a));
  }
  return out.copy(STOPS[STOPS.length - 1][1]);
}

export class WreckView {
  private renderer: THREE.WebGLRenderer;
  private scene = new THREE.Scene();
  private camera: THREE.PerspectiveCamera;
  private controls: OrbitControls;
  private mesh?: THREE.Mesh;
  private exag = 3;
  private last?: Grid;

  constructor(private host: HTMLElement) {
    this.renderer = new THREE.WebGLRenderer({ antialias: true });
    this.renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
    host.append(this.renderer.domElement);
    this.camera = new THREE.PerspectiveCamera(40, 1, 1, 5000);
    this.camera.position.set(220, 200, 260);
    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.enableDamping = true;
    this.controls.maxPolarAngle = Math.PI * 0.49;
    this.scene.add(new THREE.HemisphereLight(0xdfefff, 0x203040, 1.6));
    const sun = new THREE.DirectionalLight(0xffffff, 1.6);
    sun.position.set(-200, 300, 150);
    this.scene.add(sun);
    new ResizeObserver(() => this.resize()).observe(host);
    this.resize();
    const loop = () => { this.controls.update(); this.renderer.render(this.scene, this.camera); requestAnimationFrame(loop); };
    loop();
  }

  private resize() {
    const w = this.host.clientWidth, h = this.host.clientHeight;
    this.renderer.setSize(w, h, false);
    this.renderer.domElement.style.width = '100%';
    this.renderer.domElement.style.height = '100%';
    this.camera.aspect = w / Math.max(1, h);
    this.camera.updateProjectionMatrix();
  }

  setBackground(css: string) { this.scene.background = new THREE.Color(css); }

  setExaggeration(x: number) { this.exag = x; if (this.last) this.show(this.last); }

  show(g: Grid) {
    this.last = g;
    if (this.mesh) { this.scene.remove(this.mesh); this.mesh.geometry.dispose(); }
    const z = new Float32Array(g.q.length);
    for (let i = 0; i < z.length; i++) z[i] = g.zmin + (g.q[i] / 65535) * (g.zmax - g.zmin);
    const rel = relief(z, g.nx, g.ny);
    const W = g.nx * g.res, H = g.ny * g.res;
    const geo = new THREE.PlaneGeometry(W, H, g.nx - 1, g.ny - 1);
    geo.rotateX(-Math.PI / 2);
    const pos = geo.attributes.position as THREE.BufferAttribute;
    const col = new Float32Array(pos.count * 3), c = new THREE.Color();
    for (let i = 0; i < pos.count; i++) {
      pos.setY(i, rel[i] * this.exag);
      ramp(rel[i], c);
      col.set([c.r, c.g, c.b], i * 3);
    }
    geo.setAttribute('color', new THREE.BufferAttribute(col, 3));
    geo.computeVertexNormals();
    this.mesh = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.85, metalness: 0, flatShading: false }));
    this.scene.add(this.mesh);
    const r = Math.max(W, H);
    this.camera.position.set(r * 0.55, r * 0.6, r * 0.75);
    this.controls.target.set(0, 0, 0);
  }
}
