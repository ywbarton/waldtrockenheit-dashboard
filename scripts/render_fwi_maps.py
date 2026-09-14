<!DOCTYPE html>
<html lang="fr">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Prévision FWI horaire — Suisse</title>
  <script src="https://cdn.plot.ly/plotly-2.27.0.min.js"></script>
  <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"
        integrity="sha256-p4NxAoJBhIIN+hmNHrzRCf9tD/miZyoHS5obTRR9BMY=" crossorigin="" />
  <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"
          integrity="sha256-20nQCchB9co0qIjJZRGuk2/Z9VM+kNiyxNV1lvTlZBo=" crossorigin=""></script>
  <script src="https://cdn.jsdelivr.net/npm/leaflet-image@0.4.0/leaflet-image.js"></script>
  <link rel="stylesheet" href="style.css">
</head>
<body>
  <header>
    <div class="header-top">
      <div class="header-title-group">
        <a href="index.html" class="home-link" title="Retour à l'accueil">&larr;</a>
        <h1 id="page-title">Prévision FWI horaire — Suisse</h1>
        <span class="beta-badge" title="Prototype exploratoire, non officiel">BETA</span>
        <span id="map-date-badge" class="map-date-badge-header"></span>
      </div>
      <select id="lang-select" class="lang-select">
        <option value="de" selected>DE</option>
        <option value="fr">FR</option>
        <option value="it">IT</option>
        <option value="en">EN</option>
      </select>
    </div>
  </header>

  <nav id="sticky-nav" class="sticky-nav">
    <a href="index.html" class="home-link nav-home-link" id="nav-home-link" title="Retour à l'accueil" style="display:none;">&larr;</a>
    <button class="nav-btn active" data-target="aggregated-section" id="nav-aggregated-btn">Alerte</button>
    <button class="nav-btn" data-target="pixel-maps-section" id="nav-pixel-btn">Détail</button>
  </nav>

  <main>
    <div id="fwi-layout" class="fwi-layout">
      <div class="chart-block" id="fwi-controls-block">
        <div id="data-warning" class="record-banner" style="display:none;"></div>

        <!-- Barre d'outils COMMUNE a toutes les cartes (jours + indicateur) --
             positionnee ICI, hors des sections nav-ciblees, pour rester
             accessible peu importe la section vers laquelle on defile. -->
      <div class="shared-map-toolbar">
        <div class="day-selector-group">
          <div id="day-selector" class="day-selector">
            <button class="day-btn active" data-day="0">Heute</button>
            <button class="day-btn" data-day="1">1</button>
            <button class="day-btn" data-day="2">2</button>
            <button class="day-btn" data-day="3">3</button>
          </div>
          <span id="model-source-badge" class="model-source-badge"></span>
        </div>
        <select id="indicator-select" class="map-indicator-select"></select>
      </div>

      <!-- Legende PARTAGEE -- meme texte pour les 4 cartes FWI (memes 5
           degres officiels), pas la peine de la repeter 4 fois. Pour la
           meteo, les 2 legendes (valeurs + IQR) cote a cote. Enveloppee
           dans <details>/<summary> -- repliable en un petit bouton info
           quand la largeur manque (cf. media query dans le CSS), sans
           JS supplementaire necessaire pour le pli/depli lui-meme. -->
      <div id="shared-legend-area" class="shared-legend-area">
        <details class="shared-legend-details" open>
          <summary class="legend-info-summary">&#9432;</summary>
          <div class="shared-legend-block" id="shared-legend-block-0">
            <span id="shared-legend-title-0" class="discoch-legend-title"></span>
            <div id="shared-legend-continuous-0">
              <div id="shared-legend-bar-0" class="discoch-legend-bar"></div>
              <div class="discoch-legend-ticks">
                <span id="shared-legend-min-0"></span>
                <span id="shared-legend-max-0"></span>
              </div>
            </div>
            <div id="shared-legend-discrete-0" style="display:none;"></div>
          </div>
        </details>
        <details class="shared-legend-details" id="shared-legend-details-1" open style="display:none;">
          <summary class="legend-info-summary">&#9432;</summary>
          <div class="shared-legend-block" id="shared-legend-block-1">
            <span id="shared-legend-title-1" class="discoch-legend-title"></span>
            <div id="shared-legend-continuous-1">
              <div id="shared-legend-bar-1" class="discoch-legend-bar"></div>
              <div class="discoch-legend-ticks">
                <span id="shared-legend-min-1"></span>
                <span id="shared-legend-max-1"></span>
              </div>
            </div>
            <div id="shared-legend-discrete-1" style="display:none;"></div>
          </div>
        </details>
      </div>
    </div>

    <div id="fwi-main-content" class="fwi-main-content">
    <!-- GROUPE 1 -- Vue d'alerte : carte agregee (P80/region d'alerte),
         pensee comme le premier niveau de lecture (decision rapide),
         suivie du graphique d'evolution PAR REGION juste en dessous.
         N'existe pas pour la meteo (pas de notion d'agregation par
         region pour temp/precip/etc.) -- la section entiere se cache
         alors, geree en JS. -->
    <section id="aggregated-section" class="page-section">
      <div class="group-box">
      <div class="chart-block" id="aggregated-chart-block">
        <h2 id="aggregated-section-title" class="section-title"></h2>
        <div id="aggregated-maps-container" class="maps-container"></div>
      </div>

      <div class="chart-block" id="hourly-chart-block">
        <div class="section-header">
          <div>
            <h2 id="hourly-chart-title" class="section-title"></h2>
          </div>
          <div class="header-right-group" id="hourly-header-right-group">
            <select id="hourly-region-select" class="header-select"></select>
            <select id="hourly-compare-select" class="header-select"></select>
          </div>
        </div>
        <p id="hourly-chart-unavailable-note" class="chart-note" style="display:none;"></p>
        <div id="hourly-chart-plot"></div>
      </div>
      </div>
    </section>

    <!-- GROUPE 2 -- Detail pixel : controle/moyenne/max pour les indices
         FWI, controle+IQR pour la meteo, suivi du graphique d'evolution
         PAR PIXEL (clic sur la carte) juste en dessous. -->
    <section id="pixel-maps-section" class="page-section">
      <div class="group-box">
      <div class="chart-block" id="pixel-maps-chart-block">
        <h2 id="pixel-maps-section-title" class="section-title"></h2>
        <div id="pixel-maps-container" class="maps-container">
          <div class="mini-map-wrapper" id="map-wrapper-0">
            <div class="map-card-header">
              <select id="run-selector" class="map-run-selector" title="Choix du run"></select>
              <button id="download-btn-0" class="download-btn download-btn-inline" title="Télécharger">&#8681;</button>
            </div>
            <div id="fwi-map-0" class="fwi-national-map"></div>
            <div id="fwi-tooltip-0" class="fwi-tooltip-custom" style="display:none;">
              <span class="fwi-tooltip-content"></span>
              <div class="fwi-tooltip-arrow"></div>
            </div>
          </div>

          <div class="mini-map-wrapper" id="map-wrapper-1">
            <div class="map-card-header">
              <p class="map-card-title" id="map-card-title-1"></p>
              <button id="download-btn-1" class="download-btn download-btn-inline" title="Télécharger">&#8681;</button>
            </div>
            <div id="fwi-map-1" class="fwi-national-map"></div>
            <div id="fwi-tooltip-1" class="fwi-tooltip-custom" style="display:none;">
              <span class="fwi-tooltip-content"></span>
              <div class="fwi-tooltip-arrow"></div>
            </div>
          </div>
        </div>

        <p id="methodology-note" class="chart-note"></p>
      </div>

      <div class="chart-block" id="pixel-chart-block">
        <div class="section-header">
          <div>
            <h2 id="pixel-chart-title" class="section-title"></h2>
          </div>
        </div>
        <p id="pixel-chart-unavailable-note" class="chart-note"></p>
        <div id="pixel-chart-plot" style="display:none;"></div>
      </div>
      </div>
    </section>
    </div>
    </div>
  </main>

  <footer id="app-footer" class="app-footer"></footer>

  <script>
    let currentLang = localStorage.getItem('dashboardLang') || 'de';
    let currentDay = 0;
    let currentIndicator = 'fwi_max';

    const INDICATOR_KEYS = ['fwi_max', 'isi_max', 'ffmc_max', 'dc', 'dmc', 'bui',
                             'temp_max', 'rh_min', 'wind_max', 'precip_sum'];

    const LOCALE_BY_LANG = { de: 'de-CH', fr: 'fr-CH', it: 'it-CH', en: 'en-GB' };

    const I18N = {
      de: {
        pageTitle: 'Stündliche FWI-Vorhersage — Schweiz',
        headerHint: 'Karte überfahren, um den genauen Wert zu sehen.',
        dataDate: 'Lauf vom:', dataUnavailable: 'Daten nicht verfügbar.',
        downloadLabel: 'Herunterladen', todayLabel: 'Heute',
        methodologyNote: 'Prototyp — ICON-CH1/CH2-EPS (MeteoSchweiz), Berechnung Van-Wagner-System. Nicht offiziell, nicht validiert. Nicht bewaldete Pixel werden ausgeblendet.',
        mapExportError: 'Kartenexport nicht möglich.',
        peakAt: 'Maximum am',
        indicators: {
          fwi_max: 'FWI (Tagesmaximum)', isi_max: 'ISI (Tagesmaximum)', ffmc_max: 'FFMC (Tagesmaximum)',
          dc: 'DC (Trockenheitscode)', dmc: 'DMC (Streuschichtcode)', bui: 'BUI (Brennstoffindex)',
          temp_max: 'Temperatur (Maximum)', rh_min: 'Relative Feuchte (Minimum)',
          wind_max: 'Wind (Maximum)', precip_sum: 'Niederschlag (Summe)',
        },
        shortIndicators: {
          fwi_max: 'FWI', isi_max: 'ISI', ffmc_max: 'FFMC', dc: 'DC', dmc: 'DMC', bui: 'BUI',
          temp_max: 'Temp.', rh_min: 'Feuchte', wind_max: 'Wind', precip_sum: 'Niederschlag',
        },
        levelLabel: 'Stufe',
        levelNames: { 1: 'geringe Gefahr', 2: 'mässige Gefahr', 3: 'erhebliche Gefahr', 4: 'grosse Gefahr', 5: 'sehr grosse Gefahr' },
        uncertaintyTitleProbability: 'Wahrscheinlichkeit einer höheren Gefahrenstufe',
        uncertaintyTitleStd: 'Streuung zwischen Ensemblemitgliedern',
        regionNames: { 1: 'Jura', 2: 'Mittelland', 3: 'Alpennordflanke', 4: 'Alpen (hohe Lage)', 5: 'Alpen (tiefe Lage)', 6: 'Alpensüdflanke' },
        ensembleMembers: 'Ensemblemitglieder',
        cardControl: 'Kontrolllauf', cardAggregated: 'Aggregiert (P80/Warnregion)',
        cardMean: 'Ensemble-Mittel', cardMax: 'Ensemble-Maximum', cardIqr: 'IQR (Unsicherheit)',
        hourlyChartTitle: 'Stündlicher Verlauf nach Warnregion', hourlyCompareNone: 'Kein Vergleich',
        hourlyChartDailyOnly: 'Einzelner Tageswert -- direkt auf den Karten oben ersichtlich.',
        navAggregated: 'Warnstufe', navPixel: 'Detail', navHourly: 'Stündlicher Verlauf',
        aggregatedSectionTitle: 'Warnstufe (aggregiert nach Warnregion)',
        pixelMapsSectionTitle: 'Detailkarten (Rasterdaten)',
        hourlyMeanLabel: 'Ensemble-Mittel', hourlyMaxLabel: 'Ensemble-Maximum', hourlyKendaLabel: 'KENDA (beobachtet)', hourlyObservedLabel: 'Beobachtung', hourlyForecastLabel: 'Prognose', pixelChartTitle: 'Stündlicher Verlauf (Pixel)', pixelChartNoMetadata: 'Pixelweise Daten nicht verfügbar.', pixelChartUnsupportedIndicator: 'Dieser Indikator wird für die Pixelansicht (Prototyp) noch nicht unterstützt.', pixelChartLoading: 'Berechnung läuft...', pixelChartError: 'Fehler bei der Berechnung -- bitte erneut versuchen.', pixelChartClickInstruction: 'Klicken Sie auf die Karte oben, um den stündlichen Verlauf dieses Pixels anzuzeigen.',
      },
      fr: {
        pageTitle: 'Prévision FWI horaire — Suisse',
        headerHint: 'Survolez la carte pour voir la valeur exacte.',
        dataDate: 'Run du :', dataUnavailable: 'Données indisponibles.',
        downloadLabel: 'Télécharger', todayLabel: "Aujourd'hui",
        methodologyNote: "Prototype — ICON-CH1/CH2-EPS (MeteoSuisse), calcul selon le système Van Wagner. Non officiel, non validé. Les pixels non forestiers sont masqués.",
        mapExportError: 'Export de la carte impossible.',
        peakAt: 'Maximum le',
        indicators: {
          fwi_max: 'FWI (maximum du jour)', isi_max: 'ISI (maximum du jour)', ffmc_max: 'FFMC (maximum du jour)',
          dc: 'DC (code de sécheresse)', dmc: 'DMC (code de litière)', bui: "BUI (indice de combustible)",
          temp_max: 'Température (maximum)', rh_min: 'Humidité relative (minimum)',
          wind_max: 'Vent (maximum)', precip_sum: 'Précipitations (cumul)',
        },
        shortIndicators: {
          fwi_max: 'FWI', isi_max: 'ISI', ffmc_max: 'FFMC', dc: 'DC', dmc: 'DMC', bui: 'BUI',
          temp_max: 'Temp.', rh_min: 'Humidité', wind_max: 'Vent', precip_sum: 'Précip.',
        },
        levelLabel: 'Degré',
        levelNames: { 1: 'faible danger', 2: 'danger limité', 3: 'danger marqué', 4: 'fort danger', 5: 'très fort danger' },
        uncertaintyTitleProbability: 'Probabilité de passer à un degré supérieur',
        uncertaintyTitleStd: 'Dispersion entre les membres d\'ensemble',
        regionNames: { 1: 'Jura', 2: 'Plateau central', 3: 'Préalpes nord', 4: 'Alpes (haute altitude)', 5: 'Alpes (basse altitude)', 6: 'Région sud' },
        ensembleMembers: 'membres d\'ensemble',
        cardControl: 'Contrôle', cardAggregated: 'Agrégée (P80/région d\'alerte)',
        cardMean: 'Moyenne d\'ensemble', cardMax: 'Maximum d\'ensemble', cardIqr: 'IQR (incertitude)',
        hourlyChartTitle: 'Évolution horaire par région d\'alerte', hourlyCompareNone: 'Aucune comparaison',
        hourlyChartDailyOnly: 'Valeur journalière unique — consultable directement sur les cartes ci-dessus.',
        navAggregated: 'Alerte', navPixel: 'Détail', navHourly: 'Évolution horaire',
        aggregatedSectionTitle: 'Niveau d\'alerte (agrégé par région)',
        pixelMapsSectionTitle: 'Cartes détaillées (données pixel)',
        hourlyMeanLabel: 'Moyenne d\'ensemble', hourlyMaxLabel: 'Maximum d\'ensemble', hourlyKendaLabel: 'KENDA (observe)', hourlyObservedLabel: 'Observation', hourlyForecastLabel: 'Prevision', pixelChartTitle: 'Évolution horaire (pixel)', pixelChartNoMetadata: 'Données par pixel non disponibles.', pixelChartUnsupportedIndicator: 'Cet indicateur n\'est pas encore pris en charge pour la vue par pixel (prototype).', pixelChartLoading: 'Calcul en cours...', pixelChartError: 'Échec du calcul -- réessayez.', pixelChartClickInstruction: 'Cliquez sur la carte ci-dessus pour afficher l\'évolution horaire de ce pixel.',
      },
      it: {
        pageTitle: 'Previsione FWI oraria — Svizzera',
        headerHint: 'Passa sopra la mappa per vedere il valore esatto.',
        dataDate: 'Run del:', dataUnavailable: 'Dati non disponibili.',
        downloadLabel: 'Scarica', todayLabel: 'Oggi',
        methodologyNote: 'Prototipo — ICON-CH1/CH2-EPS (MeteoSvizzera), calcolo secondo il sistema Van Wagner. Non ufficiale, non validato. I pixel non boschivi sono mascherati.',
        mapExportError: 'Esportazione mappa non riuscita.',
        peakAt: 'Massimo il',
        indicators: {
          fwi_max: 'FWI (massimo giornaliero)', isi_max: 'ISI (massimo giornaliero)', ffmc_max: 'FFMC (massimo giornaliero)',
          dc: 'DC (codice di siccità)', dmc: 'DMC (codice della lettiera)', bui: 'BUI (indice combustibile)',
          temp_max: 'Temperatura (massima)', rh_min: 'Umidità relativa (minima)',
          wind_max: 'Vento (massimo)', precip_sum: 'Precipitazioni (cumulate)',
        },
        shortIndicators: {
          fwi_max: 'FWI', isi_max: 'ISI', ffmc_max: 'FFMC', dc: 'DC', dmc: 'DMC', bui: 'BUI',
          temp_max: 'Temp.', rh_min: 'Umidità', wind_max: 'Vento', precip_sum: 'Precip.',
        },
        levelLabel: 'Livello',
        levelNames: { 1: 'pericolo debole', 2: 'pericolo moderato', 3: 'pericolo marcato', 4: 'pericolo forte', 5: 'pericolo molto forte' },
        uncertaintyTitleProbability: 'Probabilità di passare a un livello superiore',
        uncertaintyTitleStd: 'Dispersione tra i membri dell\'insieme',
        regionNames: { 1: 'Giura', 2: 'Altipiano', 3: 'Versante nord delle Alpi', 4: 'Alpi (alta quota)', 5: 'Alpi (bassa quota)', 6: 'Versante sud delle Alpi' },
        ensembleMembers: 'membri dell\'insieme',
        cardControl: 'Controllo', cardAggregated: 'Aggregata (P80/regione di allerta)',
        cardMean: 'Media dell\'insieme', cardMax: 'Massimo dell\'insieme', cardIqr: 'IQR (incertezza)',
        hourlyChartTitle: 'Andamento orario per regione di allerta', hourlyCompareNone: 'Nessun confronto',
        hourlyChartDailyOnly: 'Valore giornaliero unico -- consultabile direttamente sulle mappe qui sopra.',
        navAggregated: 'Allerta', navPixel: 'Dettaglio', navHourly: 'Andamento orario',
        aggregatedSectionTitle: 'Livello di allerta (aggregato per regione)',
        pixelMapsSectionTitle: 'Mappe dettagliate (dati pixel)',
        hourlyMeanLabel: 'Media dell\'insieme', hourlyMaxLabel: 'Massimo dell\'insieme', hourlyKendaLabel: 'KENDA (osservato)', hourlyObservedLabel: 'Osservazione', hourlyForecastLabel: 'Previsione', pixelChartTitle: 'Andamento orario (pixel)', pixelChartNoMetadata: 'Dati per pixel non disponibili.', pixelChartUnsupportedIndicator: 'Questo indicatore non e ancora supportato per la vista per pixel (prototipo).', pixelChartLoading: 'Calcolo in corso...', pixelChartError: 'Errore nel calcolo -- riprova.', pixelChartClickInstruction: 'Clicca sulla mappa sopra per visualizzare l\'andamento orario di questo pixel.',
      },
      en: {
        pageTitle: 'Hourly FWI forecast — Switzerland',
        headerHint: 'Hover the map to see the exact value.',
        dataDate: 'Run from:', dataUnavailable: 'Data unavailable.',
        downloadLabel: 'Download', todayLabel: 'Today',
        methodologyNote: 'Prototype — ICON-CH1/CH2-EPS (MeteoSwiss), computed via the Van Wagner system. Not official, not validated. Non-forest pixels are masked.',
        mapExportError: 'Map export failed.',
        peakAt: 'Peak on',
        indicators: {
          fwi_max: 'FWI (daily max)', isi_max: 'ISI (daily max)', ffmc_max: 'FFMC (daily max)',
          dc: 'DC (drought code)', dmc: 'DMC (duff moisture code)', bui: 'BUI (buildup index)',
          temp_max: 'Temperature (max)', rh_min: 'Relative humidity (min)',
          wind_max: 'Wind (max)', precip_sum: 'Precipitation (sum)',
        },
        shortIndicators: {
          fwi_max: 'FWI', isi_max: 'ISI', ffmc_max: 'FFMC', dc: 'DC', dmc: 'DMC', bui: 'BUI',
          temp_max: 'Temp.', rh_min: 'Humidity', wind_max: 'Wind', precip_sum: 'Precip.',
        },
        levelLabel: 'Level',
        levelNames: { 1: 'low danger', 2: 'moderate danger', 3: 'considerable danger', 4: 'high danger', 5: 'very high danger' },
        uncertaintyTitleProbability: 'Probability of moving to a higher danger level',
        uncertaintyTitleStd: 'Spread across ensemble members',
        regionNames: { 1: 'Jura', 2: 'Central Plateau', 3: 'Northern Pre-Alps', 4: 'Alps (high elevation)', 5: 'Alps (low elevation)', 6: 'Southern region' },
        ensembleMembers: 'ensemble members',
        cardControl: 'Control', cardAggregated: 'Aggregated (P80/alert region)',
        cardMean: 'Ensemble mean', cardMax: 'Ensemble maximum', cardIqr: 'IQR (uncertainty)',
        hourlyChartTitle: 'Hourly evolution by alert region', hourlyCompareNone: 'No comparison',
        hourlyChartDailyOnly: 'Single daily value -- viewable directly on the maps above.',
        navAggregated: 'Alert', navPixel: 'Detail', navHourly: 'Hourly evolution',
        aggregatedSectionTitle: 'Alert level (aggregated by region)',
        pixelMapsSectionTitle: 'Detailed maps (pixel data)',
        hourlyMeanLabel: 'Ensemble mean', hourlyMaxLabel: 'Ensemble max', hourlyKendaLabel: 'KENDA (observed)', hourlyObservedLabel: 'Observation', hourlyForecastLabel: 'Forecast', pixelChartTitle: 'Hourly evolution (pixel)', pixelChartNoMetadata: 'Pixel-level data unavailable.', pixelChartUnsupportedIndicator: 'This indicator is not yet supported for the pixel view (prototype).', pixelChartLoading: 'Computing...', pixelChartError: 'Computation failed -- please try again.', pixelChartClickInstruction: 'Click on the map above to display this pixel\'s hourly evolution.',
      },
    };

    function t(key) {
      return (I18N[currentLang] && I18N[currentLang][key]) || I18N.fr[key] || key;
    }

    let manifest = null;
    let runDate = null; // Date JS, ancre pour tous les calculs de jour/heure (pas "aujourd'hui" du navigateur -- peut differer du jour de generation)
    let cacheBust = ''; // derive de manifest.run_datetime_utc -- evite qu'un navigateur serve un PNG/JSON en cache d'un run precedent apres un recalcul
    let kendaHourlyData = null; // {indicateur_court: {region_id: [72 valeurs, historique glissant 3 jours]}} -- pour la comparaison prevision/observe sur le graphique horaire
    let pixelMetadata = null; // {height, width, ...} -- dimensions EXACTES de la grille utilisee par la fonction serverless /api/pixel-fwi (prototype graphique par pixel), necessaires pour convertir lat/lng en ligne/colonne de facon coherente avec le backend
    let regionThresholds = null; // {indicateur: {code_region_climatique: [seuil_bas, seuil_modere, seuil_eleve, seuil_tresEleve]}}
    let alertRegionData = null; // meme format, codes region d'alerte -- pour savoir sur quelle region l'utilisateur a clique

    // Contexte par carte -- generique, reutilise pour les deux instances
    // (carte principale = valeur/classe, carte secondaire = incertitude).
    // Evite de dupliquer integralement chaque fonction pour map1/map2.
    function createMapContext(tooltipElId) {
      return {
        map: null, overlayLayer: null, regionsLayer: null,
        tooltipEl: document.getElementById(tooltipElId),
        currentValuesData: null, currentHourData: null,
        cardKey: null, // quelle carte ce slot affiche actuellement ('main'/'aggregated'/'mean'/'max'/'iqr')
      };
    }
    const N_CARD_SLOTS = 2; // slot 0 = carte de detail fusionnee (controle/moyenne/max ou controle/IQR selon dropdown), slot 1 = carte agregee. Auparavant 4 (une carte separee par role) -- fusionne en une seule carte de detail avec selecteur, a la demande.
    const mapContexts = Array.from({ length: N_CARD_SLOTS }, (_, i) => createMapContext(`fwi-tooltip-${i}`));
    let isSyncingMaps = false; // garde-fou anti-reentrance pour la synchronisation des cartes

    // Les 6 indices FWI ont 3 runs possibles pour la carte de detail
    // (controle/moyenne/max) + la carte agregee a part ; les 4
    // parametres meteo n'en ont que 2 (controle/IQR) -- pas de
    // moyenne/max par pixel pour la meteo (seule l'incertitude IQR
    // l'est, cf. discussion).
    const FWI_CARD_KEYS = ['main', 'aggregated', 'mean', 'max'];
    const WEATHER_CARD_KEYS = ['main', 'iqr'];
    const CARD_TITLE_KEYS = { main: 'cardControl', aggregated: 'cardAggregated', mean: 'cardMean', max: 'cardMax', iqr: 'cardIqr' };
    let currentRunKey = 'main'; // run actuellement affiche sur la carte de detail fusionnee -- 'main'/'mean'/'max' (FWI) ou 'main'/'iqr' (meteo), pilote par le nouveau selecteur

    function windowStartDate(dayOffset) {
      // Midi LST (UTC+1 FIXE, jamais ajuste pour l'heure d'ete) -- doit
      // rester rigoureusement coherent avec local_noon_utc() cote Python
      // (compute_fwi_national.py). Calcule directement en UTC pour eviter
      // toute dependance au fuseau civil du navigateur (qui basculerait
      // avec l'heure d'ete et introduirait un decalage d'1h en ete).
      const d = new Date(Date.UTC(runDate.getUTCFullYear(), runDate.getUTCMonth(), runDate.getUTCDate()));
      d.setUTCDate(d.getUTCDate() + dayOffset);
      d.setUTCHours(11, 0, 0, 0); // midi LST (UTC+1 fixe) = 11h00 UTC
      return d;
    }

    function formatDayButtonLabel(dayOffset) {
      if (dayOffset === 0) return t('todayLabel');
      const date = windowStartDate(dayOffset);
      return new Intl.DateTimeFormat(LOCALE_BY_LANG[currentLang], { weekday: 'long', timeZone: 'UTC' }).format(date);
    }

    function formatPeakHour(dayOffset, hourIndex) {
      // hourIndex = position dans la fenetre (0 = midi LST du jour de
      // demarrage), PAS une heure locale civile. Affiche directement en
      // convention LST (UTC+1 fixe) -- coherent avec le calcul, pas de
      // conversion vers l'heure civile (qui ajouterait de la confusion
      // sans gain reel de clarte). Jour abrege INCLUS -- sans lui,
      // l'heure seule est ambigue puisque la fenetre (midi-a-midi)
      // couvre systematiquement 2 jours calendaires (signale en
      // pratique : "14h" ne suffit pas a savoir de quel jour il s'agit).
      const base = new Date(windowStartDate(dayOffset));
      base.setUTCHours(base.getUTCHours() + hourIndex);
      const dayLabel = new Intl.DateTimeFormat(LOCALE_BY_LANG[currentLang], { weekday: 'short', timeZone: 'UTC' }).format(base);
      return `${dayLabel} ${base.getUTCHours()}h`;
    }

    function formatMultiDayHourLabel(dayOffset, hourIndex) {
      // Meme principe que formatPeakHour, mais inclut le jour abrege --
      // necessaire pour le graphique concatenant les 4 jours de
      // prevision d'affilee (96h), ou "14h" seul serait ambigu.
      const base = new Date(windowStartDate(dayOffset));
      base.setUTCHours(base.getUTCHours() + hourIndex);
      const dayLabel = new Intl.DateTimeFormat(LOCALE_BY_LANG[currentLang], { weekday: 'short', timeZone: 'UTC' }).format(base);
      return `${dayLabel} ${base.getUTCHours()}h`;
    }

    function buildIndicatorSelect() {
      const sel = document.getElementById('indicator-select');
      sel.innerHTML = INDICATOR_KEYS.map(key => `<option value="${key}">${t('indicators')[key]}</option>`).join('');
      sel.value = currentIndicator;
    }

    // --- Graphique horaire par region d'alerte -----------------------
    // Correspondance indicateur -> cle courte utilisee dans
    // hourly_by_region_control_J{jour}.json (cf. compute_fwi_national.py).
    // DC/DMC/BUI absents expres -- ce sont des valeurs JOURNALIERES
    // uniques (pas de notion d'evolution horaire), deja consultables
    // directement sur les cartes.
    const HOURLY_KEY_MAP = {
      ffmc_max: 'ffmc', isi_max: 'isi', fwi_max: 'fwi',
      temp_max: 'temp', rh_min: 'rh', wind_max: 'wind', precip_sum: 'precip',
    };
    // Sous-ensemble ayant une agregation ensemble horaire (moyenne/max)
    // -- pas la meteo (IQR est la metrique d'incertitude retenue pour
    // celle-ci, pas une notion d'evolution horaire moyenne/max).
    const ENSEMBLE_HOURLY_INDICATORS = ['ffmc_max', 'isi_max', 'fwi_max'];
    let alertRegionNames = null; // {region_id: {fr:..., de:..., it:..., en:...}}, construit une fois depuis le geojson
    let selectedHourlyRegionId = null;

    async function buildHourlyRegionSelect() {
      const sel = document.getElementById('hourly-region-select');
      const geojson = await loadRegionsGeojsonOnce();
      if (!geojson) { sel.innerHTML = ''; return; }
      if (!alertRegionNames) {
        alertRegionNames = {};
        for (const feature of geojson.features) {
          const p = feature.properties;
          alertRegionNames[String(p.region_id)] = { de: p.name_de, fr: p.name_fr, it: p.name_it, en: p.name_en };
        }
      }
      const ids = Object.keys(alertRegionNames).sort((a, b) => (alertRegionNames[a][currentLang] || '').localeCompare(alertRegionNames[b][currentLang] || ''));
      sel.innerHTML = ids.map(id => `<option value="${id}">${alertRegionNames[id][currentLang] || id}</option>`).join('');
      if (selectedHourlyRegionId === null || !alertRegionNames[selectedHourlyRegionId]) {
        selectedHourlyRegionId = ids[0] || null;
      }
      sel.value = selectedHourlyRegionId;
    }

    function buildHourlyCompareSelect() {
      const sel = document.getElementById('hourly-compare-select');
      const options = INDICATOR_KEYS.filter(key => key !== currentIndicator && HOURLY_KEY_MAP[key]);
      sel.innerHTML = `<option value="">${t('hourlyCompareNone')}</option>` +
        options.map(key => `<option value="${key}">${t('indicators')[key]}</option>`).join('');
    }

    async function loadHourlyByRegionData(dayOffset, kind) {
      // kind: 'control' -> {indicateur: {region: [24 valeurs]}}
      //       'ensemble' -> {indicateur: {mean: {region: [...]}, max: {region: [...]}}}
      const path = `data/processed/fwi/hourly_by_region_${kind}_J${dayOffset}.json?v=${cacheBust}`;
      const res = await fetch(path);
      return res.ok ? res.json() : null;
    }

    async function loadAllDaysHourlyData(kind) {
      // Charge les 4 jours en parallele, plutot qu'un seul jour a la fois
      // -- le graphique affiche desormais la prevision complete d'affilee
      // (96h), pas juste le jour actuellement selectionne sur les cartes.
      const results = await Promise.all([0, 1, 2, 3].map(day => loadHourlyByRegionData(day, kind)));
      return results; // [donnees_J0, donnees_J1, donnees_J2, donnees_J3] -- null si absent
    }

    async function updateHourlyChart() {
      const titleEl = document.getElementById('hourly-chart-title');
      const noteEl = document.getElementById('hourly-chart-unavailable-note');
      const plotEl = document.getElementById('hourly-chart-plot');
      titleEl.textContent = t('hourlyChartTitle'); // plus le nom de l'indicateur -- deja visible sur l'axe des y, redondant et prend de la place

      if (!HOURLY_KEY_MAP[currentIndicator]) {
        // DC/DMC/BUI : valeur journaliere unique, pas de courbe horaire
        noteEl.style.display = 'block';
        noteEl.textContent = t('hourlyChartDailyOnly');
        plotEl.style.display = 'none';
        return;
      }
      noteEl.style.display = 'none';
      plotEl.style.display = 'block';

      const allDaysData = await loadAllDaysHourlyData('control');
      if (allDaysData.every(d => !d) || !selectedHourlyRegionId) {
        Plotly.newPlot(plotEl, [], { annotations: [{ text: t('dataUnavailable'), showarrow: false, xref: 'paper', yref: 'paper', x: 0.5, y: 0.5 }] });
        return;
      }

      // Concatene les 4 jours d'affilee (jusqu'a 96h) -- un jour manquant
      // (donnee indisponible) laisse simplement un trou dans la courbe,
      // plutot que de faire echouer tout l'affichage.
      function concatenateAcrossDays(key) {
        const xLabels = [], values = [];
        for (let day = 0; day < 4; day++) {
          const dayData = allDaysData[day];
          const series = dayData?.[key]?.[selectedHourlyRegionId];
          if (!series) continue;
          series.forEach((v, h) => { xLabels.push(formatMultiDayHourLabel(day, h)); values.push(v); });
        }
        return { xLabels, values };
      }

      const mainKey = HOURLY_KEY_MAP[currentIndicator];
      const { xLabels, values: mainValues } = concatenateAcrossDays(mainKey);
      if (mainValues.length === 0) {
        Plotly.newPlot(plotEl, [], { annotations: [{ text: t('dataUnavailable'), showarrow: false, xref: 'paper', yref: 'paper', x: 0.5, y: 0.5 }] });
        return;
      }

      // Suit le maximum reel des COURBES uniquement (jamais des bandes de
      // fond, qui peuvent s'etendre plus haut que les seuils pour rester
      // visuellement completes) -- sert a fixer une plage Y explicite,
      // sinon Plotly etend automatiquement l'axe pour englober aussi les
      // bandes de fond (comportement observe en pratique, plage Y bien
      // trop grande).
      // Suit le MINIMUM et le maximum reels des COURBES uniquement
      // (jamais des bandes de fond) -- sert a fixer une plage Y explicite
      // sur TOUTE la plage utile. Auparavant, la borne basse etait figee
      // a 0 -- correct pour un indice comme le DC (variation large,
      // souvent proche de 0), mais pour le FFMC (echelle bornee, valeurs
      // typiquement hautes et regroupees, ex. 82-95) ca ecrasait les
      // courbes dans le haut du graphique, gaspillant l'essentiel de
      // l'espace vertical sur une plage 0-80 jamais atteinte (signale en
      // pratique : region Ajoie, minimum reel 81.8 mais ymin reste a 0).
      let curveMaxValue = Math.max(...mainValues.filter(v => v !== null && !isNaN(v)));
      let curveMinValue = Math.min(...mainValues.filter(v => v !== null && !isNaN(v)));

      // Precipitation -- cumul PAR HEURE, pas une grandeur qui evolue en
      // continu comme un FWI ou une temperature -- un barplot (une barre
      // par heure) est plus fidele a sa nature qu'une courbe.
      const isPrecip = mainKey === 'precip';
      const traces = [isPrecip
        ? { x: xLabels, y: mainValues, type: 'bar', name: t('indicators')[currentIndicator], marker: { color: '#2980b9' } }
        : { x: xLabels, y: mainValues, mode: 'lines', name: t('indicators')[currentIndicator], line: { color: '#c0392b', width: 2 } }];

      // Moyenne/max d'ensemble AFFICHEES PAR DEFAUT (pas besoin du
      // selecteur de comparaison) -- disponibles uniquement pour
      // FFMC/ISI/FWI (les seuls indices horaires ; l'agregation
      // ensemble n'est pas calculee pour la meteo, cf. discussion IQR).
      if (ENSEMBLE_HOURLY_INDICATORS.includes(currentIndicator)) {
        const allDaysEnsemble = await loadAllDaysHourlyData('ensemble');
        function concatenateEnsembleAcrossDays(statKey) {
          const values = [];
          for (let day = 0; day < 4; day++) {
            const series = allDaysEnsemble[day]?.[mainKey]?.[statKey]?.[selectedHourlyRegionId];
            if (!series) continue;
            values.push(...series);
          }
          return values;
        }
        const meanValues = concatenateEnsembleAcrossDays('mean');
        const maxValues = concatenateEnsembleAcrossDays('max');
        if (meanValues.length === xLabels.length) {
          traces.push({ x: xLabels, y: meanValues, mode: 'lines', name: t('hourlyMeanLabel'),
                        line: { color: '#e67e22', width: 2, dash: 'dash' } });
          const meanFinite = meanValues.filter(v => v !== null && !isNaN(v));
          curveMaxValue = Math.max(curveMaxValue, ...meanFinite);
          curveMinValue = Math.min(curveMinValue, ...meanFinite);
        }
        if (maxValues.length === xLabels.length) {
          traces.push({ x: xLabels, y: maxValues, mode: 'lines', name: t('hourlyMaxLabel'),
                        line: { color: '#8e44ad', width: 2, dash: 'dot' } });
          const maxFinite = maxValues.filter(v => v !== null && !isNaN(v));
          curveMaxValue = Math.max(curveMaxValue, ...maxFinite);
          curveMinValue = Math.min(curveMinValue, ...maxFinite);
        }
      }

      const compareKey = document.getElementById('hourly-compare-select').value;
      if (compareKey && HOURLY_KEY_MAP[compareKey]) {
        const { values: compareValues } = concatenateAcrossDays(HOURLY_KEY_MAP[compareKey]);
        if (compareValues.length > 0) {
          const compareIsPrecip = HOURLY_KEY_MAP[compareKey] === 'precip';
          traces.push(compareIsPrecip
            ? { x: xLabels, y: compareValues, type: 'bar', name: t('indicators')[compareKey], yaxis: 'y2', marker: { color: '#2980b9', opacity: 0.6 } }
            : { x: xLabels, y: compareValues, mode: 'lines', name: t('indicators')[compareKey], yaxis: 'y2', line: { color: '#2980b9', width: 2 } });
        }
      }

      // Historique KENDA (observe) -- superpose a la prevision pour
      // visualiser l'erreur. Utilise son PROPRE tableau x (pas xLabels,
      // qui reste celui de la prevision seule) -- Plotly n'exige pas que
      // toutes les traces partagent le meme axe x, chacune n'a besoin que
      // de couvrir sa propre plage. Fenetre KENDA : 3 jours se terminant
      // exactement a la meme heure ou commence la prevision (J0, midi
      // LST) -- meme convention de decoupage journalier des deux cotes
      // (confirme : windowStartDate() cote JS et local_noon_utc() cote
      // Python), donc les deux segments s'enchainent sans discontinuite.
      let kendaXLabels = [];
      const kendaKey = HOURLY_KEY_MAP[currentIndicator];
      const kendaSeries = kendaHourlyData?.[kendaKey]?.[selectedHourlyRegionId];
      if (kendaSeries && kendaSeries.length > 0) {
        const kendaDays = Math.ceil(kendaSeries.length / 24);
        for (let day = 0; day < kendaDays; day++) {
          for (let h = 0; h < 24 && kendaXLabels.length < kendaSeries.length; h++) {
            kendaXLabels.push(formatMultiDayHourLabel(day - kendaDays, h));
          }
        }
        const kendaIsPrecip = kendaKey === 'precip';
        traces.push(kendaIsPrecip
          ? { x: kendaXLabels, y: kendaSeries, type: 'bar', name: t('hourlyKendaLabel'), marker: { color: '#16a085', opacity: 0.5 } }
          : { x: kendaXLabels, y: kendaSeries, mode: 'lines', name: t('hourlyKendaLabel'), line: { color: '#16a085', width: 2, dash: 'dashdot' } });
        const kendaFinite = kendaSeries.filter(v => v !== null && !isNaN(v));
        if (kendaFinite.length > 0) {
          curveMaxValue = Math.max(curveMaxValue, ...kendaFinite);
          curveMinValue = Math.min(curveMinValue, ...kendaFinite);
        }
      }

      // Un seul chiffre apres la virgule au survol -- Plotly affiche
      // sinon la valeur brute non arrondie (potentiellement de nombreuses
      // decimales). Applique uniformement a toutes les traces en une
      // passe, plutot que de repeter le meme hovertemplate a chaque point
      // de construction ci-dessus. %{x} inclus -- l'heure (deja au format
      // lisible "jou. Hh" via xLabels) manquait du tooltip auparavant.
      traces.forEach(tr => { tr.hovertemplate = '%{x} : %{y:.1f}<extra></extra>'; });

      // Optimisation des etiquettes de l'axe X -- avec l'historique KENDA
      // en plus des 96h de prevision, afficher toutes les etiquettes
      // serait illisible. Approche dynamique : vise environ 16 etiquettes
      // visibles sur la plage COMBINEE (historique + prevision), peu
      // importe le nombre total d'heures.
      const allTimelineLabels = [...kendaXLabels, ...xLabels];      // dynamique : vise environ 16 etiquettes visibles, peu importe le
      // nombre total d'heures (fonctionne aussi bien si des jours
      // manquent -- moins de 96 points au total).
      const targetTickCount = 16;
      const tickStep = Math.max(1, Math.round(allTimelineLabels.length / targetTickCount));
      const tickvals = [], ticktext = [];
      for (let i = 0; i < allTimelineLabels.length; i += tickStep) {
        tickvals.push(allTimelineLabels[i]);
        ticktext.push(allTimelineLabels[i]);
      }

      // Bandes de fond colorees par degre de danger -- permet de situer
      // les courbes par rapport aux classes officielles, sans avoir a
      // regarder la carte a cote. Seuils de la region CLIMATIQUE
      // DOMINANTE de la region d'alerte selectionnee (coherent avec la
      // classification utilisee partout ailleurs dans le projet).
      // N'existe que pour FFMC/ISI/FWI (seuls indices avec des seuils
      // regionaux -- la meteo n'en a pas, cf. classify_weather.py).
      //
      // Marge PROPORTIONNELLE A L'ETENDUE REELLE des courbes (max-min),
      // pas juste un pourcentage du maximum -- une marge basee sur le
      // maximum seul n'aurait aucun sens pour la borne basse (et
      // maintenait a tort ymin=0 auparavant). Garde-fou (Math.max(...,1))
      // si les courbes sont quasi plates (span proche de 0).
      const curveSpan = curveMaxValue - curveMinValue;
      const yMargin = curveSpan > 0 ? curveSpan * 0.1 : Math.max(curveMaxValue * 0.1, 1);
      const yAxisMin = Math.max(0, curveMinValue - yMargin); // jamais negatif -- tous nos indicateurs FWI sont non-negatifs par definition
      const yAxisMax = curveMaxValue + yMargin;
      const shapes = [];
      // Seuil NATIONAL UNIQUE par indicateur desormais (plus de
      // decoupage par region climatique) -- lecture directe, plus besoin
      // de savoir quelle region climatique dominante s'applique.
      if (regionThresholds?.[currentIndicator]) {
        const thresholds = regionThresholds[currentIndicator];
        if (thresholds) {
          const [low, mod, high, vhigh] = thresholds;
          const bands = [
            { from: 0, to: low, level: 1 },
            { from: low, to: mod, level: 2 },
            { from: mod, to: high, level: 3 },
            { from: high, to: vhigh, level: 4 },
            { from: vhigh, to: yAxisMax, level: 5 }, // plafonnee exactement a la borne de l'axe, jamais au-dela
          ];
          bands.forEach(b => {
            if (b.from >= yAxisMax || b.to <= yAxisMin) return; // bande entierement hors-cadre (sous ymin ou au-dessus de ymax) -- inutile de la dessiner
            shapes.push({
              type: 'rect', xref: 'paper', x0: 0, x1: 1,
              yref: 'y', y0: Math.max(b.from, yAxisMin), y1: Math.min(b.to, yAxisMax), // jamais hors de la plage visible de l'axe, ni en haut ni en bas
              fillcolor: OFFICIAL_LEVEL_COLORS[b.level], opacity: 0.75, // meme alpha que le remplissage des polygones sur la carte agregee -- coherent avec le reste du projet
              line: { width: 0 }, layer: 'below',
            });
          });
        }
      }

      // Repere visuel entre l'historique observe (KENDA) et la prevision
      // (ICON) -- sans lui, la coupure ou la courbe KENDA s'arrete n'est
      // pas evidente a comprendre au premier coup d'oeil. Trait vertical
      // fin + 2 fleches en sens oppose, uniquement si de l'historique
      // KENDA est effectivement present sur ce graphique.
      const annotations = [];
      if (kendaXLabels.length > 0) {
        const boundaryX = xLabels[0]; // premiere heure de la prevision -- tout ce qui precede est observe
        shapes.push({
          type: 'line', xref: 'x', x0: boundaryX, x1: boundaryX,
          yref: 'paper', y0: 0, y1: 1,
          line: { color: '#333333', width: 1, dash: 'dot' },
        });
        annotations.push(
          { x: boundaryX, y: 1.08, yref: 'paper', xref: 'x', text: `← ${t('hourlyObservedLabel')}`,
            showarrow: false, xanchor: 'right', font: { size: 11, color: '#555555' } },
          { x: boundaryX, y: 1.08, yref: 'paper', xref: 'x', text: `${t('hourlyForecastLabel')} →`,
            showarrow: false, xanchor: 'left', font: { size: 11, color: '#555555' } },
        );
      }

      const layout = {
        margin: { l: 50, r: compareKey ? 50 : 20, t: 30, b: 60 }, // marge haute agrandie (10->30) -- laisse la place aux annotations Observations/Prevision, sinon rognees
        xaxis: { title: '', tickvals, ticktext, tickangle: -45 },
        yaxis: { title: t('indicators')[currentIndicator], tickformat: '.1f', range: [yAxisMin, yAxisMax], autorange: false }, // autorange:false explicite -- elimine toute ambiguite sur une possible influence des shapes (bandes) sur l'echelle automatique
        legend: { orientation: 'h', y: -0.25 },
        shapes,
        annotations,
      };
      if (compareKey) {
        // La cle yaxis2 ne doit EXISTER que si une comparaison est active
        // -- yaxis2:undefined (essaye precedemment) cree quand meme la
        // cle avec une valeur vide, et Plotly tente de la traiter comme
        // un vrai axe, plantant sur une propriete manquante (y.anchor).
        layout.yaxis2 = { title: t('indicators')[compareKey], overlaying: 'y', side: 'right', tickformat: '.1f' };
      }
      Plotly.newPlot(plotEl, traces, layout, { responsive: true, displayModeBar: false });
    }

    async function initHourlyChartSection() {
      await buildHourlyRegionSelect();
      buildHourlyCompareSelect();
      document.getElementById('hourly-region-select').addEventListener('change', (e) => {
        selectedHourlyRegionId = e.target.value;
        updateHourlyChart();
      });
      document.getElementById('hourly-compare-select').addEventListener('change', updateHourlyChart);
      await updateHourlyChart();
    }

    // Doit rester coherent avec PALETTES dans render_fwi_maps.py
    const PALETTE_BY_INDICATOR = {
      fwi_max: 'danger', isi_max: 'danger', ffmc_max: 'danger', dc: 'danger', dmc: 'danger', bui: 'danger',
      temp_max: 'temp', rh_min: 'humidity', wind_max: 'wind', precip_sum: 'precip',
    };
    const PALETTE_CSS = {
      danger: 'linear-gradient(to right, rgb(46,139,87) 0%, rgb(240,200,40) 40%, rgb(230,126,34) 70%, rgb(200,40,30) 100%)',
      temp: 'linear-gradient(to right, rgb(49,111,145) 0%, rgb(240,200,40) 50%, rgb(192,83,44) 100%)',
      humidity: 'linear-gradient(to right, rgb(192,83,44) 0%, rgb(240,200,40) 50%, rgb(49,111,145) 100%)',
      wind: 'linear-gradient(to right, rgb(245,245,245) 0%, rgb(30,60,120) 100%)',
      precip: 'linear-gradient(to right, rgb(245,245,245) 0%, rgb(20,50,130) 100%)',
    };

    // Doit rester coherent avec OFFICIAL_LEVEL_COLORS dans classify_fwi_regions.py
    const OFFICIAL_LEVEL_COLORS = { 1: '#ccff66', 2: '#ffff00', 3: '#ff9900', 4: '#ff0000', 5: '#800000' };

    // Legende generique par emplacement de carte -- gere les 3 types
    // possibles : "danger_levels" (5 degres officiels, memes couleurs
    // pour controle/agregee/moyenne/max), "weather_bins" (nombre de
    // classes VARIABLE par parametre, cf. classify_weather.py, fourni par
    // le manifeste sous weather_legend), et continu (IQR uniquement).
    // Legende PARTAGEE -- affichee UNE FOIS au-dessus des cartes (pas
    // repetee dans chaque carte, qui garde juste son titre). Pour les
    // indices FWI (4 cartes), un seul bloc suffit (memes 5 degres
    // officiels partout). Pour la meteo (2 cartes), deux blocs cote a
    // cote (valeurs + IQR, deux legendes differentes).
    function updateSharedLegend(dayEntry) {
      const block0 = document.getElementById('shared-legend-block-0');
      const block1 = document.getElementById('shared-legend-block-1');

      function fillBlock(idx, titleText, kind, extra) {
        document.getElementById(`shared-legend-title-${idx}`).textContent = titleText;
        const continuousEl = document.getElementById(`shared-legend-continuous-${idx}`);
        const discreteEl = document.getElementById(`shared-legend-discrete-${idx}`);
        if (kind === 'danger_levels') {
          continuousEl.style.display = 'none';
          discreteEl.style.display = 'block';
          discreteEl.innerHTML = [1, 2, 3, 4, 5].map(level => `
            <span class="legend-item legend-item-compact">
              <span class="legend-swatch" style="background:${OFFICIAL_LEVEL_COLORS[level]}"></span>${t('levelLabel')} ${level}: ${t('levelNames')[level]}
            </span>
          `).join('');
        } else if (kind === 'weather_bins') {
          continuousEl.style.display = 'none';
          discreteEl.style.display = 'block';
          discreteEl.innerHTML = extra.labels.map((label, i) => `
            <span class="legend-item legend-item-compact">
              <span class="legend-swatch" style="background:${extra.colors[i]}"></span>${label}
            </span>
          `).join('');
        } else if (kind === 'discrete_iqr') {
          // Classes EGALES calculees dynamiquement (le max d'IQR varie
          // d'un jour a l'autre) -- etiquettes generees a la volee a
          // partir des bornes fournies par le manifeste (discrete_bounds).
          continuousEl.style.display = 'none';
          discreteEl.style.display = 'block';
          const bounds = extra.bounds || [];
          const colors = extra.colors || [];
          const unit = extra.unit || '';
          const labels = colors.map((_, i) => {
            if (i === 0) return `< ${bounds[0]?.toFixed(1) ?? '?'}${unit}`;
            if (i === colors.length - 1) return `> ${bounds[bounds.length - 1]?.toFixed(1) ?? '?'}${unit}`;
            return `${bounds[i - 1]?.toFixed(1)} - ${bounds[i]?.toFixed(1)}${unit}`;
          });
          discreteEl.innerHTML = labels.map((label, i) => `
            <span class="legend-item legend-item-compact">
              <span class="legend-swatch" style="background:${colors[i]}"></span>${label}
            </span>
          `).join('');
        } else { // continu (residuel, plus utilise pour l'IQR desormais discretisee)
          discreteEl.style.display = 'none';
          continuousEl.style.display = 'block';
          document.getElementById(`shared-legend-min-${idx}`).textContent = `0${extra.unit || ''}`;
          document.getElementById(`shared-legend-max-${idx}`).textContent = `${extra.maxVal !== null ? extra.maxVal.toFixed(1) : '?'}${extra.unit || ''}`;
          document.getElementById(`shared-legend-bar-${idx}`).style.background = PALETTE_CSS.wind;
        }
      }

      if (!dayEntry) {
        block0.style.display = 'none';
        block1.style.display = 'none';
        return;
      }

      if (dayEntry.classification_type === 'danger_levels') {
        block0.style.display = 'block';
        block1.style.display = 'none';
        fillBlock(0, '', 'danger_levels', null); // pas de titre -- redondant avec le menu deroulant, qui affiche deja l'indicateur
      } else if (dayEntry.classification_type === 'weather_bins') {
        block0.style.display = 'block';
        block1.style.display = dayEntry.cards?.iqr ? 'block' : 'none';
        fillBlock(0, t('cardControl'), 'weather_bins', dayEntry.weather_legend);
        if (dayEntry.cards?.iqr) {
          const iqrCard = dayEntry.cards.iqr;
          fillBlock(1, t('cardIqr'), 'discrete_iqr', { unit: iqrCard.unit, bounds: iqrCard.discrete_bounds, colors: iqrCard.discrete_colors });
        }
      } else {
        block0.style.display = 'none';
        block1.style.display = 'none';
      }
    }

    async function loadAllCards() {
      const dayEntry = manifest.days[String(currentDay)]?.[currentIndicator];
      const warningEl = document.getElementById('data-warning');
      if (!dayEntry) {
        warningEl.style.display = 'block';
        warningEl.textContent = t('dataUnavailable');
        mapContexts.forEach(ctx => { if (ctx.overlayLayer) ctx.map.removeLayer(ctx.overlayLayer); });
        return;
      }
      warningEl.style.display = 'none';

      const isFwiType = dayEntry.classification_type === 'danger_levels';
      const cardKeys = isFwiType ? FWI_CARD_KEYS : WEATHER_CARD_KEYS;
      const bounds = [manifest.bounds.southWest, manifest.bounds.northEast];

      // La carte agregee n'a de sens que pour les indices FWI -- la
      // meteo n'a pas de notion d'agregation par region d'alerte. Cachee
      // SEULEMENT la carte (aggregated-chart-block), PAS la section
      // entiere -- celle-ci contient aussi le graphique d'evolution par
      // region depuis la fusion des groupes, qui LUI reste pertinent
      // pour la meteo (temperature/precipitation dans le temps, etc.).
      document.getElementById('aggregated-chart-block').style.display = isFwiType ? 'block' : 'none';
      const aggregatedContainer = document.getElementById('aggregated-maps-container');
      const pixelContainer = document.getElementById('pixel-maps-container');
      // Attenue legerement la grille pendant le chargement -- evite
      // l'effet de "vague" ou chaque carte apparaissait l'une apres
      // l'autre au fur et a mesure de ses propres donnees (signale comme
      // peu fluide) : maintenant, tout le monde change d'aspect au MEME
      // moment, une fois que TOUTES les cartes ont fini de charger.
      aggregatedContainer.style.transition = 'opacity 0.15s';
      pixelContainer.style.transition = 'opacity 0.15s';
      aggregatedContainer.style.opacity = '0.4';
      pixelContainer.style.opacity = '0.4';

      // PASSE 1 -- SYNCHRONE, pour LES 4 CARTES D'ABORD : determine le
      // role de chaque emplacement et deplace/redimensionne son wrapper
      // si besoin. CRUCIAL que ceci se termine pour toutes les cartes
      // AVANT que la carte 0 (ou toute autre) ne mesure sa largeur reelle
      // -- sinon la carte 0, traitee en premier par Promise.all, mesurait
      // sa largeur AVANT que la carte agregee n'ait quitte le conteneur
      // partage, se basant a tort sur un partage a 4 au lieu de 3 (les
      // cartes 2/3, traitees apres coup dans la meme passe, mesuraient
      // deja correctement) -- cause confirmee du decalage persistant sur
      // la toute premiere carte specifiquement.
      // Options du run pour l'indicateur actuel -- exclut "aggregated"
      // (sa propre section, pas une option du selecteur de run). FWI :
      // controle/moyenne/max. Meteo : controle/IQR.
      const runOptions = cardKeys.filter(k => k !== 'aggregated');
      if (!runOptions.includes(currentRunKey)) currentRunKey = runOptions[0] || 'main'; // repli si le run choisi n'existe pas pour ce type d'indicateur (ex. 'max' invalide en bascule vers la meteo)

      const runSelector = document.getElementById('run-selector');
      runSelector.innerHTML = runOptions.map(k => `<option value="${k}">${t(CARD_TITLE_KEYS[k] || 'cardControl')}</option>`).join('');
      runSelector.value = currentRunKey;

      function assignCardRole(i) {
        const wrapper = document.getElementById(`map-wrapper-${i}`);
        const ctx = mapContexts[i];

        // Slot 0 = carte de detail FUSIONNEE, pilotee par le selecteur de
        // run (plus une carte fixe par role) ; slot 1 = carte agregee,
        // absente pour la meteo (pas de notion d'agregation par region
        // pour temp/precip/etc.).
        const cardKey = i === 0 ? currentRunKey : (cardKeys.includes('aggregated') ? 'aggregated' : null);

        if (!cardKey) {
          wrapper.style.display = 'none';
          return null;
        }
        wrapper.style.display = 'block';
        ctx.cardKey = cardKey;
        if (i === 1) document.getElementById('map-card-title-1').textContent = t(CARD_TITLE_KEYS[cardKey] || 'cardAggregated');

        // Deplace la carte vers le BON conteneur selon son ROLE actuel
        // (pas sa position fixe) -- necessaire car le meme emplacement
        // (slot 1) est "agregee" pour les indices FWI mais absent pour la
        // meteo -- une simple separation par position ne fonctionnerait
        // pas pour les deux cas. Les cartes Leaflet tolerent d'etre
        // deplacees dans le DOM tant qu'on appelle invalidateSize()
        // ensuite (teste et confirme dans ce projet).
        const targetContainer = cardKey === 'aggregated' ? aggregatedContainer : pixelContainer;
        const wasReparented = wrapper.parentElement !== targetContainer;
        if (wasReparented) {
          targetContainer.appendChild(wrapper);
        }
        // Taille de carte AGRANDIE uniquement pour le role "agregee".
        const mapDiv = document.getElementById(`fwi-map-${i}`);
        const wantsBigMap = cardKey === 'aggregated';
        const classChanged = mapDiv.classList.contains('aggregated-map') !== wantsBigMap;
        if (classChanged) {
          mapDiv.classList.toggle('aggregated-map', wantsBigMap);
          mapDiv.classList.toggle('fwi-national-map', !wantsBigMap);
        }
        return { cardKey, wantsBigMap, classChanged, needsResize: wasReparented || classChanged };
      }

      const roleResults = [0, 1].map(i => assignCardRole(i));

      // PASSE 2 -- ASYNCHRONE, EN PARALLELE : maintenant que TOUS les
      // deplacements/changements de classe sont faits, chaque carte peut
      // mesurer sa taille reelle et definitive sans risque qu'un autre
      // emplacement ne bouge encore sous ses pieds.
      async function loadSingleCard(i) {
        const role = roleResults[i];
        if (!role) return; // wrapper cache (i >= cardKeys.length)
        const { cardKey, wantsBigMap, needsResize } = role;
        const ctx = mapContexts[i];

        if (needsResize || sharedMinZoom === null) {
          // sharedMinZoom===null en plus de needsResize -- l'emplacement 0
          // ne change JAMAIS de conteneur ni de classe (toujours en role
          // de detail, jamais agrege), donc needsResize seul serait
          // TOUJOURS faux pour lui, meme au tout premier chargement,
          // empechant le calcul initial du zoom partage de jamais se
          // declencher.
          await waitForNonZeroSize(ctx.map);
          ctx.map.invalidateSize();
          if (wantsBigMap) {
            // Cadrage INDEPENDANT et FIXE pour la carte agregee -- pas de
            // notion de zoom interactif utile ici (vue de synthese, pas
            // d'exploration pixel par pixel) : marge minimale, proche des
            // limites administratives, sans suivre le pan/zoom des
            // cartes de detail (cf. discussion).
            ctx.map.setMinZoom(1); // leve la contrainte partagee -- sinon fitBoundsRobust pourrait etre bride par sharedMinZoom (pense pour un conteneur plus petit)
            const aggBounds = sharedGeoBounds ? sharedGeoBounds.pad(0.03) : L.latLngBounds([[45.78, 5.90], [47.87, 10.55]]);
            fitBoundsRobust(ctx.map, aggBounds);
            ctx.map.setMinZoom(ctx.map.getZoom()); // verrouille sur ce cadrage precis -- pas de dezoom possible, coherent avec "pas besoin de zoom" pour cette carte
            ctx.map.dragging.disable();
            ctx.map.scrollWheelZoom.disable();
            ctx.map.doubleClickZoom.disable();
            ctx.map.touchZoom.disable();
            ctx.map.boxZoom.disable();
            if (ctx.zoomControl) { ctx.map.removeControl(ctx.zoomControl); ctx.zoomControl = null; } // pas de zoom interactif du tout pour cette carte -- le controle +/- n'a plus lieu d'etre
          } else if (sharedMinZoom === null) {
            // PREMIER calcul du zoom partage -- deplace ici (pas dans
            // initMapInstance) precisement parce qu'a ce stade, le
            // repositionnement des cartes dans leur conteneur DEFINITIF
            // (cf. assignCardRole, passe 1) a deja eu lieu : mesurer ICI
            // donne la VRAIE taille finale, pas une taille partagee
            // temporaire avec une carte qui va bientot partir ailleurs
            // (cause du "zoom trop loin + tooltip decale" signale en
            // pratique).
            const boundsToFit = sharedGeoBounds ? sharedGeoBounds.pad(0.03) : L.latLngBounds([[45.78, 5.90], [47.87, 10.55]]);
            fitBoundsRobust(ctx.map, boundsToFit);
            sharedMinZoom = ctx.map.getZoom();
            sharedDefaultCenter = ctx.map.getCenter();
            ctx.map.setMinZoom(sharedMinZoom);
          } else if (sharedMinZoom !== null) {
            // Reintegre la synchronisation partagee si cet emplacement
            // reprend un role de detail (ex. bascule FWI -> meteo, ce
            // meme emplacement redevient IQR) -- reactive les interactions
            // desactivees quand il jouait le role "agregee".
            ctx.map.scrollWheelZoom.enable();
            ctx.map.doubleClickZoom.enable();
            ctx.map.touchZoom.enable();
            ctx.map.boxZoom.enable();
            if (!ctx.zoomControl) { ctx.zoomControl = L.control.zoom({ position: 'bottomright' }).addTo(ctx.map); }
            ctx.map.setMinZoom(sharedMinZoom);
            ctx.map.setView(sharedDefaultCenter, sharedMinZoom, { animate: false });
          }
        }

        const cardData = cardKey === 'main'
          ? { png: dayEntry.png, values: dayEntry.values, unit: dayEntry.unit }
          : dayEntry.cards?.[cardKey];

        // Nettoyage des deux types de couche possibles (raster ou
        // vectoriel) -- une carte peut passer de l'un a l'autre selon
        // l'indicateur/le jour selectionne.
        if (ctx.overlayLayer) { ctx.map.removeLayer(ctx.overlayLayer); ctx.overlayLayer = null; }
        if (ctx.aggregatedLayer) { ctx.map.removeLayer(ctx.aggregatedLayer); ctx.aggregatedLayer = null; }

        if (!cardData) {
          ctx.currentValuesData = null;
          ctx.currentHourData = null;
          return;
        }

        if (cardKey === 'aggregated') {
          // Rendu VECTORIEL -- vrais polygones GeoJSON colores par classe,
          // pas un raster (bords en escalier le long des frontieres
          // administratives, signale comme moins lisible). Les 2 fetch
          // (geojson + valeurs) sont INDEPENDANTS l'un de l'autre --
          // lances en parallele via Promise.all plutot qu'en sequence.
          const [geojson, valuesRes] = await Promise.all([
            loadRegionsGeojsonOnce(),
            fetch(`data/processed/fwi/${cardData.values}?v=${cacheBust}`),
          ]);
          const p80Data = valuesRes.ok ? await valuesRes.json() : {};
          ctx.currentValuesData = p80Data; // {region_id: {p80, class}} -- reutilise pour le tooltip
          if (geojson) {
            ctx.aggregatedLayer = L.geoJSON(geojson, {
              style: (feature) => {
                const info = p80Data[String(feature.properties.region_id)];
                return { fillColor: info ? OFFICIAL_LEVEL_COLORS[info.class] : 'transparent',
                         fillOpacity: info ? 0.75 : 0, color: '#4a4a4a', weight: 1, opacity: 0.6 };
              },
              onEachFeature: (feature, layer) => {
                const info = p80Data[String(feature.properties.region_id)];
                if (info) {
                  layer.bindTooltip(`${t('indicators')[currentIndicator]} (P80) : ${info.p80}${dayEntry.unit}`);
                }
                layer.on('click', () => selectRegionAndScrollToChart(feature.properties.region_id));
              },
            }).addTo(ctx.map);
            if (ctx.regionsLayer) ctx.regionsLayer.bringToFront();
          }
          return;
        }

        // invalidateSize() FRAIS juste avant de positionner l'overlay --
        // par securite supplementaire, meme si la passe 1 a deja stabilise
        // le nombre de cartes partageant le conteneur avant toute mesure.
        ctx.map.invalidateSize();
        ctx.overlayLayer = L.imageOverlay(`data/processed/fwi/${cardData.png}?v=${cacheBust}`, bounds, { opacity: 0.85 }).addTo(ctx.map);
        if (ctx.regionsLayer) ctx.regionsLayer.bringToFront();

        // Les 2 fetch JSON (valeurs + donnees horaires) sont INDEPENDANTS
        // l'un de l'autre -- lances en parallele plutot qu'en sequence.
        const fetchPromises = [];
        fetchPromises.push(cardData.values
          ? fetch(`data/processed/fwi/${cardData.values}?v=${cacheBust}`).then(r => r.ok ? r.json() : null)
          : Promise.resolve(null));
        fetchPromises.push((cardKey === 'main' && dayEntry.hour_values)
          ? fetch(`data/processed/fwi/${dayEntry.hour_values}?v=${cacheBust}`).then(r => r.ok ? r.json() : null)
          : Promise.resolve(null));
        const [valuesData, hourData] = await Promise.all(fetchPromises);
        ctx.currentValuesData = valuesData;
        ctx.currentHourData = hourData;
      }

      // Les 2 cartes se chargent EN PARALLELE (detail fusionnee +
      // agregee) -- auparavant 4 cartes separees, fusionnees en 2 (une
      // carte de detail avec selecteur de run, plus la carte agregee).
      await Promise.all([0, 1].map(i => loadSingleCard(i)));

      aggregatedContainer.style.opacity = '1';
      pixelContainer.style.opacity = '1';


      updateSharedLegend(dayEntry); // une seule fois, apres que toutes les cartes (donc leurs valeurs IQR eventuelles) soient chargees
    }

    function selectRegionAndScrollToChart(regionId) {
      if (!regionId || !alertRegionNames?.[String(regionId)]) return; // region inconnue (ex. hors Suisse) -- ignore silencieusement
      selectedHourlyRegionId = String(regionId);
      const sel = document.getElementById('hourly-region-select');
      if (sel) sel.value = selectedHourlyRegionId;
      updateHourlyChart();
      document.querySelectorAll('.nav-btn').forEach(b => b.classList.toggle('active', b.dataset.target === 'aggregated-section'));
      document.getElementById('hourly-chart-block')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }

    // PROTOTYPE -- graphique par pixel, calcule A LA DEMANDE cote serveur
    // (pas de precalcul pour tous les pixels -- bien trop lourd en
    // stockage, cf. discussion). Portee actuelle : J0 uniquement, et
    // seuls FFMC/ISI/FWI + les 4 parametres meteo sont disponibles (pas
    // DC/DMC/BUI, qui sont des mises a jour quotidiennes uniques, pas
    // une cascade horaire -- moins pertinents pour ce prototype).
    const PIXEL_CHART_SUPPORTED_KEYS = { fwi_max: 'fwi', isi_max: 'isi', ffmc_max: 'ffmc',
                                          temp_max: 'temp', rh_min: 'rh', wind_max: 'wind', precip_sum: 'precip' };

    async function loadAndRenderPixelChart(latlng) {
      const plotEl = document.getElementById('pixel-chart-plot');
      const noteEl = document.getElementById('pixel-chart-unavailable-note');

      if (!pixelMetadata) {
        noteEl.textContent = t('pixelChartNoMetadata');
        noteEl.style.display = 'block';
        plotEl.style.display = 'none';
        return;
      }
      const rc = latLngToRowCol(latlng, pixelMetadata.height, pixelMetadata.width);
      if (!rc) return; // clic hors de la grille (ex. pays voisin) -- ignore silencieusement

      const resultKey = PIXEL_CHART_SUPPORTED_KEYS[currentIndicator];
      if (!resultKey) {
        noteEl.textContent = t('pixelChartUnsupportedIndicator');
        noteEl.style.display = 'block';
        plotEl.style.display = 'none';
        return;
      }

      noteEl.textContent = t('pixelChartLoading');
      noteEl.style.display = 'block';
      plotEl.style.display = 'none';

      try {
        const res = await fetch(`/api/pixel-fwi?row=${rc.row}&col=${rc.col}`);
        if (!res.ok) throw new Error(`Statut HTTP ${res.status}`);
        const data = await res.json();
        if (data.error) throw new Error(data.error);

        const values = data[resultKey];
        const hourLabels = values.map((_, h) => formatMultiDayHourLabel(0, h)); // PROTOTYPE J0 uniquement -- meme convention d'etiquette que le graphique par region

        Plotly.newPlot(plotEl, [{
          x: hourLabels, y: values, mode: 'lines', line: { color: '#2980b9', width: 2 },
          hovertemplate: '%{x} : %{y:.1f}<extra></extra>',
        }], {
          margin: { l: 50, r: 20, t: 10, b: 60 },
          xaxis: { title: '', tickangle: -45 },
          yaxis: { title: t('indicators')[currentIndicator], tickformat: '.1f' },
        }, { responsive: true, displayModeBar: false });

        noteEl.style.display = 'none';
        plotEl.style.display = 'block';
      } catch (err) {
        console.error('Graphique par pixel (prototype) : echec du calcul cote serveur :', err);
        noteEl.textContent = t('pixelChartError');
        noteEl.style.display = 'block';
        plotEl.style.display = 'none';
      }
    }

    function latLngToRowCol(latlng, h, w) {
      const { southWest, northEast } = manifest.bounds;
      const fracX = (latlng.lng - southWest[1]) / (northEast[1] - southWest[1]);
      const fracY = (northEast[0] - latlng.lat) / (northEast[0] - southWest[0]); // nord en haut = ligne 0
      if (fracX < 0 || fracX > 1 || fracY < 0 || fracY > 1) return null;
      const col = Math.min(Math.floor(fracX * w), w - 1);
      const row = Math.min(Math.floor(fracY * h), h - 1);
      return { row, col };
    }

    function pixelValueAtLatLng(latlng, dataObj) {
      if (!dataObj) return null;
      const [h, w] = dataObj.shape;
      const rc = latLngToRowCol(latlng, h, w);
      if (!rc) return null;
      return dataObj.values[rc.row * w + rc.col];
    }

    // Cadrage national -- inspire de la carte DiscoCH (vhi.html/app.js),
    // dont l'approche s'est averee fiable en pratique : fitBounds
    // SYNCHRONE (pas de delai/rAF), setMinZoom natif de Leaflet, et
    // setMaxBounds natif (PAS de mecanisme maison par-dessus). Notre
    // ancienne approche (enforceNationalLock forcant un setView des que
    // la vue ne correspond pas exactement) entrait en conflit avec la
    // correction interne de Leaflet pour respecter maxBounds, causant une
    // boucle infinie -- corrige en abandonnant ce mecanisme maison
    // plutot qu'en continuant a le complexifier. Compromis assume : le
    // glisser reste possible avec une legere marge autour de la Suisse
    // (comme DiscoCH), pas un verrouillage total au zoom minimum.
    // Calcule UNE SEULE FOIS (carte 1) et applique IDENTIQUEMENT aux deux
    // cartes, pour eviter tout risque de divergence entre elles.
    const SWISS_MAX_BOUNDS = [[45.5, 5.3], [48.2, 11.2]]; // legerement plus large, pour ne pas se sentir bloque pile sur la frontiere
    let sharedMinZoom = null;
    let sharedDefaultCenter = null;
    let sharedGeoBounds = null; // hisse au niveau partage -- necessaire pour le recalcul centralise au redimensionnement (cf. init())

    // Charge le GeoJSON UNE SEULE FOIS (pas une fois par carte) -- avant,
    // chaque carte le rechargeait independamment en parallele, risquant
    // une course entre elles pour savoir laquelle definit le cadrage
    // partage en premier. Sa geometrie REELLE sert de reference pour le
    // cadrage (plus fiable qu'un rectangle lat/lng devine a la main).
    let regionsGeojsonPromise = null;
    function loadRegionsGeojsonOnce() {
      if (!regionsGeojsonPromise) {
        regionsGeojsonPromise = fetch('data/processed/waldbrand_regions.geojson')
          .then(r => r.ok ? r.json() : null)
          .catch(err => { console.warn('Limites des regions non chargees :', err); return null; });
      }
      return regionsGeojsonPromise;
    }

    // fitBounds() ROBUSTE -- verifie MECANIQUEMENT apres coup que les
    // bornes voulues sont entierement contenues (dezoome si necessaire),
    // PUIS tente de rezoomer d'un cran a la fois tant que le confinement
    // reste garanti (evite une marge excessive autour du pays) -- l'arrondi
    // de zoom de Leaflet peut couper les bords OU laisser trop de marge
    // selon le rapport d'aspect du conteneur, jamais previsible a l'avance.
    // Fonction PARTAGEE (pas nichee dans initMapInstance) -- necessaire
    // depuis loadAllCards() aussi, pour le cadrage independant de la
    // carte agregee (cf. discussion sur le decouplage du zoom).
    // Attend ACTIVEMENT que le conteneur ait une taille reelle (pas juste
    // "quelques frames d'animation", insuffisant en pratique avec cette
    // mise en page complexe). Sonde la taille reelle toutes les 30ms,
    // jusqu'a 3s maximum (garde-fou). Fonction PARTAGEE (pas nichee dans
    // initMapInstance) -- necessaire aussi depuis loadSingleCard, au
    // moment precis ou la carte agregee bascule vers sa grande taille
    // (changement de classe CSS) : appeler fitBoundsRobust juste apres un
    // invalidateSize() SANS attendre la stabilisation reelle du nouveau
    // dimensionnement a produit un cadrage errone en pratique (confirme
    // par analyse HAR -- tuiles a zoom 1, requetes WMTS en erreur 400).
    function diagnoseZeroSizeContainer(container) {
      // Diagnostic approfondi -- affiche l'etat display/visibility de
      // CHAQUE ancetre, plus les dimensions exactes, pour voir la VRAIE
      // cause au lieu de continuer a deviner (un ResizeObserver ne se
      // declenche jamais sur un element display:none, par exemple --
      // aucune boite de mise en page a observer).
      console.warn('[DIAGNOSTIC taille nulle] Analyse de la chaine d ancetres :');
      let el = container;
      let depth = 0;
      while (el && depth < 10) {
        const cs = getComputedStyle(el);
        const rect = el.getBoundingClientRect();
        console.warn(`  [${depth}] <${el.tagName.toLowerCase()} id="${el.id || ''}" class="${el.className || ''}"> ` +
          `display=${cs.display} visibility=${cs.visibility} ` +
          `rect=${rect.width.toFixed(0)}x${rect.height.toFixed(0)} ` +
          `position=${cs.position}`);
        el = el.parentElement;
        depth++;
      }
    }

    async function waitForNonZeroSize(map, maxWaitMs = 3000) {
      // Sondage simple par intervalles -- ResizeObserver ABANDONNE : son
      // callback ne s'est PAS declenche de facon fiable dans cet
      // environnement (confirme par diagnostic : la carte agregee avait
      // une taille parfaitement valide, 1050x691, au moment du timeout,
      // preuve que le callback n'avait jamais ete appele malgre un
      // changement de taille bien reel). Retour a un mecanisme plus
      // simple et plus previsible. La VRAIE cause de la taille nulle
      // etait ailleurs -- un bug Safari CSS Grid + aspect-ratio (cf.
      // pixel-maps-container, corrige en CSS) -- ce sondage n'est plus
      // qu'un filet de securite, il devrait reussir tres vite en pratique
      // maintenant que la cause reelle est traitee.
      const container = map.getContainer();
      const start = performance.now();
      while (performance.now() - start < maxWaitMs) {
        const size = map.getSize();
        if (size.x > 0 && size.y > 0) return true;
        await new Promise(r => setTimeout(r, 30));
      }
      console.warn(`[fitBoundsRobust] Conteneur toujours a taille nulle apres ${maxWaitMs}ms -- abandon de l attente, le cadrage risque d etre incorrect.`);
      diagnoseZeroSizeContainer(container);
      return false;
    }


    function fitBoundsRobust(map, targetBounds, options) {
      map.fitBounds(targetBounds, { ...options, animate: false });
      let safety = 0;
      const zoomAfterFitBounds = map.getZoom();
      while (!map.getBounds().contains(targetBounds) && safety < 10) {
        map.setZoom(map.getZoom() - 1, { animate: false });
        safety++;
      }
      if (safety > 0) {
        console.log(`[DIAGNOSTIC fitBoundsRobust] Boucle de dezoom : ${safety} iterations (zoom ${zoomAfterFitBounds} -> ${map.getZoom()})`);
        if (safety >= 10) console.warn('[DIAGNOSTIC fitBoundsRobust] Securite atteinte (10 iterations) -- le confinement n a probablement jamais ete valide, verifier targetBounds.');
      }
      safety = 0;
      while (safety < 10) {
        const testZoom = map.getZoom() + 1;
        if (testZoom > map.getMaxZoom()) break;
        map.setZoom(testZoom, { animate: false });
        if (!map.getBounds().contains(targetBounds)) {
          map.setZoom(testZoom - 1, { animate: false }); // trop loin, revient en arriere et s'arrete
          break;
        }
        safety++;
      }
    }

    async function initMapInstance(mapElementId, ctx) {
      ctx.map = L.map(mapElementId, {
        attributionControl: false, zoomControl: false,
        zoomSnap: 0.25, // paliers de zoom plus fins que l'entier par defaut (1) -- permet a fitBounds de trouver un cadrage bien plus precis, au lieu d'etre coince entre deux niveaux entiers (l'un trop loin, l'autre qui coupe la Suisse), signale en pratique. Valeur non nulle (pas de zoom totalement continu) pour garder les tuiles raster nettes.
      }).setView([46.8, 8.2], 8);
      ctx.zoomControl = L.control.zoom({ position: 'bottomright' }).addTo(ctx.map); // haut-gauche = titre, haut-droite = telechargement (superposes a la carte) -- retire dynamiquement pour la carte agregee (cf. loadAllCards), qui n'a pas de zoom interactif

      L.tileLayer('https://wmts.geo.admin.ch/1.0.0/ch.swisstopo.pixelkarte-grau/default/current/3857/{z}/{x}/{y}.jpeg', {
        attribution: '&copy; <a href="https://www.swisstopo.admin.ch">swisstopo</a>',
        maxZoom: 18,
        keepBuffer: 6, // precharge davantage de tuiles hors-vue, moins de zones grises visibles pendant le chargement
        errorTileUrl: 'data:image/gif;base64,R0lGODlhAQABAIAAAOTk5AAAACH5BAAAAAAALAAAAAABAAEAAAICRAEAOw==',
      }).addTo(ctx.map);

      // Limites des regions d'alerte en surimpression -- meme geojson que
      // waldbrand.html, juste le contour (pas de remplissage) pour ne pas
      // masquer le raster FWI en dessous.
      const geojson = await loadRegionsGeojsonOnce();
      if (geojson) {
        ctx.regionsLayer = L.geoJSON(geojson, {
          style: { fillOpacity: 0, color: '#4a4a4a', weight: 1, opacity: 0.6 },
          interactive: false, // ne doit pas intercepter les evenements de la souris (tooltip du raster en dessous)
        }).addTo(ctx.map);
        if (sharedGeoBounds === null) sharedGeoBounds = ctx.regionsLayer.getBounds();
      }

      await waitForNonZeroSize(ctx.map);
      ctx.map.invalidateSize();

      // fitBounds() ROBUSTE -- verifie MECANIQUEMENT apres coup que les
      // bornes voulues sont entierement contenues, dezoome d'un cran
      // sinon, jusqu'a ce que ce soit garanti -- ne depend plus d'une
      // hypothese sur le comportement interne de Leaflet.
      ctx.map.setMaxZoom(13); // AVANT fitBoundsRobust -- sinon sa boucle de rapprochement se base sur la limite par defaut de Leaflet (18), pas notre limite voulue (au-dela, la grille 1km devient visiblement pixelisee)
      ctx.map.setMaxBounds(SWISS_MAX_BOUNDS);

      // PAS de calcul de zoom ici -- deplace dans loadSingleCard
      // (assignCardRole/needsResize), qui s'execute APRES le repositionnement
      // des cartes dans leur conteneur definitif. Ici, les 2 cartes
      // partagent encore temporairement le meme conteneur (avant que la
      // carte agregee ne soit deplacee), donc mesurer une largeur
      // partagee ici donnait un zoom trop eloigne -- la largeur mesuree
      // ne correspondait a aucune configuration reellement affichee par
      // la suite (signale en pratique : zoom trop loin + tooltip decale,
      // symptome d'une image positionnee selon une taille de conteneur
      // perimee).

      // Pas de panoramique au zoom minimum -- simple bascule de
      // dragging.disable()/enable() selon le niveau de zoom, SANS aucun
      // setView/recentrage force : contrairement au mecanisme maison
      // abandonne plus tot (qui forcait la vue et entrait en conflit avec
      // la correction interne de Leaflet pour maxBounds, causant une
      // boucle infinie), ici on se contente d'activer/desactiver la
      // capacite de glisser -- aucun risque de boucle, rien ne force la
      // vue nulle part.
      ctx.map.on('zoomend', () => {
        if (ctx.cardKey === 'aggregated') return; // gere separement (cadrage fixe, verrouille explicitement) -- sharedMinZoom n'est pas pertinent pour elle
        if (ctx.map.getZoom() <= sharedMinZoom) ctx.map.dragging.disable();
        else ctx.map.dragging.enable();
      });
      ctx.map.dragging.disable(); // etat initial : on demarre toujours exactement au zoom minimum

      // Clic sur la carte de detail (pas la carte agregee, qui gere son
      // propre clic par polygone via onEachFeature, cf. loadAllCards) --
      // declenche le NOUVEAU graphique par pixel (calcul a la demande
      // cote serveur), qui vit juste en dessous dans le meme groupe
      // "Detail". Remplace l'ancien comportement (defiler vers le
      // graphique par region, qui vit desormais dans le groupe "Alerte"
      // separement).
      ctx.map.on('click', (e) => {
        if (ctx.cardKey === 'aggregated') return; // gere separement (clic sur polygone, pas sur pixel)
        loadAndRenderPixelChart(e.latlng);
      });

      // Pas de window.addEventListener('resize') ici -- centralise une
      // seule fois pour les 4 cartes ensemble (cf. init()), pour eviter
      // que chaque carte ne recalcule independamment (risque de
      // divergence entre elles, meme piege deja rencontre et corrige
      // pour le calcul initial).
    }

    // Synchronisation des N cartes (pan + zoom) -- garde-fou anti-reentrance.
    // Toutes les cartes partagent EXACTEMENT les memes bornes
    // (sharedMinZoom/sharedDefaultCenter/SWISS_MAX_BOUNDS), donc une vue
    // validee par les bornes de l'une l'est forcement aussi par celles des
    // autres -- pas de correction contradictoire entre elles.
    function syncMapView(sourceMap, targetMaps) {
      if (isSyncingMaps) return;
      isSyncingMaps = true;
      targetMaps.forEach(m => m.setView(sourceMap.getCenter(), sourceMap.getZoom(), { animate: false }));
      isSyncingMaps = false;
    }

    function setupMapSync() {
      // La carte agregee (quand ce role est actif sur un emplacement) est
      // EXCLUE de la synchronisation -- elle a son propre cadrage fixe et
      // independant, pas besoin de suivre le pan/zoom des cartes de
      // detail (cf. discussion : elle n'a pas besoin de zoom du tout,
      // juste un encadrement proche des limites administratives).
      // Verifie ctx.cardKey AU MOMENT DE L'EVENEMENT (pas une seule fois
      // a l'initialisation) -- le meme emplacement physique peut jouer
      // "agregee" (FWI) ou "IQR" (meteo) selon l'indicateur choisi.
      mapContexts.forEach((ctx, i) => {
        ctx.map.on('move zoom', () => {
          if (ctx.cardKey === 'aggregated') return;
          const others = mapContexts.filter((c, j) => j !== i && c.cardKey !== 'aggregated').map(c => c.map);
          syncMapView(ctx.map, others);
        });
      });
      // Alignement initial explicite depuis le premier slot (au cas ou
      // les fitBounds independants divergeraient d'un pixel entre cartes).
      syncMapView(mapContexts[0].map, mapContexts.slice(1).map(c => c.map));
    }

    // Tooltip "maison" (pas L.Popup) -- positionnement continu calcule
    // nous-memes via latLngToContainerPoint, jamais d'auto-pan Leaflet.
    // La boite est nudgee juste assez pour rester dans les limites de la
    // carte (pas de saut brutal a un seuil fixe), et la fleche reste
    // alignee sur le vrai curseur meme quand la boite est decalee.
    // Generique : getTooltipText(latlng) retourne le texte a afficher, ou
    // null pour cacher le tooltip -- differe selon la carte (valeur/heure
    // de pic pour le controle, region seule pour agregee/moyenne/max,
    // valeur IQR pour l'incertitude meteo).
    function attachTooltip(ctx, getTooltipText) {
      const tooltipEl = ctx.tooltipEl;
      const tooltipContentEl = tooltipEl.querySelector('.fwi-tooltip-content');
      const tooltipArrowEl = tooltipEl.querySelector('.fwi-tooltip-arrow');
      const ARROW_SIZE = 8;
      const EDGE_MARGIN = 4;

      ctx.map.on('mousemove', (e) => {
        const text = getTooltipText(e.latlng);
        if (text === null) {
          tooltipEl.style.display = 'none';
          return;
        }
        tooltipContentEl.textContent = text;
        tooltipEl.style.display = 'block';

        const tw = tooltipEl.offsetWidth;
        const th = tooltipEl.offsetHeight;
        const point = ctx.map.latLngToContainerPoint(e.latlng);
        const mapSize = ctx.map.getSize();

        // Vertical : au-dessus par defaut (fleche bas) ; en-dessous si pas
        // assez de place au-dessus (fleche haut, cf. classe .flipped).
        const flipped = point.y < th + ARROW_SIZE + EDGE_MARGIN;
        const boxTop = flipped ? point.y + ARROW_SIZE : point.y - th - ARROW_SIZE;
        tooltipEl.classList.toggle('flipped', flipped);

        // Horizontal : centre sur le curseur, nudge en douceur si ca
        // deborderait -- jamais de saut, juste un clampage continu.
        let boxLeft = point.x - tw / 2;
        boxLeft = Math.max(EDGE_MARGIN, Math.min(boxLeft, mapSize.x - tw - EDGE_MARGIN));

        tooltipEl.style.left = `${boxLeft}px`;
        tooltipEl.style.top = `${boxTop}px`;

        // La fleche reste alignee sur le VRAI x du curseur, meme si la
        // boite a ete decalee pour rester dans les limites -- sinon elle
        // semblerait "detachee" du pixel survole.
        const arrowLeft = Math.max(ARROW_SIZE, Math.min(point.x - boxLeft, tw - ARROW_SIZE));
        tooltipArrowEl.style.left = `${arrowLeft}px`;
        tooltipArrowEl.style.transform = 'translateX(-50%)';
      });
      ctx.map.on('mouseout', () => { tooltipEl.style.display = 'none'; });
    }

    function getTooltipTextForSlot(slotIndex) {
      const ctx = mapContexts[slotIndex];
      return function (latlng) {
        // 'aggregated' -- carte vectorielle desormais (vrais polygones),
        // le tooltip est gere NATIVEMENT par Leaflet sur chaque polygone
        // (bindTooltip, cf. plus haut) -- pas le systeme de tooltip
        // "maison" base sur le curseur, qui n'a plus de sens ici.
        if (ctx.cardKey === 'aggregated') return null;

        const value = pixelValueAtLatLng(latlng, ctx.currentValuesData);
        const dayEntry = manifest.days[String(currentDay)]?.[currentIndicator];
        if (!dayEntry) return null;

        if (ctx.cardKey === 'main') {
          if (value === null || value === undefined) return null;
          const roundedValue = Math.round(value * 100) / 100;
          let text = `${t('shortIndicators')[currentIndicator]}: ${roundedValue}${dayEntry.unit}`;
          const hourValue = pixelValueAtLatLng(latlng, ctx.currentHourData);
          if (hourValue !== null && hourValue !== undefined) {
            text += ` [${formatPeakHour(currentDay, hourValue)}]`;
          }
          return text;
        }

        if (ctx.cardKey === 'iqr') {
          if (value === null || value === undefined) return null;
          const roundedValue = Math.round(value * 100) / 100;
          const unit = dayEntry.cards?.iqr?.unit || '';
          return `${t('shortIndicators')[currentIndicator]} IQR: ${roundedValue}${unit}`;
        }

        // 'mean'/'max' -- valeur brute maintenant exportee (cf. render_fwi_maps.py)
        if (value === null || value === undefined) return null;
        const roundedValue = Math.round(value * 100) / 100;
        const unit = dayEntry.cards?.[ctx.cardKey]?.unit || dayEntry.unit || '';
        return `${t('shortIndicators')[currentIndicator]}: ${roundedValue}${unit}`;
      };
    }

    const PALETTE_STOPS = {
      danger: [[0, [46,139,87]], [0.4, [240,200,40]], [0.7, [230,126,34]], [1, [200,40,30]]],
      temp: [[0, [49,111,145]], [0.5, [240,200,40]], [1, [192,83,44]]],
      humidity: [[0, [192,83,44]], [0.5, [240,200,40]], [1, [49,111,145]]],
      wind: [[0, [245,245,245]], [1, [30,60,120]]],
      precip: [[0, [245,245,245]], [1, [20,50,130]]],
    };

    function drawLegendOnCanvas(mapCanvas, legendSpec) {
      const barHeight = 14, padding = 10, fontSize = 12;
      const outCanvas = document.createElement('canvas');
      outCanvas.width = mapCanvas.width;
      outCanvas.height = mapCanvas.height + barHeight + padding * 3 + fontSize;
      const c = outCanvas.getContext('2d');
      c.fillStyle = '#ffffff';
      c.fillRect(0, 0, outCanvas.width, outCanvas.height);
      c.drawImage(mapCanvas, 0, 0);

      const barY = mapCanvas.height + padding;
      const barWidth = outCanvas.width - padding * 2;
      c.font = `${fontSize}px sans-serif`;
      c.fillStyle = '#333333';
      c.textBaseline = 'top';

      if (legendSpec.discreteColors) {
        // Bandes de couleur discretes (5 niveaux officiels), pas un degrade
        const n = legendSpec.discreteColors.length;
        const segW = barWidth / n;
        legendSpec.discreteColors.forEach((hex, i) => {
          c.fillStyle = hex;
          c.fillRect(padding + i * segW, barY, segW, barHeight);
        });
        c.strokeStyle = 'rgba(0,0,0,0.2)';
        c.strokeRect(padding, barY, barWidth, barHeight);
        c.fillStyle = '#333333';
        c.textAlign = 'center';
        legendSpec.discreteColors.forEach((hex, i) => {
          const label = legendSpec.discreteLabels ? legendSpec.discreteLabels[i] : String(i + 1);
          c.fillText(label, padding + i * segW + segW / 2, barY + barHeight + 4);
        });
        c.textAlign = 'left';
      } else {
        const gradient = c.createLinearGradient(padding, 0, padding + barWidth, 0);
        legendSpec.paletteStops.forEach(([pos, rgb]) => gradient.addColorStop(pos, `rgb(${rgb.join(',')})`));
        c.fillStyle = gradient;
        c.fillRect(padding, barY, barWidth, barHeight);
        c.strokeStyle = 'rgba(0,0,0,0.2)';
        c.strokeRect(padding, barY, barWidth, barHeight);

        c.fillStyle = '#333333';
        c.fillText(legendSpec.minLabel, padding, barY + barHeight + 4);
        c.fillText(legendSpec.maxLabel, padding + barWidth - c.measureText(legendSpec.maxLabel).width, barY + barHeight + 4);
      }

      return outCanvas;
    }

    function triggerDownload(canvas, filenamePrefix) {
      const link = document.createElement('a');
      link.download = `${filenamePrefix}-J${currentDay}-${new Date().toISOString().slice(0, 10)}.png`;
      link.href = canvas.toDataURL('image/png');
      link.click();
    }

    function buildLegendSpecForSlot(slotIndex) {
      const ctx = mapContexts[slotIndex];
      const dayEntry = manifest.days[String(currentDay)]?.[currentIndicator];
      if (!dayEntry) return null;

      if (ctx.cardKey === 'iqr') {
        const cardData = dayEntry.cards?.iqr;
        if (!cardData) return null;
        const bounds = cardData.discrete_bounds || [];
        const colors = cardData.discrete_colors || [];
        const unit = cardData.unit || '';
        const discreteLabels = colors.map((_, i) => {
          if (i === 0) return `< ${bounds[0]?.toFixed(1) ?? '?'}${unit}`;
          if (i === colors.length - 1) return `> ${bounds[bounds.length - 1]?.toFixed(1) ?? '?'}${unit}`;
          return `${bounds[i - 1]?.toFixed(1)} - ${bounds[i]?.toFixed(1)}${unit}`;
        });
        return { discreteColors: colors, discreteLabels };
      }
      if (ctx.cardKey === 'main' && dayEntry.classification_type === 'weather_bins' && dayEntry.weather_legend) {
        return { discreteColors: dayEntry.weather_legend.colors, discreteLabels: dayEntry.weather_legend.labels };
      }
      if (dayEntry.classification_type === 'danger_levels') {
        // controle, agregee, moyenne, max -- tous les memes 5 degres officiels
        return { discreteColors: [1, 2, 3, 4, 5].map(l => OFFICIAL_LEVEL_COLORS[l]) };
      }
      // Continu (degrade), cas residuel si un indicateur n'a ni classification_type ni cardKey reconnu
      return { paletteStops: PALETTE_STOPS[PALETTE_BY_INDICATOR[currentIndicator]] || PALETTE_STOPS.danger,
               minLabel: `${dayEntry.vmin}${dayEntry.unit}`, maxLabel: `${dayEntry.vmax}${dayEntry.unit}` };
    }

    for (let i = 0; i < N_CARD_SLOTS; i++) {
      document.getElementById(`download-btn-${i}`).addEventListener('click', () => {
        if (typeof leafletImage === 'undefined') return;
        const ctx = mapContexts[i];
        if (!ctx.overlayLayer) return; // rien a telecharger si cet emplacement n'a pas de donnee (carte cachee ou manquante)
        leafletImage(ctx.map, (err, canvas) => {
          if (err) { console.error(err); alert(t('mapExportError')); return; }
          const legendSpec = buildLegendSpecForSlot(i);
          if (!legendSpec) return;
          triggerDownload(drawLegendOnCanvas(canvas, legendSpec), `fwi-${currentIndicator}-${ctx.cardKey}`);
        });
      });
    }

    document.querySelectorAll('.day-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        currentDay = parseInt(btn.dataset.day, 10);
        document.querySelectorAll('.day-btn').forEach(b => b.classList.toggle('active', b === btn));
        updateModelSourceBadge();
        loadAllCards();
        updateHourlyChart();
      });
    });

    document.getElementById('indicator-select').addEventListener('change', (e) => {
      currentIndicator = e.target.value;
      loadAllCards();
      buildHourlyCompareSelect();
      updateHourlyChart();
    });

    document.getElementById('run-selector').addEventListener('change', (e) => {
      currentRunKey = e.target.value;
      loadAllCards();
    });

    function updateDateBadge() {
      const badge = document.getElementById('map-date-badge');
      if (!badge || !manifest?.run_datetime_utc) return;
      const runDt = new Date(manifest.run_datetime_utc);
      const dateStr = `${String(runDt.getUTCDate()).padStart(2, '0')}.${String(runDt.getUTCMonth() + 1).padStart(2, '0')}.${runDt.getUTCFullYear()}`;
      const timeStr = `${String(runDt.getUTCHours()).padStart(2, '0')}:${String(runDt.getUTCMinutes()).padStart(2, '0')}`;
      badge.textContent = `${t('dataDate')} ${dateStr} ${timeStr} UTC`;
    }

    function updateModelSourceBadge() {
      const badge = document.getElementById('model-source-badge');
      if (!badge) return;
      const info = manifest?.day_sources?.[String(currentDay)];
      if (!info) { badge.textContent = ''; return; }
      const source = typeof info === 'string' ? info : info.source; // compat avec un ancien manifeste (chaine simple)
      const nMembers = typeof info === 'object' ? info.n_members : null;
      badge.textContent = nMembers ? `${source} — ${nMembers} ${t('ensembleMembers')}` : (source || '');
    }

    function applyStaticTranslations() {
      document.title = t('pageTitle');
      const langSelect = document.getElementById('lang-select');
      if (langSelect && langSelect.value !== currentLang) langSelect.value = currentLang;

      const set = (id, text) => { const el = document.getElementById(id); if (el) el.textContent = text; };
      set('nav-aggregated-btn', t('navAggregated'));
      set('nav-pixel-btn', t('navPixel'));
      set('aggregated-section-title', t('aggregatedSectionTitle'));
      set('pixel-maps-section-title', t('pixelMapsSectionTitle'));
      set('pixel-chart-title', t('pixelChartTitle'));
      set('pixel-chart-unavailable-note', t('pixelChartClickInstruction'));
      set('page-title', t('pageTitle'));
      set('methodology-note', t('methodologyNote'));

      if (runDate) {
        document.querySelectorAll('.day-btn').forEach(btn => {
          btn.textContent = formatDayButtonLabel(parseInt(btn.dataset.day, 10));
        });
      }
      updateDateBadge();
      updateModelSourceBadge();
      buildIndicatorSelect();
      renderFooter();
    }

    function renderFooter() {
      const footer = document.getElementById('app-footer');
      footer.innerHTML = `
        <div class="footer-publisher">Yannick Barton — Office fédéral de l'environnement OFEV, Division Forêt</div>
        <div class="footer-sources">Source : ICON-CH1-EPS / ICON-CH2-EPS (MeteoSuisse) | Calcul FWI : systeme Van Wagner (cffdrs)</div>
        <div class="footer-disclaimer">${t('methodologyNote')}</div>
      `;
    }

    document.querySelectorAll('.nav-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('.nav-btn').forEach(b => b.classList.toggle('active', b === btn));
        document.getElementById(btn.dataset.target)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
      });
    });

    // Fleche de retour dans le menu flottant -- visible uniquement quand
    // l'en-tete (avec sa propre fleche) a completement disparu du
    // defilement, pour permettre de revenir a l'accueil rapidement sans
    // avoir a remonter tout en haut de la page.
    const headerEl = document.querySelector('header');
    const navHomeLink = document.getElementById('nav-home-link');
    if (headerEl && navHomeLink) {
      new IntersectionObserver(([entry]) => {
        navHomeLink.style.display = entry.isIntersecting ? 'none' : 'inline-flex';
      }).observe(headerEl);
    }

    document.getElementById('lang-select').addEventListener('change', (e) => {
      currentLang = e.target.value;
      localStorage.setItem('dashboardLang', currentLang);
      applyStaticTranslations();
      if (manifest) loadAllCards(); // rafraichit les legendes/titres traduits -- sans danger ici, les cartes existent deja a ce stade
    });

    async function init() {
      try {
        const res = await fetch(`data/processed/fwi/manifest.json?v=${Date.now()}`);
        if (!res.ok) throw new Error(t('dataUnavailable'));
        manifest = await res.json();

        runDate = manifest.run_date ? new Date(manifest.run_date + 'T00:00:00Z') : new Date();
        if (!manifest.run_date) console.warn('run_date absent du manifeste -- utilise la date du navigateur en secours.');
        cacheBust = manifest.run_datetime_utc || String(Date.now());

        if (manifest.alert_region_values) {
          const alertRegionRes = await fetch(`data/processed/fwi/${manifest.alert_region_values}?v=${cacheBust}`);
          alertRegionData = alertRegionRes.ok ? await alertRegionRes.json() : null;
        }
        try {
          const thresholdsRes = await fetch(`data/processed/fwi/region_thresholds.json?v=${cacheBust}`);
          regionThresholds = thresholdsRes.ok ? await thresholdsRes.json() : null;
        } catch (err) {
          console.warn('Seuils nationaux non charges -- pas de bandes de fond sur le graphique :', err);
        }
        try {
          const kendaRes = await fetch(`data/processed/fwi/hourly_by_region_kenda.json?v=${cacheBust}`);
          kendaHourlyData = kendaRes.ok ? await kendaRes.json() : null;
        } catch (err) {
          console.warn('Donnees KENDA horaires non chargees -- pas de comparaison prevision/observe sur le graphique :', err);
        }
        try {
          const pixelMetaRes = await fetch(`data/processed/fwi/pixel_metadata.json?v=${cacheBust}`);
          pixelMetadata = pixelMetaRes.ok ? await pixelMetaRes.json() : null;
        } catch (err) {
          console.warn('Metadonnees pixel non chargees -- graphique par pixel (prototype) indisponible :', err);
        }

        applyStaticTranslations();
        await Promise.all(mapContexts.map((ctx, i) => initMapInstance(`fwi-map-${i}`, ctx)));
        setupMapSync();
        mapContexts.forEach((ctx, i) => attachTooltip(ctx, getTooltipTextForSlot(i)));
        await loadAllCards();
        await initHourlyChartSection();

        // Recalcul CENTRALISE du cadrage de toutes les cartes -- fonction
        // partagee, utilisee a la fois par le gestionnaire de
        // redimensionnement ET par un declenchement force juste apres le
        // chargement initial (cf. plus bas). CAUSE CONFIRMEE par le
        // comportement observe : ouvrir les DevTools Safari (qui force un
        // redimensionnement de la fenetre) corrige le zoom -- la mise en
        // page initiale (barre laterale sticky + flex) ne se stabilise
        // PAS toujours correctement au premier rendu dans Safari, meme
        // apres plusieurs secondes d'attente active (sonde jusqu'a 3s,
        // toujours a taille nulle -- confirme par diagnostic concret).
        // Plutot que de continuer a chercher pourquoi la mise en page
        // initiale echoue, on force nous-memes le meme recalcul qu'un
        // redimensionnement declenche naturellement.
        function recomputeAllMapsFit() {
          mapContexts.forEach(ctx => ctx.map.invalidateSize());
          const boundsToFit = sharedGeoBounds ? sharedGeoBounds.pad(0.03) : L.latLngBounds([[45.78, 5.90], [47.87, 10.55]]);
          const pixelContexts = mapContexts.filter(ctx => ctx.cardKey !== 'aggregated');
          if (pixelContexts.length > 0) {
            pixelContexts[0].map.setMinZoom(1); // leve la contrainte -- sinon fitBoundsRobust pourrait etre bride par l'ancienne valeur
            fitBoundsRobust(pixelContexts[0].map, boundsToFit);
            sharedMinZoom = pixelContexts[0].map.getZoom();
            sharedDefaultCenter = pixelContexts[0].map.getCenter();
            pixelContexts.forEach(ctx => {
              ctx.map.setMinZoom(sharedMinZoom);
              ctx.map.setView(sharedDefaultCenter, sharedMinZoom, { animate: false });
            });
          }
          // La carte agregee (si active) garde son cadrage INDEPENDANT
          // -- recalcule separement, jamais avec sharedMinZoom/Center.
          const aggCtx = mapContexts.find(ctx => ctx.cardKey === 'aggregated');
          if (aggCtx) {
            aggCtx.map.setMinZoom(1);
            const aggBounds = sharedGeoBounds ? sharedGeoBounds.pad(0.03) : L.latLngBounds([[45.78, 5.90], [47.87, 10.55]]);
            fitBoundsRobust(aggCtx.map, aggBounds);
            aggCtx.map.setMinZoom(aggCtx.map.getZoom());
          }
        }

        // Le declenchement force a delais fixes (500/1500/3000ms) reste
        // retire -- redondant maintenant que le cadrage initial attend
        // (sondage simple, cf. waitForNonZeroSize) la vraie taille du
        // conteneur avant de cadrer, au lieu de sonder a l'aveugle sans
        // jamais reessayer ensuite.

        // Recalcul CENTRALISE au redimensionnement -- une seule fois pour
        // les 4 cartes ensemble (pas un gestionnaire par carte, qui
        // recalculerait chacune independamment et risquerait de
        // diverger). Anti-rebond (150ms) : evite de relancer le calcul a
        // chaque pixel pendant un redimensionnement continu de la fenetre.
        let resizeTimeout;
        window.addEventListener('resize', () => {
          clearTimeout(resizeTimeout);
          resizeTimeout = setTimeout(recomputeAllMapsFit, 150);
        });
      } catch (err) {
        console.error(err);
        const el = document.getElementById('data-warning');
        el.style.display = 'block';
        el.textContent = `${t('dataUnavailable')} (${err.message})`;
      }
    }

    init();
  </script>
</body>
</html>