# PapaBinZ Wind & Draft — for iRacing (v0.3.10)

Unofficial tool, not affiliated with or endorsed by iRacing.com Motorsport Simulations, LLC. iRacing is a trademark of iRacing.com Motorsport Simulations, LLC.

*(Version française plus bas.)*

![PapaBinZ Wind & Draft: light draft, strong draft, side by side, clean air, calm wind (demo)](screenshots/overview_en.png)

![How to read PapaBinZ Wind & Draft](screenshots/how_to_read_en.png)

## What it shows
- A top view of your car with **live airflow lines** around it, turned to match where the wind hits you (head, tail, left, right).
- Wind speed and its **head / tail / cross** components in km/h, plus the compass point it comes from.
- **Slipstream** from the car ahead: gap in seconds and metres, a green wake between the cars, a vertical gauge, and the **real speed gain** compared with your own clean-air laps at the same spot on track.
- "Side by side" when a car is next to you (no slipstream then).
- **Car shape by category (new in 0.2):** GT, prototype, open-wheel or touring / stock car. In automatic mode it follows the car name, folder and class read from the official SDK (DriverInfo), for your car and for the car ahead. You can also pick it yourself: right-click > "Car shape". The shapes are generic PapaBinZ drawings, not iRacing or manufacturer images, and the shape is only a visual cue: the wind and draft numbers are the same for every car.

- **0.3.10:** fix for the slipstream (and sometimes the whole overlay) going on and off. iRacing rewrites its session text during a session; one missed read used to erase the track length and the car list for 10 seconds. The last good values are now kept, and that text is read in the background so the display does not wait for it. Below about 100 km/h (slow chicanes) there is still no slipstream, on purpose. `diagnostic.txt` has a new "health" line.
- **0.3.9:** when a car is next to you, a **red car** is drawn on that side, with "Car on the left", "Car on the right" or "Cars on both sides" in red. The side comes from the iRacing spotter signal (CarLeftRight). How far ahead or behind it is drawn is an estimate. The sideways gap is always drawn the same, because iRacing does not give it: the drawing does not tell you how close the other car is. If the signal drops while that car is still level with you, it stays drawn for up to 2 seconds. The cloud and the wind word are now at the top right, just under the rain, to leave room for the cars. It can miss a car: keep using your mirrors and spotter. Right-click > "Car alongside (red car)" turns it off.
- **0.3.8:** the right-click menu now stays in front of all the PapaBinZ overlays. Before, every 2 seconds an overlay could cover the open menu.
- **0.3.7:** the turning air lines and white arrows around the car are gone by default (they kept spinning in corners). To the right of the car, one word now says where the wind hits you: HEAD, TAIL, SIDE L or SIDE R, with the wind speed in km/h. It only changes on straights, after the new direction has lasted 2 seconds. Above the word there is always a small cloud, a quick visual cue for the weather: grey cloud with rain drops when rain is falling, grey cloud when the sky is mostly cloudy or overcast, or at night (smiling and not blowing below 8 km/h of wind, blowing from 8 km/h), and otherwise a cloud with the sun (smiling and not blowing below 8 km/h of wind, blowing from 8 km/h). When iRacing does not give the sky, the cloud with the sun is shown. iRacing gives no forecast. The old lines are still in right-click > "Air lines and arrows around the car (old display)". New values read (official SDK, read only): Skies, SolarAltitude, YawRate. Cloud drawings by PapaBinZ.
- **0.3.6:** the dark drop shadow under the cars is gone. It fell down and to the right, so it was not symmetric around the bumpers and hid part of the slipstream beam between the two cars.
- **Fix in 0.3.5:** Wind & Draft did not open when PapaBinZ Race Engineer was running, because both used the same local single-copy lock (port 47833). Wind now uses its own port, 47834. Nothing else changes.
- **Track temperature and rain (new in 0.3.4):** top left shows the track temperature ("Track 31 °C"), top right shows the rain falling right now at the start/finish line ("Rain 27 %", light blue when it rains, with a small arrow if it is rising or falling over about 2 minutes). Note: iRacing gives no forecast or "chance of rain" in its official SDK, only the rain now. Right-click > "Track temp and rain (top corners)" hides them. Every 30 s, `diagnostic.txt` also gets a "weather raw" line with the values exactly as iRacing sends them (Precipitation 0 to 1, TrackWetness, track and air temperature).
- **Wind arrows (new in 0.3.3):** the side of your car hit by the wind is no longer outlined in colour. Instead, small white arrows with a thin dark edge land on that side, easy to see at a glance on track; the stronger the wind, the longer the arrows. The yellow, orange and red are now used only for the slipstream.
- **Wind title in light blue (new in 0.3.2):** the wind line ("Wind 24 km/h · front right") is now light blue, the colour of the air lines, so it is never confused with the yellow slipstream.
- **Slipstream in colours (new in 0.3.1):** the slipstream beam is wider and changes colour with the gap: yellow for a light slipstream (about 1.0 s), then orange, then red for a strong slipstream (0.2 s and closer). The gauge and the slipstream text use the same colour. No slipstream (clean air, side by side or too slow) = no colour at all: no beam, grey gauge. Right-click > "Slipstream colours: yellow > orange > red" brings back the green of 0.3.
- **Sharp, smooth drawing (new in 0.3):** the car, the air lines and the slipstream are drawn with smooth (anti-aliased) edges, the slipstream fades out in a soft gradient, and the cars have a light drop shadow and reflections (light from the top left). The air lines are also more discreet (thinner, darker) so the car and the numbers stand out; right-click > "Discreet air lines" brings back the brighter lines. The overlay is now also sharp when Windows display scaling is 125 % or 150 % (before, Windows enlarged it like a photo, so it looked blurry). Right-click > "Smooth drawing" turns it on or off. It uses the free Pillow image library: `installer.bat` installs it, and `lancer.bat` installs it once by itself if it is missing. Without Pillow, the overlay still works with the basic drawing of 0.2. Safety net: if smooth drawing ever takes too long (very busy computer), the overlay goes back to the basic drawing by itself so it never takes frames per second away from iRacing. The draw time is written in `diagnostic.txt`.

