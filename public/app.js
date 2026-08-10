// =================================================================
// 1. i18n -- dictionnaire UI + noms de region (source: GeoJSON)
// =================================================================
let currentLang = 'de';

const I18N = {
  de: {
    pageTitle: 'VHI-Überwachung nach Warnregion',
    headerHint: 'Klicken Sie auf eine Region der Karte für Details.',
    regionLabel: 'Region:',
    mapTitle: 'Aktueller Gesundheitszustand des Walds pro Region',
    forestTypeLabel: 'Waldtyp:',
    forestAll: 'Alle Wälder', forestBroadleaf: 'Laubwald', forestConifer: 'Nadelwald', forestMixed: 'Mischwald',
    indicatorLabel: 'Indikator:', indicatorVhi: 'Aktueller VHI', indicatorDeficit: 'Kumuliertes Defizit (Kategorien)',
    catBelowMedian: 'Unter dem Median', catMedianP90: 'Median–P90', catAboveP90: 'Über P90 (ungewöhnlich)', catRecord: 'Historischer Rekord',
    legendVhi: ['Extrem gestresst (<10)', 'Sehr gestresst (10-20)', 'Gestresst (20-30)', 'Leicht gestresst (30-40)', 'Normal (40-50)', 'Gut (50-60)', 'Exzellent (60-100)'],
    vhiLegend: ['Extrem gestresst (<10)', 'Sehr gestresst (10-20)', 'Gestresst (20-30)', 'Leicht gestresst (30-40)', 'Normal (40-50)', 'Gut (50-60)', 'Exzellent (60-100)'],
    deficitTitlePrefix: 'Kumuliertes Gesundheitsdefizit (VHI) —',
    strataTitle: 'Aufteilung nach Waldtyp (letzte verfügbare Analyse)',
    noStrataData: 'Noch keine Stratifizierungsdaten für diese Region.',
    noClimData: 'Referenzklimatologie nicht verfügbar.',
    climNoteTemplate: 'Schwarze Linie = geglätteter Median {period} (fest).',
    unreliableSuffix: '(interpoliert, mit Vorsicht zu interpretieren)',
    currentYearSuffix: '(laufendes Jahr)',
    monthAbbr: ['Jan', 'Feb', 'Mär', 'Apr', 'Mai', 'Jun', 'Jul', 'Aug', 'Sep', 'Okt', 'Nov', 'Dez'],
    xAxisTitle: 'Monat', yAxisDeficit: 'VHI-Defizit (Σ(40−VHI))',
    yAxisVhi: 'Mittlerer VHI (0-100)',
    unreliableData: 'unzuverlässige Daten',
    coverage: 'Abdeckung', daysLabel: 'Tage', pixelsLabel: 'Pixel', legendAbove: 'Über dem Median', legendBelow: 'Unter dem Median',
    dataDate: 'Datenstand:',
    backToMap: '↑ Karte',
    footerSource: 'Datenquelle: swissEO VHI, © Bundesamt für Landestopografie swisstopo | Waldgefahrenregionen: © Bundesamt für Umwelt (BAFU) | Kartenhintergrund: © swisstopo',
    footerDisclaimer: 'Dieses Dashboard ist ein persönliches Werkzeug auf Basis offener Daten (OGD) — keine offizielle Publikation von swisstopo oder BAFU.',
    footerVersion: 'Version',
    day: 'Tag', deficit: 'Defizit', median: 'Median',
    mapUnavailable: 'Karte nicht verfügbar. Verwenden Sie das Dropdown-Menü oben.',
    loadError: 'Daten konnten nicht geladen werden',
  },
  fr: {
    pageTitle: "Suivi du VHI par Région d'Alerte",
    headerHint: "Cliquez sur une région de la carte pour afficher son détail.",
    regionLabel: 'Région :',
    mapTitle: 'État de santé forestière actuel par région',
    forestTypeLabel: 'Type de forêt :',
    forestAll: 'Toutes forêts', forestBroadleaf: 'Feuillus', forestConifer: 'Résineux', forestMixed: 'Mixte',
    indicatorLabel: 'Indicateur :', indicatorVhi: 'VHI actuel', indicatorDeficit: 'Déficit cumulé (catégories)',
    catBelowMedian: 'Sous la médiane', catMedianP90: 'Médiane–P90', catAboveP90: 'Au-dessus du P90 (inhabituel)', catRecord: 'Record historique',
    legendVhi: ['Extrêmement stressé (<10)', 'Très stressé (10-20)', 'Stressé (20-30)', 'Légèrement stressé (30-40)', 'Normal (40-50)', 'Bon (50-60)', 'Excellent (60-100)'],
    deficitTitlePrefix: 'Déficit cumulé de santé forestière (VHI) —',
    strataTitle: 'Stratification par type de forêt (dernière analyse disponible)',
    noStrataData: 'Pas encore de données de stratification pour cette région.',
    noClimData: 'Climatologie de référence indisponible.',
    climNoteTemplate: 'Ligne noire = médiane lissée {period} (fixe).',
    unreliableSuffix: '(interpolé, à interpréter avec prudence)',
    currentYearSuffix: '(année en cours)',
    monthAbbr: ['Jan', 'Fév', 'Mar', 'Avr', 'Mai', 'Juin', 'Juil', 'Août', 'Sep', 'Oct', 'Nov', 'Déc'],
    xAxisTitle: 'Mois', yAxisDeficit: 'Déficit VHI (Σ(40−VHI))',
    yAxisVhi: 'VHI moyen (0-100)',
    unreliableData: 'donnée peu fiable',
    coverage: 'couverture', daysLabel: 'jours', pixelsLabel: 'pixels', legendAbove: 'Au-dessus de la médiane', legendBelow: 'Sous la médiane',
    dataDate: 'Données au :',
    backToMap: '↑ Carte',
    footerSource: 'Source des données : swissEO VHI, © Office fédéral de topographie swisstopo | Régions de danger forêt : © Office fédéral de l\'environnement (OFEV) | Fond de carte : © swisstopo',
    footerDisclaimer: 'Ce dashboard est un outil personnel utilisant des données ouvertes (OGD) — il ne constitue pas une publication officielle de swisstopo ou de l\'OFEV.',
    footerVersion: 'Version',
    day: 'Jour', deficit: 'Déficit', median: 'Médiane',
    mapUnavailable: 'Carte indisponible. Utilisez le menu déroulant ci-dessus.',
    loadError: 'Impossible de charger les données',
  },
  it: {
    pageTitle: "Monitoraggio VHI per regione di allerta",
    headerHint: "Clicca su una regione della mappa per i dettagli.",
    regionLabel: 'Regione:',
    mapTitle: 'Stato di salute forestale attuale per regione',
    forestTypeLabel: 'Tipo di bosco:',
    forestAll: 'Tutti i boschi', forestBroadleaf: 'Latifoglie', forestConifer: 'Conifere', forestMixed: 'Misto',
    indicatorLabel: 'Indicatore:', indicatorVhi: 'VHI attuale', indicatorDeficit: 'Deficit cumulato (categorie)',
    catBelowMedian: 'Sotto la mediana', catMedianP90: 'Mediana–P90', catAboveP90: 'Sopra il P90 (insolito)', catRecord: 'Record storico',
    legendVhi: ['Estremamente stressato (<10)', 'Molto stressato (10-20)', 'Stressato (20-30)', 'Leggermente stressato (30-40)', 'Normale (40-50)', 'Buono (50-60)', 'Eccellente (60-100)'],
    deficitTitlePrefix: 'Deficit cumulato di salute forestale (VHI) —',
    strataTitle: 'Stratificazione per tipo di bosco (ultima analisi disponibile)',
    noStrataData: 'Nessun dato di stratificazione ancora disponibile per questa regione.',
    noClimData: 'Climatologia di riferimento non disponibile.',
    climNoteTemplate: 'Linea nera = mediana levigata {period} (fissa).',
    unreliableSuffix: '(interpolato, da interpretare con cautela)',
    currentYearSuffix: "(anno in corso)",
    monthAbbr: ['Gen', 'Feb', 'Mar', 'Apr', 'Mag', 'Giu', 'Lug', 'Ago', 'Set', 'Ott', 'Nov', 'Dic'],
    xAxisTitle: 'Mese', yAxisDeficit: 'Deficit VHI (Σ(40−VHI))',
    yAxisVhi: 'VHI medio (0-100)',
    unreliableData: 'dato poco affidabile',
    coverage: 'copertura', daysLabel: 'giorni', pixelsLabel: 'pixel', legendAbove: 'Sopra la mediana', legendBelow: 'Sotto la mediana',
    dataDate: 'Dati aggiornati al:',
    backToMap: '↑ Mappa',
    footerSource: 'Fonte dei dati: swissEO VHI, © Ufficio federale di topografia swisstopo | Regioni di pericolo forestale: © Ufficio federale dell\'ambiente (UFAM) | Sfondo mappa: © swisstopo',
    footerDisclaimer: 'Questa dashboard è uno strumento personale basato su dati aperti (OGD) — non è una pubblicazione ufficiale di swisstopo o dell\'UFAM.',
    footerVersion: 'Versione',
    day: 'Giorno', deficit: 'Deficit', median: 'Mediana',
    mapUnavailable: 'Mappa non disponibile. Usa il menu a tendina qui sopra.',
    loadError: 'Impossibile caricare i dati',
  },
  en: {
    pageTitle: 'VHI Monitoring by Warning Region',
    headerHint: 'Click a region on the map to see its detail.',
    regionLabel: 'Region:',
    mapTitle: 'Current forest health status by region',
    forestTypeLabel: 'Forest type:',
    forestAll: 'All forests', forestBroadleaf: 'Broadleaf', forestConifer: 'Conifer', forestMixed: 'Mixed',
    indicatorLabel: 'Indicator:', indicatorVhi: 'Current VHI', indicatorDeficit: 'Cumulative deficit (categories)',
    catBelowMedian: 'Below median', catMedianP90: 'Median–P90', catAboveP90: 'Above P90 (unusual)', catRecord: 'Historical record',
    legendVhi: ['Extremely stressed (<10)', 'Very stressed (10-20)', 'Stressed (20-30)', 'Slightly stressed (30-40)', 'Normal (40-50)', 'Good (50-60)', 'Excellent (60-100)'],
    deficitTitlePrefix: 'Cumulative forest health deficit (VHI) —',
    strataTitle: 'Breakdown by forest type (latest available analysis)',
    noStrataData: 'No stratification data yet for this region.',
    noClimData: 'Reference climatology unavailable.',
    climNoteTemplate: 'Black line = smoothed median {period} (fixed).',
    unreliableSuffix: '(interpolated, interpret with caution)',
    currentYearSuffix: '(current year)',
    monthAbbr: ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'],
    xAxisTitle: 'Month', yAxisDeficit: 'VHI deficit (Σ(40−VHI))',
    yAxisVhi: 'Mean VHI (0-100)',
    unreliableData: 'unreliable data',
    coverage: 'coverage', daysLabel: 'days', pixelsLabel: 'pixels', legendAbove: 'Above median', legendBelow: 'Below median',
    dataDate: 'Data as of:',
    backToMap: '↑ Map',
    footerSource: 'Data source: swissEO VHI, © Federal Office of Topography swisstopo | Forest hazard regions: © Federal Office for the Environment (FOEN) | Basemap: © swisstopo',
    footerDisclaimer: 'This dashboard is a personal tool built on open data (OGD) — it is not an official publication of swisstopo or FOEN.',
    footerVersion: 'Version',
    day: 'Day', deficit: 'Deficit', median: 'Median',
    mapUnavailable: 'Map unavailable. Use the dropdown menu above.',
    loadError: 'Could not load data',
  },
};

