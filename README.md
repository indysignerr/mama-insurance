# Mama Aiuto Casa

Outil gratuit (IT/EN) pour Mama Insurance : la personne qui a un problème à la maison le résout grâce à des cartes plein écran façon « stories » : sécurité, diagnostic, réparation soi-même ou appel à un pro, qui paie, message prêt à envoyer, preuves, puis la proposition de polizza.

## Visite de la maison au scroll

L'accueil et la visite forment un seul bloc : le premier écran (titre, six problèmes) est posé sur la première image de l'appartement, déjà épinglée derrière lui. Quand on scrolle, ce premier écran s'en va comme une page normale et la visite « Entra in casa » commence sur la même image ; elle fait avancer le visiteur dans un appartement à mesure qu'il scrolle : séjour, cuisine, salle de bain, chambre. La caméra s'arrête devant chacun des six problèmes ; une fiche ouvre alors le parcours habituel. La photo et la liste restent en haut de page : la visite est un chemin de plus, pas un passage obligé.

- À chaque arrêt, une fiche façon agence : le problème, ce qu'on peut faire soi-même, le coût indicatif d'un professionnel, ce qu'une police Mama couvre et ne couvre pas, puis deux boutons séparés : « Risolvilo ora, gratis » (le parcours gratuit) et « Calcola il tuo prezzo » (lien tagué `utm_content=visita_<problème>_<langue>`). La mention « facoltativo » et l'avertissement « indicazioni generali » sont sur chaque fiche.
- Juste après la visite, un bloc « Il calcolatore di Mama » (`#calcolatore`) présente le calculateur officiel comme une offre séparée et facultative : les étapes telles qu'elles s'affichent sur mamainsurance.it, les prix de départ publiés par Mama, et un bouton qui ouvre directement `https://www.mamainsurance.it/it/quote` avec le tag source (`utm_content=home_calcolatore_<langue>`). Tous les autres boutons de devis ouvrent la même page.
- Plein écran : pendant la visite, l'en-tête du site s'efface et l'image occupe toute la fenêtre. Le titre de la section est posé sur la première image et disparaît dès qu'on scrolle. Sur écran vertical, l'image est en haut et la fiche du prochain problème en bas. Un bouton « Esci dalla visita » reste toujours visible.
- Technique : une suite de 346 images (`public/tour/t_000.webp` …, 12 Mo) dessinée sur un `<canvas>` collant. **Un geste vers le bas, un trajet** : un tour de molette ou un glissement du doigt vers le bas (ou une flèche du clavier, dans les deux sens) envoie la caméra jusqu'au problème suivant. Elle y va toute seule, en traversant les pièces à son allure (`V_DRV`), et ne s'arrête nulle part ailleurs : la page sait donc toujours quelle fiche et quelle photo nette afficher. **Vers le haut, la page n'est jamais retenue** : elle défile comme n'importe quelle page, la caméra recule avec elle, et quelqu'un qui remonte depuis le bas du site traverse la visite et en sort à sa vitesse (avant, la visite attrapait la molette au dernier problème et ne laissait reculer que d'un arrêt par geste : on ne pouvait plus revenir en haut). Les événements de molette espacés de moins de 180 ms et de même sens comptent pour un seul geste, ce qui absorbe l'élan d'un pavé tactile ; un changement de sens, une reprise nette après un élan qui s'éteint, ou 400 px de molette après l'arrivée de la caméra comptent comme un nouveau geste. La piste de scroll (`.tour-track`, 900 hauteurs d'écran pour 100) existe toujours : la page défile avec la caméra (`toU`, l'inverse exact de `toFrame`, pour qu'un trajet et un scroll libre tombent au même pixel), et la barre de défilement, la ligne de progression et la sortie restent justes. Entrée par le haut : la molette qui amène la page dans la visite s'arrête à sa porte, le trajet commence au geste suivant. Sortie : vers le haut à tout moment, vers le bas au dernier problème, ou le lien « Esci dalla visita ». Quand la page s'arrête entre deux problèmes après un scroll libre, la caméra finit le chemin jusqu'au problème suivant dans ce sens (ou revient sur celui qu'elle vient de dépasser de peu). 
- Mouvement : trois choses font que l'image se déplace au lieu de sauter. (1) Entre deux images, un shader WebGL fait glisser la première vers l'avant et la seconde vers l'arrière le long du mouvement réel, puis les mélange ; ce mouvement est mesuré par `python3 scripts/build-flow.py` (flux optique, cinq minutes) et rangé dans `public/tour/flow.png` (350 Ko), une tuile par paire d'images. Un simple fondu montrait tout en double, surtout dans les portes où deux images voisines sont décalées d'un dixième d'écran. Sans WebGL, la page retombe sur le fondu. (2) Les images ne sont pas régulièrement espacées (2 pixels de déplacement dans une pièce, 20 dans une porte, souvent 11 puis 23 puis 11) : la table `MOT`, affichée par le même script, sert à donner à chaque image une part du trajet proportionnelle à son déplacement (`CUM`). (3) La caméra est un ressort amorti (`W_DRV`) qui suit un point avançant à vitesse constante vers le problème : elle part en douceur, se pose en douceur, et sa position est calculée sur l'horloge de l'affichage, pas sur celle du code. Un trajet dure de 1,5 à 3 secondes selon la distance.
- Fluidité : le canvas est dessiné à la taille des images (1280 × 720 au plus) et agrandi par le navigateur, jamais à la résolution de l'écran ; les images autour de la caméra sont décodées à l'avance, hors du fil principal (`createImageBitmap`), et libérées derrière elle ; elles sont téléchargées huit à la fois, les plus proches de la caméra d'abord. Sur petit écran ou en mode économie de données, une image sur deux seulement. Mesure : l'ancien moteur tournait à 8–9 images/seconde en scroll continu sur un MacBook M1 (écran 2×), la version actuelle suit la fréquence de l'écran.
- Fin de la visite : une fois le dernier arrêt atteint (ou la page descendue plus bas), remonter ne refait pas le trajet à l'envers. Le premier vrai geste vers le haut (molette, doigt, flèche haut, plus de 32 px) ramène au premier écran derrière un court fondu. En cours de visite, rien ne change : remonter revient à l'arrêt précédent.
- Netteté : la vidéo est en 720p, donc douce en plein écran. À chaque arrêt, la photo haute définition de ce cadrage vient en fondu par-dessus, dans une balise `<img>` superposée au canvas. Les arrêts sont la vue de départ et les six problèmes (`public/tour/h_0.webp` … `h_6.webp`, les photos d'origine, 2560 px de large). Un repère orange montre le problème dans l'image ; son emplacement (`FOC`) sert aussi à recadrer autour du problème quand l'écran n'est pas en 16:9. Les vues intermédiaires `public/tour/q_NNN.webp` ne sont plus affichées par la page depuis que la caméra ne s'arrête qu'aux problèmes ; elles servent toujours à `build-sharp.py`.
- Photos intermédiaires : chaque image vidéo retenue (`blender/seedance/v2/frames/t_NNN.png`, écrite par `build-tour.py`) est refaite en photo 2K par un modèle d'image (Nano Banana 2.1 via Higgsfield, consigne « même cadrage, mêmes objets, seulement net ») et rangée dans `blender/seedance/v2/pause/p_NNN.png`. `python3 scripts/build-pause.py` cale chaque photo sur son image (position et taille), écarte celles que le modèle a recadrées ou dont un élément a disparu (comparaison zone par zone : il lui est arrivé d'effacer la moisissure), écrit `q_NNN.webp` et affiche la ligne `const PAUSE=[…]` à recopier. Il faut `numpy`, `scipy`, `Pillow` et `cwebp`. Regarder quand même chaque photo à côté de son image avant de la garder.
- Netteté en mouvement : sur grand écran (au moins 1500 pixels réels de large, hors mode économie de données), la visite utilise des images en 1920 × 1080 (`public/tour/u_000.webp` …, 24 Mo) au lieu des images 720p. Elles commencent à arriver dès que la page est chargée, avant qu'on atteigne la visite, et sont demandées en avance sur la caméra quand elle bouge. Un quart des petites images arrive d'abord, comme échafaudage, puis les grandes, les plus proches de la caméra d'abord ; une petite image déjà à l'écran est remplacée dès que la grande est là. Le canvas monte alors à 1920 × 1080 au plus. Sur téléphone la visite reste en 720p (poids, mémoire), avec la photo nette à l'arrêt.
- `python3 scripts/build-sharp.py` fabrique ces images : il suit le déplacement de l'image d'une image vidéo à la suivante (flux optique), ramène les deux photos nettes qui encadrent chaque image à son point de vue, garde la lumière de la vidéo et n'en prend que le détail. Là où le suivi n'est pas fiable (mur flou au premier plan dans les portes, mouvement trop rapide), il garde l'image vidéo agrandie : ces zones restent douces. Il affiche, tronçon par tronçon, la part de l'image couverte par le détail des photos. Il faut `numpy`, `scipy`, `scikit-image`, `Pillow` et `cwebp` ; une vingtaine de minutes. À relancer après `build-pause.py`.
- Mise au point à l'arrêt : la destination étant connue dès le geste, la photo est chargée au départ, préparée quand la caméra est à quelques images de l'arrivée et affichée au moment où elle se pose. La photo de départ est demandée avant toutes les autres images, et sa place à l'écran est calculée avant même que la première image de la vidéo soit dessinée.
- Animations réduites (`prefers-reduced-motion`) : la visite est remplacée par six vignettes fixes (`public/tour/k_<problème>.webp`).
- Fabrication des images, en local (rien de tout ça n'est versionné, dossier `blender/`) : sept photos réalistes de l'appartement meublé, une par arrêt plus la vue de départ (`blender/seedance/v2/s_0.png` … `s_6.png`, 2752 × 1536, Nano Banana Pro via Higgsfield) → six déplacements entre deux photos voisines avec Seedance 2.5, photo de départ et photo d'arrivée imposées (`blender/seedance/v2/seg_0N.mp4`, 720p : c'est le maximum de l'essai gratuit). Les clips passent par les portes et le couloir, comme dans un vrai appartement.
- `python3 scripts/build-tour.py` découpe les clips en images WebP, termine chaque clip sur la photo d'arrivée, convertit les photos en haute définition et affiche la ligne `const N=…,STOPS=…,ROOM_AT=…` à recopier dans le script de la visite de `public/index.html`. Il faut `ffmpeg` et `cwebp`.
- Les images sont générées par IA : elles illustrent des situations types, ce ne sont pas des photos de sinistres réels.

## Structure

```
public/index.html            l'outil (page unique, aucun build)
functions/e.js               POST /e : ajoute un au compteur du jour pour une étape
functions/stats.js           GET /stats : les totaux, lus par le tableau de bord (#squadra)
functions/subscribe.js       POST /subscribe : inscription au rappel d'hiver, consentements datés
functions/confirm.js         GET /confirm?t= : lien de l'e-mail de confirmation (double opt-in)
functions/unsubscribe.js     /unsubscribe?t= : une page avec un bouton, puis suppression
server/lib.js                code commun : tables, liste des étapes autorisées, envoi d'e-mail
wrangler.toml                config Pages (dossier de sortie : public, base D1 liée sous le nom DB)
```

## Mise en ligne sur Cloudflare Pages

1. Workers & Pages → Create → Pages → Connect to Git → ce repo.
2. Build command : `npm install` · Build output directory : `public`.

3. Base de données : la base D1 `mama-aiuto-casa` (Europe de l'Ouest) est créée et son identifiant est dans `wrangler.toml`. Les tables se créent toutes seules au premier appel. Pour repartir sur un autre compte : `npx wrangler d1 create mama-aiuto-casa --location weur`, puis recopier l'identifiant affiché dans `wrangler.toml` (`database_id`).
4. E-mail de confirmation (facultatif, sans lui l'inscription est enregistrée mais rien n'est envoyé, et la page le dit) : un compte Brevo avec un expéditeur vérifié, puis dans Pages → Settings → Variables and secrets : `BREVO_API_KEY` (secret), `MAIL_FROM` (l'adresse d'expéditeur), `BREVO_LIST_ID` (le numéro de la liste où ranger les adresses confirmées). Redéployer ensuite.
5. Facultatif : `STATS_KEY` (secret) pour que `/stats` ne réponde qu'à `#squadra:<clé>`.

**Coût** : rien aux volumes du projet. Pages Functions et D1 ont un palier gratuit (100 000 appels par jour), Brevo aussi (300 e-mails par jour ; la page s'arrête à 250 confirmations par jour). Aucun service d'IA.

## En local

```bash
npm install
npx wrangler pages dev
```

## Données personnelles

Pour utiliser l'outil, rien n'est demandé : les photos de l'étape « preuves », les notes et les messages restent sur l'appareil. Deux choses seulement partent vers le serveur :

- **Les étapes du parcours.** À chaque étape, la page envoie le nom de l'étape (`POST /e`) et le serveur ajoute un au total du jour. Pas de cookie, pas d'identifiant, pas d'adresse IP enregistrée : la base ne contient que des lignes « jour, étape, nombre ». Une étape compte une fois par visite. `?notrack` dans l'adresse coupe l'envoi (pour les démonstrations et les tests).
- **Le rappel d'hiver, si la personne le demande.** L'e-mail, la langue, la version de la notice, puis pour chaque case cochée la date et la phrase exacte affichée. La case « offres de Mama » est séparée et facultative. L'adresse n'entre dans la liste d'envoi qu'après le clic sur le lien de confirmation ; sans clic, elle est supprimée au bout de 30 jours. Chaque e-mail porte un lien de suppression (une page avec un bouton, pour qu'un antivirus qui ouvre les liens ne supprime rien).

L'informativa privacy de la page décrit exactement cela. Elle reste une ébauche : elle doit être relue par un juriste, et le responsable de traitement (aujourd'hui l'équipe étudiante, Tomorrow Labs S.r.l. au lancement) comme l'adresse de contact (`PRIV_MAIL` dans la page, vide pour l'instant) sont à confirmer avec Mama.

## Funnel

`#squadra` en fin d'URL affiche le tableau de bord : les totaux de tous les visiteurs lus sur le serveur (7 derniers jours ou depuis le début), ou, si le serveur ne répond pas, les compteurs de l'appareil. **Activé** = la personne a vu qui paie et, quand il y a quelqu'un à qui écrire, le message prêt ; résoudre seul compte aussi (la réponse est « personne ne paie »).

Tous les boutons de devis ouvrent la page de devis de Mama (`/it/quote` ou `/en/quote`) avec `utm_source=mama_tools`, `utm_medium=aiuto_casa`, `utm_campaign=albert_bdd` et un `utm_content` propre à chaque bouton. Sans JavaScript, les liens portent `utm_content=home_<bouton>_noscript`. Un seul bouton plein par écran ; les autres sont en contour. Il reste à faire confirmer par Mama que ces paramètres sont bien gardés jusqu'à la police.

Partage : la fiche d'un problème se partage (menu de partage du téléphone, sinon copie) ; chaque partage est compté, et une arrivée par un lien partagé (`?da=`) aussi.

## Qualité (audit du 10 décembre 2026)

- Référencement et partage : description, aperçu de partage (`og.jpg`), données structurées, `robots.txt`, `sitemap.xml`, jeu d'icônes (`favicon.svg`, `favicon.ico`, `apple-touch-icon.png`, `android-chrome-*.png`, `site.webmanifest`) et page `404.html` (sans elle, toute adresse inconnue renvoyait l'accueil).
- Accessibilité : repère `<main>`, lien « Vai al contenuto », gris de texte assombri (`--n`, contraste 5,3:1), cibles tactiles de 44 px partout, fiche de la visite jamais coupée sur petit téléphone. Quand une fiche ou l'informativa est ouverte, la page derrière est inerte (clavier et lecteur d'écran), Échap ferme, et le focus revient au bouton d'origine.
- Vérifications rejouables dans Chrome (dossier `.claude/perf/`, non versionné) : toutes les fiches des six problèmes dans les deux langues (aucun texte manquant, tous les liens Mama tracés), tailles tactiles et débordements à 320, 375 et 768 px, défilement de la visite.
- Score « How safe is your home » (punteggio) retiré le 11 décembre 2026 à la demande de l'équipe.
- Reconnaissance par photo retirée le 10 décembre 2026 à la demande de l'équipe : le plan marketing ne prévoit pas d'IA intégrée. L'entrée se fait par les six problèmes ou par la visite ; les photos de l'étape « preuves » restent, sur l'appareil.
