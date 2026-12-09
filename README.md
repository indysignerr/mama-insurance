# Mama Aiuto Casa

Outil gratuit (IT/EN) pour Mama Insurance : la personne qui a un problème à la maison le résout grâce à des cartes plein écran façon « stories » : sécurité, diagnostic, réparation soi-même ou appel à un pro, qui paie, message prêt à envoyer, preuves, puis la proposition de polizza.

## Nouveau : reconnaissance par photo

Sur l'accueil, **« Fotografa il problema »** ouvre l'appareil photo (ou la galerie). La photo est :

1. réduite dans le navigateur (JPEG ≤ 1280 px, ~100 à 300 Ko) ;
2. envoyée à `POST /api/identify`, une Cloudflare Pages Function qui la fait analyser par Claude (`claude-opus-5-5`, vision + sortie JSON structurée) ;
3. classée dans l'un des 6 problèmes connus (`muffa`, `lavatrice`, `caldaia`, `lavandino`, `perdita`, `soffitto`) ou `altro`, avec l'option de diagnostic la plus probable, un niveau de confiance et un drapeau « danger visible ».

Ensuite l'outil fonctionne **exactement comme avant** : la personne confirme (ou choisit elle-même dans la liste), passe la question de sécurité, et à l'étape diagnostic l'option reconnue est mise en avant (« Dalla tua foto »). La photo est ajoutée automatiquement aux preuves, avec sa date et son heure.

Si la photo n'est pas reconnue, si la confiance est faible ou si le réseau échoue, la liste des 6 problèmes s'affiche : on ne bloque jamais la personne.

## Structure

```
public/index.html            l'outil (page unique, aucun build)
functions/api/identify.js    reconnaissance photo (Cloudflare Pages Function)
wrangler.toml                config Pages (dossier de sortie : public)
```

## Mise en ligne sur Cloudflare Pages

1. Workers & Pages → Create → Pages → Connect to Git → ce repo.
2. Build command : `npm install` · Build output directory : `public`.
3. Settings → Variables and secrets → ajouter **`ANTHROPIC_API_KEY`** (type *Secret*) en Production et Preview. Clé à créer sur console.anthropic.com → API Keys.
4. Redéployer (Deployments → Retry deployment) pour que la Function voie le secret.
5. Conseillé : Security → WAF → Rate limiting rules, par exemple 10 requêtes par minute et par IP sur `/api/identify`, pour éviter qu'un robot ne fasse grimper la facture.

Sans la clé, la reconnaissance renvoie une erreur et l'outil propose la liste manuelle : le reste du site marche normalement.

**Coût indicatif** : environ 1 à 3 centimes d'euro par photo analysée.

## En local

```bash
npm install
echo 'ANTHROPIC_API_KEY=sk-ant-...' > .dev.vars   # jamais commité (.gitignore)
npx wrangler pages dev
```

## Données personnelles

La photo de reconnaissance passe par la Function puis par l'API d'Anthropic ; elle n'est stockée nulle part par le site. Les photos ajoutées à l'étape « preuves », les notes et les messages restent sur l'appareil. L'informativa privacy dans la page est à jour sur ce point. C'est une ébauche, à faire valider par Mama avant le lancement.

## Funnel

`#squadra` en fin d'URL affiche les compteurs (stockés sur l'appareil), dont les nouvelles étapes : `Foto scattata`, `Foto riconosciuta`, `Foto non riconosciuta`, `Foto corretta`, `Foto errore`, `Problema dalla foto`.
