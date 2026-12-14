import { axes, errbar, frame, hover, linear, log, pct, s, wilson } from './svg';

// ---------- Figure 2: ratio histogram, expert confirmed vs rejected, rule zones hatched
export function histogram(host: HTMLElement, confirmed: number[], rejected: number[], ruleLong: number, ruleShort: number) {
  const f = frame(host, 560, 320, { t: 22, r: 14, b: 48, l: 44 }, 'Histogram of wreck-to-ship length ratios for expert confirmed and rejected names');
  const lo = -1.4, hi = 1.0, bw = 0.1, nb = Math.round((hi - lo) / bw);
  const bins = (v: number[]) => { const c = new Array(nb).fill(0); for (const x of v) c[Math.min(nb - 1, Math.max(0, Math.floor((x - lo) / bw)))]++; return c; };
  const a = bins(confirmed), b = bins(rejected);
  const x = linear(lo, hi, 0, f.w), y = linear(0, Math.max(...a, ...b) * 1.12, f.h, 0);
  f.plot.append(s('rect', { x: x(ruleLong), y: 0, width: f.w - x(ruleLong), height: f.h, fill: f.hatch }));
  f.plot.append(s('rect', { x: 0, y: 0, width: x(-ruleShort), height: f.h, fill: f.hatch }));
  const ticks = [0.25, 0.5, 1, 1.5, 2].map(Math.log).filter((t) => t >= lo && t <= hi);
  axes(f, x, y, 'measured wreck length ÷ named ship length (log scale)', 'wrecks', (v) => `${Math.exp(v).toFixed(2).replace(/\.?0+$/, '')}×`, (v) => `${v}`, ticks);
  const bwpx = x(lo + bw) - x(lo), gap = 1, half = (bwpx - gap * 3) / 2;
  for (let i = 0; i < nb; i++) {
    const x0 = x(lo + i * bw) + gap;
    for (const [k, arr, col] of [[0, a, 'var(--series-1)'], [1, b, 'var(--series-2)']] as const) {
      if (!arr[i]) continue;
      const r = s('rect', { x: x0 + k * (half + gap), y: y(arr[i]), width: half, height: f.h - y(arr[i]), fill: col });
      const from = Math.exp(lo + i * bw), to = Math.exp(lo + (i + 1) * bw);
      hover(r, () => `<b>${arr[i]}</b> ${k ? 'rejected' : 'confirmed'} name${arr[i] > 1 ? 's' : ''}<br>wreck ${from.toFixed(2)}–${to.toFixed(2)}× the ship's length`);
      f.plot.append(r);
    }
  }
  for (const [v, lab] of [[ruleLong, `${Math.exp(ruleLong).toFixed(2)}×`], [-ruleShort, `${Math.exp(-ruleShort).toFixed(2)}×`], [0, '1.00×']] as const) {
    f.plot.append(s('line', { x1: x(v), x2: x(v), y1: 0, y2: f.h, stroke: 'var(--ink)', 'stroke-dasharray': v ? '4 3' : '1 3', 'stroke-width': 1 }));
    f.g.append(s('text', { x: x(v), y: -7, 'text-anchor': 'middle', class: 'ink' }, lab));
  }
  f.g.append(s('text', { x: x(ruleLong) + 8, y: 16, class: 'ital' }, 'too long'));
  f.g.append(s('text', { x: x(-ruleShort) - 8, y: 16, class: 'ital', 'text-anchor': 'end' }, 'too short'));
}

