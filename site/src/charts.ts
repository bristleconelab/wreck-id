import { axes, frame, hover, linear, log, pct, s } from './svg';

// ---------- stage 1: ratio histogram, expert confirmed vs rejected (two series, side by side per bin)
export function histogram(host: HTMLElement, confirmed: number[], rejected: number[], ruleLong: number, ruleShort: number) {
  const f = frame(host, 560, 320, { t: 14, r: 16, b: 48, l: 44 }, 'Histogram of wreck length ratios, expert confirmed and rejected names');
  const lo = -1.4, hi = 1.0, bw = 0.1, nb = Math.round((hi - lo) / bw);
  const bins = (v: number[]) => { const c = new Array(nb).fill(0); for (const x of v) c[Math.min(nb - 1, Math.max(0, Math.floor((x - lo) / bw)))]++; return c; };
  const a = bins(confirmed), b = bins(rejected);
  const x = linear(lo, hi, 0, f.w), y = linear(0, Math.max(...a, ...b) * 1.1, f.h, 0);
  // rule bands (outside bounds)
  f.g.append(s('rect', { x: x(ruleLong), y: 0, width: f.w - x(ruleLong), height: f.h, fill: 'var(--band)' }));
  f.g.append(s('rect', { x: 0, y: 0, width: x(-ruleShort), height: f.h, fill: 'var(--band)' }));
  const ticks = [0.25, 0.5, 1, 1.5, 2].map(Math.log);
  axes(f, x, y, 'measured wreck length ÷ named ship length (log scale)', 'wrecks', (v) => `${Math.exp(v).toFixed(2).replace(/\.?0+$/, '')}×`, (v) => `${v}`, ticks.filter((t) => t >= lo && t <= hi));
  const bwpx = x(lo + bw) - x(lo), gap = 2, half = (bwpx - gap * 2) / 2;
  for (let i = 0; i < nb; i++) {
    const x0 = x(lo + i * bw) + gap;
    for (const [k, arr, cls] of [[0, a, '--series-1'], [1, b, '--series-2']] as const) {
      if (!arr[i]) continue;
      const r = s('rect', { x: x0 + k * half, y: y(arr[i]), width: Math.max(1, half - 1), height: f.h - y(arr[i]), rx: 2, fill: `var(${cls})` });
      const from = Math.exp(lo + i * bw), to = Math.exp(lo + (i + 1) * bw);
      hover(r, () => `<b>${arr[i]}</b> ${k ? 'rejected' : 'confirmed'} names<br>wreck ${from.toFixed(2)}–${to.toFixed(2)}× the ship's length`);
      f.g.append(r);
    }
  }
  f.g.append(s('text', { x: x(ruleLong) + 6, y: 14, class: 'ink' }, 'too long'));
  f.g.append(s('text', { x: 6, y: 14, class: 'ink' }, 'too short'));
}

// ---------- stage 1: forest plot of misnamed-share estimates by stratum
const STRATUM: Record<string, string> = {
  'all': 'All checkable', 'comparable(depth>=21m,not broken)': 'Comparable (deep, intact)', 'comparable_qual_NONE': '… plain name',
  'comparable_qual_POSSIBLY': '… “(POSSIBLY)” name', 'comparable_1914_1918': '… sunk 1914–18', 'comparable_1939_1945': '… sunk 1939–45',
  'depth<21m': 'Shallow (<21 m) ⚠', 'broken_text': 'Noted as broken up ⚠',
};
export interface Stratum { name: string; n: number; flagged: number; est: number | null; ci: (number | null)[]; est_sp_mcc: number | null; est_sp_gsi: number | null }
export function forest(host: HTMLElement, rows: Stratum[]) {
  const H = 40 + rows.length * 34;
  const f = frame(host, 560, H, { t: 10, r: 20, b: 40, l: 190 }, 'Estimated share of misnamed wrecks by group with 95 % intervals');
  const x = linear(0, 1, 0, f.w), y = (i: number) => 14 + i * 34;
  axes(f, x, linear(0, 1, f.h, 0), 'estimated share misnamed', '', (v) => `${Math.round(v * 100)} %`, () => '', [0, 0.25, 0.5, 0.75, 1], []);
  rows.forEach((r, i) => {
    const warn = r.name === 'depth<21m' || r.name === 'broken_text';
    const g = s('g', { opacity: warn ? 0.55 : 1 });
    g.append(s('text', { x: -10, y: y(i) + 4, 'text-anchor': 'end', class: 'ink' }, STRATUM[r.name] ?? r.name));
    if (r.ci[0] != null && r.ci[1] != null) g.append(s('line', { x1: x(r.ci[0]!), x2: x(r.ci[1]!), y1: y(i), y2: y(i), stroke: 'var(--series-1)', 'stroke-width': 2, 'stroke-linecap': 'round' }));
    if (r.est != null) g.append(s('circle', { cx: x(r.est), cy: y(i), r: 6, fill: 'var(--series-1)', stroke: 'var(--surface-1)', 'stroke-width': 2 }));
    const hit = s('rect', { x: -f.m.l, y: y(i) - 15, width: f.w + f.m.l, height: 30, fill: 'transparent' });
    hover(hit, () => `<b>${STRATUM[r.name] ?? r.name}</b><br>${r.flagged} of ${r.n} flagged<br>estimate ${pct(r.est)} (95 % ${pct(r.ci[0])}–${pct(r.ci[1])})<br>with expert-only specificity ${pct(r.est_sp_mcc)}, with GSI-only ${pct(r.est_sp_gsi)}`);
    g.append(hit);
    f.g.append(g);
  });
}

