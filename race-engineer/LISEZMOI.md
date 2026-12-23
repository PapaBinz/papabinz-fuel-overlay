# PapaBinZ Race Engineer — pour iRacing (v0.2.2)

Outil gratuit et non officiel, non affilié à iRacing.com Motorsport Simulations, LLC et non approuvé par celle-ci. iRacing est une marque de commerce d'iRacing.com Motorsport Simulations, LLC.

**Version jeune.** Les mesures ont été calées sur de vrais relais de l'auteur à Watkins Glen (McLaren 720S GT3 EVO). Les conseils de la 0.2 ne sont pas encore confirmés en piste : gardez toujours une copie de votre réglage. Pour l'instant, les autres voitures utilisent exactement les mêmes règles, sans adaptation : prenez ces conseils avec prudence.

La version 0.2 garde l'enregistreur de la 0.1.2 et lui ajoute l'ingénieur. Après chaque relais, quand vous vous arrêtez dans votre stand, un compte rendu s'ouvre : ce qui s'est passé, le résultat du dernier changement, et un seul changement à essayer pour le relais suivant. L'ingénieur apprend avec vous, et seulement avec vous.

Il respecte la règle iRacing : il lit seulement le SDK officiel (télémétrie publique et réglage du garage). Il n'envoie rien à iRacing, ne change aucun réglage lui-même et ne touche ni au volant ni aux pédales. C'est vous qui faites le changement au garage ou à la molette. Il ne fait aucun son.

## Nouveau dans la version 0.2.2
- **Menu du clic droit toujours devant** : aucun overlay PapaBinZ ne passe plus par-dessus.

## Nouveau dans la version 0.2.1
- **Position verrouillée**, cochée par défaut. Pour déplacer la fenêtre : clic droit, décochez « Lock position », glissez-la, puis recochez.
- **Avis de mise à jour** : une fois par jour, le programme lit la liste publique des versions sur GitHub. Rien n'est téléchargé ni installé tout seul. L'avis ne s'affiche jamais pendant un relais et se désactive dans le menu du clic droit.
- Les règles et les conseils n'ont pas changé.

## Nouveau dans la version 0.2

### Le compte rendu au stand
Environ 12 secondes après votre arrêt dans le stand (le temps qu'iRacing mette à jour les pneus), le panneau s'agrandit et affiche le compte rendu du relais. Au départ du relais suivant, il redevient petit tout seul. Si vous repartez avant qu'il soit prêt, il s'ouvrira à l'arrêt suivant ; le bouton `Report` du petit panneau l'ouvre aussi à tout moment.

Aperçu (démo) : `screenshots/report_demo.png` (compte rendu) et `screenshots/panel_demo.png` (petit panneau).

Le compte rendu a trois onglets (en anglais, comme le reste du panneau) :

- `ENGINEER` : nombre de tours et de tours propres, meilleur tour, médiane, écart avec le relais précédent, nouveau record personnel. Ensuite le **résultat du dernier changement** et le **prochain changement**, encadré en jaune, avec son niveau de confiance (`High`, `Medium`, `Low`) et la raison. Un point jaune sur l'onglet signale qu'un changement est proposé.
- `TIRES` : pressions à froid et à chaud, températures extérieur-milieu-intérieur et gomme restante des quatre pneus, mesurées par iRacing au stand. Les températures des pneus droits sont remises dans le même ordre que les gauches (extérieur, milieu, intérieur) pour faciliter la lecture. En dessous, l'écart intérieur moins extérieur de chaque pneu, qui sert à juger le carrossage (cible habituelle : intérieur 3 à 12 °C plus chaud).
- `DRIVING` : où vous perdez du temps, virage par virage, comparé à votre meilleur passage de chaque virage dans ce relais. Il montre le virage où vous perdez le plus, ce qui change (vitesse au point de corde, moment de la pleine accélération, point de freinage) et un conseil de pilotage. Il donne aussi le « meilleur tour théorique » (vos meilleurs virages mis bout à bout). Ce n'est pas un conseil de réglage : c'est séparé.

Molette de la souris sur le compte rendu : faire défiler. Bouton `File` : ouvrir le compte rendu en texte. Bouton `Hide` : revenir au petit panneau. Chaque compte rendu est aussi gardé dans `enregistrements\<séance>\comptes_rendus\run_01.txt`, `run_02.txt`, etc., et le dernier dans `dernier_compte_rendu.txt`.

### Un seul changement à la fois
L'ingénieur propose toujours **un seul** changement. Si vous en faites plusieurs, il ne peut plus savoir lequel a aidé. Au relais suivant, il juge le résultat en comparant la médiane de vos tours propres :

- **helped** (a aidé) : au moins 0,10 s plus rapide ; il le garde et le retient.
- **worse** (pire) : au moins 0,10 s plus lent ; il vous propose de **remettre** l'ancienne valeur.
- **better balance** : même rythme, mais le problème mesuré a diminué ; à garder.
- **to confirm** : moins de 0,10 s d'écart, ce qui est trop petit pour conclure (le carburant, la gomme et la piste qui évolue font varier d'autant) ; il demande un autre relais.

