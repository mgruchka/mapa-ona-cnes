import * as maplibregl from './vendor/maplibre-gl.mjs';

const elements = Object.fromEntries(['municipio', 'total', 'acreditados', 'busca', 'so-acreditados', 'servico-ona', 'aviso', 'lista', 'detalhes'].map(id => [id, document.getElementById(id)]));
const numberFormat = new Intl.NumberFormat('pt-BR');
let municipalities = [];
let stateEstablishments = [];
let establishments = [];
let byCnes = new Map();
let selection = 0;

const map = new maplibregl.Map({
  container: 'mapa',
  style: {
    version: 8,
    sources: { basemap: { type: 'raster', tiles: ['https://tile.openstreetmap.org/{z}/{x}/{y}.png'], tileSize: 256, attribution: '© OpenStreetMap contributors' } },
    layers: [{ id: 'basemap', type: 'raster', source: 'basemap' }]
  },
  center: [-48.5, -22.65], zoom: 6,
  maxBounds: [[-54.6, -26.6], [-42.7, -18.2]],
  attributionControl: true
});
map.addControl(new maplibregl.NavigationControl(), 'top-right');

function collection(features) { return { type: 'FeatureCollection', features }; }
function unitFeatures(rows) {
  return collection(rows.filter(row => row.coordenadas).map(row => ({
    type: 'Feature', geometry: { type: 'Point', coordinates: row.coordenadas },
    properties: { cnes: row.cnes, acreditado: row.servicos.length > 0 ? 1 : 0 }
  })));
}
function setStatus(message) { elements.aviso.textContent = message; }

map.on('load', () => {
  map.addSource('unidades', { type: 'geojson', data: collection([]), cluster: true, clusterRadius: 42, clusterMaxZoom: 13 });
  map.addLayer({ id: 'grupos', type: 'circle', source: 'unidades', maxzoom: 14, filter: ['has', 'point_count'], paint: {
    'circle-color': '#2166b1', 'circle-opacity': .92,
    'circle-radius': ['interpolate', ['linear'], ['zoom'], 6, 20, 13, 12],
    'circle-stroke-color': '#fff', 'circle-stroke-width': 2
  }});
  map.addLayer({ id: 'grupo-contagem', type: 'symbol', source: 'unidades', maxzoom: 14, filter: ['has', 'point_count'], layout: {
    'text-field': ['get', 'point_count_abbreviated'], 'text-size': 12
  }, paint: { 'text-color': '#fff' } });
  map.addLayer({ id: 'grupo-unitario', type: 'circle', source: 'unidades', maxzoom: 14, filter: ['!', ['has', 'point_count']], paint: {
    'circle-color': '#2166b1', 'circle-opacity': .92,
    'circle-radius': ['interpolate', ['linear'], ['zoom'], 6, 20, 13, 12],
    'circle-stroke-color': '#fff', 'circle-stroke-width': 2
  }});
  map.addLayer({ id: 'grupo-unitario-contagem', type: 'symbol', source: 'unidades', maxzoom: 14, filter: ['!', ['has', 'point_count']], layout: {
    'text-field': '1', 'text-size': 12
  }, paint: { 'text-color': '#fff' } });
  map.addLayer({ id: 'unidades-cinza', type: 'circle', source: 'unidades', minzoom: 14, filter: ['all', ['!', ['has', 'point_count']], ['==', ['get', 'acreditado'], 0]], paint: {
    'circle-color': '#687d81', 'circle-radius': 6.5,
    'circle-opacity': .93, 'circle-stroke-color': '#fff', 'circle-stroke-width': 1.5
  }});
  map.addLayer({ id: 'unidades-verde', type: 'circle', source: 'unidades', minzoom: 14, filter: ['all', ['!', ['has', 'point_count']], ['==', ['get', 'acreditado'], 1]], paint: {
    'circle-color': '#16834b', 'circle-radius': 10,
    'circle-opacity': .97, 'circle-stroke-color': '#fff', 'circle-stroke-width': 2
  }});
  map.on('click', async event => {
    const feature = map.queryRenderedFeatures(event.point, { layers: ['unidades-verde', 'unidades-cinza', 'grupos', 'grupo-unitario'] })[0];
    if (!feature) return;
    if (feature.properties.cluster_id !== undefined) {
      const zoom = await map.getSource('unidades').getClusterExpansionZoom(feature.properties.cluster_id);
      map.easeTo({ center: feature.geometry.coordinates, zoom: Math.max(zoom, map.getZoom() + 1) });
    } else if (map.getZoom() < 14) {
      map.easeTo({ center: feature.geometry.coordinates, zoom: 14 });
    } else {
      showUnit(feature.properties.cnes);
    }
  });
  for (const layer of ['unidades-cinza', 'unidades-verde', 'grupos', 'grupo-unitario']) {
    map.on('mouseenter', layer, () => { map.getCanvas().style.cursor = 'pointer'; });
    map.on('mouseleave', layer, () => { map.getCanvas().style.cursor = ''; });
  }
  loadIndex();
});

