import * as maplibregl from 'maplibre-gl';
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?url';

maplibregl.setWorkerUrl(workerUrl);

const BATHY = 'https://tiles.emodnet-bathymetry.eu/2020/baselayer/web_mercator/{z}/{x}/{y}.png';
const ATTR = 'Bathymetry © <a href="https://emodnet.ec.europa.eu/en/bathymetry">EMODnet Bathymetry Consortium</a> (CC BY 4.0) · wrecks: UKHO via EMODnet Human Activities (OGL v3) · seabed checks: INFOMAR (CC BY 4.0)';
// sequential one-hue ramps, light -> dark
const PRUSSIAN = ['#e3ecf4', '#b9cfe2', '#8eb1cf', '#5f8fb8', '#3b6f9e', '#245e93', '#173f66'];
const OCHRE = ['#f6ecd6', '#ecd5a3', '#e0bb6e', '#d29a2a', '#b07d1a', '#8a6114', '#5f430e'];
const LOW_N = 8;

const PLACES: [string, number, number, boolean][] = [
  ['Ireland', -8.1, 53.2, true], ['Great Britain', -1.6, 52.7, true], ['Wales', -3.75, 52.25, true], ['Scotland', -4.3, 57.2, true],
  ['Irish Sea', -5.05, 53.75, false], ['Celtic Sea', -7.6, 50.9, false], ["St George's Channel", -5.75, 52.05, false],
  ['English Channel', -2.4, 50.15, false], ['North Sea', 2.2, 56.2, false], ['Atlantic Ocean', -11.3, 54.6, false],
  ['North Channel', -5.75, 55.35, false], ['Isle of Man', -4.52, 54.22, true],
];

type Line = { type: 'Feature'; properties: Record<string, never>; geometry: { type: 'LineString'; coordinates: number[][] } };
function graticule(): { type: 'FeatureCollection'; features: Line[] } {
  const feats: Line[] = [];
  for (let lon = -16; lon <= 6; lon += 2) feats.push({ type: 'Feature', properties: {}, geometry: { type: 'LineString', coordinates: [[lon, 46], [lon, 63]] } });
  for (let lat = 46; lat <= 62; lat += 2) feats.push({ type: 'Feature', properties: {}, geometry: { type: 'LineString', coordinates: [[-17, lat], [7, lat]] } });
  return { type: 'FeatureCollection', features: feats };
}

const fmtLon = (v: number) => (v === 0 ? '0°' : `${Math.abs(v)}°${v < 0 ? 'W' : 'E'}`);

/** Degree labels where the graticule meets the bottom and left edges (map is north-up and cannot rotate). */
function edgeLabels(map: maplibregl.Map, el: HTMLElement) {
  const layer = document.createElement('div');
  el.append(layer);
  const draw = () => {
    layer.replaceChildren();
    const W = el.clientWidth, H = el.clientHeight, c = map.getCenter();
    for (let lon = -16; lon <= 6; lon += 2) {
      const p = map.project([lon, c.lat]);
      if (p.x < 30 || p.x > W - 30) continue;
      const d = document.createElement('span');
      d.className = 'graticule-lab'; d.textContent = fmtLon(lon);
      d.style.left = `${p.x}px`; d.style.top = '4px'; d.style.transform = 'translateX(-50%)';
      layer.append(d);
    }
    for (let lat = 46; lat <= 62; lat += 2) {
      const p = map.project([c.lng, lat]);
      if (p.y < 20 || p.y > H - 40) continue;
      const d = document.createElement('span');
      d.className = 'graticule-lab'; d.textContent = `${lat}°N`;
      d.style.left = '4px'; d.style.top = `${p.y}px`; d.style.transform = 'translateY(-50%)';
      layer.append(d);
    }
  };
  map.on('move', draw);
  map.on('load', draw);
  new ResizeObserver(draw).observe(el);
}