![Car shapes: GT, prototype, open-wheel, touring / stock car (demo)](screenshots/silhouettes_en.png)

![Right-click menu](screenshots/menu_en.png)

![Update notice](screenshots/update_notice_en.png)

## Install
1. Install Python 3 from python.org (tick "Add python.exe to PATH").
2. Double-click `installer.bat` (installs `pyirsdk`, `pyyaml` and `pillow`).
3. `demo.bat` shows a demo without iRacing. `lancer.bat` runs it with iRacing, without a black console window (if something goes wrong, details are written to `erreurs.txt` in the folder).
4. Optional: `raccourci_bureau.bat` puts a "PapaBinZ Wind & Draft" shortcut with its icon on the Desktop. Right-click it > Pin to taskbar (Windows 11: Show more options > Pin to taskbar).
5. Optional: `demarrage_auto_activer.bat` starts it with Windows (it only appears while iRacing is running). `demarrage_auto_retirer.bat` removes it.

While it runs, the overlay has its own button with the PapaBinZ Wind & Draft icon in the taskbar. Click it to bring the overlay back to the front. Launching it again (lancer.bat or the shortcut) does the same thing: the copy already open comes to the front, with no message.
Right-click the overlay for the menu (language FR / EN / IT, lock position, opacity, check the wind direction, quit). `+` / `–` change the size.
Your settings are saved in `config.json`, which is never in the zip, so updating will not reset them.

## Update notice
Once a day the overlay asks GitHub (public page, nothing personal sent) whether a newer **wind-v…** release exists. Fuel and Tire releases are ignored. If there is one: an 8-second message, a **blue dot** in the title bar that stays until you update (click it to open the download page), and a menu line "Update available: version …". Nothing is downloaded or installed automatically. No internet = no message, no error. It can be turned off in the menu.

