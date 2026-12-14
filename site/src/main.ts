import './styles.css';
import { calibration, forest, histogram, phantom, ranks, scatter, type Calib, type CalSeries, type PhGroup, type Stratum, type VRow } from './charts';
import { compass } from './compass';
import { css, fmtInt, pct } from './svg';
import type { Grid } from './dtm';

const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const get = (p: string) => fetch(`data/${p}`).then((r) => { if (!r.ok) throw new Error(`${p}: ${r.status}`); return r.json(); });

// theme toggle (OS default, the reader's choice wins)
$('theme').addEventListener('click', () => {
  const dark = matchMedia('(prefers-color-scheme: dark)').matches;
  const cur = document.documentElement.dataset.theme ?? (dark ? 'dark' : 'light');
  document.documentElement.dataset.theme = cur === 'dark' ? 'light' : 'dark';
  dispatchEvent(new Event('themechange'));
});
matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => dispatchEvent(new Event('themechange')));

compass($('compass') as unknown as SVGSVGElement, $('decl') as HTMLInputElement, $('declv') as HTMLOutputElement, $('gap'));

function bind(k: string, v: string) { document.querySelectorAll(`[data-k="${k}"]`).forEach((e) => { e.textContent = v; }); }

function whenVisible(el: Element, fn: () => void) {
  const io = new IntersectionObserver((es) => { if (es.some((e) => e.isIntersecting)) { io.disconnect(); fn(); } }, { rootMargin: '300px' });
  io.observe(el);
}

const ci = (a: (number | null)[]) => `${pct(a[0])}–${pct(a[1])}`;
const pct1 = (v: number | null | undefined) => pct(v, 1);

