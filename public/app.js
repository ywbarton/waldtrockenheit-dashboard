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
    indicatorLabel: 'Indikator:', indicatorVhi: 'Aktueller VHI', indicatorDeficit: 'Kumuliertes Gesundheitsdefizit (Σ(40−VHI))', indicatorExtremeDays: 'Tage in extremem Stress', indicatorTrend: 'Tendenz VHI (7 Tage)', mapExportError: 'Kartenexport nicht möglich (evtl. CORS-Einschränkung der Hintergrundkarte).', discochTitle: 'DiscoCH — Frühzeitige Buchenverbräunung', discochHint: 'Prototyp — WSL, Daten 2026.', discochLegendTitle: 'Wahrscheinlichkeit der Verbräunung', discochNote: 'Vorlaufige Ergebnisse des DiscoCH-Modells (WSL) — noch nicht operationell validiert.',
    extremeDaysLabel: 'Tage VHI<10', barplotTitle: 'Tage in extremem Stress pro Jahr',
    recordBannerIntro: 'Neue Rekorde seit dem', recordBannerSuffix: '(vor 7 Tagen):', trendWorseningStrong: 'Starke Verschlechterung', trendWorseningMild: 'Leichte Verschlechterung', trendStable: 'Stabil', trendImprovingMild: 'Leichte Verbesserung', trendImprovingStrong: 'Starke Verbesserung',
    catBelowMedian: 'Unter dem Median', catMedianP90: 'Median–P90', catAboveP90: 'Über P90 (ungewöhnlich)', catRecord: 'Historischer Rekord',
    legendVhi: ['Extrem gestresst (<10)', 'Sehr gestresst (10-20)', 'Gestresst (20-30)', 'Leicht gestresst (30-40)', 'Normal (40-50)', 'Gut (50-60)', 'Exzellent (60-100)'],
    vhiLegend: ['Extrem gestresst (<10)', 'Sehr gestresst (10-20)', 'Gestresst (20-30)', 'Leicht gestresst (30-40)', 'Normal (40-50)', 'Gut (50-60)', 'Exzellent (60-100)'],
    deficitTitlePrefix: 'Kumuliertes Gesundheitsdefizit (Σ(40−VHI)) —',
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
    overviewTitle: 'Übersicht', navOverview: 'Übersicht', navRegional: 'Regionalanalyse',
    footerSource: 'Datenquelle: swissEO VHI, © Bundesamt für Landestopografie swisstopo | Waldgefahrenregionen: © Bundesamt für Umwelt (BAFU) | Kartenhintergrund: © swisstopo | Kartografie: Leaflet',
    footerDisclaimer: 'Dieses Dashboard ist ein persönliches Werkzeug auf Basis offener Daten (OGD) — keine offizielle Publikation von swisstopo oder BAFU.', footerPublisher: 'Yannick Barton, Bundesamt für Umwelt BAFU, Abteilung Wald',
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
    indicatorLabel: 'Indicateur :', indicatorVhi: 'VHI actuel', indicatorDeficit: 'Déficit cumulé de santé forestière (Σ(40−VHI))', indicatorExtremeDays: 'Jours en stress extrême', indicatorTrend: 'Tendance VHI (7 jours)', mapExportError: "Export de la carte impossible (probablement une restriction CORS du fond de carte).", discochTitle: 'DiscoCH — Décoloration précoce du hêtre', discochHint: "Prototype — WSL, données 2026.", discochLegendTitle: 'Probabilité de décoloration', discochNote: "Résultats préliminaires du modèle DiscoCH (WSL) — pas encore validés opérationnellement.",
    extremeDaysLabel: 'Jours VHI<10', barplotTitle: 'Jours en stress extrême par année',
    recordBannerIntro: 'Nouveaux records depuis le', recordBannerSuffix: '(il y a 7 jours) :', trendWorseningStrong: 'Forte dégradation', trendWorseningMild: 'Légère dégradation', trendStable: 'Stable', trendImprovingMild: 'Légère amélioration', trendImprovingStrong: 'Forte amélioration',
    catBelowMedian: 'Sous la médiane', catMedianP90: 'Médiane–P90', catAboveP90: 'Au-dessus du P90 (inhabituel)', catRecord: 'Record historique',
    legendVhi: ['Extrêmement stressé (<10)', 'Très stressé (10-20)', 'Stressé (20-30)', 'Légèrement stressé (30-40)', 'Normal (40-50)', 'Bon (50-60)', 'Excellent (60-100)'],
    deficitTitlePrefix: 'Déficit cumulé de santé forestière (Σ(40−VHI)) —',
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
    overviewTitle: "Vue d'ensemble", navOverview: "Vue d'ensemble", navRegional: 'Analyse régionale',
    footerSource: 'Source des données : swissEO VHI, © Office fédéral de topographie swisstopo | Régions de danger forêt : © Office fédéral de l\'environnement (OFEV) | Fond de carte : © swisstopo | Cartographie : Leaflet',
    footerDisclaimer: 'Ce dashboard est un outil personnel utilisant des données ouvertes (OGD) — il ne constitue pas une publication officielle de swisstopo ou de l\'OFEV.', footerPublisher: 'Yannick Barton, Office fédéral de l\'environnement OFEV, Division Forêt',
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
    indicatorLabel: 'Indicatore:', indicatorVhi: 'VHI attuale', indicatorDeficit: 'Deficit cumulato di salute forestale (Σ(40−VHI))', indicatorExtremeDays: 'Giorni in stress estremo', indicatorTrend: 'Tendenza VHI (7 giorni)', mapExportError: 'Esportazione mappa non riuscita (probabile restrizione CORS dello sfondo).', discochTitle: 'DiscoCH — Scolorimento precoce del faggio', discochHint: 'Prototipo — WSL, dati 2026.', discochLegendTitle: 'Probabilita di scolorimento', discochNote: 'Risultati preliminari del modello DiscoCH (WSL) — non ancora validati operativamente.',
    extremeDaysLabel: 'Giorni VHI<10', barplotTitle: 'Giorni in stress estremo per anno',
    recordBannerIntro: 'Nuovi record dal', recordBannerSuffix: '(7 giorni fa):', trendWorseningStrong: 'Forte peggioramento', trendWorseningMild: 'Lieve peggioramento', trendStable: 'Stabile', trendImprovingMild: 'Lieve miglioramento', trendImprovingStrong: 'Forte miglioramento',
    catBelowMedian: 'Sotto la mediana', catMedianP90: 'Mediana–P90', catAboveP90: 'Sopra il P90 (insolito)', catRecord: 'Record storico',
    legendVhi: ['Estremamente stressato (<10)', 'Molto stressato (10-20)', 'Stressato (20-30)', 'Leggermente stressato (30-40)', 'Normale (40-50)', 'Buono (50-60)', 'Eccellente (60-100)'],
    deficitTitlePrefix: 'Deficit cumulato di salute forestale (Σ(40−VHI)) —',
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
    overviewTitle: 'Panoramica', navOverview: 'Panoramica', navRegional: 'Analisi regionale',
    footerSource: 'Fonte dei dati: swissEO VHI, © Ufficio federale di topografia swisstopo | Regioni di pericolo forestale: © Ufficio federale dell\'ambiente (UFAM) | Sfondo mappa: © swisstopo | Cartografia: Leaflet',
    footerDisclaimer: 'Questa dashboard è uno strumento personale basato su dati aperti (OGD) — non è una pubblicazione ufficiale di swisstopo o dell\'UFAM.', footerPublisher: 'Yannick Barton, Ufficio federale dell\'ambiente UFAM, Divisione Foreste',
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
    indicatorLabel: 'Indicator:', indicatorVhi: 'Current VHI', indicatorDeficit: 'Cumulative forest health deficit (Σ(40−VHI))', indicatorExtremeDays: 'Days in extreme stress', indicatorTrend: 'Trend VHI (7 days)', mapExportError: 'Map export failed (likely a CORS restriction on the basemap).', discochTitle: 'DiscoCH — Early Beech Discoloration', discochHint: 'Prototype — WSL, 2026 data.', discochLegendTitle: 'Discoloration probability', discochNote: 'Preliminary DiscoCH model results (WSL) — not yet operationally validated.',
    extremeDaysLabel: 'Days VHI<10', barplotTitle: 'Days in extreme stress per year',
    recordBannerIntro: 'New records since', recordBannerSuffix: '(7 days ago):', trendWorseningStrong: 'Strong worsening', trendWorseningMild: 'Mild worsening', trendStable: 'Stable', trendImprovingMild: 'Mild improvement', trendImprovingStrong: 'Strong improvement',
    catBelowMedian: 'Below median', catMedianP90: 'Median–P90', catAboveP90: 'Above P90 (unusual)', catRecord: 'Historical record',
    legendVhi: ['Extremely stressed (<10)', 'Very stressed (10-20)', 'Stressed (20-30)', 'Slightly stressed (30-40)', 'Normal (40-50)', 'Good (50-60)', 'Excellent (60-100)'],
    deficitTitlePrefix: 'Cumulative forest health deficit (Σ(40−VHI)) —',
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
    overviewTitle: 'Overview', navOverview: 'Overview', navRegional: 'Regional analysis',
    footerSource: 'Data source: swissEO VHI, © Federal Office of Topography swisstopo | Forest hazard regions: © Federal Office for the Environment (FOEN) | Basemap: © swisstopo | Mapping: Leaflet',
    footerDisclaimer: 'This dashboard is a personal tool built on open data (OGD) — it is not an official publication of swisstopo or FOEN.', footerPublisher: 'Yannick Barton, Federal Office for the Environment FOEN, Forest Division',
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
const DASHBOARD_VERSION = 'V2';
let selectedMapForestType = 'global'; // 'global' | 'feuillus' | 'resineux'

