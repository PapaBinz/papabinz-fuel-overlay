# PapaBinZ Wind & Draft — for iRacing (v0.2)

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

![Car shapes: GT, prototype, open-wheel, touring / stock car (demo)](screenshots/silhouettes_en.png)

![Right-click menu](screenshots/menu_en.png)

![Update notice](screenshots/update_notice_en.png)

## Install
1. Install Python 3 from python.org (tick "Add python.exe to PATH").
2. Double-click `installer.bat` (installs `pyirsdk` and `pyyaml`).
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

# PapaBinZ Wind & Draft — pour iRacing (v0.2)

Outil non officiel, non affilié à iRacing.com Motorsport Simulations, LLC et non approuvé par celle-ci. iRacing est une marque de commerce d'iRacing.com Motorsport Simulations, LLC.

![PapaBinZ Wind & Draft : aspiration faible, forte, côte à côte, air libre, vent calme (démo)](screenshots/overview_fr.png)

![Comment lire PapaBinZ Wind & Draft](screenshots/how_to_read_fr.png)

## Ce qu'il affiche
- Une vue de dessus de votre voiture avec des **lignes d'air en direct**, orientées selon l'endroit où le vent vous frappe (face, arrière, gauche, droite).
- La vitesse du vent et ses composantes **de face / arrière / latérale** en km/h, avec le point cardinal d'où il vient.
- L'**aspiration** derrière la voiture devant : écart en secondes et en mètres, sillage vert entre les voitures, jauge verticale, et le **gain réel de vitesse** par rapport à vos propres tours en air libre au même endroit de la piste.
- « Côte à côte » quand une voiture est à votre hauteur (pas d'aspiration).
- **Silhouette selon la catégorie (nouveau en 0.2) :** GT, prototype, monoplace ou tourisme / stock-car. En mode automatique, elle suit le nom, le dossier et la classe de la voiture lus dans le SDK officiel (DriverInfo), pour votre voiture et pour la voiture devant. Vous pouvez aussi la choisir vous-même : clic droit > « Silhouette de la voiture ». Ce sont des dessins génériques PapaBinZ, pas des images d'iRacing ni des constructeurs, et la silhouette n'est qu'un repère visuel : les chiffres du vent et de l'aspiration sont les mêmes pour toutes les voitures.

![Silhouettes : GT, prototype, monoplace, tourisme / stock-car (démo)](screenshots/silhouettes_fr.png)

![Menu du clic droit](screenshots/menu_fr.png)

![Avis de mise à jour](screenshots/update_notice_fr.png)

## Installation
1. Installez Python 3 depuis python.org (cochez « Add python.exe to PATH »).
2. Double-cliquez sur `installer.bat`.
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
