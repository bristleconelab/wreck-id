import './styles.css';
import { calibration, forest, histogram, phantom, ranks, scatter, type Stratum, type VRow, type Calib } from './charts';
import { compass } from './compass';
import { pct, css } from './svg';

const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const get = (p: string) => fetch(`data/${p}`).then((r) => { if (!r.ok) throw new Error(`${p}: ${r.status}`); return r.json(); });

// theme toggle (OS default, user choice wins)
$('theme').addEventListener('click', () => {
  const dark = matchMedia('(prefers-color-scheme: dark)').matches;
  const cur = document.documentElement.dataset.theme ?? (dark ? 'dark' : 'light');
  document.documentElement.dataset.theme = cur === 'dark' ? 'light' : 'dark';
  dispatchEvent(new Event('themechange'));
});

compass($('compass') as unknown as SVGSVGElement, $('decl') as HTMLInputElement, $('declv') as HTMLOutputElement, $('gap'));

function bind(k: string, v: string) { document.querySelectorAll(`[data-k="${k}"]`).forEach((e) => { e.textContent = v; }); }

// lazily start heavy things when they scroll into view
function whenVisible(el: Element, fn: () => void) {
  const io = new IntersectionObserver((es) => { if (es.some((e) => e.isIntersecting)) { io.disconnect(); fn(); } }, { rootMargin: '300px' });
  io.observe(el);
}

async function main() {
  const [sum, rat, cal, er, val] = await Promise.all([get('summary.json'), get('audit_ratios.json'), get('calibration.json'),
    get('expert_rank.json'), get('measure_validation.json')]);
  const s1 = sum.stage1, s2 = sum.stage2, s3 = sum.stage3;
  const comp = (s1.strata as Stratum[]).find((r) => r.name.startsWith('comparable('))!;
  bind('s1.n_named_region', s1.n_named_region.toLocaleString('en'));
  bind('s1.comparable_pct', pct(comp.est));
  bind('s1.comparable_ci', `(95 % interval ${pct(comp.ci[0])}–${pct(comp.ci[1])}, n = ${comp.n.toLocaleString('en')})`);
  bind('s1.se_pct', pct(s1.se)); bind('s1.sp_pct', pct(s1.sp)); bind('s1.n_gsi', `${s1.n_gsi_negatives}`);
  const t1 = s2.splitB_top1;
  bind('s2.top1_gain', `+${Math.round(((t1.clean_q31 - t1.upstream_q31) / t1.upstream_q31) * 100)} %`);
  bind('s2.n', `${s2.n_splitB}`); bind('s2.expert_n', `${s2.expert_n}`);
  const tv = s3.validation.test, ph = s3.phantom.unnamed_no_sonar;
  bind('s3.phantom_pct', pct(ph.share));
  bind('s3.phantom_ci', `(95 % interval ${pct(ph.ci95[0])}–${pct(ph.ci95[1])}, n = ${ph.n}, Irish waters)`);
  bind('s3.test_legs_n', `${tv.n}`); bind('s3.test_detect', pct(tv.detected / tv.n)); bind('s3.test_w20', pct(tv.within20 / tv.detected));

  histogram($('hist'), rat.expert.confirmed, rat.expert.rejected, rat.rule.long, rat.rule.short);
  forest($('forest'), s1.strata);
  const v = cal.variants;
  const drawCal = () => {
    const q = ($('calib-q') as HTMLSelectElement).value;
    calibration($('calib'), [{ name: 'size from tonnage (before)', cls: '--series-2', bins: v[`upstream_${q}`].calibration as Calib[] },
      { name: 'expert-calibrated size (this work)', cls: '--series-1', bins: v[`clean_${q}`].calibration as Calib[] }]);
  };
  $('calib-q').addEventListener('change', drawCal);
  drawCal();
  ranks($('ranks'), er.ranks, er.n);
  scatter($('scatter'), val.rows as VRow[]);
  phantom($('phantom'), s3.phantom);

  const q31 = $('q31');
  if (v.clean_q31 && v.upstream_q31) {
    const band = (c: Calib[], lo: number) => c.find((b) => b.lo === lo) ?? { n: 0, correct: 0, lo, hi: 0 };
    const b3 = band(v.clean_q31.calibration, 0.3);
    q31.innerHTML = `<b>What this does and does not buy.</b> Most WWI losses are probably not among the charted wrecks at all (the realistic setting assumes ${Math.round(v.clean_q31.q * 100)} % are). `
      + `There, the size term ranks the right wreck first more often (<b>${v.upstream_q31.top1} → ${v.clean_q31.top1}</b> over ${v.clean_q31.n} held-out losses × 10 draws), `
      + `but it is <b>over-confident</b>: of pairs it puts at 0.3–0.5, only ${pct(b3.n ? b3.correct / b3.n : null)} were right. After calibration, unfound losses with a candidate at 0.3 or more: `
      + `<b>${v.upstream_q31.listed} → ${v.clean_q31.listed}</b>. Those pairs are not listed here; they need an archaeologist and a dive, not a web page.`;
  } else {
    q31.innerHTML = '<b>Note.</b> The calibration under a realistic share of findable losses is still running and will appear here.';
  }

  // maps
  whenVisible($('map-audit'), async () => { const { auditMap } = await import('./maps'); auditMap($('map-audit'), 'data/audit_hex.geojson'); });
  whenVisible($('map-phantom'), async () => { const { phantomMap } = await import('./maps'); phantomMap($('map-phantom'), 'data/phantom_hex.geojson'); });

  // 3D
  whenVisible($('three'), async () => {
    const idx = await get('wrecks3d/index.json') as { slug: string; name: string; lost: string; depth_m: number; gsi_len: number; gsi_wid: number; len: number; wid: number; height: number; res: number }[];
    if (!idx.length) return;
    const { WreckView } = await import('./wreck3d');
    const view = new WreckView($('three'));
    const paint = () => view.setBackground(css('--surface-2') || '#1d252c');
    paint(); addEventListener('themechange', paint);
    const pick = $('wreck-pick') as HTMLSelectElement;
    pick.replaceChildren(...idx.map((w) => new Option(`${w.name}${w.lost ? ` (${w.lost.slice(0, 4)})` : ''}`, w.slug)));
    const facts = $('wreck-facts');
    const load = async () => {
      const w = idx.find((x) => x.slug === pick.value)!;
      view.show(await get(`wrecks3d/${w.slug}.json`));
      facts.innerHTML = `<dt>Lost</dt><dd>${w.lost || '–'}</dd><dt>Water depth</dt><dd>${w.depth_m} m</dd><dt>Grid</dt><dd>${w.res} m cells</dd>`
        + `<dt>Length</dt><dd>${w.len} m here · ${w.gsi_len} m GSI</dd><dt>Width</dt><dd>${w.wid} m here · ${w.gsi_wid || '–'} m GSI</dd>`
        + `<dt>Height</dt><dd>${w.height} m above seabed</dd>`;
    };
    pick.addEventListener('change', load);
    ($('exag') as HTMLInputElement).addEventListener('change', (e) => view.setExaggeration((e.target as HTMLInputElement).checked ? 3 : 1));
    await load();
  });

  addEventListener('themechange', () => {
    histogram($('hist'), rat.expert.confirmed, rat.expert.rejected, rat.rule.long, rat.rule.short);
  });
}

main().catch((e) => { console.error(e); document.querySelector('.hero .note')!.textContent = `Could not load the data: ${e.message}`; });