function t(key) {
  return (I18N[currentLang] && I18N[currentLang][key]) || I18N.fr[key] || key;
}

// regionNamesByLang[lang][id] = nom, rempli depuis le GeoJSON au chargement
const regionNamesByLang = { de: {}, fr: {}, it: {}, en: {} };
function regionName(id) {
  return regionNamesByLang[currentLang][id] || regionNamesByLang.fr[id] || `Région ${id}`;
}

// =================================================================
// 2. Palette de couleurs par annee (stable, independante du nombre
//    d'annees affichees -- basee sur l'annee elle-meme, pas son index)
// =================================================================
const YEAR_COLOR_PALETTE = ['#1f77b4', '#ff7f0e', '#2ca02c', '#9467bd', '#8c564b', '#17becf', '#bcbd22', '#7f7f7f'];
function getYearColor(year) {
  const idx = Math.abs(parseInt(year) - 2018) % YEAR_COLOR_PALETTE.length;
  return YEAR_COLOR_PALETTE[idx];
}

const COVERAGE_FULL = 85;
const DASHBOARD_VERSION = 'V1';
let mapIndicator = 'deficit'; // 'vhi' | 'deficit'
let selectedMapForestType = 'global'; // 'global' | 'feuillus' | 'resineux'

let timeseriesData = {};
let stratifiedTimeseriesData = {}; // { regionId: { feuillus: {climatology, years}, resineux: {...} } }
let strataData = {};
let regionsGeoJSON = null;

