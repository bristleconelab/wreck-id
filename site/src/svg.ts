// Small SVG chart kit: scales, axes, clip, hatching, tooltip. No dependencies.
const NS = 'http://www.w3.org/2000/svg';
let uid = 0;

export function s<K extends keyof SVGElementTagNameMap>(tag: K, attrs: Record<string, string | number> = {}, text?: string): SVGElementTagNameMap[K] {
  const e = document.createElementNS(NS, tag);
  let style = '';
  for (const [k, v] of Object.entries(attrs)) {
    // CSS variables are not reliable inside SVG presentation attributes: route them through style
    if (typeof v === 'string' && v.includes('var(') && (k === 'fill' || k === 'stroke')) style += `${k}:${v};`;
    else e.setAttribute(k, String(v));
  }
  if (style) e.setAttribute('style', style);
  if (text !== undefined) e.textContent = text;
  return e;
}

export type Scale = ((v: number) => number) & { domain: [number, number]; ticks: (n?: number) => number[] };

export function linear(d0: number, d1: number, r0: number, r1: number): Scale {
  const f = ((v: number) => r0 + ((v - d0) / (d1 - d0)) * (r1 - r0)) as Scale;
  f.domain = [d0, d1];
  f.ticks = (n = 5) => {
    const span = d1 - d0, raw = span / n, mag = 10 ** Math.floor(Math.log10(raw));
    const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((m) => span / m <= n) ?? mag * 10;
    const out: number[] = [];
    for (let v = Math.ceil(d0 / step) * step; v <= d1 + 1e-9; v += step) out.push(+v.toFixed(10));
    return out;
  };
  return f;
}

export function log(d0: number, d1: number, r0: number, r1: number): Scale {
  const l0 = Math.log10(d0), l1 = Math.log10(d1);
  const f = ((v: number) => r0 + ((Math.log10(v) - l0) / (l1 - l0)) * (r1 - r0)) as Scale;
  f.domain = [d0, d1];
  f.ticks = () => [5, 10, 20, 50, 100, 200, 500].filter((t) => t >= d0 && t <= d1);
  return f;
}

export interface Frame { svg: SVGSVGElement; g: SVGGElement; plot: SVGGElement; w: number; h: number; m: { t: number; r: number; b: number; l: number }; hatch: string }

/** A chart frame: margins, a plot group clipped to the plot area, and a diagonal hatch pattern (vermilion). */
export function frame(host: HTMLElement, w = 560, h = 320, m = { t: 14, r: 16, b: 44, l: 52 }, label = ''): Frame {
  host.replaceChildren();
  const id = `c${++uid}`;
  const svg = s('svg', { viewBox: `0 0 ${w} ${h}`, role: 'img', 'aria-label': label });
  const defs = s('defs');
  const cw = w - m.l - m.r, ch = h - m.t - m.b;
  const clip = s('clipPath', { id: `${id}-clip` });
  clip.append(s('rect', { x: 0, y: 0, width: cw, height: ch }));
  const pat = s('pattern', { id: `${id}-hatch`, width: 6, height: 6, patternUnits: 'userSpaceOnUse', patternTransform: 'rotate(45)' });
  pat.append(s('line', { x1: 0, y1: 0, x2: 0, y2: 6, stroke: 'var(--hatch)', 'stroke-width': 1.2 }));
  defs.append(clip, pat);
  const g = s('g', { transform: `translate(${m.l},${m.t})` });
  const plot = s('g', { 'clip-path': `url(#${id}-clip)` });
  g.append(plot);
  svg.append(defs, g);
  host.append(svg);
  return { svg, g, plot, w: cw, h: ch, m, hatch: `url(#${id}-hatch)` };
}

/** L-shaped axes with short outward ticks and dashed hairline gridlines. */
export function axes(f: Frame, x: Scale, y: Scale, xl: string, yl: string, fmtX = (v: number) => `${v}`, fmtY = (v: number) => `${v}`,
  xt?: number[], yt?: number[], yAxisLine = true) {
  const ax = s('g', { class: 'axis' });
  for (const t of yt ?? y.ticks(5)) {
    ax.append(s('line', { x1: 0, x2: f.w, y1: y(t), y2: y(t), class: 'gridl' }));
    ax.append(s('line', { x1: -5, x2: 0, y1: y(t), y2: y(t) }));
    ax.append(s('text', { x: -8, y: y(t) + 4, 'text-anchor': 'end' }, fmtY(t)));
  }
  for (const t of xt ?? x.ticks(6)) {
    ax.append(s('line', { x1: x(t), x2: x(t), y1: f.h, y2: f.h + 5 }));
    ax.append(s('text', { x: x(t), y: f.h + 18, 'text-anchor': 'middle' }, fmtX(t)));
  }
  ax.append(s('line', { x1: 0, x2: f.w, y1: f.h, y2: f.h }));
  if (yAxisLine) ax.append(s('line', { x1: 0, x2: 0, y1: 0, y2: f.h }));
  if (xl) ax.append(s('text', { x: f.w / 2, y: f.h + 37, 'text-anchor': 'middle', class: 'serif' }, xl));
  if (yl) ax.append(s('text', { x: -f.m.l + 13, y: f.h / 2, transform: `rotate(-90 ${-f.m.l + 13} ${f.h / 2})`, 'text-anchor': 'middle', class: 'serif' }, yl));
  f.g.prepend(ax);
}

/** Horizontal or vertical error bar with end caps. */
export function errbar(parent: SVGGElement, a: [number, number], b: [number, number], stroke: string, cap = 4) {
  const g = s('g', { stroke, 'stroke-width': 1.4, fill: 'none' });
  g.append(s('line', { x1: a[0], y1: a[1], x2: b[0], y2: b[1] }));
  const vertical = a[0] === b[0];
  for (const p of [a, b]) {
    g.append(vertical ? s('line', { x1: p[0] - cap, x2: p[0] + cap, y1: p[1], y2: p[1] }) : s('line', { x1: p[0], x2: p[0], y1: p[1] - cap, y2: p[1] + cap }));
  }
  parent.append(g);
  return g;
}

export function wilson(k: number, n: number, z = 1.96): [number, number] {
  if (!n) return [0, 0];
  const p = k / n, d = 1 + (z * z) / n, c = (p + (z * z) / (2 * n)) / d;
  const h = (z * Math.sqrt((p * (1 - p)) / n + (z * z) / (4 * n * n))) / d;
  return [Math.max(0, c - h), Math.min(1, c + h)];
}

const tip = () => document.getElementById('tip') as HTMLDivElement;
export function hover(el: Element, html: () => string) {
  el.addEventListener('pointerenter', () => { const t = tip(); t.innerHTML = html(); t.hidden = false; });
  el.addEventListener('pointermove', (e) => {
    const t = tip(), ev = e as PointerEvent;
    t.style.left = `${Math.min(ev.clientX + 14, innerWidth - 310)}px`; t.style.top = `${ev.clientY + 14}px`;
  });
  el.addEventListener('pointerleave', () => { tip().hidden = true; });
}

export const pct = (v: number | null | undefined, d = 0) => (v == null || !Number.isFinite(v) ? '–' : `${(Math.floor(v * 100 * 10 ** d + 0.5) / 10 ** d).toFixed(d)} %`);
export const css = (name: string) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
export const fmtInt = (n: number) => n.toLocaleString('en');
