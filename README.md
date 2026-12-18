# Outils de suivi forestier — OFEV Division Forêt

Tableaux de bord (version bêta) pour le suivi de la sécheresse et du danger d'incendie de forêt en Suisse.

**Application en ligne : <https://waldtrockenheit-dashboard.vercel.app/>**

| Thème | Contenu |
|---|---|
| Sécheresse | Suivi du stress hydrique des forêts (VHI) par région d'alerte |
| Incendie de forêt | Prévision FWI horaire à 4 jours (ICON-CH1/CH2-EPS), historique du danger par région d'alerte |

Interface en allemand, français, italien et anglais.

## Structure du dépôt

- `public/` : pages statiques (HTML, CSS, JavaScript ; Leaflet et Plotly)
- `api/` : fonctions serverless Vercel
- `scripts/` : pipelines de calcul et de mise à jour des données (Python)
- `data/` : données d'entrée et données intermédiaires
- `.github/workflows/` : mise à jour automatique des données

## Licence

Le code source est publié sous licence [MIT](LICENSE).

Ce projet a été développé avec l'assistance d'outils d'IA.

Cette licence s'applique au code. Les données affichées proviennent de sources tierces (notamment MétéoSuisse et swisstopo) et restent soumises à leurs propres conditions d'utilisation ; la mention de la source est en général obligatoire. `public/geotiff.js` est une bibliothèque tierce distribuée sous sa propre licence.

---

# Waldmonitoring-Tools — BAFU Abteilung Wald

Dashboards (Beta) zur Überwachung von Trockenheit und Waldbrandgefahr in der Schweiz.

**Live-Anwendung: <https://waldtrockenheit-dashboard.vercel.app/>**

Dieses Projekt wurde mit Unterstützung von KI-Werkzeugen entwickelt.

Der Quellcode steht unter der [MIT-Lizenz](LICENSE). Die angezeigten Daten stammen aus Drittquellen (u. a. MeteoSchweiz, swisstopo) und unterliegen deren Nutzungsbedingungen.
