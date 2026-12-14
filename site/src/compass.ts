import { s } from './svg';

// Schematic of a two-landmark loss report: "20 nm south of A, 20 nm west of B", read with a magnetic compass.
// True bearing = magnetic bearing + declination (west declination is negative). Landmarks are placed so that the two
// fixes coincide at a declination of -19.5 deg (south-west Ireland, 1917, IGRF-14); the geometry is otherwise invented.
const R = 20;
const D0 = (-19.5 * Math.PI) / 180;
const fix = (b: number) => [R * Math.sin(b), R * Math.cos(b)] as const;       // east, north (nm)
const pA = fix(Math.PI + D0), pB = fix(1.5 * Math.PI + D0);
const A = [0, 0] as const, B = [pA[0] - pB[0], pA[1] - pB[1]] as const;

export function compass(svg: SVGSVGElement, input: HTMLInputElement, out: HTMLOutputElement, gapEl: HTMLElement) {
  const W = 520, H = 420, k = 10.5, ox = 150, oy = 150;
  const X = (e: number) => ox + e * k, Y = (n: number) => oy - n * k;
  const g = s('g');
  svg.replaceChildren(g);
  const draw = () => {
    const d = (parseFloat(input.value) * Math.PI) / 180;
    out.value = `${parseFloat(input.value).toFixed(1)}°`;
    const a = fix(Math.PI + d), b = fix(1.5 * Math.PI + d);
    const fa = [A[0] + a[0], A[1] + a[1]], fb = [B[0] + b[0], B[1] + b[1]];
    const gap = Math.hypot(fa[0] - fb[0], fa[1] - fb[1]);
    gapEl.textContent = `${gap.toFixed(1)} nautical miles (${(gap * 1.852).toFixed(1)} km)`;
    g.replaceChildren();
    // north arrows
    g.append(s('line', { x1: 40, y1: 80, x2: 40, y2: 30, stroke: 'var(--text-secondary)', 'stroke-width': 2 }));
    g.append(s('text', { x: 40, y: 22, 'text-anchor': 'middle' }, 'true N'));
    const mx = 40 + 50 * Math.sin(d), my = 80 - 50 * Math.cos(d);
    g.append(s('line', { x1: 40, y1: 80, x2: mx, y2: my, stroke: 'var(--series-2)', 'stroke-width': 2 }));
    g.append(s('text', { x: mx - 4, y: my - 6, 'text-anchor': 'end', fill: 'var(--series-2)' }, 'compass N'));
    // range circles
    for (const [p, f, lab] of [[A, fa, 'A'], [B, fb, 'B']] as const) {
      g.append(s('circle', { cx: X(p[0]), cy: Y(p[1]), r: R * k, fill: 'none', stroke: 'var(--line)', 'stroke-dasharray': '3 5' }));
      g.append(s('line', { x1: X(p[0]), y1: Y(p[1]), x2: X(f[0]), y2: Y(f[1]), stroke: 'var(--series-1)', 'stroke-width': 2 }));
      g.append(s('path', { d: `M${X(p[0])},${Y(p[1]) - 9} l6,12 h-12 z`, fill: 'var(--text-primary)' }));
      g.append(s('text', { x: X(p[0]) + 10, y: Y(p[1]) - 6, class: 'ink' }, `lighthouse ${lab}`));
      g.append(s('circle', { cx: X(f[0]), cy: Y(f[1]), r: 7, fill: 'var(--series-1)', stroke: 'var(--surface-1)', 'stroke-width': 2 }));
    }
    g.append(s('line', { x1: X(fa[0]), y1: Y(fa[1]), x2: X(fb[0]), y2: Y(fb[1]), stroke: 'var(--series-2)', 'stroke-width': 2, 'stroke-dasharray': '2 4' }));
    g.append(s('text', { x: X(A[0]) + 4, y: Y(A[1] - 10), class: 'ink' }, '20 nm “south”'));
    g.append(s('text', { x: X(B[0]) - 6, y: Y(B[1]) + 22, 'text-anchor': 'end', class: 'ink' }, '20 nm “west”'));
    g.append(s('text', { x: W - 10, y: H - 10, 'text-anchor': 'end' }, 'schematic, not to any real chart'));
  };
  input.addEventListener('input', draw);
  draw();
}
