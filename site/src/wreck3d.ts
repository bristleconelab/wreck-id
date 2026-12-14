import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { decode, rampRGB, type Grid } from './dtm';

// Oblique 3D view of the same relief as the plan plate (relief above the local seabed, same colour ramp).
// Renders only when something changes (camera move, resize, new wreck), not every frame.
export class WreckView {
  private renderer: THREE.WebGLRenderer;
  private scene = new THREE.Scene();
  private camera: THREE.PerspectiveCamera;
  private controls: OrbitControls;
  private mesh?: THREE.Mesh;
  private exag = 2;
  private last?: Grid;
  private pending = false;

  constructor(private host: HTMLElement) {
    this.renderer = new THREE.WebGLRenderer({ antialias: true });
    this.renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
    host.append(this.renderer.domElement);
    this.camera = new THREE.PerspectiveCamera(38, 1, 1, 5000);
    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.maxPolarAngle = Math.PI * 0.47;
    this.controls.addEventListener('change', () => this.request());
    this.scene.add(new THREE.HemisphereLight(0xf4efe2, 0x2a3640, 1.4));
    const sun = new THREE.DirectionalLight(0xffffff, 1.7);
    sun.position.set(-200, 280, -200);   // from the north-west, as on the plan plate
    this.scene.add(sun);
    new ResizeObserver(() => this.resize()).observe(host);
    this.resize();
  }

  private request() {
    if (this.pending) return;
    this.pending = true;
    requestAnimationFrame(() => { this.pending = false; this.renderer.render(this.scene, this.camera); });
  }

  private resize() {
    const w = this.host.clientWidth, h = this.host.clientHeight;
    if (!w || !h) return;
    this.renderer.setSize(w, h, false);
    this.renderer.domElement.style.width = '100%';
    this.renderer.domElement.style.height = '100%';
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    this.request();
  }

  setBackground(css: string) { this.scene.background = new THREE.Color(css); this.request(); }

  setExaggeration(x: number) { this.exag = x; if (this.last) this.show(this.last, false); }

  show(g: Grid, resetCamera = true) {
    this.last = g;
    if (this.mesh) {
      this.scene.remove(this.mesh);
      this.mesh.geometry.dispose();
      (this.mesh.material as THREE.Material).dispose();
    }
    const rel = decode(g);
    const W = g.nx * g.res, H = g.ny * g.res;
    const geo = new THREE.PlaneGeometry(W, H, g.nx - 1, g.ny - 1);
    geo.rotateX(-Math.PI / 2);   // plane rows run north (-z) to south (+z): row 0 is north, as in the grid
    const pos = geo.attributes.position as THREE.BufferAttribute;
    const col = new Float32Array(pos.count * 3);
    for (let i = 0; i < pos.count; i++) {
      pos.setY(i, rel[i] * this.exag);
      const [r, gg, b] = rampRGB(rel[i]);
      col.set([r / 255, gg / 255, b / 255], i * 3);
    }
    geo.setAttribute('color', new THREE.BufferAttribute(col, 3));
    geo.computeVertexNormals();
    this.mesh = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.9, metalness: 0 }));
    this.scene.add(this.mesh);
    if (resetCamera) {
      const r = Math.max(W, H);
      this.camera.position.set(-r * 0.75, r * 0.85, r * 1.05);
      this.controls.target.set(0, 0, 0);
      this.controls.update();
    }
    this.request();
  }

  resizeNow() { this.resize(); }
}