function rose(el: HTMLElement) {
  const NS = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(NS, 'svg');
  svg.setAttribute('viewBox', '-40 -40 80 80');
  svg.setAttribute('class', 'rose');
  svg.setAttribute('aria-hidden', 'true');
  let inner = '<circle r="30" fill="var(--surface-1)" stroke="var(--rule-strong)" stroke-width="0.8"/><circle r="25" fill="none" stroke="var(--rule-strong)" stroke-width="0.4"/>';
  for (let d = 0; d < 360; d += 10) {
    const a = (d * Math.PI) / 180, l = d % 90 === 0 ? 6 : 3;
    inner += `<line x1="${(30 - l) * Math.sin(a)}" y1="${-(30 - l) * Math.cos(a)}" x2="${30 * Math.sin(a)}" y2="${-30 * Math.cos(a)}" stroke="var(--ink)" stroke-width="${d % 90 ? 0.5 : 0.9}"/>`;
  }
  inner += '<path d="M0,-24 L4,0 L0,4 L-4,0 Z" fill="var(--ink)"/><path d="M0,24 L4,0 L-4,0 Z" fill="none" stroke="var(--ink)" stroke-width="0.8"/>'
    + '<path d="M-24,0 L0,3 L0,-3 Z M24,0 L0,3 L0,-3 Z" fill="var(--ink-2)"/><text x="0" y="-32" text-anchor="middle" style="font:600 9px var(--serif);fill:var(--ink)">N</text>';
  svg.innerHTML = inner;
  el.append(svg);
}

type Key = { label: string; fill: string; stroke: string; r: number };
function cartouche(host: HTMLElement, title: string, keys: Key[], sub: string) {
  const el = document.createElement('div');
  el.className = 'cartouche';
  const dot = (k: Key) => `<svg width="14" height="14" viewBox="-7 -7 14 14" aria-hidden="true"><circle r="${k.r}" fill="${k.fill}" stroke="${k.stroke}" stroke-width="1"/></svg>`;
  el.innerHTML = `<div class="t">${title}</div>` + keys.map((k) => `<div class="mkey">${dot(k)}<span>${k.label}</span></div>`).join('')
    + `<div class="sub">${sub}</div>`;
  host.append(el);
}

function dark() {
  const t = document.documentElement.dataset.theme;
  return t ? t === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches;
}

function base(container: HTMLElement, center: [number, number], zoom: number) {
  const map = new maplibregl.Map({
    container, center, zoom, minZoom: 3.8, maxZoom: 9, attributionControl: { compact: true, customAttribution: ATTR },
    dragRotate: false, pitchWithRotate: false, cooperativeGestures: true,
    style: {
      version: 8,
      sources: { bathy: { type: 'raster', tiles: [BATHY], tileSize: 256, maxzoom: 9 }, grat: { type: 'geojson', data: graticule() } },
      layers: [
        { id: 'bg', type: 'background', paint: { 'background-color': '#e9e4d6' } },
        { id: 'bathy', type: 'raster', source: 'bathy', paint: { 'raster-saturation': -0.35, 'raster-contrast': -0.1, 'raster-brightness-min': 0.12 } },
        { id: 'grat', type: 'line', source: 'grat', paint: { 'line-color': '#3d4a55', 'line-width': 0.5, 'line-opacity': 0.45 } },
      ],
    },
  });
  map.touchZoomRotate.disableRotation();
  map.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'top-left');
  map.addControl(new maplibregl.ScaleControl({ unit: 'nautical', maxWidth: 120 }), 'bottom-right');
  const paint = () => {
    if (!map.isStyleLoaded()) return;
    const d = dark();
    map.setPaintProperty('bathy', 'raster-brightness-max', d ? 0.62 : 1);
    map.setPaintProperty('bathy', 'raster-saturation', d ? -0.55 : -0.35);
    map.setPaintProperty('grat', 'line-color', d ? '#c9d3da' : '#3d4a55');
    map.setPaintProperty('bg', 'background-color', d ? '#1b2934' : '#e9e4d6');
  };
  map.on('load', paint);
  addEventListener('themechange', paint);
  for (const [name, lon, lat, land] of PLACES) {
    const d = document.createElement('div');
    d.className = `place${land ? ' land' : ''}`;
    d.textContent = name;
    new maplibregl.Marker({ element: d }).setLngLat([lon, lat]).addTo(map);
  }
  edgeLabels(map, container);
  rose(container);
  return map;
}