// ---------- Figure 3: forest plot of misnamed-share estimates by stratum
const STRATUM: Record<string, string> = {
  'all': 'All checkable records', 'comparable(depth>=21m,not broken)': 'Comparable: deep, intact', 'comparable_qual_NONE': '   plain name',
  'comparable_qual_POSSIBLY': '   “(POSSIBLY)” name', 'comparable_1914_1918': '   sunk 1914–18', 'comparable_1939_1945': '   sunk 1939–45',
  'depth<21m': 'Shallower than 21 m †', 'broken_text': 'Noted as broken up †',
};
export interface Stratum { name: string; n: number; flagged: number; flagged_share: number; est: number | null; ci: (number | null)[]; est_sp_mcc: number | null; est_sp_gsi: number | null; est_comparable_se_sp: number | null }
export function forest(host: HTMLElement, rows: Stratum[]) {
  const RH = 30, H = 58 + rows.length * RH;
  const f = frame(host, 560, H, { t: 26, r: 108, b: 40, l: 210 }, 'Estimated share of misnamed wrecks by group, with 95 % intervals');
  const x = linear(0, 1, 0, f.w), y = (i: number) => 12 + i * RH;
  axes(f, x, linear(0, 1, f.h, 0), 'estimated share misnamed', '', (v) => `${Math.round(v * 100)}%`, () => '', [0, 0.25, 0.5, 0.75, 1], [], false);
  f.g.append(s('text', { x: -f.m.l, y: -10, class: 'serif ink' }, 'Group'));
  f.g.append(s('text', { x: -8, y: -10, 'text-anchor': 'end', class: 'serif ink' }, 'flagged / n'));
  f.g.append(s('text', { x: f.w + f.m.r, y: -10, 'text-anchor': 'end', class: 'serif ink' }, 'est. (95 % CI)'));
  rows.forEach((r, i) => {
    const out = r.name === 'depth<21m' || r.name === 'broken_text';
    const g = s('g');
    const lab = STRATUM[r.name] ?? r.name;
    g.append(s('text', { x: -f.m.l, y: y(i) + 4, class: 'serif ink', 'xml:space': 'preserve' }, lab));
    g.append(s('text', { x: -8, y: y(i) + 4, 'text-anchor': 'end' }, `${r.flagged}/${r.n.toLocaleString('en')}`));
    const col = out ? 'var(--ink-3)' : 'var(--series-1)';
    if (r.ci[0] != null && r.ci[1] != null) errbar(g, [x(r.ci[0]!), y(i)], [x(r.ci[1]!), y(i)], col, 4);
    if (r.est != null) g.append(s('rect', { x: x(r.est) - 5, y: y(i) - 5, width: 10, height: 10, fill: out ? 'var(--surface-1)' : col, stroke: col, 'stroke-width': 1.5 }));
    g.append(s('text', { x: f.w + f.m.r, y: y(i) + 4, 'text-anchor': 'end' }, `${pct(r.est)} (${pct(r.ci[0])}–${pct(r.ci[1])})`.replace(/ %/g, '%')));
    const hit = s('rect', { x: -f.m.l, y: y(i) - RH / 2, width: f.w + f.m.l + f.m.r, height: RH, fill: 'transparent' });
    hover(hit, () => `<b>${lab.trim()}</b><br>${r.flagged} of ${r.n.toLocaleString('en')} flagged (raw ${pct(r.flagged_share)})<br>`
      + `corrected ${pct(r.est)}, 95 % ${pct(r.ci[0])}–${pct(r.ci[1])}<br>with expert-only specificity ${pct(r.est_sp_mcc)}; GSI-only ${pct(r.est_sp_gsi)}; `
      + `error rates from comparable experts only ${pct(r.est_comparable_se_sp)}`);
    g.append(hit);
    f.g.append(g);
  });
}

