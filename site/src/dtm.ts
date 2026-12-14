// Plan-view seabed plate: hill-shaded relief above the local seabed, 1 m contours, measured axes, north arrow,
// scale bar and colour bar, drawn on a canvas. Relief = elevation minus the same median background as measure.py.

export interface Axis { cx: number; cy: number; ux: number; uy: number; vx: number; vy: number; major: [number, number]; minor: [number, number] }
export interface Grid { nx: number; ny: number; res: number; ox: number; oy: number; zmin: number; zmax: number; axis: Axis; q: number[] }
export interface PlateInfo { name: string; lost: string; depth_m: number; len: number; wid: number; res: number }

// hydrographic relief ramp: scour (blue) -> seabed (grey-green) -> sand -> ochre -> terracotta
const STOPS: [number, [number, number, number]][] = [
  [-1.5, [35, 71, 107]], [-0.5, [70, 112, 140]], [0, [168, 188, 182]], [0.6, [222, 212, 172]], [2, [205, 163, 88]],
  [4.5, [182, 104, 58]], [9, [118, 48, 30]],
];
export function rampRGB(v: number): [number, number, number] {
  if (v <= STOPS[0][0]) return STOPS[0][1];
  for (let i = 1; i < STOPS.length; i++) if (v <= STOPS[i][0]) {
    const [a, ca] = STOPS[i - 1], [b, cb] = STOPS[i], t = (v - a) / (b - a);
    return [ca[0] + (cb[0] - ca[0]) * t, ca[1] + (cb[1] - ca[1]) * t, ca[2] + (cb[2] - ca[2]) * t];
  }
  return STOPS[STOPS.length - 1][1];
}

export function decode(g: Grid) {
  const z = new Float32Array(g.q.length);
  for (let i = 0; i < z.length; i++) z[i] = g.zmin + (g.q[i] / 65535) * (g.zmax - g.zmin);
  return z;
}

// marching squares for one level; returns segments in grid coordinates (cell centres at integer i, j)
function contour(z: Float32Array, nx: number, ny: number, lev: number) {
  const seg: number[] = [];
  const at = (i: number, j: number) => z[j * nx + i];
  const lerp = (a: number, b: number) => (lev - a) / (b - a);
  for (let j = 0; j < ny - 1; j++) for (let i = 0; i < nx - 1; i++) {
    const a = at(i, j), b = at(i + 1, j), c = at(i + 1, j + 1), d = at(i, j + 1);
    const code = (a > lev ? 8 : 0) | (b > lev ? 4 : 0) | (c > lev ? 2 : 0) | (d > lev ? 1 : 0);
    if (code === 0 || code === 15) continue;
    const T = [i + lerp(a, b), j], Rr = [i + 1, j + lerp(b, c)], Bm = [i + lerp(d, c), j + 1], L = [i, j + lerp(a, d)];
    const add = (p: number[], q: number[]) => seg.push(p[0], p[1], q[0], q[1]);
    switch (code) {
      case 1: case 14: add(L, Bm); break;
      case 2: case 13: add(Bm, Rr); break;
      case 3: case 12: add(L, Rr); break;
      case 4: case 11: add(T, Rr); break;
      case 5: add(L, T); add(Bm, Rr); break;
      case 6: case 9: add(T, Bm); break;
      case 7: case 8: add(L, T); break;
      case 10: add(T, Rr); add(L, Bm); break;
    }
  }
  return seg;
}