let map = null;
let regionLayerGroup = null;
const layerByRegionId = {};
let selectedRegionId = null;

// =================================================================
// 3. Initialisation
// =================================================================
document.addEventListener('DOMContentLoaded', () => {
  initDashboard();

  document.getElementById('region-select')?.addEventListener('change', (e) => {
    selectRegion(e.target.value);
  });
  document.getElementById('map-indicator-select')?.addEventListener('change', (e) => {
    mapIndicator = e.target.value;
    buildLegend();
    if (regionLayerGroup) regionLayerGroup.eachLayer(l => l.setStyle(styleForFeature(l.feature)));
  });
  document.getElementById('map-forest-type-select')?.addEventListener('change', (e) => {
    selectedMapForestType = e.target.value;
    if (regionLayerGroup) regionLayerGroup.eachLayer(l => l.setStyle(styleForFeature(l.feature)));
  });
  document.getElementById('back-to-map-btn')?.addEventListener('click', () => {
    document.getElementById('map-section')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  });
  const indicatorSelectInit = document.getElementById('map-indicator-select');
  if (indicatorSelectInit) indicatorSelectInit.value = mapIndicator;
  document.getElementById('forest-type-select')?.addEventListener('change', updateStrataChart);
  document.getElementById('lang-select')?.addEventListener('change', (e) => {
    currentLang = e.target.value;
    applyStaticTranslations();
    populateRegionSelect();
    buildLegend();
    if (regionLayerGroup) regionLayerGroup.eachLayer(l => l.setStyle(styleForFeature(l.feature)));
    updateDeficitChart();
    updateStrataChart();
    updateDateBadge();
  });
});

function applyStaticTranslations() {
  document.title = t('pageTitle');
  const langSelect = document.getElementById('lang-select');
  if (langSelect && langSelect.value !== currentLang) langSelect.value = currentLang;

  const set = (id, text) => { const el = document.getElementById(id); if (el) el.textContent = text; };
  set('page-title', t('pageTitle'));
  set('header-hint', t('headerHint'));
  set('region-label', t('regionLabel'));
  set('map-title', t('mapTitle'));
  set('forest-type-label', t('forestTypeLabel'));
  set('strata-title', t('strataTitle'));

  const forestSelect = document.getElementById('forest-type-select');
  if (forestSelect) {
    const opts = forestSelect.options;
    if (opts[0]) opts[0].textContent = t('forestAll');
    if (opts[1]) opts[1].textContent = t('forestBroadleaf');
    if (opts[2]) opts[2].textContent = t('forestConifer');
    if (opts[3]) opts[3].textContent = t('forestMixed');
  }

  const indicatorSelect = document.getElementById('map-indicator-select');
  if (indicatorSelect) {
    const opts = indicatorSelect.options;
    if (opts[0]) opts[0].textContent = t('indicatorVhi');
    if (opts[1]) opts[1].textContent = t('indicatorDeficit');
  }

  const mapForestSelect = document.getElementById('map-forest-type-select');
  if (mapForestSelect) {
    const opts = mapForestSelect.options;
    if (opts[0]) opts[0].textContent = t('forestAll');
    if (opts[1]) opts[1].textContent = t('forestBroadleaf');
    if (opts[2]) opts[2].textContent = t('forestConifer');
  }

  set('panel-title-global', t('forestAll'));
  set('panel-title-feuillus', t('forestBroadleaf'));
  set('panel-title-resineux', t('forestConifer'));
  set('indicator-label', t('indicatorLabel'));
  set('back-to-map-btn', t('backToMap'));
  renderFooter();
}