let timeseriesData = {};
let stratifiedTimeseriesData = {}; // { regionId: { feuillus: {climatology, years}, resineux: {...} } }
let regionsGeoJSON = null;

const MAP_CONFIGS = [
  { indicator: 'vhi', mapDivId: 'region-map-vhi', legendDivId: 'map-legend-vhi', titleKey: 'indicatorVhi', titleElId: 'map-title-vhi' },
  { indicator: 'trend', mapDivId: 'region-map-trend', legendDivId: 'map-legend-trend', titleKey: 'indicatorTrend', titleElId: 'map-title-trend' },
  { indicator: 'deficit', mapDivId: 'region-map-deficit', legendDivId: 'map-legend-deficit', titleKey: 'indicatorDeficit', titleElId: 'map-title-deficit' },
  { indicator: 'extreme_days', mapDivId: 'region-map-extreme', legendDivId: 'map-legend-extreme', titleKey: 'indicatorExtremeDays', titleElId: 'map-title-extreme' },
];
const mapsState = {}; // indicator -> { map, layerGroup, layerByRegionId }
let selectedRegionId = null;

// =================================================================
// 3. Initialisation
// =================================================================
document.addEventListener('DOMContentLoaded', () => {
  initDashboard();

  document.getElementById('region-select')?.addEventListener('change', (e) => {
    selectRegion(e.target.value);
  });
  document.getElementById('map-forest-type-select')?.addEventListener('change', (e) => {
    selectedMapForestType = e.target.value;
    restyleAllMaps();
  });
  document.getElementById('back-to-overview-btn')?.addEventListener('click', () => {
    document.getElementById('overview-section')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  });
  document.querySelectorAll('.nav-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      document.getElementById(btn.dataset.target)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    });
  });

  // Telechargement des mini-cartes : leaflet-image, specifique a Leaflet,
  // evite le decalage spatial que produisait html2canvas (mauvaise
  // interpretation des transformations CSS internes de Leaflet).
  // Reserve connue : si les tuiles swisstopo n'envoient pas d'en-tetes
  // CORS permissifs, le fond de carte peut apparaitre vide dans l'export
  // (regions/contours restent visibles) -- a verifier en conditions reelles.
  document.querySelectorAll('.download-btn[data-indicator]').forEach(btn => {
    btn.addEventListener('click', () => {
      const state = mapsState[btn.dataset.indicator];
      if (!state || typeof leafletImage === 'undefined') return;
      leafletImage(state.map, (err, canvas) => {
        if (err) {
          console.error('Export carte impossible :', err);
          alert(t('mapExportError'));
          return;
        }
        const finalCanvas = drawLegendOnCanvas(canvas, btn.dataset.indicator);
        const link = document.createElement('a');
        link.download = `carte-${btn.dataset.name}-${new Date().toISOString().slice(0, 10)}.png`;
        link.href = finalCanvas.toDataURL('image/png');
        link.click();
      });
    });
  });

  // Telechargement du graphique/barplot : export natif Plotly, plus fiable
  // qu'une capture DOM generique.
  document.querySelectorAll('.download-btn[data-plotly]').forEach(btn => {
    btn.addEventListener('click', () => {
      const divId = btn.dataset.plotly;
      if (typeof Plotly === 'undefined' || !document.getElementById(divId)) return;
      Plotly.downloadImage(divId, {
        format: 'png',
        filename: `${btn.dataset.name}-${new Date().toISOString().slice(0, 10)}`,
      }).catch(err => {
        console.error('Export graphique impossible :', err);
        alert(t('mapExportError'));
      });
    });
  });

  // Met en valeur le bouton correspondant a la section actuellement visible
  const sectionIds = ['discoch-section', 'overview-section', 'regional-section'];
  const setActiveNav = (sectionId) => {
    document.querySelectorAll('.nav-btn').forEach(btn => {
      btn.classList.toggle('active', btn.dataset.target === sectionId);
    });
  };
  if ('IntersectionObserver' in window) {
    const observer = new IntersectionObserver((entries) => {
      entries.forEach(entry => {
        if (entry.isIntersecting) setActiveNav(entry.target.id);
      });
    }, { rootMargin: '-40% 0px -55% 0px' }); // se declenche quand la section occupe le milieu de l'ecran
    sectionIds.forEach(id => {
      const el = document.getElementById(id);
      if (el) observer.observe(el);
    });
  }
  document.getElementById('lang-select')?.addEventListener('change', (e) => {
    currentLang = e.target.value;
    applyStaticTranslations();
    populateRegionSelect();
    MAP_CONFIGS.forEach(config => buildLegend(config.indicator, config.legendDivId));
    restyleAllMaps();
    updateDeficitChart();
    updateDateBadge();
    updateRecordBanner();
    updateExtremeDaysBarplot();
  });
});