// ---------- Figure 5: calibration (observed vs mean predicted) with Wilson intervals and a count strip
export interface Calib { lo: number; hi: number; n: number; correct: number; mean_p: number | null }
export interface CalSeries { name: string; color: string; style: 'square' | 'solid' | 'dash'; bins: Calib[] }
export function calibration(host: HTMLElement, series: CalSeries[]) {
  const f = frame(host, 560, 390, { t: 12, r: 14, b: 44, l: 52 }, 'Calibration of match probabilities');
  const stripH = 54, gapH = 18;
  const x = linear(0, 1, 0, f.w), y = linear(0, 1, f.h - stripH - gapH, 0);
  axes(f, x, linear(0, 1, f.h, f.h), 'predicted probability of the pair', '', (v) => `${v}`, () => '', [0, .1, .3, .5, .7, 1], []);
  // reliability panel axes
  const ax = s('g', { class: 'axis' });
  for (const t of [0, .25, .5, .75, 1]) {
    ax.append(s('line', { x1: 0, x2: f.w, y1: y(t), y2: y(t), class: 'gridl' }));
    ax.append(s('line', { x1: -5, x2: 0, y1: y(t), y2: y(t) }));
    ax.append(s('text', { x: -8, y: y(t) + 4, 'text-anchor': 'end' }, `${Math.round(t * 100)}%`));
  }
  ax.append(s('line', { x1: 0, x2: 0, y1: 0, y2: y(0) }), s('line', { x1: 0, x2: f.w, y1: y(0), y2: y(0) }));
  ax.append(s('text', { x: -f.m.l + 13, y: y(0.5), transform: `rotate(-90 ${-f.m.l + 13} ${y(0.5)})`, 'text-anchor': 'middle', class: 'serif' }, 'share of pairs that were right'));
  f.g.prepend(ax);
  f.plot.append(s('line', { x1: x(0), y1: y(0), x2: x(1), y2: y(1), stroke: 'var(--ink-3)', 'stroke-dasharray': '3 3' }));
  const top = f.h - stripH, maxn = Math.max(...series.flatMap((d) => d.bins.map((b) => b.n)));
  f.g.append(s('text', { x: 4, y: top - 3, class: 'ital' }, 'pairs per band (√ scale)'));
  series.forEach((sr, k) => {
    const pts: string[] = [];
    sr.bins.forEach((b) => {
      if (!b.n) return;
      const bw = (x(b.hi) - x(b.lo) - 6) / series.length;
      const hh = Math.sqrt(b.n / maxn) * (stripH - 6);
      const bar = s('rect', { x: x(b.lo) + 3 + k * bw, y: f.h - hh, width: Math.max(1, bw - 1), height: hh,
        fill: sr.style === 'dash' ? 'none' : sr.color, stroke: sr.color, 'stroke-dasharray': sr.style === 'dash' ? '2 2' : '' });
      hover(bar, () => `<b>${sr.name}</b><br>${b.n.toLocaleString('en')} pairs predicted ${b.lo}–${Math.min(b.hi, 1)}`);
      f.g.append(bar);
      const mp = b.mean_p ?? (b.lo + Math.min(b.hi, 1)) / 2, obs = b.correct / b.n, [l, h] = wilson(b.correct, b.n);
      pts.push(`${x(mp)},${y(obs)}`);
      const g = s('g');
      errbar(g, [x(mp), y(l)], [x(mp), y(h)], sr.color, 3);
      if (sr.style === 'square') g.append(s('rect', { x: x(mp) - 4.5, y: y(obs) - 4.5, width: 9, height: 9, fill: sr.color, stroke: 'var(--surface-1)', 'stroke-width': 1 }));
      else g.append(s('circle', { cx: x(mp), cy: y(obs), r: 4.5, fill: sr.style === 'dash' ? 'var(--surface-1)' : sr.color, stroke: sr.color, 'stroke-width': 1.6 }));
      hover(g, () => `<b>${sr.name}</b><br>band ${b.lo}–${Math.min(b.hi, 1)}, mean prediction ${mp.toFixed(3)}<br>${b.correct} of ${b.n.toLocaleString('en')} right (${pct(obs)}; 95 % ${pct(l)}–${pct(h)})`);
      f.plot.append(g);
    });
    f.plot.prepend(s('polyline', { points: pts.join(' '), fill: 'none', stroke: sr.color, 'stroke-width': 1.6, 'stroke-dasharray': sr.style === 'dash' ? '5 4' : '' }));
  });
}

// ---------- Figure 6: expert rank, grouped bars (top 1 / top 3 / top 10)
export interface RankSeries { key: string; name: string; fill: 'neutral' | 's1' | 's3' | 'hs1' }
export function ranks(host: HTMLElement, data: Record<string, number[]>, n: number, series: RankSeries[]) {
  const f = frame(host, 560, 320, { t: 16, r: 14, b: 44, l: 52 }, 'Rank of the expert-identified wreck under four scoring options');
  const groups = [1, 3, 10];
  const x = linear(0, groups.length, 0, f.w), y = linear(0, Math.max(10, Math.ceil(n / 5) * 5), f.h, 0);
  axes(f, x, y, '', `losses (of ${n})`, () => '', (v) => `${v}`, [], y.ticks(5));
  const pat = s('pattern', { id: `rk-hatch-${Math.random().toString(36).slice(2, 7)}`, width: 5, height: 5, patternUnits: 'userSpaceOnUse', patternTransform: 'rotate(45)' });
  pat.append(s('rect', { width: 5, height: 5, fill: 'var(--surface-1)' }), s('line', { x1: 0, y1: 0, x2: 0, y2: 5, stroke: 'var(--series-1)', 'stroke-width': 2.2 }));
  f.svg.querySelector('defs')!.append(pat);
  const fillOf = (k: RankSeries['fill']) => (k === 'neutral' ? 'var(--neutral)' : k === 's1' ? 'var(--series-1)' : k === 's3' ? 'var(--series-3)' : `url(#${pat.id})`);
  const gw = x(1) - x(0), bw = (gw - 36) / series.length;
  groups.forEach((k, gi) => {
    f.g.append(s('text', { x: x(gi) + gw / 2, y: f.h + 22, 'text-anchor': 'middle', class: 'serif ink' }, k === 1 ? 'ranked first' : `in the top ${k}`));
    series.forEach((sr, si) => {
      const v = (data[sr.key] ?? []).filter((r) => r <= k).length;
      const bx = x(gi) + 18 + si * bw + 1;
      const r = s('rect', { x: bx, y: y(v), width: bw - 2, height: f.h - y(v), fill: fillOf(sr.fill), stroke: sr.fill === 'hs1' ? 'var(--series-1)' : 'none' });
      hover(r, () => `<b>${sr.name}</b><br>${v} of ${n} expert wrecks ${k === 1 ? 'ranked first' : `in the top ${k}`}`);
      f.plot.append(r);
      f.g.append(s('text', { x: bx + (bw - 2) / 2, y: y(v) - 5, 'text-anchor': 'middle', class: 'ink' }, `${v}`));
    });
  });
}

