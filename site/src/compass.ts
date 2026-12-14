import { s } from './svg';

// Schematic plotting sheet for a two-landmark loss report: "20 nm south of A, 20 nm west of B", read off a magnetic
// compass. True bearing = magnetic bearing + declination (west declination is negative). The landmarks are placed so
// that the two fixes coincide at -19.5 deg (south-west Ireland, 1917, IGRF-14); the geometry is otherwise invented.
const R = 20;
const D0 = (-19.5 * Math.PI) / 180;
const fix = (b: number) => [R * Math.sin(b), R * Math.cos(b)] as const;       // east, north (nm)
const pA = fix(Math.PI + D0), pB = fix(1.5 * Math.PI + D0);
const A = [0, 0] as const, B = [pA[0] - pB[0], pA[1] - pB[1]] as const;

function lighthouse(x: number, y: number) {
  // chart symbol: a star with a magenta-red flare
  const g = s('g');
  g.append(s('path', { d: `M${x},${y} l14,-22 a6,6 0 0 1 8,6 z`, fill: 'var(--series-2)', opacity: 0.55 }));
  const pts: string[] = [];
  for (let i = 0; i < 16; i++) {
    const r = i % 2 ? 2.4 : 7, a = (i * Math.PI) / 8;
    pts.push(`${x + r * Math.sin(a)},${y - r * Math.cos(a)}`);
  }
  g.append(s('polygon', { points: pts.join(' '), fill: 'var(--ink)' }));
  return g;
}

function rose(cx: number, cy: number, r: number, decl: number) {
  const g = s('g');
  g.append(s('circle', { cx, cy, r, fill: 'var(--surface-1)', stroke: 'var(--rule-strong)', 'stroke-width': 1 }));
  g.append(s('circle', { cx, cy, r: r - 9, fill: 'none', stroke: 'var(--rule-strong)', 'stroke-width': 0.6 }));
  for (let deg = 0; deg < 360; deg += 5) {
    const a = (deg * Math.PI) / 180, l = deg % 30 === 0 ? 8 : deg % 10 === 0 ? 5 : 3;
    g.append(s('line', { x1: cx + (r - l) * Math.sin(a), y1: cy - (r - l) * Math.cos(a), x2: cx + r * Math.sin(a), y2: cy - r * Math.cos(a),
      stroke: 'var(--ink)', 'stroke-width': deg % 30 === 0 ? 1 : 0.6 }));
    if (deg % 90 === 0) g.append(s('text', { x: cx + (r + 9) * Math.sin(a), y: cy - (r + 9) * Math.cos(a) + 4, 'text-anchor': 'middle', class: 'ink' }, `${deg.toString().padStart(3, '0')}`));
  }
  // true north: star point
  g.append(s('path', { d: `M${cx},${cy - r + 10} l5,${r - 14} h-10 z`, fill: 'var(--ink)' }));
  g.append(s('text', { x: cx + 16, y: cy - r - 2, 'text-anchor': 'start', class: 'serif ink' }, '★ true north'));
  // magnetic north: arrow rotated by the declination
  const a = decl, tx = cx + (r - 12) * Math.sin(a), ty = cy - (r - 12) * Math.cos(a);
  g.append(s('line', { x1: cx, y1: cy, x2: tx, y2: ty, stroke: 'var(--series-2)', 'stroke-width': 2 }));
  g.append(s('path', { d: `M${tx},${ty} l-4,9 h8 z`, transform: `rotate(${(a * 180) / Math.PI} ${tx} ${ty})`, fill: 'var(--series-2)' }));
  g.append(s('text', { x: cx + (r + 4) * Math.sin(a - 0.35), y: cy - (r + 4) * Math.cos(a - 0.35), 'text-anchor': 'end', class: 'ital', fill: 'var(--series-2)' }, 'magnetic'));
  g.append(s('circle', { cx, cy, r: 2.5, fill: 'var(--ink)' }));
  return g;
}

