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
- Technique : une suite de 346 images (`public/tour/t_000.webp` …, 12 Mo) dessinée sur un `<canvas>` collant, pilotée par la position du scroll. La piste de scroll fait 900 hauteurs d'écran pour 100 (`.tour-track`), soit une vingtaine de pixels de scroll par image : à 460, un cran de molette sautait onze images d'un coup. La caméra ralentit près d'un problème, et s'y pose toute seule quand le scroll s'arrête à proximité.
- Mouvement : trois choses font que l'image se déplace au lieu de sauter. (1) Entre deux images, un shader WebGL fait glisser la première vers l'avant et la seconde vers l'arrière le long du mouvement réel, puis les mélange ; ce mouvement est mesuré par `python3 scripts/build-flow.py` (flux optique, cinq minutes) et rangé dans `public/tour/flow.png` (350 Ko), une tuile par paire d'images. Un simple fondu montrait tout en double, surtout dans les portes où deux images voisines sont décalées d'un dixième d'écran. Sans WebGL, la page retombe sur le fondu. (2) Les images ne sont pas régulièrement espacées (2 pixels de déplacement dans une pièce, 20 dans une porte, souvent 11 puis 23 puis 11) : la table `MOT`, affichée par le même script, sert à donner à chaque image une part de scroll proportionnelle à son déplacement (`CUM`). (3) La caméra est un ressort amorti (`W_MOVE`) : sa vitesse change sans à-coup, et les crans d'une molette se fondent en un seul glissement. Tant que le scroll bouge, elle va exactement où il dit. Elle ne se pose sur une photo nette que quand le scroll est vraiment arrêté (`STILL`), seulement si cette photo est proche à l'écran (`BUD`) et jamais en reculant.
- Fluidité : le canvas est dessiné à la taille des images (1280 × 720 au plus) et agrandi par le navigateur, jamais à la résolution de l'écran ; les images autour de la caméra sont décodées à l'avance, hors du fil principal (`createImageBitmap`), et libérées derrière elle ; elles sont téléchargées huit à la fois, les plus proches de la caméra d'abord. Sur petit écran ou en mode économie de données, une image sur deux seulement. Mesure : l'ancien moteur tournait à 8–9 images/seconde en scroll continu sur un MacBook M1 (écran 2×), la version actuelle suit la fréquence de l'écran.
- Netteté : la vidéo est en 720p, donc douce en plein écran. Quand le scroll s'arrête, la caméra glisse jusqu'au point de pause suivant s'il est proche et la photo haute définition de ce cadrage vient en fondu par-dessus, dans une balise `<img>` superposée au canvas. Les points de pause sont les six problèmes et la vue de départ (`public/tour/h_0.webp` … `h_6.webp`, les photos d'origine) plus une vingtaine de vues intermédiaires (`public/tour/q_NNN.webp`, liste `PAUSE` dans le script), toutes en 2560 px de large. Un repère orange montre le problème dans l'image ; son emplacement (`FOC`) sert aussi à recadrer autour du problème quand l'écran n'est pas en 16:9.
- Photos intermédiaires : chaque image vidéo retenue (`blender/seedance/v2/frames/t_NNN.png`, écrite par `build-tour.py`) est refaite en photo 2K par un modèle d'image (Nano Banana 2.1 via Higgsfield, consigne « même cadrage, mêmes objets, seulement net ») et rangée dans `blender/seedance/v2/pause/p_NNN.png`. `python3 scripts/build-pause.py` cale chaque photo sur son image (position et taille), écarte celles que le modèle a recadrées ou dont un élément a disparu (comparaison zone par zone : il lui est arrivé d'effacer la moisissure), écrit `q_NNN.webp` et affiche la ligne `const PAUSE=[…]` à recopier. Il faut `numpy`, `scipy`, `Pillow` et `cwebp`. Regarder quand même chaque photo à côté de son image avant de la garder.
- Netteté en mouvement : sur grand écran (au moins 1500 pixels réels de large, hors mode économie de données), la visite utilise des images en 1920 × 1080 (`public/tour/u_000.webp` …, 24 Mo) au lieu des images 720p. Elles commencent à arriver dès que la page est chargée, avant qu'on atteigne la visite, et sont demandées en avance sur la caméra quand elle bouge. Un quart des petites images arrive d'abord, comme échafaudage, puis les grandes, les plus proches de la caméra d'abord ; une petite image déjà à l'écran est remplacée dès que la grande est là. Le canvas monte alors à 1920 × 1080 au plus. Sur téléphone la visite reste en 720p (poids, mémoire), avec la photo nette à l'arrêt.
- `python3 scripts/build-sharp.py` fabrique ces images : il suit le déplacement de l'image d'une image vidéo à la suivante (flux optique), ramène les deux photos nettes qui encadrent chaque image à son point de vue, garde la lumière de la vidéo et n'en prend que le détail. Là où le suivi n'est pas fiable (mur flou au premier plan dans les portes, mouvement trop rapide), il garde l'image vidéo agrandie : ces zones restent douces. Il affiche, tronçon par tronçon, la part de l'image couverte par le détail des photos. Il faut `numpy`, `scipy`, `scikit-image`, `Pillow` et `cwebp` ; une vingtaine de minutes. À relancer après `build-pause.py`.
- Mise au point à l'arrêt : la photo est préparée pendant que la caméra glisse vers elle et affichée dès que le canvas montre cette même image, environ 0,6 s après l'arrêt. S'il n'y a pas de photo assez proche devant (un arrêt sur trois, surtout dans les passages), la caméra reste sur l'image entière suivante, en 1080p sur grand écran.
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
