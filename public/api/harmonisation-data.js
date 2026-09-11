/**
 * Sert canton_harmonization.json (donnees confidentielles) apres
 * verification d'authentification HTTP Basic -- meme mecanisme que
 * harmonisation.js. Le navigateur reutilise automatiquement les
 * identifiants deja saisis pour charger la page (mise en cache HTTP
 * Basic standard, par origine), pas de code supplementaire necessaire
 * cote frontend pour ca.
 *
 * ATTENTION -- le script Python qui genere ce fichier doit ecrire vers
 * api/_protected/canton_harmonization.json, PAS vers
 * public/data/processed/ (l'ancien emplacement, desormais public et
 * donc a eviter pour une donnee confidentielle).
 */

const fs = require('fs');
const path = require('path');
const { checkAuth } = require('./_auth');

module.exports = (req, res) => {
  if (!checkAuth(req, res)) return;

  const filePath = path.join(__dirname, '_protected', 'canton_harmonization.json');
  const data = fs.readFileSync(filePath, 'utf-8');
  res.setHeader('Content-Type', 'application/json; charset=utf-8');
  res.status(200).send(data);
};