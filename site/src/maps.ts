import * as maplibregl from 'maplibre-gl';
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?url';

maplibregl.setWorkerUrl(workerUrl);

const BATHY = 'https://tiles.emodnet-bathymetry.eu/2020/baselayer/web_mercator/{z}/{x}/{y}.png';
const ATTR = 'Bathymetry © <a href="https://emodnet.ec.europa.eu/en/bathymetry">EMODnet Bathymetry Consortium</a> (CC BY 4.0) · wrecks: UKHO via EMODnet Human Activities (OGL v3) · seabed checks: INFOMAR (CC BY 4.0)';
// sequential ramps (one hue, light -> dark), dataviz reference blue; orange for the second map
const BLUE = ['#cce3fd', '#9dc8f7', '#6aabf1', '#338ced', '#2370cd', '#1757ac', '#0e3d7e'];
const ORANGE = ['#fde3d3', '#fbc4a2', '#f7a06f', '#f47230', '#d95a1a', '#b34510', '#82300a'];

function legend(host: HTMLElement, title: string, ramp: string[], lo: string, hi: string) {
  const el = document.createElement('div');
  el.className = 'maplegend';
  el.innerHTML = `<div>${title}</div><div class="ramp" style="background:linear-gradient(90deg,${ramp.join(',')})"></div><div class="ends"><span>${lo}</span><span>${hi}</span></div>`;
  host.append(el);
}

function base(container: HTMLElement, center: [number, number], zoom: number) {
  return new maplibregl.Map({
    container, center, zoom, minZoom: 3.5, maxZoom: 9, attributionControl: { compact: true, customAttribution: ATTR },
    style: {
      version: 8,
      sources: { bathy: { type: 'raster', tiles: [BATHY], tileSize: 256, maxzoom: 9 } },
      layers: [{ id: 'bg', type: 'background', paint: { 'background-color': '#0f1418' } },
        { id: 'bathy', type: 'raster', source: 'bathy', paint: { 'raster-saturation': -0.85, 'raster-opacity': 0.75, 'raster-brightness-max': 0.8 } }],
    },
    cooperativeGestures: true,
  });
}

function tipOn(map: maplibregl.Map, layer: string, html: (p: Record<string, number>) => string) {
  const popup = new maplibregl.Popup({ closeButton: false, closeOnClick: false, className: 'hexpop' });
  map.on('mousemove', layer, (e: maplibregl.MapLayerMouseEvent) => {
    const f = e.features?.[0];
    if (!f) return;
    map.getCanvas().style.cursor = 'default';
    popup.setLngLat(e.lngLat).setHTML(html(f.properties as Record<string, number>)).addTo(map);
  });
  map.on('mouseleave', layer, () => popup.remove());
}

export function auditMap(el: HTMLElement, url: string) {
  const map = base(el, [-4.5, 54.5], 4.6);
  map.addControl(new maplibregl.NavigationControl({ showCompass: false }));
  map.on('load', () => {
    map.addSource('hex', { type: 'geojson', data: url });
    map.addLayer({ id: 'hex', type: 'fill', source: 'hex', paint: {
      'fill-color': ['interpolate', ['linear'], ['get', 'share'], 0, BLUE[0], 0.1, BLUE[1], 0.2, BLUE[2], 0.3, BLUE[3], 0.4, BLUE[4], 0.6, BLUE[5], 0.8, BLUE[6]],
      'fill-opacity': 0.85 } });
    map.addLayer({ id: 'hex-line', type: 'line', source: 'hex', paint: { 'line-color': '#0f1418', 'line-width': 0.8 } });
    tipOn(map, 'hex', (p) => `<b>${p.flagged} of ${p.n}</b> checkable named wrecks flagged (${Math.round(p.share * 100)} %)<br>${p.possibly} carry “(POSSIBLY)”`);
  });
  legend(el, 'share of named wrecks flagged', BLUE, '0 %', '≥ 80 %');
  return map;
}

export function phantomMap(el: HTMLElement, url: string) {
  const map = base(el, [-7.8, 53.2], 5.4);
  map.addControl(new maplibregl.NavigationControl({ showCompass: false }));
  map.on('load', () => {
    map.addSource('hex', { type: 'geojson', data: url });
    map.addLayer({ id: 'hex', type: 'fill', source: 'hex', paint: {
      'fill-color': ['interpolate', ['linear'], ['-', 1, ['/', ['get', 'present'], ['get', 'n']]], 0, ORANGE[0], 0.25, ORANGE[2], 0.5, ORANGE[3], 0.75, ORANGE[5], 1, ORANGE[6]],
      'fill-opacity': 0.85 } });
    map.addLayer({ id: 'hex-line', type: 'line', source: 'hex', paint: { 'line-color': '#0f1418', 'line-width': 0.8 } });
    tipOn(map, 'hex', (p) => `<b>${p.n}</b> charted points without a sonar length<br>${p.present} show an object, ${p.n - p.present} empty seabed`);
  });
  legend(el, 'share of points with empty seabed', ORANGE, '0 %', '100 %');
  return map;
}