async function loadIndex() {
  try {
    const response = await fetch('data/municipios.json');
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    municipalities = await response.json();
    for (const item of municipalities) {
      const option = document.createElement('option');
      option.value = item.municipio;
      option.textContent = item.municipio;
      elements.municipio.append(option);
    }
    elements.total.textContent = numberFormat.format(municipalities.reduce((sum, item) => sum + item.total, 0));
    elements.acreditados.textContent = numberFormat.format(municipalities.reduce((sum, item) => sum + item.acreditados, 0));
    const stateResponse = await fetch('data/estado_todos.json');
    if (!stateResponse.ok) throw new Error(`HTTP ${stateResponse.status}`);
    stateEstablishments = await stateResponse.json();
    const services = [...new Set(stateEstablishments.flatMap(row => row.servicos.map(service => service.servico.trim())))].sort((a, b) => a.localeCompare(b, 'pt-BR'));
    for (const service of services) {
      const option = document.createElement('option');
      option.value = service;
      option.textContent = service;
      elements['servico-ona'].append(option);
    }
    elements['servico-ona'].disabled = false;
    const requested = new URLSearchParams(location.search).get('municipio');
    if (municipalities.some(item => item.municipio === requested)) {
      elements.municipio.value = requested;
    }
    selectMunicipality();
  } catch (error) { setStatus(`Não foi possível carregar os dados: ${error.message}`); }
}

async function selectMunicipality() {
  const current = ++selection;
  const item = municipalities.find(entry => entry.municipio === elements.municipio.value);
  const url = new URL(location.href);
  if (item) url.searchParams.set('municipio', item.municipio);
  else url.searchParams.delete('municipio');
  history.replaceState(null, '', url);
  establishments = [];
  byCnes = new Map();
  elements.busca.value = '';
  elements.busca.disabled = false;
  elements['so-acreditados'].checked = false;
  elements['so-acreditados'].disabled = false;
  elements.lista.replaceChildren();
  map.getSource('unidades').setData(collection([]));
  if (!item) {
    establishments = stateEstablishments;
    byCnes = new Map(establishments.map(row => [row.cnes, row]));
    elements.total.textContent = numberFormat.format(municipalities.reduce((sum, entry) => sum + entry.total, 0));
    elements.acreditados.textContent = numberFormat.format(municipalities.reduce((sum, entry) => sum + entry.acreditados, 0));
    map.flyTo({ center: [-48.5, -22.65], zoom: 6 });
    updateResults();
    return;
  }
  setStatus('Carregando estabelecimentos…');
  try {
    const response = await fetch(`data/${item.arquivo}`);
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const rows = await response.json();
    if (current !== selection) return;
    establishments = rows;
    byCnes = new Map(rows.map(row => [row.cnes, row]));
    elements.total.textContent = numberFormat.format(item.total);
    elements.acreditados.textContent = numberFormat.format(item.acreditados);
    map.flyTo({ center: item.centro || [-48.5, -22.65], zoom: item.total > 1000 ? 10 : 12 });
    updateResults();
  } catch (error) { setStatus(`Não foi possível carregar o município: ${error.message}`); }
}

function updateResults() {
  const search = elements.busca.value.trim().toLocaleLowerCase('pt-BR');
  const accreditedOnly = elements['so-acreditados'].checked;
  const selectedService = elements['servico-ona'].value;
  const rows = establishments.filter(row => (!accreditedOnly || row.servicos.length) &&
    (!selectedService || (row.servicos.length
      ? row.servicos.some(service => service.servico.trim() === selectedService)
      : row.compativeis.includes(selectedService))) &&
    (!search || `${row.nome} ${row.cnes} ${row.endereco} ${row.municipio || ''}`.toLocaleLowerCase('pt-BR').includes(search)));
  map.getSource('unidades').setData(unitFeatures(rows));
  const missing = rows.filter(row => !row.coordenadas).length;
  setStatus(`${numberFormat.format(rows.length)} unidades no filtro. ${missing ? `${missing} sem ponto preciso, disponíveis na lista.` : ''}`);
  elements.lista.replaceChildren();
  for (const row of rows.slice(0, 100)) {
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = row.nome;
    const sub = document.createElement('small');
    sub.textContent = `CNES ${row.cnes}${row.servicos.length ? ' · ONA' : ''}`;
    button.append(sub);
    button.addEventListener('click', () => showUnit(row.cnes));
    elements.lista.append(button);
  }
}

