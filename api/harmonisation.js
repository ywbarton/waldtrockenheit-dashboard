/**
 * Sert harmonisation.html apres verification d'authentification HTTP
 * Basic -- approche fonction serverless plutot que Middleware, ce
 * dernier s'etant revele non fonctionnel dans ce projet 100% statique
 * (aucun builder autre que @vercel/static resolu, cf. diagnostic
 * detaille via `vercel dev --debug`).
 *
 * Le vrai contenu HTML vit dans api/_protected/harmonisation.html --
 * PAS dans public/, qui reste accessible sans authentification (tout
 * fichier statique dans public/ est servi tel quel par Vercel, sans
 * passer par ici). Redirige via vercel.json (rewrites), le lien
 * "harmonisation.html" sur la page d'accueil n'a pas besoin de changer.
 */

const fs = require('fs');
const path = require('path');
const { checkAuth } = require('./_auth');

module.exports = (req, res) => {
  if (!checkAuth(req, res)) return;

  const filePath = path.join(__dirname, '_protected', 'harmonisation.html');
  const html = fs.readFileSync(filePath, 'utf-8');
  res.setHeader('Content-Type', 'text/html; charset=utf-8');
  res.status(200).send(html);
};