function renderFooter() {
  const footer = document.getElementById('app-footer');
  if (!footer) return;
  footer.innerHTML = `
    <span class="footer-version">${t('footerVersion')} ${DASHBOARD_VERSION}</span>
    ${t('footerSource')}
    <div class="footer-disclaimer">${t('footerDisclaimer')}</div>
  `;
}

async function initDashboard() {
  try {
    const [tsResp, strataResp, geoResp, stratTsResp] = await Promise.all([
      fetch('data/processed/vhi_timeseries_by_region.json'),
      fetch('data/processed/vhi_stats_by_region_timeseries.json'),
      fetch('data/processed/gefahrenregionen_wgs84.json'),
      fetch('data/processed/vhi_stratified_timeseries_by_region.json'),
    ]);

    if (!tsResp.ok) throw new Error(`${t('loadError')} (${tsResp.status})`);
    timeseriesData = await tsResp.json();
    strataData = strataResp.ok ? await strataResp.json() : {};
    stratifiedTimeseriesData = stratTsResp.ok ? await stratTsResp.json() : {};

    if (geoResp.ok) {
      regionsGeoJSON = await geoResp.json();
      regionsGeoJSON.features.forEach(f => {
        const id = String(f.properties.ID);
        regionNamesByLang.de[id] = f.properties.name_de;
        regionNamesByLang.fr[id] = f.properties.name_fr;
        regionNamesByLang.it[id] = f.properties.name_it;
        regionNamesByLang.en[id] = f.properties.name_en;
      });
    }

    // Zones forestieres agregees (regroupement de plusieurs regions
    // d'alerte, cf. build_macro_region_csv.py) -- IDs 901-905
    const MACRO_NAMES = {
      "901": { de: "Jura", fr: "Jura", it: "Giura", en: "Jura" },
      "902": { de: "Mittelland", fr: "Plateau", it: "Altipiano", en: "Plateau" },
      "903": { de: "Voralpen", fr: "Préalpes", it: "Prealpi", en: "Prealps" },
      "904": { de: "Alpen", fr: "Alpes", it: "Alpi", en: "Alps" },
      "905": { de: "Alpensüdseite", fr: "Sud des Alpes", it: "Sudalpi", en: "Southern Alps" },
    };
    Object.entries(MACRO_NAMES).forEach(([id, names]) => {
      if (!timeseriesData[id]) return; // n'ajoute que si les donnees existent reellement
      regionNamesByLang.de[id] = `\u2605 ${names.de}`;
      regionNamesByLang.fr[id] = `\u2605 ${names.fr}`;
      regionNamesByLang.it[id] = `\u2605 ${names.it}`;
      regionNamesByLang.en[id] = `\u2605 ${names.en}`;
    });

    applyStaticTranslations();
    populateRegionSelect();

    if (regionsGeoJSON) {
      initMap();
    } else {
      document.getElementById('region-map').innerHTML =
        `<p style="padding:20px;color:#888;">${t('mapUnavailable')}</p>`;
    }

    const firstRegionId = Object.keys(timeseriesData).sort((a, b) => parseInt(a) - parseInt(b))[0];
    if (firstRegionId) {
      selectedRegionId = firstRegionId;
      const regionSelect = document.getElementById('region-select');
      if (regionSelect) regionSelect.value = firstRegionId;
      if (layerByRegionId[firstRegionId]) {
        layerByRegionId[firstRegionId].setStyle(styleForFeature(layerByRegionId[firstRegionId].feature));
      }
      updateDeficitChart();
      updateStrataChart();
    }

  } catch (error) {
    console.error("Erreur lors de l'initialisation :", error);
    const el = document.getElementById('deficit-chart');
    if (el) {
      el.innerHTML = `<p style="color:red;padding:20px;">${t('loadError')}: ${error.message}<br><br><em>Vérifiez que les scripts de build ont bien tourné, et utilisez Live Server pour éviter les blocages CORS.</em></p>`;
    }
  }
}

function populateRegionSelect() {
  const regionSelect = document.getElementById('region-select');
  if (!regionSelect) return;
  const previousValue = regionSelect.value;
  regionSelect.innerHTML = '';
  const sortedRegionIds = Object.keys(timeseriesData).sort((a, b) => parseInt(a) - parseInt(b));
  sortedRegionIds.forEach(regionId => {
    const option = document.createElement('option');
    option.value = regionId;
    option.textContent = `${regionName(regionId)} (${regionId})`;
    regionSelect.appendChild(option);
  });
  if (previousValue) regionSelect.value = previousValue;
}

// =================================================================
// 4. Carte Leaflet
// =================================================================
function capAvailability(value) {
  if (value === null || value === undefined) return null;
  return Math.max(0, Math.min(100, value));
}

// Renvoie l'entree de donnees (climatology + years) pour une region, selon
// le type de foret choisi pour la carte -- global vient de timeseriesData,
// feuillus/resineux de stratifiedTimeseriesData (schema identique).
function getMapRegionEntry(regionId) {
  if (selectedMapForestType === 'global') {
    return timeseriesData[regionId];
  }
  return stratifiedTimeseriesData[regionId]?.[selectedMapForestType];
}