// ---------- Figure 8: measured vs GSI length, with unresolved wrecks kept as a strip
export interface VRow { split: string; status: string; gsi_len: number; gsi_wid: number | null; len: number | null; wid: number | null; height: number | null; res: number; depth: number | null }
export function scatter(host: HTMLElement, rows: VRow[]) {
  const f = frame(host, 560, 430, { t: 12, r: 14, b: 46, l: 52 }, 'Measured wreck length against GSI length');
  const stripH = 30;
  const x = log(5, 400, 0, f.w), y = log(5, 400, f.h - stripH, 0);
  axes(f, x, linear(0, 1, f.h, f.h), 'length measured by GSI surveyors (m)', '', (v) => `${v}`, () => '', x.ticks(), []);
  const ax = s('g', { class: 'axis' });
  for (const t of y.ticks()) {
    ax.append(s('line', { x1: 0, x2: f.w, y1: y(t), y2: y(t), class: 'gridl' }));
    ax.append(s('line', { x1: -5, x2: 0, y1: y(t), y2: y(t) }));
    ax.append(s('text', { x: -8, y: y(t) + 4, 'text-anchor': 'end' }, `${t}`));
  }
  ax.append(s('line', { x1: 0, x2: 0, y1: 0, y2: f.h }), s('line', { x1: 0, x2: f.w, y1: f.h - stripH, y2: f.h - stripH }));
  ax.append(s('text', { x: -f.m.l + 13, y: (f.h - stripH) / 2, transform: `rotate(-90 ${-f.m.l + 13} ${(f.h - stripH) / 2})`, 'text-anchor': 'middle', class: 'serif' }, 'length measured here (m)'));
  ax.append(s('text', { x: -8, y: f.h - stripH / 2 + 4, 'text-anchor': 'end', class: 'ital' }, 'none'));
  f.g.prepend(ax);
  const band = [5, 400].map((v) => `${x(v)},${y(v * 1.2)}`).concat([400, 5].map((v) => `${x(v)},${y(v / 1.2)}`)).join(' ');
  const clipTop = s('g');
  clipTop.append(s('polygon', { points: band, fill: 'var(--surface-2)' }));
  clipTop.append(s('line', { x1: x(5), y1: y(5), x2: x(400), y2: y(400), stroke: 'var(--ink-3)', 'stroke-dasharray': '3 3' }));
  f.plot.append(clipTop);
  // keep the band out of the strip
  f.plot.append(s('rect', { x: 0, y: f.h - stripH, width: f.w, height: stripH, fill: 'var(--surface-1)' }));
  const clamp = (v: number) => Math.min(400, Math.max(5, v));
  for (const r of rows) {
    const col = r.split === 'test' ? 'var(--series-2)' : 'var(--series-1)';
    const cx = x(clamp(r.gsi_len));
    let el: SVGElement;
    if (r.status === 'detected' && r.len) {
      el = s('circle', { cx, cy: y(clamp(r.len)), r: 4, fill: col, stroke: 'var(--surface-1)', 'stroke-width': 1, opacity: 0.9 });
    } else {
      const yy = f.h - stripH / 2 + (r.split === 'test' ? 6 : -6);
      el = s('path', { d: `M${cx - 4},${yy - 3} h8 l-4,6 z`, fill: r.status === 'edge' ? 'none' : col, stroke: col, 'stroke-width': 1 });
    }
    hover(el, () => `<b>${r.split === 'test' ? 'held-out test' : 'tuning'} leg</b><br>GSI ${r.gsi_len} m${r.gsi_wid ? ` × ${r.gsi_wid} m` : ''}`
      + (r.status === 'detected' && r.len ? `<br>here ${r.len} m × ${r.wid} m (length ${((r.len / r.gsi_len - 1) * 100).toFixed(0)} %)<br>height ${r.height} m`
        : `<br>not resolved: ${r.status === 'edge' ? 'feature larger than the window (sand wave or outcrop)' : 'nothing above the thresholds'}`)
      + `<br>grid ${r.res} m${r.depth ? ` · depth ${r.depth} m` : ''}`);
    f.plot.append(el);
  }
}