export function drawPlate(canvas: HTMLCanvasElement, g: Grid, info: PlateInfo, annot: boolean) {
  const dpr = Math.min(devicePixelRatio || 1, 2);
  const W = canvas.clientWidth, H = canvas.clientHeight;
  canvas.width = Math.round(W * dpr); canvas.height = Math.round(H * dpr);
  const ctx = canvas.getContext('2d')!;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  const z = decode(g), { nx, ny, res } = g;
  // relief image with hill shading (sun from the north-west, 45 deg; vertical x3 for the shading only)
  const img = new ImageData(nx, ny);
  const az = (315 * Math.PI) / 180, alt = (45 * Math.PI) / 180, ex = 3;
  const Lx = Math.sin(az) * Math.cos(alt), Ly = Math.cos(az) * Math.cos(alt), Lz = Math.sin(alt);
  for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) {
    const k = j * nx + i, v = z[k];
    const zl = z[j * nx + Math.max(0, i - 1)], zr = z[j * nx + Math.min(nx - 1, i + 1)];
    const zu = z[Math.max(0, j - 1) * nx + i], zd = z[Math.min(ny - 1, j + 1) * nx + i];
    const dzdx = ((zr - zl) / (2 * res)) * ex, dzdy = ((zu - zd) / (2 * res)) * ex;   // north is up (row 0)
    // surface normal (east, north, up) against the light vector
    const nl = Math.hypot(dzdx, dzdy, 1);
    const shade = Math.max(0, (-dzdx * Lx - dzdy * Ly + Lz) / nl);
    const [r, gg, b] = rampRGB(v), f = 0.5 + 0.62 * shade;
    img.data.set([Math.min(255, r * f), Math.min(255, gg * f), Math.min(255, b * f), 255], k * 4);
  }
  const off = document.createElement('canvas');
  off.width = nx; off.height = ny;
  off.getContext('2d')!.putImageData(img, 0, 0);
  const side = Math.min(W, H), px = side / Math.max(nx, ny);       // screen px per cell
  const x0 = (W - nx * px) / 2, y0 = (H - ny * px) / 2;
  ctx.imageSmoothingEnabled = true;
  ctx.drawImage(off, x0, y0, nx * px, ny * px);
  const G = (i: number, j: number) => [x0 + (i + 0.5) * px, y0 + (j + 0.5) * px];
  // 1 m contours (every 5 m heavier)
  const zmax = Math.max(...z);
  for (let lev = 1; lev <= Math.floor(zmax); lev++) {
    const seg = contour(z, nx, ny, lev);
    ctx.beginPath();
    for (let s = 0; s < seg.length; s += 4) {
      const [ax, ay] = G(seg[s], seg[s + 1]), [bx, by] = G(seg[s + 2], seg[s + 3]);
      ctx.moveTo(ax, ay); ctx.lineTo(bx, by);
    }
    ctx.strokeStyle = 'rgba(40,30,20,0.55)';
    ctx.lineWidth = lev % 5 === 0 ? 1.1 : 0.5;
    ctx.stroke();
  }
  // local metres -> screen
  const M = (e: number, n: number) => [x0 + ((e - g.ox) / res + 0.5) * px, y0 + ((g.oy - n) / res + 0.5) * px];
  const ink = '#1a2026', paper = '#fbf9f2';
  const label = (t: string, x: number, y: number, align: CanvasTextAlign = 'left', font = '12px "IBM Plex Mono", monospace') => {
    ctx.font = font; ctx.textAlign = align; ctx.textBaseline = 'middle';
    ctx.lineWidth = 3; ctx.strokeStyle = paper; ctx.strokeText(t, x, y);
    ctx.fillStyle = ink; ctx.fillText(t, x, y);
  };
  if (annot && g.axis) {
    const a = g.axis, u = [a.ux, a.uy], v = [a.vx, a.vy];
    const P = (s: number, t: number) => M(a.cx + u[0] * s + v[0] * t, a.cy + u[1] * s + v[1] * t);
    const off1 = a.minor[1] + Math.max(8, 0.25 * (a.major[1] - a.major[0]) / 4);
    const cal = (p: number[], q: number[], text: string, nrm: number[]) => {
      ctx.strokeStyle = ink; ctx.lineWidth = 1.2; ctx.beginPath(); ctx.moveTo(p[0], p[1]); ctx.lineTo(q[0], q[1]); ctx.stroke();
      for (const e of [p, q]) { ctx.beginPath(); ctx.moveTo(e[0] - nrm[0] * 6, e[1] - nrm[1] * 6); ctx.lineTo(e[0] + nrm[0] * 6, e[1] + nrm[1] * 6); ctx.stroke(); }
      label(text, (p[0] + q[0]) / 2 + nrm[0] * 14, (p[1] + q[1]) / 2 + nrm[1] * 14, 'center');
    };
    // length caliper, offset to one side of the hull
    const l0 = P(a.major[0], off1), l1 = P(a.major[1], off1);
    const nl = [l1[1] - l0[1], -(l1[0] - l0[0])], nlen = Math.hypot(nl[0], nl[1]) || 1;
    cal(l0, l1, `L ${info.len} m`, [nl[0] / nlen, nl[1] / nlen]);
    // width caliper, beyond the bow end
    const offW = a.major[1] + 10;
    const w0 = P(offW, a.minor[0]), w1 = P(offW, a.minor[1]);
    const nw = [w1[1] - w0[1], -(w1[0] - w0[0])], nwl = Math.hypot(nw[0], nw[1]) || 1;
    cal(w0, w1, `W ${info.wid} m`, [-nw[0] / nwl, -nw[1] / nwl]);
  }
  // north arrow
  ctx.fillStyle = ink; ctx.beginPath(); ctx.moveTo(W - 26, 16); ctx.lineTo(W - 19, 40); ctx.lineTo(W - 26, 35); ctx.lineTo(W - 33, 40); ctx.closePath(); ctx.fill();
  label('N', W - 26, 50, 'center', '600 13px "Newsreader Variable", serif');
  // scale bar: 0-50-100 m
  const bar = 50 / res * px, sx = 16, sy = H - 22;
  for (let i = 0; i < 2; i++) { ctx.fillStyle = i ? paper : ink; ctx.fillRect(sx + i * bar, sy, bar, 6); ctx.strokeStyle = ink; ctx.lineWidth = 1; ctx.strokeRect(sx + i * bar, sy, bar, 6); }
  for (const [t, xx] of [['0', sx], ['50', sx + bar], ['100 m', sx + 2 * bar]] as const) label(t, xx, sy - 9, 'center');
  // colour bar (relief, m)
  const cbx = W - 22, cby = 70, cbh = Math.min(170, H - 140);
  const lo = -1.5, hi = Math.max(3, Math.min(9, Math.ceil(zmax)));
  for (let yy = 0; yy < cbh; yy++) { const [r, gg, b] = rampRGB(hi - (yy / cbh) * (hi - lo)); ctx.fillStyle = `rgb(${r},${gg},${b})`; ctx.fillRect(cbx, cby + yy, 10, 1.2); }
  ctx.strokeStyle = ink; ctx.strokeRect(cbx, cby, 10, cbh);
  for (const t of [lo, 0, Math.round(hi / 2), hi]) label(`${t}`, cbx - 5, cby + ((hi - t) / (hi - lo)) * cbh, 'right', '11px "IBM Plex Mono", monospace');
  label('m', cbx + 5, cby - 10, 'center', '11px "IBM Plex Mono", monospace');
  // cartouche
  const lines = [info.name.toUpperCase(), `${info.lost ? `lost ${info.lost} · ` : ''}depth ${info.depth_m} m`, `INFOMAR ${info.res} m grid · relief above seabed`];
  ctx.font = '600 13px "Newsreader Variable", serif';
  const cw = Math.max(...lines.map((t, i) => { ctx.font = i ? '11px "IBM Plex Mono", monospace' : '600 13px "Newsreader Variable", serif'; return ctx.measureText(t).width; })) + 18;
  ctx.fillStyle = paper; ctx.fillRect(12, 12, cw, 58); ctx.strokeStyle = ink; ctx.lineWidth = 1; ctx.strokeRect(12, 12, cw, 58); ctx.strokeRect(15, 15, cw - 6, 52);
  ctx.fillStyle = ink; ctx.textAlign = 'left'; ctx.textBaseline = 'middle';
  lines.forEach((t, i) => { ctx.font = i ? '11px "IBM Plex Mono", monospace' : '600 13px "Newsreader Variable", serif'; ctx.fillText(t, 22, 27 + i * 17); });
  // hit test for the readout
  return (mx: number, my: number) => {
    const i = Math.floor((mx - x0) / px), j = Math.floor((my - y0) / px);
    if (i < 0 || j < 0 || i >= nx || j >= ny) return null;
    return { relief: z[j * nx + i], east: g.ox + i * res, north: g.oy - j * res };
  };
}