function applyStaticTranslations() {
  document.title = t('pageTitle');
  const langSelect = document.getElementById('lang-select');
  if (langSelect && langSelect.value !== currentLang) langSelect.value = currentLang;

  const set = (id, text) => { const el = document.getElementById(id); if (el) el.textContent = text; };
  set('page-title', t('pageTitle'));
  set('header-hint', t('headerHint'));
  set('overview-title', t('overviewTitle'));
  set('forest-type-label', t('forestTypeLabel'));
  set('nav-discoch-btn', 'DiscoCH');
  set('nav-overview-btn', t('navOverview'));
  set('nav-regional-btn', t('navRegional'));
  set('back-to-overview-btn', `\u2191 ${t('navOverview')}`);
  set('discoch-title', t('discochTitle'));
  set('discoch-hint', t('discochHint'));
  set('discoch-legend-title', t('discochLegendTitle'));
  set('discoch-footer-note', t('discochNote'));

  MAP_CONFIGS.forEach(config => set(config.titleElId, t(config.titleKey)));

  const mapForestSelect = document.getElementById('map-forest-type-select');
  if (mapForestSelect) {
    const opts = mapForestSelect.options;
    if (opts[0]) opts[0].textContent = t('forestAll');
    if (opts[1]) opts[1].textContent = t('forestBroadleaf');
    if (opts[2]) opts[2].textContent = t('forestConifer');
  }

  renderFooter();
}

function renderFooter() {
  const footer = document.getElementById('app-footer');
  if (!footer) return;
  footer.innerHTML = `
    <div class="footer-publisher">${t('footerPublisher')}</div>
    <div class="footer-sources">${t('footerSource')}</div>
    <div class="footer-disclaimer">${t('footerDisclaimer')}</div>
    <div class="footer-version">${t('footerVersion')} ${DASHBOARD_VERSION}</div>
  `;
}