function getLatestVHI(regionId) {
  const regionEntry = getMapRegionEntry(regionId);
  if (!regionEntry || !regionEntry.years) return { value: null, availability: null };

  const years = Object.keys(regionEntry.years).sort();
  const currentYear = years[years.length - 1];
  const series = regionEntry.years[currentYear];
  if (!series || !series.vhi_mean || !series.vhi_mean.length) return { value: null, availability: null };

  const i = series.vhi_mean.length - 1;
  return {
    value: series.vhi_mean[i],
    availability: capAvailability(series.availability_pct ? series.availability_pct[i] : null),
  };
}

// Categorise le deficit cumule de l'annee en cours par rapport a la
// climatologie 2018-2025 au MEME jour de l'annee (comparaison equitable,
// le deficit cumule croit naturellement au fil de la saison).
function getLatestDeficitCategory(regionId) {
  const regionEntry = getMapRegionEntry(regionId);
  if (!regionEntry || !regionEntry.years || !regionEntry.climatology) return { category: null, value: null };

  const years = Object.keys(regionEntry.years).sort();
  const currentYear = years[years.length - 1];
  const series = regionEntry.years[currentYear];
  if (!series || !series.deficit_cum || !series.deficit_cum.length) return { category: null, value: null };

  const i = series.deficit_cum.length - 1;
  const value = series.deficit_cum[i];
  const doy = series.day_of_year[i];

  const clim = regionEntry.climatology;
  const climIdx = clim.day_of_year.indexOf(doy);
  if (climIdx === -1) return { category: null, value };

  const median = clim.median[climIdx];
  const p90 = clim.p90[climIdx];
  const max = clim.max[climIdx];

  let category;
  if (value > max) category = 'record';
  else if (value > p90) category = 'above_p90';
  else if (value > median) category = 'median_p90';
  else category = 'below_median';

  return { category, value, median, p90, max };
}

const DEFICIT_CATEGORY_COLORS = {
  below_median: '#58d68d',
  median_p90: '#f4d03f',
  above_p90: '#e67e22',
  record: '#7b241c',
};
const DEFICIT_CATEGORY_I18N_KEY = {
  below_median: 'catBelowMedian',
  median_p90: 'catMedianP90',
  above_p90: 'catAboveP90',
  record: 'catRecord',
};

function getColorForDeficitCategory(category) {
  return DEFICIT_CATEGORY_COLORS[category] || '#cccccc';
}
function getLabelForDeficitCategory(category) {
  return category ? t(DEFICIT_CATEGORY_I18N_KEY[category]) : 'n/d';
}

function getColorForVHI(value) {
  if (value === null || value === undefined) return '#cccccc';
  if (value < 10) return '#7b241c';
  if (value < 20) return '#cb4335';
  if (value < 30) return '#e67e22';
  if (value < 40) return '#f4d03f';
  if (value < 50) return '#d4efdf';
  if (value < 60) return '#58d68d';
  return '#229954';
}

// Plus de bordure noire epaisse pour la region selectionnee -- juste une
// opacite de remplissage plus marquee, moins agressif visuellement.
function styleForFeature(feature) {
  const id = String(feature.properties.ID);
  const isSelected = id === selectedRegionId;

  let fillColor;
  if (mapIndicator === 'deficit') {
    const { category } = getLatestDeficitCategory(id);
    fillColor = getColorForDeficitCategory(category);
  } else {
    const { value } = getLatestVHI(id);
    fillColor = getColorForVHI(value);
  }

  return {
    fillColor,
    fillOpacity: isSelected ? 0.95 : 0.7,
    color: '#666666',
    weight: 1,
  };
}

function initMap() {
  map = L.map('region-map', { scrollWheelZoom: false }).setView([46.8, 8.2], 8);

  L.tileLayer('https://wmts.geo.admin.ch/1.0.0/ch.swisstopo.pixelkarte-grau/default/current/3857/{z}/{x}/{y}.jpeg', {
    attribution: '&copy; <a href="https://www.swisstopo.admin.ch">swisstopo</a>',
    maxZoom: 18,
  }).addTo(map);

  regionLayerGroup = L.geoJSON(regionsGeoJSON, {
    style: styleForFeature,
    onEachFeature: (feature, layer) => {
      const id = String(feature.properties.ID);
      layerByRegionId[id] = layer;

      layer.bindTooltip(() => {
        const name = regionName(id);
        const forestSuffix = selectedMapForestType !== 'global'
          ? ` (${t(selectedMapForestType === 'feuillus' ? 'forestBroadleaf' : 'forestConifer')})`
          : '';
        if (mapIndicator === 'deficit') {
          const { category, value, median, p90 } = getLatestDeficitCategory(id);
          const catLabel = getLabelForDeficitCategory(category);
          const valueText = value !== null && value !== undefined ? value.toFixed(0) : 'n/d';
          const medianText = median !== undefined ? median.toFixed(0) : 'n/d';
          return `<b>${name}${forestSuffix}</b> — ${t('deficit')}: ${valueText}<br>${catLabel} (${t('median')}: ${medianText}, P90: ${p90 !== undefined ? p90.toFixed(0) : 'n/d'})`;
        }
        const { value, availability } = getLatestVHI(id);
        const valueText = value !== null ? value.toFixed(0) : 'n/d';
        const availText = availability !== null ? `${availability.toFixed(0)}%` : 'n/d';
        const qualityWarning = availability !== null && availability < 50
          ? ` <span style="color:#c0392b;">(${t('unreliableData')})</span>`
          : '';
        return `<b>${name}${forestSuffix}</b> — VHI: ${valueText}<br>${t('coverage')}: ${availText}${qualityWarning}`;
      });

      layer.on('click', () => {
        selectRegion(id);
        document.getElementById('deficit-section')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
      });
      layer.on('mouseover', () => layer.setStyle({ weight: 2 }));
      layer.on('mouseout', () => layer.setStyle(styleForFeature(feature)));
    },
  }).addTo(map);

  // Ajuste le zoom sur l'etendue reelle des regions plutot qu'un
  // centre/zoom fixe -- evite que la carte soit tronquee selon la largeur
  // reelle du conteneur (grille 2 colonnes).
  map.fitBounds(regionLayerGroup.getBounds(), { padding: [10, 10] });

  // Leaflet peut mesurer un conteneur pas encore stabilise par la grille
  // CSS au moment de l'init -- invalidateSize corrige la taille apres coup.
  setTimeout(() => map.invalidateSize(), 0);
  window.addEventListener('resize', () => map.invalidateSize());

  buildLegend();
  updateDateBadge();
}