## Limits (please read)
- iRacing gives **one wind value for the whole track, measured at the start/finish line**. It is live (about 60 times per second) and your heading changes all the time, so the angle on the car updates everywhere on track, but local gusts behind buildings or trees are not simulated in the data.
- The slipstream level is an **estimate** from the gap. The SDK does not give the side offset of the car ahead.
- The speed gain appears only after you have done at least one lap in clean air.
- If the wind side looks reversed compared with iRacing's weather screen, use the menu items "Wind check: flip head / tail" or "Wind check: flip left / right" and send `diagnostic.txt` to the author.

## Legal
Read-only: it uses only the official iRacing SDK (via pyirsdk). It never sends inputs to the wheel, pedals or the game, and never reads hidden memory.

---

# PapaBinZ Wind & Draft — pour iRacing (v0.3.10)

Outil non officiel, non affilié à iRacing.com Motorsport Simulations, LLC et non approuvé par celle-ci. iRacing est une marque de commerce d'iRacing.com Motorsport Simulations, LLC.

![PapaBinZ Wind & Draft : aspiration faible, forte, côte à côte, air libre, vent calme (démo)](screenshots/overview_fr.png)

![Comment lire PapaBinZ Wind & Draft](screenshots/how_to_read_fr.png)

## Ce qu'il affiche
- Une vue de dessus de votre voiture avec des **lignes d'air en direct**, orientées selon l'endroit où le vent vous frappe (face, arrière, gauche, droite).
- La vitesse du vent et ses composantes **de face / arrière / latérale** en km/h, avec le point cardinal d'où il vient.
- L'**aspiration** derrière la voiture devant : écart en secondes et en mètres, sillage vert entre les voitures, jauge verticale, et le **gain réel de vitesse** par rapport à vos propres tours en air libre au même endroit de la piste.
- « Côte à côte » quand une voiture est à votre hauteur (pas d'aspiration).
- **Silhouette selon la catégorie (nouveau en 0.2) :** GT, prototype, monoplace ou tourisme / stock-car. En mode automatique, elle suit le nom, le dossier et la classe de la voiture lus dans le SDK officiel (DriverInfo), pour votre voiture et pour la voiture devant. Vous pouvez aussi la choisir vous-même : clic droit > « Silhouette de la voiture ». Ce sont des dessins génériques PapaBinZ, pas des images d'iRacing ni des constructeurs, et la silhouette n'est qu'un repère visuel : les chiffres du vent et de l'aspiration sont les mêmes pour toutes les voitures.

- **0.3.10 :** correction de l'aspiration (et parfois de tout l'overlay) qui s'allumait et s'éteignait. iRacing réécrit son texte de session pendant la séance ; une seule lecture ratée effaçait la longueur de piste et la liste des voitures pendant 10 secondes. Les dernières bonnes valeurs sont maintenant gardées, et ce texte est lu en arrière-plan pour que l'affichage ne l'attende pas. Sous environ 100 km/h (chicanes lentes), il n'y a toujours pas d'aspiration, c'est voulu. `diagnostic.txt` a une nouvelle ligne « health ».
- **0.3.9 :** quand une voiture est à côté de vous, une **voiture rouge** est dessinée de ce côté, avec « Voiture à gauche », « Voiture à droite » ou « Voitures des deux côtés » en rouge. Le côté vient du signal du spotter d'iRacing (CarLeftRight). Son avance ou son retard est une estimation. L'espace de côté est toujours dessiné pareil, car iRacing ne le donne pas : le dessin ne dit pas à quelle distance est l'autre voiture. Si le signal retombe alors que cette voiture est encore à votre hauteur, elle reste dessinée 2 secondes au maximum. Le nuage et le mot du vent sont maintenant en haut à droite, juste sous la pluie, pour laisser la place aux voitures. Une voiture peut être manquée : gardez vos miroirs et votre spotter. Clic droit > « Voiture à côté (voiture rouge) » pour la désactiver.
- **0.3.7 :** les lignes d'air qui tournaient et les flèches blanches autour de la voiture sont retirées par défaut (elles tournoyaient en virage). À droite de la voiture, un mot dit où le vent vous frappe : FACE, ARRIÈRE, CÔTÉ G ou CÔTÉ D, avec la vitesse du vent en km/h. Il change seulement en ligne droite, quand la nouvelle direction dure 2 secondes. Au-dessus du mot, il y a toujours un petit nuage, un repère visuel rapide de la météo : nuage gris avec gouttes quand il pleut, nuage gris quand le ciel est très nuageux ou couvert, ou la nuit (souriant et sans souffle sous 8 km/h de vent, qui souffle à partir de 8 km/h), et sinon un nuage avec le soleil (souriant et sans souffle sous 8 km/h de vent, qui souffle à partir de 8 km/h). Quand iRacing ne donne pas le ciel, c'est le nuage avec le soleil. iRacing ne donne aucune prévision. Les anciennes lignes restent dans clic droit > « Lignes d'air et flèches autour de la voiture (ancien affichage) ». Nouvelles valeurs lues (SDK officiel, lecture seule) : Skies, SolarAltitude, YawRate. Dessins des nuages : PapaBinZ.
- **0.3.6 :** l'ombre sombre sous les voitures est retirée. Décalée vers le bas à droite, elle n'était pas symétrique autour des pare-chocs et cachait une partie du faisceau d'aspiration entre les deux voitures.
- **Correction 0.3.5 :** Wind & Draft ne s'ouvrait pas quand PapaBinZ Race Engineer tournait, car les deux utilisaient le même verrou local « une seule copie » (port 47833). Wind a maintenant son propre port, 47834. Rien d'autre ne change.
- **Température de piste et pluie (nouveau en 0.3.4) :** en haut à gauche, la température de la piste (« Piste 31 °C »); en haut à droite, la pluie qui tombe maintenant à la ligne de départ/arrivée (« Pluie 27 % », en bleu clair quand il pleut, avec une petite flèche si elle augmente ou diminue depuis environ 2 minutes). Attention : iRacing ne donne aucune prévision ni « risque de pluie » dans son SDK officiel, seulement la pluie actuelle. Clic droit > « Température de piste et pluie (coins du haut) » pour les cacher. Toutes les 30 s, `diagnostic.txt` reçoit aussi une ligne « weather raw » avec les valeurs exactement comme iRacing les envoie (Precipitation de 0 à 1, TrackWetness, températures piste et air).
- **Flèches de vent (nouveau en 0.3.3) :** le côté de votre voiture frappé par le vent n'est plus entouré de couleur. À la place, de petites flèches blanches à fin bord sombre arrivent sur ce côté, visibles d'un coup d'œil en piste; plus le vent est fort, plus elles sont longues. Le jaune, l'orange et le rouge servent maintenant seulement à l'aspiration.
- **Titre du vent en bleu clair (nouveau en 0.3.2) :** la ligne du vent (« Vent 24 km/h · avant droit ») est maintenant bleu clair, la couleur des lignes d'air, pour ne jamais la confondre avec l'aspiration jaune.
- **Aspiration en couleurs (nouveau en 0.3.1) :** le faisceau de l'aspiration est plus large et change de couleur selon l'écart : jaune pour une aspiration faible (environ 1,0 s), puis orange, puis rouge pour une aspiration forte (0,2 s et moins). La jauge et le texte de l'aspiration prennent la même couleur. Sans aspiration (air libre, côte à côte ou trop lent) = aucune couleur : pas de faisceau, jauge grise. Clic droit > « Couleurs de l'aspiration : jaune > orange > rouge » pour revenir au vert de la 0.3.
- **Dessin net et lissé (nouveau en 0.3) :** la voiture, les lignes d'air et l'aspiration sont dessinées avec des bords lissés (sans escaliers), le sillage s'estompe en dégradé doux, et les voitures ont une ombre légère et des reflets (lumière venant d'en haut à gauche). Les lignes d'air sont aussi plus discrètes (plus fines et plus sombres) pour que la voiture et les chiffres ressortent; clic droit > « Lignes d'air discrètes » pour revenir aux lignes vives. L'overlay est aussi net quand la mise à l'échelle de Windows est à 125 % ou 150 % (avant, Windows l'agrandissait comme une photo, d'où le flou). Clic droit > « Dessin lissé » pour l'activer ou le couper. Il utilise la bibliothèque d'images gratuite Pillow : `installer.bat` l'installe, et `lancer.bat` l'installe une seule fois tout seul si elle manque. Sans Pillow, l'overlay marche quand même avec le dessin de base de la 0.2. Garde-fou : si le dessin lissé prend un jour trop de temps (ordinateur très occupé), l'overlay revient tout seul au dessin de base pour ne jamais enlever d'images par seconde à iRacing. Le temps de dessin est écrit dans `diagnostic.txt`.