export function compass(svg: SVGSVGElement, input: HTMLInputElement, out: HTMLOutputElement, gapEl: HTMLElement) {
  const W = 560, H = 470, k = 9.6, ox = 176, oy = 120;
  const X = (e: number) => ox + e * k, Y = (n: number) => oy - n * k;
  const g = s('g');
  const defs = s('defs'), clip = s('clipPath', { id: 'sheet-clip' });
  clip.append(s('rect', { x: 11, y: 11, width: W - 22, height: H - 22 }));
  defs.append(clip);
  svg.replaceChildren(defs, g);
  const draw = () => {
    const deg = parseFloat(input.value), d = (deg * Math.PI) / 180;
    out.value = `${deg.toFixed(1)}°`;
    const a = fix(Math.PI + d), b = fix(1.5 * Math.PI + d);
    const fa = [A[0] + a[0], A[1] + a[1]], fb = [B[0] + b[0], B[1] + b[1]];
    const gap = Math.hypot(fa[0] - fb[0], fa[1] - fb[1]);
    gapEl.textContent = `${gap.toFixed(1)} nautical miles (${(gap * 1.852).toFixed(1)} km)`;
    g.replaceChildren();
    // sheet: paper, graticule every 5 nm, double neatline
    g.append(s('rect', { x: 0, y: 0, width: W, height: H, fill: 'var(--surface-1)' }));
    for (let e = -40; e <= 60; e += 5) g.append(s('line', { x1: X(e), x2: X(e), y1: 14, y2: H - 14, stroke: 'var(--grid)', 'stroke-width': e % 10 ? 0.5 : 1 }));
    for (let n = -40; n <= 20; n += 5) g.append(s('line', { x1: 14, x2: W - 14, y1: Y(n), y2: Y(n), stroke: 'var(--grid)', 'stroke-width': n % 10 ? 0.5 : 1 }));
    g.append(s('rect', { x: 6, y: 6, width: W - 12, height: H - 12, fill: 'none', stroke: 'var(--rule-strong)', 'stroke-width': 1.6 }));
    g.append(s('rect', { x: 11, y: 11, width: W - 22, height: H - 22, fill: 'none', stroke: 'var(--rule-strong)', 'stroke-width': 0.6 }));
    // range arcs (20 nm) and reported bearings
    const arcs = s('g', { 'clip-path': 'url(#sheet-clip)' });
    g.append(arcs);
    for (const [p, f, lab, dir] of [[A, fa, 'A', '“south”'], [B, fb, 'B', '“west”']] as const) {
      arcs.append(s('circle', { cx: X(p[0]), cy: Y(p[1]), r: R * k, fill: 'none', stroke: 'var(--ink-3)', 'stroke-dasharray': '2 4', 'stroke-width': 0.8 }));
      g.append(s('line', { x1: X(p[0]), y1: Y(p[1]), x2: X(f[0]), y2: Y(f[1]), stroke: 'var(--series-1)', 'stroke-width': 1.6 }));
      g.append(lighthouse(X(p[0]), Y(p[1])));
      g.append(s('text', { x: X(p[0]) + 12, y: Y(p[1]) + 16, class: 'serif ink' }, `Lighthouse ${lab}`));
      const mx = (X(p[0]) + X(f[0])) / 2, my = (Y(p[1]) + Y(f[1])) / 2;
      g.append(s('text', { x: mx + (lab === 'A' ? 8 : 0), y: my + (lab === 'A' ? 0 : -8), 'text-anchor': lab === 'A' ? 'start' : 'middle', class: 'ital' }, `20 nm ${dir}`));
      // fix: circle with a dot, the chart symbol for a position
      g.append(s('circle', { cx: X(f[0]), cy: Y(f[1]), r: 6, fill: 'var(--surface-1)', stroke: 'var(--series-1)', 'stroke-width': 1.6 }));
      g.append(s('circle', { cx: X(f[0]), cy: Y(f[1]), r: 1.8, fill: 'var(--series-1)' }));
    }
    // closure between the two fixes
    g.append(s('line', { x1: X(fa[0]), y1: Y(fa[1]), x2: X(fb[0]), y2: Y(fb[1]), stroke: 'var(--series-2)', 'stroke-width': 1.6, 'stroke-dasharray': '5 3' }));
    if (gap > 1) g.append(s('text', { x: (X(fa[0]) + X(fb[0])) / 2 + 8, y: (Y(fa[1]) + Y(fb[1])) / 2 + 4, class: 'mono', fill: 'var(--series-2)' }, `${gap.toFixed(1)} nm`));
    g.append(rose(W - 92, H - 112, 54, d));
    // scale bar 0-10-20 nm
    const sx = 30, sy = H - 34;
    for (let i = 0; i < 4; i++) g.append(s('rect', { x: sx + i * 5 * k, y: sy, width: 5 * k, height: 5, fill: i % 2 ? 'var(--surface-1)' : 'var(--ink)', stroke: 'var(--ink)', 'stroke-width': 0.8 }));
    for (const v of [0, 10, 20]) g.append(s('text', { x: sx + v * k, y: sy - 5, 'text-anchor': 'middle' }, `${v}`));
    g.append(s('text', { x: sx + 20 * k + 8, y: sy + 6, class: 'ital' }, 'nautical miles'));
    g.append(s('text', { x: 24, y: 32, class: 'serif ink' }, `Declination applied: ${deg.toFixed(1)}° ${deg < 0 ? 'W' : ''}`));
    g.append(s('text', { x: 24, y: 50, class: 'ital' }, 'Schematic sheet; not a real chart'));
  };
  input.addEventListener('input', draw);
  addEventListener('themechange', draw);
  draw();
}