function getLatestDataDate() {
  let latest = null;
  Object.values(timeseriesData).forEach(entry => {
    const years = Object.keys(entry.years || {}).sort();
    const currentYear = years[years.length - 1];
    const dates = entry.years?.[currentYear]?.dates;
    if (dates && dates.length) {
      const last = dates[dates.length - 1];
      if (!latest || last > latest) latest = last;
    }
  });
  return latest;
}

function updateDateBadge() {
  const badge = document.getElementById('map-date-badge');
  if (!badge) return;
  const latest = getLatestDataDate();
  if (!latest) { badge.textContent = ''; return; }
  const [y, m, d] = latest.split('-');
  badge.textContent = `${t('dataDate')} ${d}.${m}.${y}`;
}

function buildLegend() {
  const legendEl = document.getElementById('map-legend');
  if (!legendEl) return;

  const vhiColors = ['#7b241c', '#cb4335', '#e67e22', '#f4d03f', '#d4efdf', '#58d68d', '#229954'];
  const classes = mapIndicator === 'deficit'
    ? [
        { key: t('catBelowMedian'), color: DEFICIT_CATEGORY_COLORS.below_median },
        { key: t('catMedianP90'), color: DEFICIT_CATEGORY_COLORS.median_p90 },
        { key: t('catAboveP90'), color: DEFICIT_CATEGORY_COLORS.above_p90 },
        { key: t('catRecord'), color: DEFICIT_CATEGORY_COLORS.record },
      ]
    : t('legendVhi').map((label, i) => ({ key: label, color: vhiColors[i] }));

  legendEl.innerHTML = classes.map(c =>
    `<span class="legend-item"><span class="legend-swatch" style="background:${c.color}"></span>${c.key}</span>`
  ).join('');
}

// =================================================================
// 5. Selection de region
// =================================================================
function selectRegion(regionId) {
  if (!regionId || !timeseriesData[regionId]) return;

  const previousId = selectedRegionId;
  selectedRegionId = regionId;

  const regionSelect = document.getElementById('region-select');
  if (regionSelect && regionSelect.value !== regionId) {
    regionSelect.value = regionId;
  }

  if (regionLayerGroup) {
    if (previousId && layerByRegionId[previousId]) {
      layerByRegionId[previousId].setStyle(styleForFeature(layerByRegionId[previousId].feature));
    }
    if (layerByRegionId[regionId]) {
      layerByRegionId[regionId].setStyle(styleForFeature(layerByRegionId[regionId].feature));
    }
  }

  updateDeficitChart();
  updateStrataChart();
}

// =================================================================
// 6. Fan chart climatologique
// =================================================================
function monthTicks() {
  return {
    tickvals: [1, 32, 60, 91, 121, 152, 182, 213, 244, 274, 305, 335],
    ticktext: t('monthAbbr'),
  };
}

function dayOfYearToLabel(doy) {
  const d = new Date(Date.UTC(2001, 0, doy)); // annee de reference non-bissextile
  const dd = String(d.getUTCDate()).padStart(2, '0');
  const mm = String(d.getUTCMonth() + 1).padStart(2, '0');
  return `${dd}.${mm}`;
}

// Aligne une serie annuelle (potentiellement avec des trous) sur le domaine
// complet jour-de-l'annee de la climatologie -- null la ou aucune donnee.
function alignToClimatology(climDoy, yearDoy, yearValues) {
  const lookup = new Map(yearDoy.map((d, i) => [d, yearValues[i]]));
  return climDoy.map(d => lookup.has(d) ? lookup.get(d) : null);
}

// Comble les trous INTERNES par interpolation lineaire (entre deux valeurs
// connues) -- laisse les trous en fin de serie (pas encore de donnee) tels
// quels, ils sont geres separement par la troncature a maxDoy.
function interpolateInternalGaps(arr) {
  const result = arr.slice();
  let lastValidIdx = null;
  for (let i = 0; i < result.length; i++) {
    if (result[i] !== null) {
      if (lastValidIdx !== null && i - lastValidIdx > 1) {
        const startVal = result[lastValidIdx];
        const endVal = result[i];
        const steps = i - lastValidIdx;
        for (let k = 1; k < steps; k++) {
          result[lastValidIdx + k] = startVal + (endVal - startVal) * (k / steps);
        }
      }
      lastValidIdx = i;
    }
  }
  return result;
}