function tipOn(map: maplibregl.Map, layer: string, html: (p: Record<string, number>) => string) {
  const popup = new maplibregl.Popup({ closeButton: false, closeOnClick: false, className: 'mappop' });
  map.on('mousemove', layer, (e: maplibregl.MapLayerMouseEvent) => {
    const f = e.features?.[0];
    if (!f) return;
    map.getCanvas().style.cursor = 'default';
    popup.setLngLat(e.lngLat).setHTML(html(f.properties as Record<string, number>)).addTo(map);
  });
  map.on('mouseleave', layer, () => popup.remove());
}

const RED = '#c9502e', SLATE = '#22303b', BLUE = '#245e93', GOLD = '#d29a2a';

function pointLayers(map: maplibregl.Map, url: string, key: string, on: { fill: string; r: number }, off: { fill: string; r: number; hollow: boolean }) {
  map.addSource('pts', { type: 'geojson', data: url });
  const rad = (r: number): maplibregl.ExpressionSpecification => ['interpolate', ['linear'], ['zoom'], 4, r * 0.75, 7, r * 1.6];
  map.addLayer({ id: 'pts-off', type: 'circle', source: 'pts', filter: ['==', ['get', key], 0], paint: {
    'circle-radius': rad(off.r), 'circle-color': off.hollow ? 'rgba(0,0,0,0)' : off.fill,
    'circle-stroke-color': off.hollow ? off.fill : 'rgba(251,249,242,0.75)', 'circle-stroke-width': off.hollow ? 1.2 : 0.6,
    'circle-opacity': 0.9, 'circle-stroke-opacity': 0.9 } });
  map.addLayer({ id: 'pts-on', type: 'circle', source: 'pts', filter: ['==', ['get', key], 1], paint: {
    'circle-radius': rad(on.r), 'circle-color': on.fill, 'circle-stroke-color': '#fbf9f2', 'circle-stroke-width': 0.8 } });
}

export function auditMap(el: HTMLElement, url: string) {
  const map = base(el, [-4.2, 54.0], 4.45);
  map.on('load', () => {
    pointLayers(map, url, 'f', { fill: RED, r: 3.4 }, { fill: SLATE, r: 2.3, hollow: false });
    const tip = (p: Record<string, number>) => (p.f ? '<b>Flagged</b>: sonar length inconsistent with the named ship' : 'Not flagged: sizes agree')
      + (p.p ? '<br>name carries “(POSSIBLY)”' : '');
    tipOn(map, 'pts-on', tip);
    tipOn(map, 'pts-off', tip);
  });
  cartouche(el, 'Size test of the name', [
    { label: 'flagged: size inconsistent', fill: RED, stroke: '#fbf9f2', r: 4 },
    { label: 'not flagged', fill: SLATE, stroke: '#fbf9f2', r: 3 },
  ], 'comparable named records; positions snapped to a 0.05° grid');
  return map;
}

export function phantomMap(el: HTMLElement, url: string) {
  const map = base(el, [-7.9, 53.3], 5.4);
  map.on('load', () => {
    pointLayers(map, url, 'o', { fill: GOLD, r: 3.6 }, { fill: BLUE, r: 2.6, hollow: true });
    const tip = (p: Record<string, number>) => (p.o ? '<b>Object</b> within 90 m of the charted point' : '<b>Nothing</b> above the thresholds within 90 m')
      + (p.d ? `<br>last detected ${p.d}` : '<br>no detection year');
    tipOn(map, 'pts-on', tip);
    tipOn(map, 'pts-off', tip);
  });
  cartouche(el, 'Charted points without a sonar length', [
    { label: 'object found within 90 m', fill: GOLD, stroke: '#fbf9f2', r: 4 },
    { label: 'nothing found', fill: 'none', stroke: BLUE, r: 3 },
  ], 'raw detections, before correction; positions snapped to a 0.05° grid');
  return map;
}