![Silhouettes : GT, prototype, monoplace, tourisme / stock-car (démo)](screenshots/silhouettes_fr.png)

![Menu du clic droit](screenshots/menu_fr.png)

![Avis de mise à jour](screenshots/update_notice_fr.png)

## Installation
1. Installez Python 3 depuis python.org (cochez « Add python.exe to PATH »).
2. Double-cliquez sur `installer.bat` (installe `pyirsdk`, `pyyaml` et `pillow`).
3. `demo.bat` pour la démo sans iRacing, `lancer.bat` avec iRacing, sans fenêtre noire (en cas de problème, le détail est écrit dans `erreurs.txt`, dans le dossier).
4. Facultatif : `raccourci_bureau.bat` met un raccourci « PapaBinZ Wind & Draft » avec son icône sur le Bureau. Clic droit dessus > Épingler à la barre des tâches (Windows 11 : Afficher d'autres options > Épingler à la barre des tâches).
5. Facultatif : `demarrage_auto_activer.bat` pour le lancer avec Windows (il n'apparaît que pendant iRacing); `demarrage_auto_retirer.bat` pour l'enlever.

Pendant qu'il tourne, l'overlay a son propre bouton avec l'icône PapaBinZ Wind & Draft dans la barre des tâches; un clic le ramène au premier plan. Le relancer (lancer.bat ou le raccourci) fait la même chose : la copie déjà ouverte revient devant, sans message.
Clic droit sur l'overlay pour le menu (langue, verrouillage de la position, opacité, vérification du sens du vent, quitter). `+` / `–` changent la taille.
Vos réglages sont gardés dans `config.json`, qui n'est jamais dans le zip : une mise à jour ne les efface plus.

## Avis de mise à jour
Une fois par jour, l'overlay demande à GitHub (page publique, rien de personnel n'est envoyé) s'il existe une version **wind-v…** plus récente. Les versions Fuel et Tire sont ignorées. Si oui : un message de 8 secondes, une **pastille bleue** dans la barre du haut qui reste jusqu'à la mise à jour (un clic ouvre la page de téléchargement), et la ligne « Mise à jour disponible : version … » dans le menu. Rien n'est téléchargé ni installé tout seul. Sans internet : aucun message, aucune erreur. Désactivable dans le menu.

## Limites
- iRacing ne donne **qu'une valeur de vent pour toute la piste, mesurée à la ligne d'arrivée**. Elle est en temps réel et votre cap change sans arrêt, donc l'angle sur la voiture se met à jour partout sur la piste, mais les rafales locales ne sont pas dans les données.
- Le niveau d'aspiration est une **estimation** à partir de l'écart; le SDK ne donne pas le décalage latéral de la voiture devant.
- Le gain de vitesse n'apparaît qu'après au moins un tour en air libre.
- Si le côté du vent semble inversé par rapport à la météo d'iRacing, utilisez « Vérification du vent : inverser face / arrière » ou « … gauche / droite » dans le menu et envoyez `diagnostic.txt`.

## Légalité
Lecture seule : uniquement le SDK officiel d'iRacing (via pyirsdk). Aucune commande envoyée au volant, au pédalier ni au jeu, aucune lecture de mémoire cachée.