// ---------- Figure 9: phantom shares, raw (open) and corrected (filled), with intervals
const PH: [string, string][] = [['has_sonar_length', 'Has a UKHO sonar length'], ['no_sonar_length', 'No sonar length'],
  ['unnamed_no_sonar', '   unnamed'], ['named_no_sonar', '   named'], ['no_sonar_last_detec<1990', '   last detected before 1990'],
  ['no_sonar_last_detec>=1990', '   last detected 1990 or later']];
export interface PhGroup { n: number; object_present: number; share: number | null; ci95: (number | null)[]; real_object_share_est?: number | null; real_object_ci95?: (number | null)[] }
export function phantom(host: HTMLElement, groups: Record<string, PhGroup>) {
  const rows = PH.filter(([k]) => groups[k] && groups[k].n > 0);
  const RH = 36;
  const f = frame(host, 560, 64 + rows.length * RH, { t: 26, r: 14, b: 40, l: 236 }, 'Share of charted points with an object on the seabed');
  const x = linear(0, 1, 0, f.w), y = (i: number) => 14 + i * RH;
  axes(f, x, linear(0, 1, f.h, 0), 'share with a wreck-sized object', '', (v) => `${Math.round(v * 100)}%`, () => '', [0, .25, .5, .75, 1], [], false);
  f.g.append(s('text', { x: -f.m.l, y: -10, class: 'serif ink' }, 'Charted UKHO points'));
  f.g.append(s('text', { x: -8, y: -10, 'text-anchor': 'end', class: 'serif ink' }, 'object / n'));
  rows.forEach(([k, label], i) => {
    const gr = groups[k];
    const g = s('g');
    const col = k === 'has_sonar_length' ? 'var(--series-1)' : 'var(--series-2)';
    g.append(s('text', { x: -f.m.l, y: y(i) + 4, class: 'serif ink', 'xml:space': 'preserve' }, label));
    g.append(s('text', { x: -8, y: y(i) + 4, 'text-anchor': 'end' }, `${gr.object_present}/${gr.n}`));
    if (gr.ci95[0] != null) errbar(g, [x(gr.ci95[0]!), y(i) - 6], [x(gr.ci95[1]!), y(i) - 6], 'var(--ink-3)', 3);
    if (gr.share != null) g.append(s('rect', { x: x(gr.share) - 4.5, y: y(i) - 10.5, width: 9, height: 9, fill: 'var(--surface-1)', stroke: 'var(--ink-2)', 'stroke-width': 1.4 }));
    const c = k === 'has_sonar_length' ? undefined : gr.real_object_ci95;   // calibration group: correction is 1 by construction
    if (c && c[0] != null && c[1] != null) errbar(g, [x(c[0]!), y(i) + 6], [x(c[1]!), y(i) + 6], col, 3);
    if (c && gr.real_object_share_est != null) g.append(s('rect', { x: x(gr.real_object_share_est) - 5, y: y(i) + 1, width: 10, height: 10, fill: col, stroke: col }));
    const hit = s('rect', { x: -f.m.l, y: y(i) - RH / 2, width: f.w + f.m.l, height: RH, fill: 'transparent' });
    hover(hit, () => `<b>${label.trim()}</b><br>${gr.object_present} of ${gr.n} points show an object: raw ${pct(gr.share)} (95 % ${pct(gr.ci95[0])}–${pct(gr.ci95[1])})`
      + (c && gr.real_object_share_est != null ? `<br>corrected for hit and false-alarm rates: ${pct(gr.real_object_share_est)} (95 % ${pct(c?.[0])}–${pct(c?.[1])})` : ''));
    g.append(hit);
    f.g.append(g);
  });
}