Il juge aussi les changements que vous faites vous-même, même s'il ne les a pas proposés. En réglage fixe (`Fixed setup: Yes`), il ne propose que ce qui est permis : les molettes du volant (TC, ABS, répartition de freinage).

### Ce qu'il mesure
Dans la télémétrie de chaque tour propre, il repère les virages (baisses de vitesse et fortes accélérations latérales), puis il mesure : le contre-braquage à l'entrée et à la sortie (l'arrière qui glisse), l'ABS actif, le point et la force de freinage, la vitesse minimale, le temps jusqu'à la pleine accélération et les levers de pied. Un symptôme compte seulement s'il revient dans plusieurs tours, au même virage. Par exemple : « l'arrière glisse à la remise des gaz au virage 8, dans 3 tours sur 13 » donne « TC 2 → 3 ».

### Il apprend avec vous, et seulement vous
- **Le propriétaire.** Le premier compte iRacing vu par le programme devient le propriétaire. Son numéro de membre (DriverUserID, donné par le SDK) est noté dans `config.json`, section `pilote`. Seuls les tours de ce compte remplissent la mémoire.
- **Un autre pilote** sur votre PC (ou une séance d'équipe où ce n'est pas vous dans la voiture) reçoit quand même un compte rendu, mais **rien n'est appris**. Le bas du panneau l'indique : `Learning OFF: ... is not the owner`. Quand c'est vous : `Learning ON · <votre nom> only`.
- **Ce qu'il retient**, par voiture et par piste : la carte des virages, le résumé de chaque relais, chaque changement et son verdict, votre meilleur passage de chaque virage et votre meilleur tour. Avec le temps, il vous dira par exemple « point faible habituel : virage 4 » (sur vos 8 derniers relais) ou « plus lent que votre meilleur passage de ce virage ». Il ne vous proposera plus un changement qui a déjà été pire pour vous à cette piste.
- **Tout reste sur votre PC**, dans `memoire_pilote.json`. Vos données ne sont jamais envoyées sur Internet, aucun compte à créer. Seul accès à Internet : la lecture de la liste des versions sur GitHub, une fois par jour, désactivable.

### Le menu (clic droit)
- `Show last report` : rouvrir le dernier compte rendu. `Open report file` : l'ouvrir en texte.
- `Explanations language` : `English` ou `Français (explications)`. Les titres restent en anglais ; les explications (le « pourquoi » et les conseils) passent en français à partir du prochain compte rendu.
- `Learn from my old recordings` : relit vos enregistrements des versions 0.1.1 et 0.1.2 (et 0.2), du plus ancien au plus récent, pour remplir la mémoire tout de suite. Un relais déjà appris n'est jamais compté deux fois. Les dossiers d'un autre compte iRacing sont sautés.
- `Forget my memory for this car + track` : efface ce qu'il a appris pour la voiture et la piste de la séance ouverte (une question de confirmation est posée). Les enregistrements restent sur le disque.
- Les autres choix (taille, transparence, dossier, préparer l'envoi, quitter) sont inchangés.

### Les règles, modifiables
Les règles de l'ingénieur sont dans le dossier `regles\` : `mclaren_720s_gt3_evo.json` pour la McLaren 720S GT3 EVO et `defaut.json` pour les autres voitures (contenu identique pour l'instant). Chaque règle dit quel symptôme mène à quel changement (par exemple « contre-braquage en sortie » → « TC +1 »), avec la confiance et l'explication en anglais et en français. Vous pouvez les ouvrir avec le Bloc-notes et les modifier (gardez une copie avant).

### Les limites, franchement
- **Ce n'est pas un vrai ingénieur, ni Track Titan ou Trophi AI.** Ce sont des règles simples, appliquées à des mesures réelles. Elles sont utiles pour les problèmes clairs (l'arrière qui glisse, l'ABS trop souvent actif, un pneu trop chaud à l'intérieur), beaucoup moins pour les détails fins.
- **La McLaren ne donne pas la vitesse de chaque roue** dans le SDK (ni les hauteurs de caisse en roulant). Le blocage de roue et le patinage ne sont donc pas mesurés directement : il les déduit du contre-braquage, de l'ABS et de la rotation de la voiture.
- **Les crans.** Le nom des réglages vient d'iRacing. Pour la barre antiroulis, l'aileron et le carrossage, il dit « 1 cran » (`1 click`) plutôt qu'une valeur exacte, parce que la taille d'un cran dépend de la voiture.
- **Comparer deux relais n'est jamais parfait** : le carburant, l'usure des pneus et la piste qui change jouent aussi. C'est pour cela qu'un écart de moins de 0,10 s est « à confirmer ».
- **Le temps par virage** est calculé à partir de la vitesse, puis ajusté au temps officiel du tour. Les fichiers des versions 0.1.x enregistraient l'heure de séance au dixième de seconde seulement ; c'est corrigé dans la 0.2 (7 chiffres significatifs).
- **Dans une chicane**, la « vitesse au point de corde » peut varier de plusieurs km/h d'un tour à l'autre sans vraie perte. Fiez-vous surtout au temps perdu en secondes.
- **Cliquer sur le panneau peut faire perdre le focus à iRacing** (comme les autres overlays). Cliquez de nouveau dans iRacing avant de reprendre la piste.

