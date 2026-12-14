// Small SVG chart kit: scales, axes, tooltip. No dependencies.
const NS = 'http://www.w3.org/2000/svg';

export function s<K extends keyof SVGElementTagNameMap>(tag: K, attrs: Record<string, string | number> = {}, text?: string): SVGElementTagNameMap[K] {
  const e = document.createElementNS(NS, tag);
  let style = '';
  for (const [k, v] of Object.entries(attrs)) {
    // CSS variables are not reliable inside SVG presentation attributes: route them through style
    if (typeof v === 'string' && v.startsWith('var(') && (k === 'fill' || k === 'stroke')) style += `${k}:${v};`;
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

export interface Frame { svg: SVGSVGElement; g: SVGGElement; w: number; h: number; m: { t: number; r: number; b: number; l: number } }

export function frame(host: HTMLElement, w = 560, h = 320, m = { t: 14, r: 16, b: 44, l: 52 }, label = ''): Frame {
  host.replaceChildren();
  const svg = s('svg', { viewBox: `0 0 ${w} ${h}`, role: 'img', 'aria-label': label });
  const g = s('g', { transform: `translate(${m.l},${m.t})` });
  svg.append(g);
  host.append(svg);
  return { svg, g, w: w - m.l - m.r, h: h - m.t - m.b, m };
}

export function axes(f: Frame, x: Scale, y: Scale, xl: string, yl: string, fmtX = (v: number) => `${v}`, fmtY = (v: number) => `${v}`,
  xt?: number[], yt?: number[]) {
  const ax = s('g', { class: 'axis' });
  for (const t of yt ?? y.ticks(5)) {
    ax.append(s('line', { x1: 0, x2: f.w, y1: y(t), y2: y(t), class: 'gridl' }));
    ax.append(s('text', { x: -8, y: y(t) + 4, 'text-anchor': 'end' }, fmtY(t)));
  }
  for (const t of xt ?? x.ticks(6)) {
    ax.append(s('line', { x1: x(t), x2: x(t), y1: f.h, y2: f.h + 5 }));
    ax.append(s('text', { x: x(t), y: f.h + 19, 'text-anchor': 'middle' }, fmtX(t)));
  }
  ax.append(s('line', { x1: 0, x2: f.w, y1: f.h, y2: f.h }));
  ax.append(s('text', { x: f.w / 2, y: f.h + 38, 'text-anchor': 'middle' }, xl));
  ax.append(s('text', { x: -f.m.l + 12, y: f.h / 2, transform: `rotate(-90 ${-f.m.l + 12} ${f.h / 2})`, 'text-anchor': 'middle' }, yl));
  f.g.prepend(ax);
}

const tip = () => document.getElementById('tip') as HTMLDivElement;
export function hover(el: Element, html: () => string) {
  el.addEventListener('pointerenter', () => { const t = tip(); t.innerHTML = html(); t.hidden = false; });
  el.addEventListener('pointermove', (e) => {
    const t = tip(), ev = e as PointerEvent;
    t.style.left = `${Math.min(ev.clientX + 14, innerWidth - 300)}px`; t.style.top = `${ev.clientY + 14}px`;
  });
  el.addEventListener('pointerleave', () => { tip().hidden = true; });
}

export const pct = (v: number | null | undefined, d = 0) => (v == null ? '–' : `${(Math.floor(v * 100 * 10 ** d + 0.5) / 10 ** d).toFixed(d)} %`);
export const css = (name: string) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