function updateDeficitChart() {
  const chartDiv = document.getElementById('deficit-chart');
  const regionEntry = timeseriesData[selectedRegionId];

  if (!regionEntry) {
    if (chartDiv) chartDiv.innerHTML = `<p style="padding:20px;color:#888;">${t('noClimData')}</p>`;
    return;
  }
  if (chartDiv) chartDiv.innerHTML = '';

  const rName = regionName(selectedRegionId);
  const clim = regionEntry.climatology;
  const years = regionEntry.years || {};
  const sortedYearKeys = Object.keys(years).sort();
  const currentYear = sortedYearKeys[sortedYearKeys.length - 1];

  const traces = [];
  const LINE_GREY_DARK = '#333333';
  const LINE_WIDTH = 1;
  const N_BANDS = 20;
  const BAND_BASE_ALPHA = 0.55;
  const ORANGE = '230,126,34';
  const TURQUOISE = '64,200,190';
  const SPLINE = { shape: 'spline', smoothing: 0.3 };

  if (clim) {
    traces.push({
      x: clim.day_of_year, y: clim.min, type: 'scatter', mode: 'lines',
      line: { width: 0, ...SPLINE }, showlegend: false, hoverinfo: 'skip',
    });
    traces.push({
      x: clim.day_of_year, y: clim.max, type: 'scatter', mode: 'lines',
      line: { width: 0, ...SPLINE }, fill: 'tonexty', fillcolor: 'rgba(180,180,180,0.18)',
      name: `Min-Max ${clim.reference_period}`, hoverinfo: 'skip',
    });

    sortedYearKeys.forEach(year => {
      if (year === currentYear) return;
      const yearData = years[year];
      const availArr = (yearData.availability_pct || []).map(capAvailability);
      const pointData = yearData.dates.map((d, i) => [d, availArr[i]]);
      traces.push({
        x: yearData.day_of_year, y: yearData.deficit_cum, type: 'scatter', mode: 'lines',
        name: year, showlegend: true, visible: 'legendonly',
        line: { color: getYearColor(year), width: 1.3, ...SPLINE },
        customdata: pointData,
        hovertemplate: `${year} (${yearData.coverage_pct}% ${t('daysLabel')})<br>%{customdata[0]}<br>${t('deficit')}: %{y:.0f}<br>` +
          `${t('pixelsLabel')}: %{customdata[1]}%<extra></extra>`,
      });
    });

    if (currentYear && years[currentYear]) {
      const cur = years[currentYear];
      const maxDoy = Math.max(...cur.day_of_year);
      const idx = clim.day_of_year.map((d, i) => i).filter(i => clim.day_of_year[i] <= maxDoy);
      const doyTrunc = idx.map(i => clim.day_of_year[i]);
      const medianTrunc = idx.map(i => clim.median[i]);
      const alignedFull = interpolateInternalGaps(alignToClimatology(clim.day_of_year, cur.day_of_year, cur.deficit_cum));
      const currentTrunc = idx.map(i => alignedFull[i]);

      const upperTrunc = medianTrunc.map((m, i) => currentTrunc[i] === null ? m : Math.max(currentTrunc[i], m));
      const lowerTrunc = medianTrunc.map((m, i) => currentTrunc[i] === null ? m : Math.min(currentTrunc[i], m));

      const buildGradientBands = (targetArr, rgb, legendName) => {
        let prevY = medianTrunc;
        for (let b = 1; b <= N_BANDS; b++) {
          const frac = b / N_BANDS;
          const bandY = medianTrunc.map((m, i) => m + (targetArr[i] - m) * frac);
          const alpha = BAND_BASE_ALPHA * (b / N_BANDS);
          traces.push({
            x: doyTrunc, y: prevY, type: 'scatter', mode: 'lines',
            line: { width: 0, ...SPLINE }, showlegend: false, hoverinfo: 'skip',
          });
          traces.push({
            x: doyTrunc, y: bandY, type: 'scatter', mode: 'lines',
            line: { width: 0, ...SPLINE }, fill: 'tonexty', fillcolor: `rgba(${rgb},${alpha.toFixed(2)})`,
            name: legendName, showlegend: b === N_BANDS, hoverinfo: 'skip',
          });
          prevY = bandY;
        }
      };

      buildGradientBands(upperTrunc, ORANGE, t('legendAbove'));
      buildGradientBands(lowerTrunc, TURQUOISE, t('legendBelow'));
    }

    traces.push({
      x: clim.day_of_year, y: clim.median, type: 'scatter', mode: 'lines',
      line: { color: LINE_GREY_DARK, width: LINE_WIDTH, dash: 'dot', ...SPLINE },
      name: `${t('median')} ${clim.reference_period}`,
      customdata: clim.day_of_year.map(dayOfYearToLabel),
      hovertemplate: `${t('median')}<br>%{customdata}<br>${t('deficit')}: %{y:.0f}<extra></extra>`,
    });
  }

  if (currentYear && years[currentYear]) {
    const cur = years[currentYear];
    const availArr = (cur.availability_pct || []).map(capAvailability);
    const pointData = cur.dates.map((d, i) => [d, availArr[i]]);
    traces.push({
      x: cur.day_of_year, y: cur.deficit_cum, type: 'scatter', mode: 'lines',
      name: `${currentYear} ${t('currentYearSuffix')}`,
      line: { color: LINE_GREY_DARK, width: LINE_WIDTH, ...SPLINE },
      customdata: pointData,
      hovertemplate: `${currentYear}<br>%{customdata[0]}<br>${t('deficit')}: %{y:.0f}<br>` +
        `${t('pixelsLabel')}: %{customdata[1]}%<extra></extra>`,
    });
  }

  // Superposition feuillus/resineux : uniquement l'annee en cours, sans
  // leur propre climatologie/bandes -- juste 2 traits colores pour montrer
  // ou l'agregat "toutes forets" ci-dessus se situe entre les deux essences.
  const STRATA_COLORS = { feuillus: '#1a7a3c', resineux: '#8b4a1f' };
  ['feuillus', 'resineux'].forEach(forestType => {
    const stratEntry = stratifiedTimeseriesData[selectedRegionId]?.[forestType];
    if (!stratEntry || !stratEntry.years) return;
    const stratYears = Object.keys(stratEntry.years).sort();
    const stratCurrentYear = stratYears[stratYears.length - 1];
    const stratCur = stratEntry.years[stratCurrentYear];
    if (!stratCur || !stratCur.deficit_cum || !stratCur.deficit_cum.length) return;

    traces.push({
      x: stratCur.day_of_year, y: stratCur.deficit_cum, type: 'scatter', mode: 'lines',
      name: `${t(forestType === 'feuillus' ? 'forestBroadleaf' : 'forestConifer')} ${stratCurrentYear}`,
      line: { color: STRATA_COLORS[forestType], width: 1.5, ...SPLINE },
      hovertemplate: `${t(forestType === 'feuillus' ? 'forestBroadleaf' : 'forestConifer')} ${stratCurrentYear}<br>` +
        `${t('day')} %{x}<br>${t('deficit')}: %{y:.0f}<extra></extra>`,
    });
  });

  const layout = {
    title: { text: `${t('deficitTitlePrefix')} ${rName}`, font: { size: 16 } },
    xaxis: { title: t('xAxisTitle'), ...monthTicks() },
    yaxis: { title: t('yAxisDeficit') },
    margin: { t: 40, l: 60, r: 30, b: 50 },
    showlegend: true,
    legend: { orientation: 'h', y: -0.2 },
    hoverlabel: { bgcolor: '#f5f5f5', bordercolor: '#333333', font: { color: '#333333' } },
  };

  Plotly.newPlot('deficit-chart', traces, layout, { responsive: true });

  const noteEl = document.getElementById('deficit-chart-note');
  if (noteEl) {
    noteEl.textContent = clim
      ? t('climNoteTemplate').replace('{period}', clim.reference_period)
      : t('noClimData');
  }
}