async function initDashboard() {
  try {
    const [tsResp, geoResp, stratTsResp] = await Promise.all([
      fetch('data/processed/vhi_timeseries_by_region.json'),
      fetch('data/processed/gefahrenregionen_wgs84.json'),
      fetch('data/processed/vhi_stratified_timeseries_by_region.json'),
    ]);

    if (!tsResp.ok) throw new Error(`${t('loadError')} (${tsResp.status})`);
    timeseriesData = await tsResp.json();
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
      initAllMaps();
      initDiscoChMap();
    } else {
      MAP_CONFIGS.forEach(config => {
        const el = document.getElementById(config.mapDivId);
        if (el) el.innerHTML = `<p style="padding:10px;color:#888;font-size:12px;">${t('mapUnavailable')}</p>`;
      });
    }

    const firstRegionId = Object.keys(timeseriesData).sort((a, b) => parseInt(a) - parseInt(b))[0];
    if (firstRegionId) {
      selectedRegionId = firstRegionId;
      const regionSelect = document.getElementById('region-select');
      if (regionSelect) regionSelect.value = firstRegionId;
      restyleAllMaps();
      updateDeficitChart();
      updateExtremeDaysBarplot();
    }
    updateRecordBanner();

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
// Categorise le deficit cumule d'une region a un jour-de-l'annee precis
// (pas forcement le dernier) -- necessaire pour comparer a une date passee
// (ex. le bandeau "nouveaux records", qui compare a il y a 7 jours).
// Utilise toujours timeseriesData (global), independamment du filtre de
// foret choisi pour la carte -- le bandeau porte sur l'indicateur principal.
function getDeficitCategoryAtDoy(regionId, targetDoy) {
  const regionEntry = timeseriesData[regionId];
  if (!regionEntry || !regionEntry.years || !regionEntry.climatology) return { category: null, value: null };

  const years = Object.keys(regionEntry.years).sort();
  const currentYear = years[years.length - 1];
  const series = regionEntry.years[currentYear];
  if (!series || !series.deficit_cum) return { category: null, value: null };

  const i = series.day_of_year.indexOf(targetDoy);
  if (i === -1) return { category: null, value: null };
  const value = series.deficit_cum[i];

  const clim = regionEntry.climatology;
  const climIdx = clim.day_of_year.indexOf(targetDoy);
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

// Regions dont le dernier point disponible est en "record" alors qu'elles
// ne l'etaient pas il y a 7 jours -- pour le bandeau.
function getNewRecordRegions() {
  const result = [];
  Object.keys(timeseriesData).forEach(regionId => {
    const regionEntry = timeseriesData[regionId];
    const years = Object.keys(regionEntry.years || {}).sort();
    const currentYear = years[years.length - 1];
    const series = regionEntry.years?.[currentYear];
    if (!series || !series.day_of_year || !series.day_of_year.length) return;

    const latestDoy = series.day_of_year[series.day_of_year.length - 1];
    const weekAgoDoy = latestDoy - 7;

    const current = getDeficitCategoryAtDoy(regionId, latestDoy);
    const past = getDeficitCategoryAtDoy(regionId, weekAgoDoy);

    if (current.category === 'record' && past.category !== null && past.category !== 'record') {
      result.push(regionId);
    }
  });
  return result;
}

function updateRecordBanner() {
  const banner = document.getElementById('record-banner');
  if (!banner) return;
  const newRecords = getNewRecordRegions();
  if (newRecords.length === 0) {
    banner.style.display = 'none';
    banner.textContent = '';
    return;
  }
  const names = newRecords.map(id => regionName(id)).join(', ');

  const latest = getLatestDataDate();
  let dateText = '';
  if (latest) {
    const d = new Date(latest);
    d.setDate(d.getDate() - 7);
    const dd = String(d.getDate()).padStart(2, '0');
    const mm = String(d.getMonth() + 1).padStart(2, '0');
    dateText = ` ${dd}.${mm} ${t('recordBannerSuffix')}`;
  }

  banner.textContent = `${t('recordBannerIntro')}${dateText} ${names}`;
  banner.style.display = 'block';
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

const EXTREME_VHI_THRESHOLD = 10;

// Nombre TOTAL de jours (pas consecutifs) ou le VHI est passe sous le
// seuil "extremement stresse", pour une annee donnee. Delibere : un
// compteur consecutif se remettrait a zero au moindre episode frais/humide
// passager (bruit thermique du TCI), sans que la foret aille reellement
// mieux -- un total cumule est plus robuste.
function countExtremeDays(regionId, forestType, year) {
  const source = forestType === 'global' ? timeseriesData[regionId] : stratifiedTimeseriesData[regionId]?.[forestType];
  const series = source?.years?.[year];
  if (!series || !series.vhi_mean) return null;
  return series.vhi_mean.filter(v => v !== null && v < EXTREME_VHI_THRESHOLD).length;
}

function getLatestExtremeDaysCount(regionId) {
  const source = selectedMapForestType === 'global' ? timeseriesData[regionId] : stratifiedTimeseriesData[regionId]?.[selectedMapForestType];
  const years = Object.keys(source?.years || {}).sort();
  if (!years.length) return null;
  const currentYear = years[years.length - 1];
  return countExtremeDays(regionId, selectedMapForestType, currentYear);
}

function getColorForExtremeDays(count) {
  if (count === null || count === undefined) return '#cccccc';
  if (count === 0) return '#d4efdf';
  if (count <= 5) return '#f4d03f';
  if (count <= 15) return '#e67e22';
  if (count <= 30) return '#cb4335';
  return '#7b241c';
}

// Tendance = rythme d'accumulation du deficit sur les 7 derniers jours,
// compare au rythme median historique a la MEME periode de l'annee (pas
// une comparaison absolue -- le deficit ne peut que croitre, donc ce qui
// compte c'est si ca s'accelere ou ralentit par rapport a la normale).
// Tendance = evolution brute du VHI sur 7 jours (memes unites que la carte
// "VHI actuel", plus intuitif). Reserve connue : reintroduit un peu du
// bruit thermique (TCI) qu'on evite avec le deficit -- attenue par le fait
// que le VHI est deja lisse ~2 semaines a la source, mais a surveiller.
function getWeeklyTrend(regionId) {
  const source = selectedMapForestType === 'global'
    ? timeseriesData[regionId]
    : stratifiedTimeseriesData[regionId]?.[selectedMapForestType];
  const years = Object.keys(source?.years || {}).sort();
  if (!years.length) return { trend: null };
  const currentYear = years[years.length - 1];
  const series = source.years[currentYear];
  if (!series || !series.day_of_year || !series.day_of_year.length) return { trend: null };

  const iLatest = series.day_of_year.length - 1;
  const latestDoy = series.day_of_year[iLatest];
  const weekAgoDoy = latestDoy - 7;
  const iWeekAgo = series.day_of_year.indexOf(weekAgoDoy);
  if (iWeekAgo === -1) return { trend: null };

  const deltaVhi = series.vhi_mean[iLatest] - series.vhi_mean[iWeekAgo];

  let trend;
  if (deltaVhi < -15) trend = 'worsening_strong';
  else if (deltaVhi < -5) trend = 'worsening_mild';
  else if (deltaVhi > 15) trend = 'improving_strong';
  else if (deltaVhi > 5) trend = 'improving_mild';
  else trend = 'stable';

  return { trend, deltaVhi };
}

const TREND_COLORS = {
  worsening_strong: '#a5281f',
  worsening_mild: '#e5978d',
  stable: '#f2f2ee',
  improving_mild: '#a8d9be',
  improving_strong: '#2e8b57',
};

function getColorForTrend(trend) {
  return TREND_COLORS[trend] || '#cccccc';
}

const TREND_I18N_KEY = {
  worsening_strong: 'trendWorseningStrong',
  worsening_mild: 'trendWorseningMild',
  stable: 'trendStable',
  improving_mild: 'trendImprovingMild',
  improving_strong: 'trendImprovingStrong',
};

function getLabelForTrend(trend) {
  return trend ? t(TREND_I18N_KEY[trend]) : 'n/d';
}

// Plus de bordure noire epaisse pour la region selectionnee -- juste une
// opacite de remplissage plus marquee, moins agressif visuellement.
function getFillColorForIndicator(regionId, indicatorType) {
  if (indicatorType === 'deficit') {
    const { category } = getLatestDeficitCategory(regionId);
    return getColorForDeficitCategory(category);
  }
  if (indicatorType === 'extreme_days') {
    return getColorForExtremeDays(getLatestExtremeDaysCount(regionId));
  }
  if (indicatorType === 'trend') {
    const { trend } = getWeeklyTrend(regionId);
    return getColorForTrend(trend);
  }
  const { value } = getLatestVHI(regionId);
  return getColorForVHI(value);
}

function styleForFeature(feature, indicatorType) {
  const id = String(feature.properties.ID);
  const isSelected = id === selectedRegionId;
  return {
    fillColor: getFillColorForIndicator(id, indicatorType),
    fillOpacity: isSelected ? 0.95 : 0.7,
    color: '#666666',
    weight: 1,
  };
}

function buildTooltipForIndicator(id, indicatorType) {
  const name = regionName(id);
  const forestSuffix = selectedMapForestType !== 'global'
    ? ` (${t(selectedMapForestType === 'feuillus' ? 'forestBroadleaf' : 'forestConifer')})`
    : '';
  if (indicatorType === 'deficit') {
    const { category, value, median, p90 } = getLatestDeficitCategory(id);
    const catLabel = getLabelForDeficitCategory(category);
    const valueText = value !== null && value !== undefined ? value.toFixed(0) : 'n/d';
    const medianText = median !== undefined ? median.toFixed(0) : 'n/d';
    return `<b>${name}${forestSuffix}</b> — ${t('deficit')}: ${valueText}<br>${catLabel} (${t('median')}: ${medianText}, P90: ${p90 !== undefined ? p90.toFixed(0) : 'n/d'})`;
  }
  if (indicatorType === 'extreme_days') {
    const count = getLatestExtremeDaysCount(id);
    const countText = count !== null ? count : 'n/d';
    return `<b>${name}${forestSuffix}</b> — ${t('extremeDaysLabel')}: ${countText}`;
  }
  if (indicatorType === 'trend') {
    const { trend, deltaVhi } = getWeeklyTrend(id);
    const trendLabel = getLabelForTrend(trend);
    const deltaText = deltaVhi !== undefined ? (deltaVhi >= 0 ? '+' : '') + deltaVhi.toFixed(0) : 'n/d';
    return `<b>${name}${forestSuffix}</b> — ${trendLabel}<br>VHI ${deltaText} (7j)`;
  }
  const { value, availability } = getLatestVHI(id);
  const valueText = value !== null ? value.toFixed(0) : 'n/d';
  const availText = availability !== null ? `${availability.toFixed(0)}%` : 'n/d';
  const qualityWarning = availability !== null && availability < 50
    ? ` <span style="color:#c0392b;">(${t('unreliableData')})</span>`
    : '';
  return `<b>${name}${forestSuffix}</b> — VHI: ${valueText}<br>${t('coverage')}: ${availText}${qualityWarning}`;
}

function initOneMap(config) {
  const el = document.getElementById(config.mapDivId);
  if (!el) return;

  // Cartes de la vue d'ensemble : statiques (clic + survol seulement),
  // pas de zoom/pan -- 3 instances simultanees, on garde ca leger.
  const leafletMap = L.map(config.mapDivId, {
    zoomControl: false, scrollWheelZoom: false, dragging: false,
    touchZoom: false, doubleClickZoom: false, boxZoom: false, keyboard: false,
    attributionControl: false,
    preferCanvas: true, // requis par leaflet-image pour capturer les couches vectorielles
  }).setView([46.8, 8.2], 8);

  L.tileLayer('https://wmts.geo.admin.ch/1.0.0/ch.swisstopo.pixelkarte-grau/default/current/3857/{z}/{x}/{y}.jpeg', {
    attribution: '&copy; <a href="https://www.swisstopo.admin.ch">swisstopo</a>',
    maxZoom: 18,
    // Si une tuile ne charge pas (frequent avec 3 cartes simultanees),
    // remplace par un gris clair uni plutot que de laisser un trou blanc.
    errorTileUrl: 'data:image/gif;base64,R0lGODlhAQABAIAAAOTk5AAAACH5BAAAAAAALAAAAAABAAEAAAICRAEAOw==',
  }).addTo(leafletMap);

  const layerByRegionId = {};
  const layerGroup = L.geoJSON(regionsGeoJSON, {
    style: (feature) => styleForFeature(feature, config.indicator),
    onEachFeature: (feature, layer) => {
      const id = String(feature.properties.ID);
      layerByRegionId[id] = layer;

      layer.bindTooltip(() => buildTooltipForIndicator(id, config.indicator));

      layer.on('click', () => {
        selectRegion(id);
        document.getElementById('regional-section')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
      });
      layer.on('mouseover', () => layer.setStyle({ weight: 2 }));
      layer.on('mouseout', () => layer.setStyle(styleForFeature(feature, config.indicator)));
    },
  }).addTo(leafletMap);

  leafletMap.fitBounds(layerGroup.getBounds(), { padding: [0, 0] });
  leafletMap.setZoom(leafletMap.getZoom() + 0.4); // legerement plus serre que le fit exact
  setTimeout(() => leafletMap.invalidateSize(), 0);
  window.addEventListener('resize', () => leafletMap.invalidateSize());

  mapsState[config.indicator] = { map: leafletMap, layerGroup, layerByRegionId };
  buildLegend(config.indicator, config.legendDivId);
}

// Prototype DiscoCH : carte statique, tuiles servies depuis
// Tuiles servies depuis Vercel Blob Storage (pas via public/, trop
// Liste des dates disponibles -- lue dynamiquement depuis manifest.json
// (genere automatiquement par build_discoch_cog.py, reflete toujours
// exactement ce qui est reellement present dans public/) plutot que codee
// en dur ici.
let DISCOCH_DATES = [];

// URL publique du bucket R2 -- remplacer par la votre une fois obtenue
// (Cloudflare Dashboard -> R2 -> votre bucket -> Settings -> Public Access).
const DISCOCH_R2_BASE = 'https://pub-918b07335cef41c8badec3cdacbbfe6a.r2.dev/discoch';

function discochCogUrl(dateStr) {
  return `${DISCOCH_R2_BASE}/Disco_Proba_${dateStr}_cog.tif`;
}

function formatDiscoChDate(dateStr) {
  const [y, m, d] = dateStr.split('-');
  return `${d}.${m}.${y}`;
}
function formatDiscoChDateShort(dateStr) {
  const [, m, d] = dateStr.split('-');
  return `${d}.${m}`;
}

let discochMap = null;
let discochCurrentLayer = null;
let discochLoadGeneration = 0; // ecarte les reponses perimees si on avance vite dans le slider
let discochPlayTimer = null;
const DISCOCH_AUTOPLAY_INTERVAL_MS = 1500;
const DISCOCH_TARGET_WIDTH = 3000; // largeur cible du niveau de resume choisi, en pixels

// APPROCHE REVUE : georaster-layer-for-leaflet telechargeait le COG
// ENTIER (~150 Mo) a chaque changement de date au lieu de lire par plage
// comme prevu, et echouait a creer certaines tuiles ("near-vectorize")
// pour des raisons jamais identifiees avec certitude malgre plusieurs
// pistes tentees (CORS, predictor). Remplace par une lecture directe via
// geotiff.js : on choisit UN SEUL niveau de resume (overview) de taille
// raisonnable pour l'affichage (pas la pleine resolution), on le colore
// nous-memes sur un canvas, et on l'affiche comme une simple image statique
// (L.imageOverlay) -- plus de decoupage en tuiles, plus de workers, plus
// de dependance a un comportement de bibliotheque qu'on ne maitrise pas.
async function buildDiscoChImageOverlay(dateStr) {
  // fromUrl() tente des requetes Range en interne -- mais l'acces public
  // gratuit r2.dev de Cloudflare R2 ne les honore pas de facon fiable
  // (bug documente cote Cloudflare, renvoie parfois 200 au lieu de 206),
  // ce que geotiff.js detecte et rejette explicitement ("Server responded
  // with full file"). Le fichier etant de toute facon telecharge en
  // entier dans ce cas, autant le faire nous-memes explicitement et
  // laisser geotiff.js lire depuis un buffer deja en main -- aucune
  // requete Range tentee, donc plus d'incoherence possible.
  const response = await fetch(discochCogUrl(dateStr));
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  const arrayBuffer = await response.arrayBuffer();
  const tiff = await GeoTIFF.fromArrayBuffer(arrayBuffer);
  const imageCount = await tiff.getImageCount();
  const baseImage = await tiff.getImage(0);
  // Les etendues geographiques des niveaux de resume (overviews) ne
  // portent pas toujours leur propre metadonnee d'affine transformation
  // (confirme par test : erreur "no affine transformation" sur ces
  // niveaux specifiquement) -- l'etendue reelle est de toute facon
  // identique quel que soit le niveau de detail, donc toujours la lire
  // depuis l'image de base (niveau 0), qui l'a systematiquement.
  const bbox = baseImage.getBoundingBox(); // [minX, minY, maxX, maxY] -- EPSG:4326, deja compatible Leaflet

  // Cherche le niveau de resume le plus proche de DISCOCH_TARGET_WIDTH
  // sans redescendre sous ce seuil (evite un rendu trop grossier).
  let chosenImage = baseImage;
  for (let i = 1; i < imageCount; i++) {
    const candidate = await tiff.getImage(i);
    if (candidate.getWidth() >= DISCOCH_TARGET_WIDTH) {
      chosenImage = candidate;
    } else {
      break; // les niveaux suivants ne feront que rapetisser davantage
    }
  }

  const width = chosenImage.getWidth();
  const height = chosenImage.getHeight();
  const rasters = await chosenImage.readRasters();
  const band = rasters[0];
  const noDataValue = chosenImage.getGDALNoData();

  const canvas = document.createElement('canvas');
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext('2d');
  const imageData = ctx.createImageData(width, height);

  for (let i = 0; i < band.length; i++) {
    const v = band[i];
    const pixelIdx = i * 4;
    if (v === null || v === undefined || v === noDataValue || v < 0 || v > 1 || Number.isNaN(v)) {
      imageData.data[pixelIdx + 3] = 0; // transparent
      continue;
    }
    const [r, g, b] = probabilityToRgb(v);
    imageData.data[pixelIdx] = r;
    imageData.data[pixelIdx + 1] = g;
    imageData.data[pixelIdx + 2] = b;
    imageData.data[pixelIdx + 3] = Math.round(0.75 * 255);
  }
  ctx.putImageData(imageData, 0, 0);

  const bounds = [[bbox[1], bbox[0]], [bbox[3], bbox[2]]]; // [[south, west], [north, east]]
  return { dataUrl: canvas.toDataURL('image/png'), bounds };
}

function loadDiscoChDate(index) {
  if (!discochMap || index < 0 || index >= DISCOCH_DATES.length) return;
  const dateStr = DISCOCH_DATES[index];
  const myGeneration = ++discochLoadGeneration;

  const dateEl = document.getElementById('discoch-time-date');
  if (dateEl) dateEl.textContent = formatDiscoChDate(dateStr);

  buildDiscoChImageOverlay(dateStr)
    .then(({ dataUrl, bounds }) => {
      if (myGeneration !== discochLoadGeneration) return; // reponse perimee, on l'ignore
      const newLayer = L.imageOverlay(dataUrl, bounds, { opacity: 1 }); // opacite deja geree pixel par pixel
      newLayer.on('add', () => {
        // Rendu net/pixelise plutot que lisse au zoom -- coherent avec le
        // fait qu'on regarde de vrais pixels individuels de 10m, pas une
        // photo continue. Sans ca, le navigateur floute par interpolation
        // des qu'on zoome au-dela de la resolution de l'image generee.
        const imgEl = newLayer.getElement();
        if (imgEl) imgEl.style.imageRendering = 'pixelated';
      });
      newLayer.addTo(discochMap);
      if (discochCurrentLayer) discochMap.removeLayer(discochCurrentLayer);
      discochCurrentLayer = newLayer;
    })
    .catch(err => console.error(`Chargement du COG DiscoCH (${dateStr}) impossible :`, err));
}

function stopDiscoChPlay() {
  clearInterval(discochPlayTimer);
  discochPlayTimer = null;
  const btn = document.getElementById('discoch-play-toggle');
  if (btn) btn.innerHTML = '&#9654;'; // ▶
}
function startDiscoChPlay() {
  if (discochPlayTimer || DISCOCH_DATES.length <= 1) return;
  discochPlayTimer = setInterval(() => {
    const slider = document.getElementById('discoch-time-slider');
    if (!slider) return;
    const next = (parseInt(slider.value, 10) + 1) % DISCOCH_DATES.length;
    slider.value = next;
    loadDiscoChDate(next);
  }, DISCOCH_AUTOPLAY_INTERVAL_MS);
  const btn = document.getElementById('discoch-play-toggle');
  if (btn) btn.innerHTML = '&#9208;'; // ⏸
}

function buildDiscoChTimeTicks() {
  const row = document.getElementById('discoch-time-ticks');
  if (!row) return;
  row.innerHTML = DISCOCH_DATES.map(d => `<span>${formatDiscoChDateShort(d)}</span>`).join('');
}

async function initDiscoChMap() {
  const el = document.getElementById('discoch-map');
  if (!el) return;

  try {
    const manifestResp = await fetch(`${DISCOCH_R2_BASE}/manifest.json`);
    if (manifestResp.ok) {
      const manifest = await manifestResp.json();
      DISCOCH_DATES = manifest.dates || [];
    }
  } catch (err) {
    console.error('Chargement du manifeste DiscoCH impossible :', err);
  }

  if (DISCOCH_DATES.length === 0) {
    el.innerHTML = `<p style="padding:10px;color:#888;font-size:12px;">${t('mapUnavailable')}</p>`;
    return;
  }

  const map = L.map('discoch-map', { attributionControl: false });
  discochMap = map;
  // Bornes reelles de la Suisse (pas celles du raster DiscoCH, qui debordent
  // avec une marge) -- fitBounds calcule le zoom exact pour cette taille de
  // conteneur precise, plus fiable qu'un niveau de zoom code en dur.
  map.fitBounds([[45.78, 5.90], [47.87, 10.55]]);
  map.setMinZoom(map.getZoom()); // interdit de dezoomer plus loin que cette vue
  // Empeche aussi le panoramique (glisser la carte) au-dela d'une marge
  // raisonnable autour de la Suisse -- une valeur legerement plus large que
  // fitBounds pour ne pas se sentir bloque pile sur la frontiere.
  map.setMaxBounds([[45.5, 5.3], [48.2, 11.2]]);

  L.tileLayer('https://wmts.geo.admin.ch/1.0.0/ch.swisstopo.pixelkarte-farbe/default/current/3857/{z}/{x}/{y}.jpeg', {
    maxZoom: 18,
    errorTileUrl: 'data:image/gif;base64,R0lGODlhAQABAIAAAOTk5AAAACH5BAAAAAAALAAAAAABAAEAAAICRAEAOw==',
  }).addTo(map);

  setTimeout(() => map.invalidateSize(), 0);
  window.addEventListener('resize', () => map.invalidateSize());

  if (typeof GeoTIFF === 'undefined') {
    console.error('geotiff.js non charge.');
    return;
  }

  // Slider temporel
  const slider = document.getElementById('discoch-time-slider');
  if (slider) {
    slider.max = String(DISCOCH_DATES.length - 1);
    slider.value = String(DISCOCH_DATES.length - 1); // la plus recente par defaut
    slider.addEventListener('input', (e) => loadDiscoChDate(parseInt(e.target.value, 10)));
    slider.addEventListener('pointerdown', stopDiscoChPlay); // ajustement manuel = stop la lecture auto
  }
  buildDiscoChTimeTicks();

  const playBtn = document.getElementById('discoch-play-toggle');
  if (playBtn) {
    playBtn.addEventListener('click', () => {
      if (discochPlayTimer) stopDiscoChPlay(); else startDiscoChPlay();
    });
  }

  // Bouton telechargement -- meme mecanisme (leaflet-image) que les 4
  // cartes principales, applique ici a la carte DiscoCH.
  const downloadBtn = document.querySelector('[data-discoch-download]');
  if (downloadBtn) {
    downloadBtn.addEventListener('click', () => {
      if (typeof leafletImage === 'undefined') return;
      leafletImage(map, (err, canvas) => {
        if (err) {
          console.error('Export carte DiscoCH impossible :', err);
          alert(t('mapExportError'));
          return;
        }
        const currentDate = DISCOCH_DATES[parseInt(slider?.value || '0', 10)];
        const link = document.createElement('a');
        link.download = `carte-discoch-${currentDate}.png`;
        link.href = canvas.toDataURL('image/png');
        link.click();
      });
    });
  }

  loadDiscoChDate(DISCOCH_DATES.length - 1); // la plus recente par defaut, lecture auto desactivee
}

// Meme rampe de couleur qu'avant (vert sain -> jaune -> rouge risque
// eleve), renvoie desormais un tableau [r,g,b] plutot qu'une chaine CSS,
// plus direct pour ecrire dans un ImageData.
function probabilityToRgb(v) {
  const stops = [
    [0.0, [46, 139, 87]],
    [0.5, [240, 200, 40]],
    [1.0, [200, 40, 30]],
  ];
  for (let i = 0; i < stops.length - 1; i++) {
    const [v0, c0] = stops[i];
    const [v1, c1] = stops[i + 1];
    if (v >= v0 && v <= v1) {
      const t = (v - v0) / (v1 - v0);
      return [
        Math.round(c0[0] + t * (c1[0] - c0[0])),
        Math.round(c0[1] + t * (c1[1] - c0[1])),
        Math.round(c0[2] + t * (c1[2] - c0[2])),
      ];
    }
  }
  return [0, 0, 0];
}


function initAllMaps() {
  MAP_CONFIGS.forEach((config, i) => {
    setTimeout(() => initOneMap(config), i * 150);
  });
  updateDateBadge();
}

function restyleAllMaps() {
  MAP_CONFIGS.forEach(config => {
    const state = mapsState[config.indicator];
    if (!state) return;
    state.layerGroup.eachLayer(l => l.setStyle(styleForFeature(l.feature, config.indicator)));
  });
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

function getLegendClasses(indicatorType) {
  const vhiColors = ['#7b241c', '#cb4335', '#e67e22', '#f4d03f', '#d4efdf', '#58d68d', '#229954'];
  const extremeColors = ['#d4efdf', '#f4d03f', '#e67e22', '#cb4335', '#7b241c'];
  const extremeLabels = ['0', '1-5', '6-15', '16-30', '>30'];

  if (indicatorType === 'deficit') {
    return [
      { key: t('catBelowMedian'), color: DEFICIT_CATEGORY_COLORS.below_median },
      { key: t('catMedianP90'), color: DEFICIT_CATEGORY_COLORS.median_p90 },
      { key: t('catAboveP90'), color: DEFICIT_CATEGORY_COLORS.above_p90 },
      { key: t('catRecord'), color: DEFICIT_CATEGORY_COLORS.record },
    ];
  }
  if (indicatorType === 'extreme_days') {
    return extremeLabels.map((label, i) => ({ key: `${t('extremeDaysLabel')}: ${label}`, color: extremeColors[i] }));
  }
  if (indicatorType === 'trend') {
    return [
      { key: t('trendImprovingStrong'), color: TREND_COLORS.improving_strong },
      { key: t('trendImprovingMild'), color: TREND_COLORS.improving_mild },
      { key: t('trendStable'), color: TREND_COLORS.stable },
      { key: t('trendWorseningMild'), color: TREND_COLORS.worsening_mild },
      { key: t('trendWorseningStrong'), color: TREND_COLORS.worsening_strong },
    ];
  }
  return t('legendVhi').map((label, i) => ({ key: label, color: vhiColors[i] }));
}

function buildLegend(indicatorType, legendDivId) {
  const legendEl = document.getElementById(legendDivId);
  if (!legendEl) return;

  const classes = getLegendClasses(indicatorType);
  legendEl.innerHTML = classes.map(c =>
    `<span class="legend-item"><span class="legend-swatch" style="background:${c.color}"></span>${c.key}</span>`
  ).join('');
}

// Dessine la legende directement sur le canvas exporte (leaflet-image ne
// capture que la carte elle-meme, pas les elements HTML autour). Empile
// les items en lignes, en enchainant tant que ca tient en largeur.
function drawLegendOnCanvas(mapCanvas, indicatorType) {
  const classes = getLegendClasses(indicatorType);
  const fontSize = 13;
  const swatchSize = 12;
  const itemGapX = 10;
  const rowHeight = 22;
  const padding = 10;
  const ctx0 = mapCanvas.getContext('2d');
  ctx0.font = `${fontSize}px sans-serif`;

  // Calcule le nombre de lignes necessaires selon la largeur disponible
  const maxWidth = mapCanvas.width - padding * 2;
  let rows = [[]];
  let rowWidth = 0;
  classes.forEach(c => {
    const itemWidth = swatchSize + 6 + ctx0.measureText(c.key).width + itemGapX;
    if (rowWidth + itemWidth > maxWidth && rows[rows.length - 1].length > 0) {
      rows.push([]);
      rowWidth = 0;
    }
    rows[rows.length - 1].push(c);
    rowWidth += itemWidth;
  });

  const legendHeight = padding * 2 + rows.length * rowHeight;
  const outCanvas = document.createElement('canvas');
  outCanvas.width = mapCanvas.width;
  outCanvas.height = mapCanvas.height + legendHeight;
  const ctx = outCanvas.getContext('2d');

  ctx.fillStyle = '#ffffff';
  ctx.fillRect(0, 0, outCanvas.width, outCanvas.height);
  ctx.drawImage(mapCanvas, 0, 0);

  ctx.font = `${fontSize}px sans-serif`;
  ctx.textBaseline = 'middle';
  rows.forEach((row, rowIndex) => {
    let x = padding;
    const y = mapCanvas.height + padding + rowIndex * rowHeight + rowHeight / 2;
    row.forEach(c => {
      ctx.fillStyle = c.color;
      ctx.fillRect(x, y - swatchSize / 2, swatchSize, swatchSize);
      ctx.strokeStyle = 'rgba(0,0,0,0.2)';
      ctx.strokeRect(x, y - swatchSize / 2, swatchSize, swatchSize);
      x += swatchSize + 6;
      ctx.fillStyle = '#333333';
      ctx.fillText(c.key, x, y);
      x += ctx.measureText(c.key).width + itemGapX;
    });
  });

  return outCanvas;
}

// =================================================================
// 5. Selection de region
// =================================================================
function selectRegion(regionId) {
  if (!regionId || !timeseriesData[regionId]) return;

  selectedRegionId = regionId;

  const regionSelect = document.getElementById('region-select');
  if (regionSelect && regionSelect.value !== regionId) {
    regionSelect.value = regionId;
  }

  restyleAllMaps();
  updateDeficitChart();
  updateExtremeDaysBarplot();
}

// Barplot : nombre de jours en stress extreme, une barre par annee,
// pour la region selectionnee (VHI global uniquement, plus simple a lire).
function updateExtremeDaysBarplot() {
  const container = document.getElementById('extreme-days-barplot');
  if (!container) return;

  const regionEntry = timeseriesData[selectedRegionId];
  const years = Object.keys(regionEntry?.years || {}).sort();
  if (!years.length) { container.innerHTML = ''; return; }

  const counts = years.map(y => countExtremeDays(selectedRegionId, 'global', y));
  const validPairs = years.map((y, i) => [y, counts[i]]).filter(([, c]) => c !== null);
  if (!validPairs.length) { container.innerHTML = ''; return; }

  const trace = {
    x: validPairs.map(([y]) => y),
    y: validPairs.map(([, c]) => c),
    type: 'bar',
    marker: { color: validPairs.map(([, c]) => getColorForExtremeDays(c)) },
    text: validPairs.map(([, c]) => c),
    textposition: 'auto',
    hovertemplate: `%{x}<br>${t('extremeDaysLabel')}: %{y}<extra></extra>`,
  };
  const layout = {
    title: { text: t('barplotTitle'), font: { size: 13 } },
    yaxis: { title: { text: t('extremeDaysLabel'), font: { size: 11 } }, tickfont: { size: 10 } },
    xaxis: { tickfont: { size: 10 } },
    margin: { t: 30, l: 45, r: 10, b: 30 },
    hoverlabel: { bgcolor: '#f5f5f5', bordercolor: '#333333', font: { color: '#333333' } },
  };
  Plotly.newPlot('extreme-days-barplot', [trace], layout, { responsive: true, displayModeBar: false });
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