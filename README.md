# Mama Aiuto Casa

Outil gratuit (IT/EN) pour Mama Insurance : la personne qui a un problème à la maison le résout grâce à des cartes plein écran façon « stories » : sécurité, diagnostic, réparation soi-même ou appel à un pro, qui paie, message prêt à envoyer, preuves, puis la proposition de polizza.

## Nouveau : reconnaissance par photo

Sur l'accueil, **« Fotografa il problema »** ouvre l'appareil photo (ou la galerie). La photo est :

1. réduite dans le navigateur (JPEG ≤ 1280 px, ~100 à 300 Ko) ;
2. envoyée à `POST /api/identify`, une Cloudflare Pages Function qui la fait analyser par Claude (`claude-opus-5-5`, vision + sortie JSON structurée) ;
3. classée dans l'un des 6 problèmes connus (`muffa`, `lavatrice`, `caldaia`, `lavandino`, `perdita`, `soffitto`) ou `altro`, avec l'option de diagnostic la plus probable, un niveau de confiance et un drapeau « danger visible ».

Ensuite l'outil fonctionne **exactement comme avant** : la personne confirme (ou choisit elle-même dans la liste), passe la question de sécurité, et à l'étape diagnostic l'option reconnue est mise en avant (« Dalla tua foto »). La photo est ajoutée automatiquement aux preuves, avec sa date et son heure.

Si la photo n'est pas reconnue, si la confiance est faible ou si le réseau échoue, la liste des 6 problèmes s'affiche : on ne bloque jamais la personne.

## Visite de la maison au scroll

Sous l'accueil, la section « Entra in casa » fait avancer le visiteur dans un appartement à mesure qu'il scrolle : séjour, cuisine, salle de bain, chambre. La caméra s'arrête devant chacun des six problèmes ; une fiche ouvre alors le parcours habituel. La photo et la liste restent en haut de page : la visite est un chemin de plus, pas un passage obligé.

- À chaque arrêt, une fiche façon agence : le problème, ce qu'on peut faire soi-même, le coût indicatif d'un professionnel, ce qu'une police Mama couvre et ne couvre pas, puis deux boutons séparés : « Risolvilo ora, gratis » (le parcours gratuit) et « Calcola il tuo prezzo » (lien tagué `utm_content=visita_<problème>_<langue>`). La mention « facoltativo » et l'avertissement « indicazioni generali » sont sur chaque fiche.
- Plein écran : pendant la visite, l'en-tête du site s'efface et l'image occupe toute la fenêtre. Le titre de la section est posé sur la première image et disparaît dès qu'on scrolle. Sur écran vertical, l'image est en haut et la fiche du prochain problème en bas. Un bouton « Esci dalla visita » reste toujours visible.
- Technique : une suite de 346 images (`public/tour/t_000.webp` …, 12 Mo) dessinée sur un `<canvas>` collant, pilotée par la position du scroll, avec un fondu entre deux images voisines. Les images ne sont pas prises à intervalle fixe dans les clips mais à quantité de mouvement égale. La caméra bouge à chaque cran de molette : elle ralentit seulement près d'un problème, et s'y pose toute seule quand le scroll s'arrête à proximité.
- Fluidité : le canvas est dessiné à la taille des images (1280 × 720 au plus) et agrandi par le navigateur, jamais à la résolution de l'écran ; les images autour de la caméra sont décodées à l'avance, hors du fil principal (`createImageBitmap`), et libérées derrière elle ; elles sont téléchargées huit à la fois, les plus proches de la caméra d'abord. Sur petit écran ou en mode économie de données, une image sur deux seulement. Mesure : l'ancien moteur tournait à 8–9 images/seconde en scroll continu sur un MacBook M1 (écran 2×), la version actuelle suit la fréquence de l'écran.
- Netteté : la vidéo est en 720p, donc un peu douce en plein écran. À chaque arrêt, dès que le scroll se pose, la photo d'origine de ce cadrage (`public/tour/h_0.webp` … `h_6.webp`, 2560 px de large) vient en fondu par-dessus, dans une balise `<img>` superposée au canvas. Un repère orange montre le problème dans l'image ; son emplacement (`FOC` dans le script) sert aussi à recadrer autour du problème quand l'écran n'est pas en 16:9.
- Animations réduites (`prefers-reduced-motion`) : la visite est remplacée par six vignettes fixes (`public/tour/k_<problème>.webp`).
- Fabrication des images, en local (rien de tout ça n'est versionné, dossier `blender/`) : sept photos réalistes de l'appartement meublé, une par arrêt plus la vue de départ (`blender/seedance/v2/s_0.png` … `s_6.png`, 2752 × 1536, Nano Banana Pro via Higgsfield) → six déplacements entre deux photos voisines avec Seedance 2.5, photo de départ et photo d'arrivée imposées (`blender/seedance/v2/seg_0N.mp4`, 720p : c'est le maximum de l'essai gratuit). Les clips passent par les portes et le couloir, comme dans un vrai appartement.
- `python3 scripts/build-tour.py` découpe les clips en images WebP, termine chaque clip sur la photo d'arrivée, convertit les photos en haute définition et affiche la ligne `const N=…,STOPS=…,ROOM_AT=…` à recopier dans le script de la visite de `public/index.html`. Il faut `ffmpeg` et `cwebp`.
- Les images sont générées par IA : elles illustrent des situations types, ce ne sont pas des photos de sinistres réels.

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

`#squadra` en fin d'URL affiche les compteurs (stockés sur l'appareil), dont les nouvelles étapes : `Foto scattata`, `Foto riconosciuta`, `Foto non riconosciuta`, `Foto corretta`, `Foto errore`, `Problema dalla foto`, `Problema dalla visita`, `Preventivo dalla visita`.