// ---------- stage 2: calibration (observed vs predicted) for two variants
export interface Calib { lo: number; hi: number; n: number; correct: number }
export function calibration(host: HTMLElement, series: { name: string; cls: string; bins: Calib[] }[]) {
  const f = frame(host, 560, 360, { t: 14, r: 16, b: 44, l: 52 }, 'Calibration of match probabilities');
  const x = linear(0, 1, 0, f.w), y = linear(0, 1, f.h - 70, 0), yb = linear(0, 1, f.h, f.h - 56);
  axes(f, x, y, 'predicted probability of the pair', 'share of pairs that were right', (v) => `${v}`, (v) => `${Math.round(v * 100)} %`, [0, .1, .3, .5, .7, 1], [0, .25, .5, .75, 1]);
  f.g.append(s('line', { x1: x(0), y1: y(0), x2: x(1), y2: y(1), stroke: 'var(--line)', 'stroke-dasharray': '4 4' }));
  const maxn = Math.max(...series.flatMap((d) => d.bins.map((b) => b.n)));
  series.forEach((sr, k) => {
    const pts: string[] = [];
    sr.bins.forEach((b) => {
      if (!b.n) return;
      const mid = (b.lo + Math.min(b.hi, 1)) / 2, obs = b.correct / b.n;
      pts.push(`${x(mid)},${y(obs)}`);
      const w = (x(b.hi) - x(b.lo)) / 2 - 3;
      const bar = s('rect', { x: x(b.lo) + 2 + k * (w + 1), y: yb(Math.sqrt(b.n / maxn)), width: w, height: f.h - yb(Math.sqrt(b.n / maxn)), rx: 2, fill: `var(${sr.cls})`, opacity: 0.55 });
      hover(bar, () => `<b>${sr.name}</b><br>${b.n} pairs predicted ${b.lo}–${Math.min(b.hi, 1)}`);
      f.g.append(bar);
    });
    f.g.append(s('polyline', { points: pts.join(' '), fill: 'none', stroke: `var(${sr.cls})`, 'stroke-width': 2 }));
    sr.bins.forEach((b) => {
      if (!b.n) return;
      const mid = (b.lo + Math.min(b.hi, 1)) / 2, obs = b.correct / b.n;
      const c = s('circle', { cx: x(mid), cy: y(obs), r: 5, fill: `var(${sr.cls})`, stroke: 'var(--bg)', 'stroke-width': 2 });
      hover(c, () => `<b>${sr.name}</b><br>predicted ${b.lo}–${Math.min(b.hi, 1)}: ${b.correct} of ${b.n} right (${pct(obs)})`);
      f.g.append(c);
    });
  });
  series.forEach((sr, k) => {
    f.g.append(s('rect', { x: 8, y: 6 + k * 18, width: 10, height: 10, rx: 2, fill: `var(${sr.cls})` }));
    f.g.append(s('text', { x: 24, y: 15 + k * 18, class: 'ink' }, sr.name));
  });
  f.g.append(s('text', { x: f.w - 4, y: f.h - 60, 'text-anchor': 'end' }, 'pairs per band (√ scale)'));
}

// ---------- stage 2: expert rank (grouped bars top1/top3/top10)
export function ranks(host: HTMLElement, data: Record<string, number[]>, n: number) {
  const f = frame(host, 560, 320, { t: 28, r: 16, b: 44, l: 52 }, 'Rank of the expert-identified wreck under three scoring options');
  const groups = [1, 3, 10], names: [string, string, string][] = [['pos', 'position only', '--series-3'], ['pos+up', '+ tonnage size (before)', '--series-2'], ['pos+clean', '+ calibrated size (this work)', '--series-1']];
  const x = linear(0, groups.length, 0, f.w), y = linear(0, n, f.h, 0);
  axes(f, x, y, '', `losses (of ${n})`, () => '', (v) => `${v}`, [], y.ticks(5));
  const gw = x(1) - x(0), bw = (gw - 40) / names.length;
  groups.forEach((k, gi) => {
    f.g.append(s('text', { x: x(gi) + gw / 2, y: f.h + 22, 'text-anchor': 'middle', class: 'ink' }, k === 1 ? 'ranked first' : `in top ${k}`));
    names.forEach(([key, label, cls], si) => {
      const v = (data[key] ?? []).filter((r) => r <= k).length;
      const r = s('rect', { x: x(gi) + 20 + si * bw + 1, y: y(v), width: bw - 2, height: f.h - y(v), rx: 3, fill: `var(${cls})` });
      hover(r, () => `<b>${label}</b><br>${v} of ${n} expert wrecks ${k === 1 ? 'ranked first' : `in the top ${k}`}`);
      f.g.append(r);
      f.g.append(s('text', { x: x(gi) + 20 + si * bw + bw / 2, y: y(v) - 5, 'text-anchor': 'middle', class: 'ink' }, `${v}`));
    });
  });
  names.forEach(([, label, cls], i) => {
    const lx = [0, 110, 270][i];
    f.g.append(s('rect', { x: lx, y: -24, width: 10, height: 10, rx: 2, fill: `var(${cls})` }));
    f.g.append(s('text', { x: lx + 15, y: -15 }, label));
  });
}

