/**
 * Verification d'authentification HTTP Basic, partagee par les
 * endpoints proteges (harmonisation.js, harmonisation-data.js) --
 * evite de dupliquer la meme logique deux fois.
 *
 * Identifiants stockes en variables d'environnement Vercel
 * (HARMONISATION_AUTH_USER / HARMONISATION_AUTH_PASS), jamais en clair
 * dans le code. Sans ces variables configurees, l'acces est refuse par
 * defaut (echec securise).
 */

function checkAuth(req, res) {
  const expectedUser = process.env.HARMONISATION_AUTH_USER;
  const expectedPass = process.env.HARMONISATION_AUTH_PASS;

  if (!expectedUser || !expectedPass) {
    res.status(500).send('Configuration manquante -- acces refuse par securite.');
    return false;
  }

  const authHeader = req.headers.authorization;
  let authorized = false;
  if (authHeader && authHeader.startsWith('Basic ')) {
    const decoded = Buffer.from(authHeader.slice(6), 'base64').toString('utf-8');
    const sep = decoded.indexOf(':');
    const user = decoded.slice(0, sep);
    const pass = decoded.slice(sep + 1);
    authorized = user === expectedUser && pass === expectedPass;
  }

  if (!authorized) {
    res.setHeader('WWW-Authenticate', 'Basic realm="Harmonisation - acces restreint"');
    res.status(401).send('Authentification requise.');
    return false;
  }

  return true;
}

module.exports = { checkAuth };