import * as maplibregl from './vendor/maplibre-gl.mjs';

const elements = Object.fromEntries(['municipio', 'total', 'acreditados', 'busca', 'so-acreditados', 'aviso', 'lista', 'detalhes'].map(id => [id, document.getElementById(id)]));
const numberFormat = new Intl.NumberFormat('pt-BR');
let municipalities = [];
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
function municipalityFeatures() {
  return collection(municipalities.filter(item => item.centro).map(item => ({
    type: 'Feature', geometry: { type: 'Point', coordinates: item.centro },
    properties: { municipio: item.municipio, total: item.total, acreditados: item.acreditados }
  })));
}
function unitFeatures(rows) {
  return collection(rows.filter(row => row.coordenadas).map(row => ({
    type: 'Feature', geometry: { type: 'Point', coordinates: row.coordenadas },
    properties: { cnes: row.cnes, acreditado: row.servicos.length > 0 ? 1 : 0 }
  })));
}
function setStatus(message) { elements.aviso.textContent = message; }

map.on('load', () => {
  map.addSource('municipios', { type: 'geojson', data: collection([]) });
  map.addSource('unidades', { type: 'geojson', data: collection([]), cluster: true, clusterRadius: 42, clusterMaxZoom: 13 });
  map.addLayer({ id: 'municipios', type: 'circle', source: 'municipios', paint: {
    'circle-color': '#18654b', 'circle-opacity': .78,
    'circle-radius': ['interpolate', ['linear'], ['get', 'total'], 1, 7, 30000, 28],
    'circle-stroke-color': '#fff', 'circle-stroke-width': 1.5
  }});
  map.addLayer({ id: 'grupos', type: 'circle', source: 'unidades', filter: ['has', 'point_count'], paint: {
    'circle-color': '#2d6256', 'circle-radius': ['step', ['get', 'point_count'], 16, 100, 23, 1000, 30],
    'circle-stroke-color': '#fff', 'circle-stroke-width': 1.5
  }});
  map.addLayer({ id: 'grupo-contagem', type: 'symbol', source: 'unidades', filter: ['has', 'point_count'], layout: {
    'text-field': ['get', 'point_count_abbreviated'], 'text-size': 12
  }, paint: { 'text-color': '#fff' } });
  map.addLayer({ id: 'unidades', type: 'circle', source: 'unidades', filter: ['!', ['has', 'point_count']], paint: {
    'circle-color': ['case', ['==', ['get', 'acreditado'], 1], '#16834b', '#687d81'],
    'circle-radius': ['case', ['==', ['get', 'acreditado'], 1], 7, 5],
    'circle-opacity': .85, 'circle-stroke-color': '#fff', 'circle-stroke-width': 1
  }});
  map.on('click', 'municipios', event => { elements.municipio.value = event.features[0].properties.municipio; selectMunicipality(); });
  map.on('click', 'unidades', event => showUnit(event.features[0].properties.cnes));
  map.on('click', 'grupos', async event => {
    const feature = event.features[0];
    const zoom = await map.getSource('unidades').getClusterExpansionZoom(feature.properties.cluster_id);
    map.easeTo({ center: feature.geometry.coordinates, zoom });
  });
  for (const layer of ['municipios', 'unidades', 'grupos']) {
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
    map.getSource('municipios').setData(municipalityFeatures());
    const requested = new URLSearchParams(location.search).get('municipio');
    if (municipalities.some(item => item.municipio === requested)) {
      elements.municipio.value = requested;
      selectMunicipality();
    }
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
  elements.busca.disabled = !item;
  elements['so-acreditados'].checked = false;
  elements['so-acreditados'].disabled = !item;
  elements.lista.replaceChildren();
  map.getSource('unidades').setData(collection([]));
  map.setLayoutProperty('municipios', 'visibility', item ? 'none' : 'visible');
  if (!item) {
    elements.total.textContent = numberFormat.format(municipalities.reduce((sum, entry) => sum + entry.total, 0));
    elements.acreditados.textContent = numberFormat.format(municipalities.reduce((sum, entry) => sum + entry.acreditados, 0));
    setStatus('Selecione um município para ver os estabelecimentos.');
    map.flyTo({ center: [-48.5, -22.65], zoom: 6 });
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
  const rows = establishments.filter(row => (!accreditedOnly || row.servicos.length) &&
    (!search || `${row.nome} ${row.cnes} ${row.endereco}`.toLocaleLowerCase('pt-BR').includes(search)));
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
  for (const value of [row.tipo, `${row.endereco} · CEP ${row.cep}`, `CNES ${row.cnes}`]) {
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
  if (row.coordenadas) map.easeTo({ center: row.coordenadas, zoom: Math.max(map.getZoom(), 14) });
}

elements.municipio.addEventListener('change', selectMunicipality);
elements.busca.addEventListener('input', updateResults);
elements['so-acreditados'].addEventListener('change', updateResults);
