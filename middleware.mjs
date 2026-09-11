/**
 * Middleware Vercel (Edge) -- protege harmonisation.html et son fichier
 * de donnees associe par authentification HTTP Basic, cote SERVEUR (a
 * l'edge, avant que quoi que ce soit ne soit envoye au navigateur).
 *
 * POURQUOI un middleware plutot qu'un simple mot de passe en JavaScript
 * dans la page : un controle cote CLIENT (JS execute dans le navigateur)
 * ne protege rien reellement -- le mot de passe serait visible dans le
 * code source de la page, ET le fichier de donnees
 * (canton_harmonization.json) resterait accessible directement par son
 * URL, completement en contournant la page et son controle. Un
 * middleware s'execute cote serveur/edge, AVANT que le fichier ne soit
 * envoye -- protection reelle, pas juste cosmetique.
 *
 * Portee : UNIQUEMENT harmonisation.html et canton_harmonization.json
 * (cf. `matcher` ci-dessous) -- le reste du site (waldbrand.html, vhi.html,
 * fwi_national.html, etc.) reste entierement public, inchange.
 *
 * Identifiants : stockes en variables d'environnement Vercel
 * (HARMONISATION_AUTH_USER / HARMONISATION_AUTH_PASS), JAMAIS en clair
 * dans ce fichier -- a definir dans Vercel : Project Settings ->
 * Environment Variables. Sans ces variables definies, l'acces est
 * refuse par defaut (echec securise, pas d'acces libre par oubli de
 * configuration).
 *
 * Plan Vercel : Password Protection natif de Vercel n'est PAS disponible
 * sur le plan Hobby (necessite Pro + option payante) -- ce middleware est
 * l'alternative documentee par Vercel elle-meme pour ce cas, gratuite sur
 * Hobby.
 */

export const config = {
  matcher: ['/harmonisation.html', '/data/processed/canton_harmonization.json'],
};

export default function middleware(request) {
  const expectedUser = process.env.HARMONISATION_AUTH_USER;
  const expectedPass = process.env.HARMONISATION_AUTH_PASS;

  // Echec securise : si les variables d'environnement ne sont pas
  // configurees dans Vercel, on refuse l'acces plutot que de le laisser
  // ouvert par defaut -- une erreur de configuration ne doit jamais se
  // traduire par une fuite de donnees confidentielles.
  if (!expectedUser || !expectedPass) {
    return new Response('Configuration manquante -- acces refuse par securite.', { status: 500 });
  }

  const authHeader = request.headers.get('authorization');

  if (authHeader) {
    const [scheme, encoded] = authHeader.split(' ');
    if (scheme === 'Basic' && encoded) {
      try {
        const decoded = atob(encoded);
        const separatorIndex = decoded.indexOf(':');
        const user = decoded.slice(0, separatorIndex);
        const pass = decoded.slice(separatorIndex + 1);
        if (user === expectedUser && pass === expectedPass) {
          return; // laisse la requete continuer normalement -- identifiants corrects
        }
      } catch {
        // decodage echoue (en-tete malforme) -- traite comme non authentifie ci-dessous
      }
    }
  }

  // Pas (ou mal) authentifie -- renvoie 401 avec l'en-tete standard qui
  // declenche l'invite de connexion native du navigateur (pas besoin de
  // page de connexion personnalisee).
  return new Response('Authentification requise.', {
    status: 401,
    headers: { 'WWW-Authenticate': 'Basic realm="Harmonisation - acces restreint"' },
  });
}