// ---------- stage 3: measured vs GSI length scatter
export interface VRow { split: string; gsi_len: number; len: number; height: number; res: number; depth: number }
export function scatter(host: HTMLElement, rows: VRow[]) {
  const f = frame(host, 560, 400, { t: 14, r: 16, b: 44, l: 52 }, 'Measured wreck length against GSI length');
  const ok = rows.filter((r) => r.len > 0 && r.gsi_len > 0);
  const x = log(5, 400, 0, f.w), y = log(5, 400, f.h, 0);
  axes(f, x, y, 'length measured by GSI surveyors (m)', 'length measured here (m)', (v) => `${v}`, (v) => `${v}`, x.ticks(), y.ticks());
  const band = [5, 400].map((v) => `${x(v)},${y(v * 1.2)}`).concat([400, 5].map((v) => `${x(v)},${y(v / 1.2)}`)).join(' ');
  f.g.append(s('polygon', { points: band, fill: 'var(--band)' }));
  f.g.append(s('line', { x1: x(5), y1: y(5), x2: x(400), y2: y(400), stroke: 'var(--line)', 'stroke-dasharray': '4 4' }));
  for (const r of ok) {
    const c = s('circle', { cx: x(Math.min(400, Math.max(5, r.gsi_len))), cy: y(Math.min(400, Math.max(5, r.len))), r: 5,
      fill: r.split === 'test' ? 'var(--series-2)' : 'var(--series-1)', stroke: 'var(--surface-1)', 'stroke-width': 1.5, opacity: 0.9 });
    hover(c, () => `<b>${r.split === 'test' ? 'test' : 'tuning'} leg</b><br>GSI ${r.gsi_len} m · here ${r.len} m (${((r.len / r.gsi_len - 1) * 100).toFixed(0)} %)<br>height ${r.height} m · grid ${r.res} m · depth ${r.depth} m`);
    f.g.append(c);
  }
}

// ---------- stage 3: phantom shares with Wilson intervals
const PH: [string, string][] = [['has_sonar_length', 'Has a UKHO sonar length'], ['no_sonar_length', 'No sonar length'],
  ['unnamed_no_sonar', '… unnamed'], ['named_no_sonar', '… named'], ['no_sonar_last_detec<1990', '… last detected before 1990'],
  ['no_sonar_last_detec>=1990', '… last detected 1990 or later'], ['no_sonar_no_detec_year', '… no detection year']];
export function phantom(host: HTMLElement, groups: Record<string, { n: number; object_present: number; share: number | null; ci95: (number | null)[] }>) {
  const rows = PH.filter(([k]) => groups[k] && groups[k].n > 0);
  const f = frame(host, 560, 40 + rows.length * 34, { t: 10, r: 20, b: 40, l: 210 }, 'Share of charted points with an object on the seabed');
  const x = linear(0, 1, 0, f.w), y = (i: number) => 14 + i * 34;
  axes(f, x, linear(0, 1, f.h, 0), 'share with an object ≥ 1 m high within 180 m', '', (v) => `${Math.round(v * 100)} %`, () => '', [0, .25, .5, .75, 1], []);
  rows.forEach(([k, label], i) => {
    const gr = groups[k];
    const cls = k === 'has_sonar_length' ? '--series-1' : '--series-2';
    f.g.append(s('text', { x: -10, y: y(i) + 4, 'text-anchor': 'end', class: 'ink' }, `${label} (n=${gr.n})`));
    if (gr.ci95[0] != null) f.g.append(s('line', { x1: x(gr.ci95[0]!), x2: x(gr.ci95[1]!), y1: y(i), y2: y(i), stroke: `var(${cls})`, 'stroke-width': 2, 'stroke-linecap': 'round' }));
    if (gr.share != null) f.g.append(s('circle', { cx: x(gr.share), cy: y(i), r: 6, fill: `var(${cls})`, stroke: 'var(--surface-1)', 'stroke-width': 2 }));
    const hit = s('rect', { x: -f.m.l, y: y(i) - 15, width: f.w + f.m.l, height: 30, fill: 'transparent' });
    hover(hit, () => `<b>${label}</b><br>${gr.object_present} of ${gr.n} points show an object (${pct(gr.share)}; 95 % ${pct(gr.ci95[0])}–${pct(gr.ci95[1])})`);
    f.g.append(hit);
  });
}