## Installation

**Vous avez déjà une version 0.1.x ou 0.2 :** fermez-la, puis décompressez la 0.2.2 par-dessus. Vos réglages (`config.json`), votre mémoire et vos enregistrements ne sont pas dans le zip : ils ne sont pas remplacés. Si vous avez modifié les fichiers du dossier `regles`, gardez-en une copie avant.

**Avec Wind & Draft :** utilisez la version 0.3.5 ou plus récente. Les versions plus anciennes ne s'ouvrent pas en même temps que Race Engineer.

**Nouvelle installation :**

1. Décompressez le dossier où vous voulez, par exemple à côté des autres overlays.
2. Installez Python 3 (python.org, en cochant « Add python.exe to PATH ») s'il n'est pas déjà là, puis double-cliquez sur `installer.bat` (il installe pyirsdk et pyyaml, comme pour l'overlay carburant).
3. Double-cliquez sur `demo.bat` pour voir le panneau sans iRacing (une fausse séance à Spa, accélérée).
4. Double-cliquez sur `lancer.bat` pour l'utiliser avec iRacing.

## Ouverture automatique avec iRacing

Double-cliquez sur `demarrage_auto_activer.bat`, une seule fois. L'enregistreur démarre alors caché avec Windows et apparaît dès qu'iRacing est connecté, comme les overlays carburant et pneus. `demarrage_auto_retirer.bat` annule ce réglage. Une seule copie peut tourner à la fois.

## Le petit panneau (en anglais)

- `Run 2 · Lap 3 · 2 clean` : le relais en cours, le nombre de tours faits et de tours propres. Le point rouge qui clignote indique que l'enregistrement est en marche. « need 3 » rappelle qu'il faut au moins 3 tours propres pour un compte rendu utile.
- La ligne en dessous résume le relais précédent ; le bouton vert `Report` ouvre le dernier compte rendu.
- `Next change` : le changement proposé, en jaune (par exemple `Traction control setting: 4 (TC) → 5 (TC)`). S'il n'y a pas encore de compte rendu, il affiche le nombre de réglages changés et le dernier changement.
- `Fixed setup` : Yes en réglage fixe, No en réglage libre, ? si iRacing ne le dit pas.
- La ligne du bas : `Learning ON · <nom> only`, ou un message (par exemple `In pit stall · writing report...`).
- Clic gauche et glisser : déplacer (si la position est déverrouillée). Molette ou boutons [–] [+] : taille. Clic droit : menu.

## Ce qu'il enregistre

Tout va dans `enregistrements\<date>_<voiture>_<piste>\` :

| Fichier | Contenu |
|---|---|
| `relais_01.csv.gz`, `relais_02.csv.gz`... | La télémétrie de chaque relais, 30 fois par seconde : vitesse, volant, accélérateur, frein, ABS, rapport, régime, accélérations, rotation, vitesse de chaque roue, débattement des amortisseurs, pression de freinage, molettes du volant, carburant, position sur la piste. Le fichier est compressé ; un relais de 5 tours pèse environ 1 à 2 Mo. |
| `tours.csv` | Une ligne par tour : temps, propre ou non (et pourquoi), vitesse maximale, % du freinage avec l'ABS actif, carburant, réglages du volant, durée mesurée et source du temps. |
| `changements.csv` | Chaque différence de réglage, avec l'avant, l'après et l'endroit (garage, stand, ou volant en roulant). Type « reglage » pour vos changements, « volant » pour les molettes en piste, « mesure » pour ce qu'iRacing met à jour lui-même (pressions et températures des pneus, usure, hauteurs calculées). |
| `reglages\setup_NNN.json` | Une copie complète du réglage, tel que le garage d'iRacing l'affiche, à chaque changement et à chaque arrivée au stand (3 s et 10 s après, le temps que les pneus soient mis à jour). |
| `session_info_debut.txt` | La copie brute des informations de séance d'iRacing (outil officiel de pyirsdk). |
| `variables_disponibles.txt` | Les variables que la voiture fournit, et celles qui manquent. |

### Ce qu'est un tour propre

Un tour n'est pas propre s'il s'agit du tour de sortie, d'un tour qui passe par la voie des puits, d'un tour avec une sortie de piste, un incident ou un drapeau jaune, ou d'un tour plus lent de plus de 3 % que votre meilleur tour propre du relais.

### Comment il voit vos changements

Il compare le réglage complet avant et après chaque passage au garage. Vous n'avez rien à cocher ni à noter. Il compare aussi avec le dernier réglage connu pour la même voiture et la même piste, même si c'était un autre jour (fichier `derniers_reglages.json`).

## L'essai à faire

1. Installez la version (voir l'installation) et lancez `lancer.bat`.
2. Si vous avez des enregistrements d'une version 0.1.x : clic droit, puis `Learn from my old recordings`, pour que l'ingénieur en tienne compte.
3. Roulez un relais d'au moins 5 tours (3 propres ou plus), puis arrêtez-vous dans votre stand. Lisez le compte rendu.
4. Faites le changement proposé, et seulement celui-là. Roulez un autre relais, revenez au stand : le compte rendu dit si le changement a aidé.
5. Si quelque chose vous semble faux, clic droit, `Prepare files to send (zip)`, puis joignez le zip à une demande dans l'onglet Issues de GitHub. Attention, cet onglet est public : le zip contient vos enregistrements, `diagnostic.txt` et les comptes rendus, avec votre nom et votre numéro iRacing. Regardez son contenu avant.

## Réglages possibles (config.json)

Ce fichier est créé dans le dossier dès que vous changez un réglage, ou à la première séance iRacing.

- `frequence_hz` : échantillons par seconde (30 par défaut, 60 au maximum utile).
- `ecart_tour_lent_pct` : écart au-delà duquel un tour est jugé trop lent (3 %).
- `tours_propres_min` : tours propres demandés par relais (3).
- Section `ingenieur` : `langue` (`en` ou `fr`, pour les explications), `apprendre` (`true` ou `false`), `ouvrir_compte_rendu_au_stand` (`true` ou `false`).
- Section `pilote` : `user_id` et `nom` du propriétaire, remplis tout seuls la première fois. Pour changer de propriétaire, remettez `user_id` à `null`.

Votre ancien `config.json` peut être gardé : les réglages qui manquent sont ajoutés tout seuls.

## Anciennes versions

### Version 0.1.2
- **Temps au tour corrigés.** iRacing publie le temps d'un tour quelques secondes après la ligne d'arrivée. La version 0.1.1 le lisait trop tôt et écrivait dans `tours.csv` le temps du tour précédent (tout était décalé d'un tour). L'enregistreur attend maintenant que le nouveau temps soit publié. S'il n'arrive pas, il utilise la durée qu'il a mesurée lui-même. Deux colonnes s'ajoutent à `tours.csv` : `duree_mesuree_s` (durée mesurée, au dixième) et `source_temps` (« iRacing » ou « mesure »).
- **Plus aucun zéro enregistré.** Quand vous sortez de la voiture (ESC) ou ouvrez un menu, iRacing envoie toutes les molettes à 0. Ces lectures ne sont plus jamais notées comme un changement, même si vous restez hors de la voiture plusieurs minutes.
- **Plus de faux relais.** Un « relais » de moins de 10 secondes sans aucun tour (le stand qui clignote au départ) est effacé. Vos relais sont numérotés 1, 2, 3 sans trous.
- **diagnostic.txt plus clair.** Il note maintenant, avec l'heure : « Dans la voiture » / « Hors de la voiture (ESC ou sortie) », « Ecran du garage ouvert / ferme », « Arrete dans le stand » / « Sorti du stand », « Molettes du volant a zero » puis « revenues apres X s », et « Mesures du garage recues d'iRacing » quand les pressions, températures et usure des pneus arrivent. Cela permet de savoir à quel moment iRacing donne les mesures des pneus.

### Version 0.1.1
- **Lectures à zéro ignorées.** Le Race Engineer recevait parfois une lecture vide où toutes les molettes du volant (répartition de freinage, ABS, antipatinage, courbe d'accélérateur) valent 0 en même temps. La version 0.1 la prenait pour un vrai changement et remplissait `changements.csv` de faux changements, toutes les 2 secondes environ. Ces lectures sont maintenant ignorées.
- **Changement confirmé après 1 seconde.** Un changement de molette est noté seulement si la nouvelle valeur reste stable au moins 1 seconde. Un vrai changement fait en roulant est donc toujours enregistré, mais pas un parasite très court.
- **Une seule copie à la fois**, comme avant : si le Race Engineer est déjà ouvert (par exemple en démarrage automatique), un deuxième lancement affiche un message et se ferme.