function showUnit(cnes) {
  const row = byCnes.get(cnes);
  if (!row) return;
  const panel = elements.detalhes;
  panel.replaceChildren();
  const heading = document.createElement('h2');
  heading.textContent = row.nome;
  panel.append(heading);
  for (const value of [row.tipo, row.municipio, `${row.endereco} · CEP ${row.cep}`, `CNES ${row.cnes}`].filter(Boolean)) {
    const paragraph = document.createElement('p');
    paragraph.textContent = value;
    panel.append(paragraph);
  }
  const title = document.createElement('h3');
  title.textContent = row.servicos.length ? 'Serviços com vínculo ONA' : 'Acreditação ONA';
  panel.append(title);
  if (!row.servicos.length) {
    const paragraph = document.createElement('p');
    paragraph.textContent = 'Sem vínculo ONA identificado nesta consulta.';
    panel.append(paragraph);
    if (elements['servico-ona'].value && row.compativeis.includes(elements['servico-ona'].value)) {
      const compatibility = document.createElement('p');
      compatibility.textContent = `Tipo CNES compatível com ${elements['servico-ona'].value}. Compatibilidade estimada pelo cadastro, sem certificação ONA identificada.`;
      panel.append(compatibility);
    }
  }
  for (const service of row.servicos) {
    const section = document.createElement('div');
    section.className = 'service';
    for (const value of [service.servico, service.qualificacao, `${service.certificacao} · validade ${service.validade}`]) {
      const paragraph = document.createElement('p');
      paragraph.textContent = value;
      section.append(paragraph);
    }
    panel.append(section);
  }
  if (row.coordenadas) map.easeTo({ center: row.coordenadas, zoom: Math.max(map.getZoom() + 1, 16) });
}

elements.municipio.addEventListener('change', selectMunicipality);
elements.busca.addEventListener('input', updateResults);
elements['so-acreditados'].addEventListener('change', updateResults);
elements['servico-ona'].addEventListener('change', updateResults);

const main = document.querySelector('main');
const mapArea = document.querySelector('.map-area');
const fullscreenButton = document.getElementById('fullscreen-map');

new ResizeObserver(() => map.resize()).observe(mapArea);

function resizePane(side, requestedWidth) {
  const otherPane = document.getElementById(side === 'controls' ? 'detalhes' : 'filtros');
  const handle = document.getElementById(side === 'controls' ? 'resize-controls' : 'resize-details');
  const maximum = Math.max(220, main.clientWidth - otherPane.getBoundingClientRect().width - 320 - 16);
  const width = Math.min(maximum, Math.max(220, requestedWidth));
  main.style.setProperty(side === 'controls' ? '--controls-width' : '--details-width', `${width}px`);
  handle.setAttribute('aria-valuemin', '220');
  handle.setAttribute('aria-valuemax', String(Math.round(maximum)));
  handle.setAttribute('aria-valuenow', String(Math.round(width)));
}

for (const [side, handleId, paneId] of [
  ['controls', 'resize-controls', 'filtros'],
  ['details', 'resize-details', 'detalhes']
]) {
  const handle = document.getElementById(handleId);
  const pane = document.getElementById(paneId);
  handle.setAttribute('aria-valuenow', String(Math.round(pane.getBoundingClientRect().width)));
  handle.addEventListener('pointerdown', event => {
    if (event.button !== 0) return;
    const startX = event.clientX;
    const startWidth = pane.getBoundingClientRect().width;
    handle.setPointerCapture(event.pointerId);
    document.body.classList.add('resizing');
    const move = moveEvent => {
      const difference = moveEvent.clientX - startX;
      resizePane(side, startWidth + (side === 'controls' ? difference : -difference));
    };
    const finish = () => {
      handle.removeEventListener('pointermove', move);
      handle.removeEventListener('pointerup', finish);
      handle.removeEventListener('pointercancel', finish);
      handle.removeEventListener('lostpointercapture', finish);
      document.body.classList.remove('resizing');
    };
    handle.addEventListener('pointermove', move);
    handle.addEventListener('pointerup', finish);
    handle.addEventListener('pointercancel', finish);
    handle.addEventListener('lostpointercapture', finish);
  });
  handle.addEventListener('keydown', event => {
    if (!['ArrowLeft', 'ArrowRight'].includes(event.key)) return;
    event.preventDefault();
    const direction = event.key === 'ArrowRight' ? 1 : -1;
    resizePane(side, pane.getBoundingClientRect().width + (side === 'controls' ? direction : -direction) * 24);
  });
}

window.addEventListener('resize', () => {
  if (window.innerWidth <= 1000) return;
  resizePane('controls', document.getElementById('filtros').getBoundingClientRect().width);
  resizePane('details', document.getElementById('detalhes').getBoundingClientRect().width);
});

if (!mapArea.requestFullscreen) fullscreenButton.hidden = true;
fullscreenButton.addEventListener('click', async () => {
  try {
    if (document.fullscreenElement === mapArea) await document.exitFullscreen();
    else await mapArea.requestFullscreen();
  } catch (error) {
    setStatus(`Não foi possível abrir o mapa em tela cheia: ${error.message}`);
  }
});

document.addEventListener('fullscreenchange', () => {
  const expanded = document.fullscreenElement === mapArea;
  fullscreenButton.textContent = expanded ? 'Sair da tela cheia' : '⛶ Tela cheia';
  fullscreenButton.setAttribute('aria-label', expanded ? 'Sair da tela cheia' : 'Abrir mapa em tela cheia');
  map.resize();
});