// =================================================================
// 7. Stratification par type de foret
// =================================================================
function getLatestStrataForRegion(regionId) {
  const dates = Object.keys(strataData).sort();
  for (let i = dates.length - 1; i >= 0; i--) {
    const entry = strataData[dates[i]]?.[regionId];
    if (entry) return { date: dates[i], stats: entry };
  }
  return null;
}

function updateStrataChart() {
  const regionId = selectedRegionId;
  const forestTypeSelect = document.getElementById('forest-type-select');
  if (!regionId || !forestTypeSelect) return;

  const selectedForestType = forestTypeSelect.value;
  const chartDiv = document.getElementById('strata-chart');

  const latest = getLatestStrataForRegion(regionId);
  if (!latest) {
    chartDiv.innerHTML = `<p style="padding:20px;color:#888;">${t('noStrataData')}</p>`;
    return;
  }

  const rName = regionName(regionId);
  const stats = latest.stats;

  if (selectedForestType === 'global') {
    const categories = [t('forestAll'), t('forestBroadleaf'), t('forestConifer'), t('forestMixed')];
    const values = [
      stats.mean_vhi_global ?? 0,
      stats.mean_vhi_feuillus ?? 0,
      stats.mean_vhi_resineux ?? 0,
      stats.mean_vhi_mixte ?? 0,
    ];
    const trace = {
      x: categories, y: values, type: 'bar',
      marker: { color: ['#2b5c8f', '#2ca02c', '#1f77b4', '#ff7f0e'] },
      text: values.map(v => v.toFixed(1)), textposition: 'auto',
    };
    const layout = {
      title: { text: `${t('yAxisVhi')} — ${rName} (${latest.date})`, font: { size: 16 } },
      yaxis: { title: t('yAxisVhi'), range: [0, 100] },
      margin: { t: 40, l: 50, r: 30, b: 50 },
    };
    Plotly.newPlot('strata-chart', [trace], layout, { responsive: true });
  } else {
    const labelMap = { feuillus: t('forestBroadleaf'), resineux: t('forestConifer'), mixte: t('forestMixed') };
    const value = stats[`mean_vhi_${selectedForestType}`] ?? 0;
    const trace = {
      x: [labelMap[selectedForestType]], y: [value], type: 'bar',
      marker: { color: '#2ca02c' },
      text: [value.toFixed(1)], textposition: 'auto',
    };
    const layout = {
      title: { text: `${labelMap[selectedForestType]} — ${rName} (${latest.date})`, font: { size: 16 } },
      yaxis: { title: t('yAxisVhi'), range: [0, 100] },
      margin: { t: 40, l: 50, r: 30, b: 50 },
    };
    Plotly.newPlot('strata-chart', [trace], layout, { responsive: true });
  }
}