async function main() {
  const [sum, rat, cal, er, val] = await Promise.all([get('summary.json'), get('audit_ratios.json'), get('calibration.json'),
    get('expert_rank.json'), get('measure_validation.json')]);
  const s1 = sum.stage1, s2 = sum.stage2, s3 = sum.stage3;
  const strata = s1.strata as Stratum[];
  const st = (n: string) => strata.find((r) => r.name === n)!;
  const comp = st('comparable(depth>=21m,not broken)'), plain = st('comparable_qual_NONE'), poss = st('comparable_qual_POSSIBLY');

  // ---- text bindings
  bind('s1.n_named_region', fmtInt(s1.n_named_region));
  bind('s1.n_checkable', fmtInt(s1.n_checkable));
  bind('s1.n_comparable', fmtInt(comp.n));
  bind('s1.raw_pct', pct(comp.flagged_share));
  bind('s1.comparable_pct', pct(comp.est));
  bind('s1.long_pct', pct(Math.exp(s1.thresholds.long) - 1));
  bind('s1.short_pct', pct(Math.exp(-s1.thresholds.short)));
  bind('s1.se_pct', pct(s1.se)); bind('s1.sp_pct', pct(s1.sp)); bind('s1.n_gsi', `${s1.n_gsi_negatives}`);
  bind('s1.n_expert_usable', `${s1.n_expert_usable}`);
  bind('s2.expert_n', `${s2.expert_n}`); bind('s2.n_pool', fmtInt(er.n_pool));
  const tv = s3.validation.test;
  bind('s3.test_n', `${tv.n}`); bind('s3.test_detect', pct(tv.detected / tv.n));
  bind('s3.test_w20', pct(tv.within20 / tv.detected)); bind('s3.test_w20_all', pct(tv.within20 / tv.n));
  const bc = s3.blank_control, kw = s3.known_wreck_detection;
  bind('s3.fp_txt', `hit rate ${pct(kw.share)} on ${kw.n} known wrecks; false alarms ${pct(bc.share)} on ${bc.n} blank points`);

  // ---- Table 1
  const sb = s2.splitB;
  const ph = s3.phantom as Record<string, PhGroup>;
  const rows: [string, string, string, string, string, string][] = [
    ['Named wrecks whose measured size contradicts the name', pct(comp.flagged_share), pct(comp.est), ci(comp.ci), fmtInt(comp.n),
      'Water deeper than 21 m, not noted as broken up; agreement with an expert size judgement'],
    ['   of which plain names', pct(plain.flagged_share), pct(plain.est), ci(plain.ci), fmtInt(plain.n), 'Same domain'],
    ['   of which names marked “(POSSIBLY)”', pct(poss.flagged_share), pct(poss.est), ci(poss.ci), fmtInt(poss.n), 'Same domain'],
    ['WWI losses whose true wreck ranks first: earlier model → this work', `${pct1(sb.upstream_q31.share)} → ${pct1(sb.lr_clean_ton_q31.share)}`,
      `upper bound ${pct1(sb.lr_clean_q31.share)}`, '–', `${fmtInt(sb.upstream_q31.present)}`,
      `Held-out losses with a known wreck, ${s2.n_splitB} losses × ${sb.upstream_q31.draws} draws, 31 % findable; count = losses whose wreck was present`],
    ['Test wrecks measured within 20 % of the surveyors’ length', pct(tv.within20 / tv.n), `${pct(tv.within20 / tv.detected)} of resolved`, '–', `${tv.n}`,
      'INFOMAR legs not used for tuning; Irish waters'],
    ['Charted points without a sonar length that show a wreck-sized object', pct(ph.no_sonar_length.share), pct(ph.no_sonar_length.real_object_share_est),
      ci(ph.no_sonar_length.real_object_ci95 ?? [null, null]), `${ph.no_sonar_length.n}`, 'Within 90 m of the charted point; adjusted for hit and false-alarm rates; Irish waters'],
    ['   last detected before 1990', pct(ph['no_sonar_last_detec<1990'].share), pct(ph['no_sonar_last_detec<1990'].real_object_share_est),
      ci(ph['no_sonar_last_detec<1990'].real_object_ci95 ?? [null, null]), `${ph['no_sonar_last_detec<1990'].n}`, 'Same'],
  ];
  const tb = $('table1').querySelector('tbody')!;
  tb.replaceChildren(...rows.map((r) => {
    const tr = document.createElement('tr');
    r.forEach((c, i) => {
      const td = document.createElement('td');
      td.textContent = c;
      if (i >= 1 && i <= 4) td.className = 'n';
      if (i === 5) td.className = 'note';
      if (i === 0) td.style.whiteSpace = 'pre-wrap';
      tr.append(td);
    });
    return tr;
  }));

  // ---- figures
  const drawAll = () => {
    histogram($('hist'), rat.expert.confirmed, rat.expert.rejected, rat.rule.long, rat.rule.short);
    forest($('forest'), strata);
    drawCal();
    ranks($('ranks'), er.ranks, er.n, [
      { key: 'pos', name: 'position only', fill: 'neutral' }, { key: 'pos+up', name: '+ earlier size model', fill: 's3' },
      { key: 'pos+clean_ton', name: '+ this work (length from tonnage)', fill: 's1' }, { key: 'pos+clean_reg', name: '+ upper bound (registered length)', fill: 'hs1' }]);
    scatter($('scatter'), val.rows as VRow[]);
    phantom($('phantom'), ph);
  };
  const v = cal.variants;
  const drawCal = () => {
    const q = ($('calib-q') as HTMLSelectElement).value;
    const series: CalSeries[] = [
      { name: 'earlier size model', color: 'var(--series-3)', style: 'square', bins: v[`upstream_${q}`].calibration as Calib[] },
      { name: 'this work (length from tonnage)', color: 'var(--series-1)', style: 'solid', bins: v[`lr_clean_ton_${q}`].calibration as Calib[] },
      { name: 'upper bound (registered length)', color: 'var(--series-1)', style: 'dash', bins: v[`lr_clean_${q}`].calibration as Calib[] },
    ];
    calibration($('calib'), series);
  };
  $('calib-q').addEventListener('change', drawCal);
  drawAll();
  addEventListener('themechange', drawAll);

  // ---- the honest note under Section II
  const up = v.upstream_q31, tn = v.lr_clean_ton_q31, rg = v.lr_clean_q31;
  const band = (c: Calib[], lo: number) => c.find((b) => b.lo === lo) ?? { n: 0, correct: 0, lo, hi: 0, mean_p: null };
  const b3 = band(tn.calibration, 0.3);
  $('q31').innerHTML = `<span class="label">What this buys.</span> Most WWI losses are probably not among the charted wrecks; the realistic setting assumes ${Math.round(tn.q * 100)} % are. `
    + `There, the true wreck ranks first for <b>${pct1(up.top1_share)}</b> of present losses with the earlier size model and <b>${pct1(tn.top1_share)}</b> with this work `
    + `(${up.top1} → ${tn.top1} of ${fmtInt(tn.present)} over ${tn.draws} draws); with registered lengths, which unfound losses do not have, ${pct1(rg.top1_share)}. `
    + `Of pairs this work puts at 0.3–0.5 (mean ${b3.mean_p ?? '–'}), ${b3.n ? pct(b3.correct / b3.n) : '–'} were right. `
    + `Unfound losses with a calibrated candidate at 0.3 or more: <b>${up.listed} → ${tn.listed}</b>. Those pairs are not listed here; they need an archaeologist and a dive, not a web page.`;

  // ---- maps
  whenVisible($('map-audit'), async () => { const { auditMap } = await import('./maps'); auditMap($('map-audit'), 'data/audit_points.geojson'); });
  whenVisible($('map-phantom'), async () => { const { phantomMap } = await import('./maps'); phantomMap($('map-phantom'), 'data/phantom_points.geojson'); });

  // ---- seabed plate (plan by default, oblique 3D on request)
  whenVisible($('stage'), async () => {
    const idx = await get('wrecks3d/index.json') as { slug: string; name: string; lost: string; depth_m: number; gsi_len: number; gsi_wid: number; len: number; wid: number; height: number; res: number }[];
    if (!idx.length) return;
    const { drawPlate } = await import('./dtm');
    const pick = $('wreck-pick') as HTMLSelectElement, canvas = $('dtm') as HTMLCanvasElement, three = $('three'), annot = $('annot') as HTMLInputElement;
    const b2 = $('v2d'), b3d = $('v3d'), readout = $('readout'), facts = $('wreck-facts');
    pick.replaceChildren(...idx.map((w) => new Option(`${w.name}${w.lost ? ` (${w.lost.slice(0, 4)})` : ''}`, w.slug)));
    let grid: Grid | undefined, hit: ((x: number, y: number) => { relief: number; east: number; north: number } | null) | undefined;
    let view: import('./wreck3d').WreckView | undefined;
    const info = () => idx.find((x) => x.slug === pick.value)!;
    const paint2d = () => { if (grid) { const w = info(); hit = drawPlate(canvas, grid, { name: w.name, lost: w.lost, depth_m: w.depth_m, len: w.len, wid: w.wid, res: w.res }, annot.checked); } };
    const mode3d = () => b3d.getAttribute('aria-pressed') === 'true';
    const load = async () => {
      const w = info();
      grid = await get(`wrecks3d/${w.slug}.json`) as Grid;
      paint2d();
      if (view && mode3d()) view.show(grid);
      facts.innerHTML = `<dt>Lost</dt><dd>${w.lost || '–'}</dd><dt>Water depth</dt><dd>${w.depth_m} m</dd><dt>Grid</dt><dd>${w.res} m cells</dd>`
        + `<dt>Length</dt><dd>${w.len} m here<br>${w.gsi_len} m GSI</dd><dt>Width</dt><dd>${w.wid} m here<br>${w.gsi_wid || '–'} m GSI</dd>`
        + `<dt>Height</dt><dd>${w.height} m above seabed</dd>`;
    };
    const setMode = async (three3d: boolean) => {
      b2.setAttribute('aria-pressed', String(!three3d)); b3d.setAttribute('aria-pressed', String(three3d));
      canvas.hidden = three3d; three.hidden = !three3d;
      if (three3d) {
        if (!view) {
          const { WreckView } = await import('./wreck3d');
          view = new WreckView(three);
          const bg = () => view!.setBackground(css('--surface-2') || '#ece6d6');
          bg(); addEventListener('themechange', bg);
        }
        view.resizeNow();
        if (grid) view.show(grid);
      } else paint2d();
    };
    b2.addEventListener('click', () => setMode(false));
    b3d.addEventListener('click', () => setMode(true));
    pick.addEventListener('change', load);
    annot.addEventListener('change', paint2d);
    new ResizeObserver(() => { if (!mode3d()) paint2d(); }).observe($('stage'));
    canvas.addEventListener('pointermove', (e) => {
      const r = canvas.getBoundingClientRect(), h = hit?.(e.clientX - r.left, e.clientY - r.top);
      readout.textContent = h ? `relief ${h.relief.toFixed(2)} m · ${Math.round(h.east)} m E, ${Math.round(h.north)} m N of the charted point` : 'Hover the plate to read the relief.';
    });
    await load();
  });
}

main().catch((e) => { console.error(e); document.querySelector('.status')!.textContent = `Could not load the data: ${e.message}`; });
