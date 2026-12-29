<img src="suite/programme/icones/cadre.png" alt="PapaBinZ Suite logo" width="128">

# PapaBinZ Overlays for iRacing

## New: PapaBinZ Suite 1.2

**Five free iRacing overlays in one download. Everything is included, nothing else to install.**

- **Fuel (with Pit Exit):** fuel to add, pit warning, traffic at pit exit
- **Tire-Damage:** estimated tire wear and impact zone
- **Wind & Draft:** wind on your car and draft from the car ahead
- **Race Engineer:** advice from your own laps (McLaren 720S GT3)
- **Spotter:** Mike, your spotter and crew chief, in English or French. New: he calls your incident points (1x, 2x, 4x) and how many are left

One small frame opens and closes each overlay with a click, and asks for a second click on track.

**[Download PapaBinZ Suite 1.2](https://github.com/PapaBinz/papabinz-overlay-suite/releases/tag/suite-v1.2)** · [Read the guide](suite/README.md)

Extract the zip, double-click `installer.bat`, then use the desktop icon.

![PapaBinZ Suite: the frame (test view)](suite/screenshots/frame.png)

## Nouveau : PapaBinZ Suite 1.2 (en français)

**Cinq overlays iRacing gratuits dans un seul téléchargement. Tout est inclus, rien d'autre à installer.**

- **Fuel (avec Pit Exit) :** essence à ajouter, alerte pour rentrer aux puits, trafic à la sortie des puits
- **Tire-Damage :** usure estimée des pneus et zone d'impact
- **Wind & Draft :** vent sur votre voiture et aspiration de la voiture devant
- **Race Engineer :** conseils tirés de vos propres tours (McLaren 720S GT3)
- **Spotter :** Mike, votre spotter et chef de course, en français ou en anglais. Nouveau : il annonce vos X et combien il en reste

Un petit cadre ouvre et ferme chaque overlay d'un clic, et demande un deuxième clic en piste.

**[Télécharger PapaBinZ Suite 1.2](https://github.com/PapaBinz/papabinz-overlay-suite/releases/tag/suite-v1.2)** · [Lire le guide en français](suite/LISEZMOI.txt)

Faites Extraire tout sur le zip, double-cliquez `installer.bat`, puis utilisez l'icône du Bureau.

## Fuel Overlay on its own

A small, free fuel overlay for iRacing, written in Python. It measures your fuel use lap after lap, works out how many litres you need at the next stop to finish the race, and **writes that amount into the iRacing pit box for you**. You don't have to touch the fuel box during the race.

![Detailed view](screenshots/detailed.png)

![Banner view](screenshots/banner.png)

> **Unofficial tool.** This is a free, personal, community project. It is not affiliated with, endorsed by or sponsored by iRacing.com Motorsport Simulations, LLC. iRacing is a trademark of iRacing.com Motorsport Simulations, LLC. The name is only used to say which simulator the tool works with. No iRacing logo is used.

**New in 0.9.32:** the right-click menu and the small windows (amount to type, messages) now stay in front of all the PapaBinZ overlays. Before, every 2 seconds an overlay could cover the open menu. Update the other overlays too for the cleanest result.

**New in 0.9.31:** no more fast blinking when fuel is low. The red frame and the numbers stay steady, and only the full red PIT shows, for 2 seconds every 15 seconds, when it is time to refuel. The PIT OPEN band no longer blinks when it opens: it changes colour once, for 2 seconds. The yellow "incident ahead" alert and the GO signal in the pits are unchanged. The version number is shown while the overlay waits for iRacing.

**New in 0.9.30:** calmer last lap. The full red PIT now shows for 2 seconds every 15 seconds (`flash_pit_s` in config.json) instead of every other second, and the rest stays steady. The PIT OPEN band stays visible between flashes. In practice and qualifying the band says "PIT, last lap of fuel".

**New in 0.9.29:** in practice, qualifying and warmup, the red PIT flash always shows on the last lap of fuel, even if the amount to add is 0 L. When fuel gets low and the amount is still 0 L, the overlay also says "0 L: ADD FUEL". The amount itself is never changed for you outside races.

**New in 0.9.28:** **PIT OPEN**. A large band shows when one stop is enough to finish: green "PIT OPEN" with the litres to finish, grey "TOO EARLY" with the number of laps before it opens, orange "PIT, another stop will be needed" if fuel is low before it opens. It takes your margin and the series tank limit into account. PIT OPEN is about fuel only: traffic at the pit exit is in Pit Exit. If iRacing reports that the pit lane is closed, the band says "PIT CLOSED".

![PIT OPEN band: green when one stop is enough, grey when it is too early, orange when another stop will be needed (demo)](screenshots/pit_open.png)

**Two times:** race time left and fuel time left (laps left x average lap time) are shown together, at the top right.
**Safety minimum in races (AUTO):** your - / + buttons, a typed amount or a black box change can add fuel, but no longer go below the amount calculated to finish. To put less on purpose, switch to MANUEL. The amount also uses the last clean lap when it burned more than the average (`conso_prudente` in config.json).
**Red warning:** "X L SHORT TO FINISH" if you leave the pits with too little fuel. In practice, 0 L no longer hides the low fuel alert. These are estimates: a crash, a long caution or a change of pace can still change the need.

**New in 0.9.27:** **update notice**. Once a day at most, the overlay asks GitHub for the list of published versions of the Fuel overlay (a simple public request, like opening the releases page in a browser). If a newer version exists, it shows "New version 0.9.28 available (right-click)" (or the same in French or Italian) for a few seconds, and right-click > "Mise à jour disponible" opens the download page. Nothing is downloaded or installed automatically: you decide. No personal data is sent, nothing is sent to iRacing, and without internet nothing happens. Right-click > "Vérifier les mises à jour" turns it off. Note: the notice works from this version on; older versions must be updated by hand one last time. You can also follow new versions on GitHub: Watch > Custom > Releases.

**0.9.26:** **locked position**. The Fuel and Pit Exit windows now stay where you placed them, even when iRacing opens on your screens and Windows moves small windows around. Every 2 seconds, each window checks its place: if it was moved, it goes back and stays on top. While locked, dragging with the mouse does not move it. To move a window: right-click > "Position verrouillée" (untick), drag it, then tick it again. It is on by default. This only moves the overlay's own windows: nothing is sent to iRacing and nothing touches the wheel or pedals.

**0.9.25:** a live **fuel saving arrow** in the Pit Exit window (and on the tablet page). During the lap it compares the fuel you have burned since the line with what you usually burn at the same point of the track (learned from your clean laps): green ▼ = you are saving, yellow ▼ = saving but not yet enough for the finish target, = = as usual, orange ▲ = more than usual. It also shows the finish target in L/lap ("fuel / (laps left + margin)"), "already enough to finish" or "a stop is still needed". It is off by default: turn it on and off with the new Stream Deck key **Ctrl+F13** or right-click > "Fuel saving". Right-click > "Fuel saving : mode" > "Automatique" also shows it on its own when saving 12 % or less would avoid the last stop. Read only, from the official iRacing SDK (FuelLevel, LapDistPct): nothing is sent to iRacing and nothing touches the wheel or pedals.

**New in 0.9.24:** the tablet page also shows the **Pit Exit traffic window**: the pit exit band, the rivals just ahead and just behind you in your class with where they would be at your pit exit, the Stop box (expected stop time and how it is calculated), and the green / orange outline when it is a good time to pit. Same texts and colours as the Pit Exit window on the PC, still read only. Long alert words (for example "INCIDENTE" in Italian) now fit the tablet panel.

**New in 0.9.23:** a **tablet page**. The overlay serves a small web page on your home Wi-Fi, so a tablet or phone can show the fuel numbers in its web browser, with nothing to install on it. When the overlay starts, it shows the address to type for 20 seconds, for example `http://192.168.1.23:8765`. Right-click > "Tablette : afficher l'adresse à taper" shows it again. The first time, Windows asks to allow Python on the network: accept for "Private networks". If the Tire/Damage overlay (0.15 or later) is open too, the same page shows both overlays side by side. The page is **read only**: it has no buttons and cannot send anything to iRacing. It is on by default; right-click > "Tablette (page web) : activer / désactiver" turns it off. See `LISEZMOI_TABLETTE.txt` (in French).

![Tablet page in 0.9.24 with the Pit Exit window (demo, Italian display)](screenshots/tablet.png)

**0.9.22:** Italian display. Right-click > "Langue / Language / Lingua" > Italiano. The Stream Deck language key now cycles French > English > Italian. The right-click menu itself stays in French. Nothing else changes: keep `consommations.json` and your settings, and unzip the new version over the old folder.

![Italian display in 0.9.22](screenshots/italian.png)

**0.9.21:** the top bars now say "PapaBinZ Fuel **for iRacing**" and "PapaBinZ Pit Exit **for iRacing**" ("pour iRacing" in French). The right-click menu (in French) shows a grey line: "Outil non officiel, non affilié à iRacing" (unofficial tool, not affiliated with iRacing). Nothing else changes: keep `consommations.json` and your settings, and unzip the new version over the old folder.

![Top bar in 0.9.21: detailed, compact, demo and banner](screenshots/top_bar.png)

**0.9.20:** pit exit traffic now has its own window, "PapaBinZ Pit Exit", separate from the fuel calculator. It opens with the fuel window and you can put it on another screen. It has the exit band, the GO / RISK / CAUTION start signal, the green or orange outline, the rivals and the stop box. Each window has its own detailed, compact and banner sizes. The fuel window right-click menu has "Fenêtre Pit Exit (sortie des puits) : montrer / cacher" (Pit Exit window: show / hide).

**0.9.19:** in timed races, the end of the race now follows the leader, like iRacing does. The chequered flag falls when the leader crosses the line after the clock reaches zero, so the overlay counts your laps until that moment. It also shows "EXTRA LAP POSSIBLE" when a faster leader may give you one more lap. The demo has a simulated leader.

## Also here: PapaBinZ Tire/Damage Overlay for iRacing
This repository also has a free **tyre and damage overlay** in the [`tire-damage-overlay`](tire-damage-overlay) folder. It estimates the wear and temperature of each tyre live, and recalibrates at each pit stop. It also shows the estimated impact zone after a hit, and a red front or rear downforce loss warning about 2 seconds after the hit. Since version 0.11, damage flashes for 15 seconds at most, then stays lit until the car is repaired. See the [iRacing Tire/Damage Overlay README](tire-damage-overlay/README.md), or download it from the [latest iRacing Tire/Damage release](https://github.com/PapaBinz/papabinz-overlay-suite/releases/tag/tire-v0.21).

![Tire/Damage Overlay: impact zone and downforce loss](tire-damage-overlay/screenshots/damage.png)

## Also here: PapaBinZ Tire/Damage Overlay for Le Mans Ultimate
The [`lmu-tire-damage-overlay`](lmu-tire-damage-overlay) folder has the same tyre and damage panel for **Le Mans Ultimate**. LMU publishes tyre wear, temperatures, dents and front / rear downforce live in its official shared memory, so this version shows the real values instead of estimates. It also shows a torn-off rear wing and punctures. See the [LMU Tire/Damage Overlay README](lmu-tire-damage-overlay/README.md), or download it from the [LMU Tire/Damage release](https://github.com/PapaBinz/papabinz-overlay-suite/releases/tag/lmu-tire-v0.2). New in LMU 0.2: Italian display and voice. Tested in demo mode only so far.

## Also here: PapaBinZ Wind & Draft for iRacing
The [`wind-overlay`](wind-overlay) folder has **PapaBinZ Wind & Draft**: a top view of your car with live airflow lines that turn with your heading, the wind's head / tail and cross parts in km/h, and the draft from the car ahead (gap in seconds and metres, a wake that turns yellow, orange then red as the slipstream gets stronger, a gauge, and the real speed gain compared with your own clean-air laps). iRacing gives one wind value for the whole track, measured at the start/finish line. See the [Wind & Draft README](wind-overlay/README.md), or download it from the [latest Wind & Draft release](https://github.com/PapaBinz/papabinz-overlay-suite/releases/tag/wind-v0.3.10) (0.3.7: a word right of the car says HEAD, TAIL, SIDE L or SIDE R, changing only on straights, with a small weather cloud above it: sun, grey, or rain; the turning air lines are now optional; 0.3.6: no more dark shadow under the cars, so the slipstream beam is fully visible; 0.3.5: fixes Wind not opening when PapaBinZ Race Engineer is running; 0.3.4: track temperature top left and rain now top right; 0.3.3: small white arrows show where the wind hits the car, wind title in light blue; 0.3.1: wider slipstream beam in yellow > orange > red, no colour when there is no slipstream; 0.3: smooth, sharp drawing, light shadow and reflections, more discreet air lines). Version 0.2 was tried on track by the author (McLaren 720S GT3 EVO); 0.3 to 0.3.3 change only the drawing; the 0.3.4 rain reading is not yet verified in a rain session.

![PapaBinZ Wind & Draft (demo)](wind-overlay/screenshots/overview_en.png)

## Also here: PapaBinZ Race Engineer for iRacing
The [`race-engineer`](race-engineer) folder has **PapaBinZ Race Engineer**: a small panel that records your runs, then writes a report when you stop in your pit stall, with the result of your last setup change, the tire readings, where you lose time corner by corner, and one single change to try next. It learns only from your own laps, everything stays on your PC, and it never changes a setup by itself. See the [Race Engineer README](race-engineer/README.md), or download it from the [Race Engineer 0.2.2 release](https://github.com/PapaBinz/papabinz-overlay-suite/releases/tag/engineer-v0.2.2). Young version: calibrated on the author's real runs at Watkins Glen (McLaren 720S GT3 EVO), but the 0.2 advice is not yet confirmed on track, and other cars use the same McLaren rules for now.

![PapaBinZ Race Engineer: report after a run (demo)](race-engineer/screenshots/report_demo.png)

## Also here: PapaBinZ Spotter (formerly Radio)
The [`radio`](radio) folder has **PapaBinZ Spotter**: Mike, a voice spotter, race engineer and practice coach in English or French. You can type your own name, and strong language is off until you turn it on. Wheel setting advice is for the McLaren 720S GT3 only. See the [Spotter README](radio/README.md). The current version, with its voice files, is included in [PapaBinZ Suite 1.2](https://github.com/PapaBinz/papabinz-overlay-suite/releases/tag/suite-v1.2).

![PapaBinZ Spotter: the window and the name box](radio/screenshots/name_box.png)

## Also here: PapaBinZ Icons
The [`desktop-icons`](desktop-icons) folder has **PapaBinZ Icons**: one desktop icon that opens a small frame with all your PapaBinZ overlays, a MASTER icon that opens them together, and an ON-OFF panel. The overlays are separate downloads. Its menus are in French for now. See the [Icons README](desktop-icons/README.md), or download it from the [Icons 0.5 release](https://github.com/PapaBinz/papabinz-overlay-suite/releases/tag/icons-v0.5).

![PapaBinZ Icons: the desktop frame](desktop-icons/screenshots/frame_demo.png)

## iRacing-legal
- It only reads the public telemetry from the **official iRacing SDK** (through [pyirsdk](https://github.com/kutu/pyirsdk)). It never reads hidden memory.
- The only things it sends are the official pit commands (add X litres, uncheck fuel), the same ones RaceLab or Crew Chief use. iRacing only accepts them while you are in the car.
- It never touches the wheel, the pedals or any car control.

## Features
- Fuel on board, laps left, and time left (the race clock, or an estimate for lap races).
- Average fuel use from your last 5 clean laps. Out laps, in laps, laps under caution and laps more than 10 % slower are ignored.
- Fuel to add at the next stop, with a safety margin you choose (in laps). It shows when the car needs a full tank and two stops.
- **Automatic pit box:**
  - It fills in the amount and ticks "Begin Fueling" each lap and at pit entry.
  - It unticks the box when you already have enough fuel.
  - It never changes anything during a stop or before the green flag.
- Manual -/+ buttons, or type a number in litres or US gallons. The AUTO / MANUAL switch lets you turn the automatic pit box off.
- Practice and qualifying: the fuel amount is your own choice (default 10 L) and is kept from one session to the next.
- Pit exit traffic:
  - it shows whether you will rejoin in clear air or in traffic;
  - it shows the pit window and the rivals around you when you exit;
  - it gives a green, orange or red start signal.
- Warning when there is an incident ahead of you. All warnings are visual only, with no sounds.
- **Three layouts:** detailed, compact, and a wide banner for the top of the screen. You can resize them and stretch them in width and height.
- Per car and per track memory of fuel use.
- English, French or Italian display (right-click > "Langue / Language / Lingua").
- Demo mode, so you can try it without iRacing.
- Optional global hotkeys (F13 to F24, Shift+ and Alt+, plus Ctrl+F13 for the fuel saving arrow) to control it from a Stream Deck with the built-in "Hotkey" action.

Built and tested mostly with the McLaren 720S GT3 EVO at Spa. It works with any car and any track.

## Install (Windows)
1. Install **Python 3** from [python.org](https://www.python.org/downloads/). During setup, tick **"Add python.exe to PATH"**.
2. Download this project: green **Code** button > **Download ZIP**, then unzip it anywhere.
3. Double-click `installer.bat`. It installs `pyirsdk` and `pyyaml`.

## Use
| File | What it does |
|---|---|
| `demo.bat` | Demo: a simulated 40-minute race, sped up 8 times. Nothing is sent to iRacing. An orange "DEMO MODE" bar is shown. |
| `lancer.bat` | Starts the overlay with iRacing ("lancer" means "launch"). |
| `demarrage_auto_activer.bat` | Optional: the overlay opens hidden when Windows starts. It appears when you join an iRacing session and hides when you close iRacing. |
| `demarrage_auto_retirer.bat` | Turns that auto-start off. |

**Before your first race, let only one tool set the fuel:**
- turn off the iRacing **AutoFuel** ;
- turn off auto-refuel in RaceLab or any other fuel tool.

The overlay warns you if AutoFuel is on, or if another tool keeps changing the fuel.

### Controls
- Left-click and drag: move the overlay.
- [–] [+] or the mouse wheel: change its size.
- The corner grip at the bottom right: stretch it in width and height.
- **Margin ▼ ▲:** the safety margin, in laps.
- **Alert ▼ ▲:** how many laps left before the red alert.
- **AUTO / MANUAL:** AUTO sets the pit box. MANUAL only shows the advice.
- Right-click: layout, size, opacity, language, memory, quit. Note: the right-click menu itself is in French.

Your settings are saved in `config.json`. Fuel memory is in `consommations.json`, and a log is written to `diagnostic.txt`.

## Limits
- iRacing only lets tools change the fuel **added at the next stop**, through the pit box. The starting fuel comes from your setup in the garage.
- It needs a couple of clean laps before the estimate is reliable. Until then, it uses the saved memory for that car and track if there is one.
- Windows only for live use. The demo also runs elsewhere with Python and Tkinter.
- The code comments and file names are in French.

## Feedback
This is a hobby project. Bug reports and ideas are welcome in the **Issues** tab. If something goes wrong, please attach your `diagnostic.txt`.

## Trademarks
iRacing is a trademark of iRacing.com Motorsport Simulations, LLC. These overlays are unofficial and are not affiliated with or endorsed by iRacing. They only use the word "iRacing" to say which simulator they work with ("for iRacing"), never the logo. They are free and are not sold.

## License
MIT. See [LICENSE](LICENSE).
