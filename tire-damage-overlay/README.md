# PapaBinZ Tire/Damage Overlay for iRacing

> **Unofficial tool.** This is a free, personal, community project. It is not affiliated with, endorsed by or sponsored by iRacing.com Motorsport Simulations, LLC. iRacing is a trademark of iRacing.com Motorsport Simulations, LLC. The name is only used to say which simulator the tool works with. No iRacing logo is used.

**New in 0.21:** the right-click menu and the message windows now stay in front of all the PapaBinZ overlays. Before, every 2 seconds an overlay could cover the open menu. Also fixed: the overlay did not start with Python 3.11 or older, and the zip no longer replaces your `config.json` (it is created from `config_defaut.json` on the first start).

**0.20:** **update notice**. Once a day at most, the overlay asks GitHub for the list of published versions of the Tire/Damage overlay (a simple public request, like opening the releases page in a browser). If a newer version exists, it shows "New version 0.21 available (right-click)" for a few seconds, and right-click > "Update available" opens the download page. Nothing is downloaded or installed automatically: you decide. No personal data is sent, nothing is sent to iRacing, and without internet nothing happens. Right-click > "Check for updates" turns it off. Note: the notice works from this version on; older versions must be updated by hand one last time. You can also follow new versions on GitHub: Watch > Custom > Releases.

**0.19:** **damage colour follows the impact force**. Instead of 3 fixed colours, each hit zone on the car outline now goes smoothly from a faint pale yellow (a light touch) to yellow, orange and bright red (a heavy hit). The zone also shows an **impact index from 10 to 100**, and the text below reads for example "FRONT L HIT (light) 14 %". Two hits in the same place add up. Important: iRacing does not publish the real state of each part, so this index is the **force of the hit** (from the official acceleration data), not the real damage of the part. The downforce loss banner now shows the share of downforce lost on that axle (for example "REAR DOWNFORCE LOSS -48 %", measured from ride height) and goes from orange (about 30 %) to bright red (60 % and more). The tablet page follows the same colours.

**0.18:** **calmer alerts**. A tyre in the red, an overheating tyre, the impact zone and the downforce loss banner now flash for **10 seconds only**, then keep their colour without flashing (steady red tyre, steady red outline, steady damage colour). The tablet page does the same. If an alert goes away for more than 30 seconds and comes back, it flashes 10 seconds again. The short full-panel "DOWNFORCE LOSS" flash (3 s) and the yellow "INCIDENT AHEAD" warning are unchanged.

**0.17:** **lock position**. The overlay now stays where you placed it, even when iRacing opens on your screens and Windows moves small windows around. Every 2 seconds it checks its place: if it was moved, it goes back and stays on top. While locked, dragging with the mouse does not move it. To move it: right-click > "Lock position" (untick), drag it, then tick it again. It is on by default. This only moves the overlay's own window: nothing is sent to iRacing.

**0.16:** French display and voice. Right-click > "Language / Lingua / Langue" > Français. Tyres show as AVG / AVD / ARG / ARD (avant gauche, avant droit, arrière gauche, arrière droit). Voice alerts are spoken in French if a Windows French voice (for example Hortense, Julie, Paul or Sylvie) is installed; otherwise they stay in English. The tablet page follows the same language. The right-click menu itself stays in English. Nothing else changes: keep your calibration files and unzip the new version over the old folder. A small fix also applies to Italian: the tablet address no longer gets commas in place of dots.

**0.15:** a **tablet page**. The overlay serves a small web page on your home Wi-Fi, so a tablet or phone can show the four tyres and the damage in its web browser, with nothing to install on it. When the overlay starts, it shows the address to type for 20 seconds, for example `http://192.168.1.23:8766`. Right-click > "Tablet: show the address to type" shows it again. The first time, Windows asks to allow Python on the network: accept for "Private networks". If the Fuel overlay (0.9.23 or later) is open too, its address (port 8765) shows both overlays side by side. The page is **read only**: it has no buttons and cannot send anything to iRacing. It is on by default; right-click > "Tablet (web page): on / off" turns it off.

![Tablet page (demo, Italian display)](screenshots/tablet.png)

**0.14:** Italian display and voice. Right-click > "Language / Lingua" > Italiano. Voice alerts are spoken in Italian if a Windows Italian voice (for example Elsa or Cosimo) is installed; otherwise they stay in English. The right-click menu itself stays in English. Nothing else changes: keep your calibration files and unzip the new version over the old folder.

![Italian display in 0.14](screenshots/italian.png)

**0.13:** the top bar now says "PapaBinZ Tire/Damage **for iRacing**", and "for iRacing" in compact view (the orange bar shows demo mode). The right-click menu shows a grey line: "Unofficial tool, not affiliated with iRacing". Nothing else changes: keep your calibration files and unzip the new version over the old folder.

![Top bar in 0.13: live and demo, detailed and compact](screenshots/top_bar.png)

**0.12:** the top bar shows the full name "PapaBinZ Tire/Damage **iRacing**", so it is not mixed up with the [Le Mans Ultimate version](../lmu-tire-damage-overlay). In demo mode it shows "DEMO · PapaBinZ Tire/Damage iRacing", and in compact view "iRacing". If there is not enough room next to the name, the track temperature is hidden. Nothing else changes: keep your calibration files and unzip the new version over the old folder.

A free tyre overlay for iRacing, written in Python. It **estimates** the wear and temperature of each tyre live, lap after lap, and shows them on a top view of the car. Since version 0.10, it also shows an **estimated impact zone** after a hit, and a red **downforce loss** warning about 2 seconds after the hit. Since version 0.11, the damage flashes for 15 seconds at most, then stays lit, without flashing, until the car is repaired.

![Detailed view](screenshots/detailed.png)

![Impact zone and downforce loss (detailed and compact)](screenshots/damage.png)

## iRacing-legal
- It only reads public telemetry from the **official iRacing SDK** (through [pyirsdk](https://github.com/kutu/pyirsdk)). It never reads hidden memory.
- It sends nothing to iRacing, and it never touches the wheel, the pedals or any car control.

## Estimates, not measurements
iRacing only publishes the real tyre wear and temperature when the car is stopped in its pit stall. So the overlay works them out from legal data: G-forces, speed, braking, throttle, wheel speed and track temperature.
At each stop in your pit stall, it reads the real values published by iRacing and **recalibrates itself**. The more stops you make, the closer the estimate gets.

## Features
- **Wear for each tyre**, added up continuously (about 30 times a second) from distance, load on the tyre, lock-ups, wheelspin and temperature.
- **Laps left before red** for each tyre, from your own laps on that track.
- **Temperature** for each tyre, with three bands (outside, middle, inside).
- **Colors:** green above 70 %, yellow from 50 to 70 %, orange from 30 to 50 %, flashing red below 30 %. Optional beeps and an English voice ("Front right tyre, 48 percent").
- **Calibration per car and per track**, saved in `calibrations.json` and kept from one session to the next.
- **Incident ahead warning:** the whole panel flashes yellow when a car is stopped, very slow or off track ahead of you. No sound.
- **Damage (new in 0.10):** estimated impact zone and downforce loss warning (details below). No sound.
- **Car outline** picked from the car name: GT, prototype, single-seater or stock car. You can change it with a right-click.
- **Two layouts:** detailed and compact. You can resize them.
- **Demo mode**, so you can try it without iRacing.

Built and tested mostly with the McLaren 720S GT3 EVO at Spa. It works with any car and any track.

## Damage: impact zone and downforce loss (version 0.10)
**Please read this first.** iRacing does **not** publish where the car is damaged, or the state of the wings, for any car. Everything below is **estimated** from public telemetry.

### Impact zone on the car outline
- At the moment of a hit, the car's G-forces spike for a very short time. The overlay removes the normal cornering and braking forces, and the direction of the spike gives the side that was hit. A car pushed forward was hit at the rear; a car pushed to the right was hit on the left.
- There are 8 zones: FRONT, FRONT L, LEFT, REAR L, REAR, REAR R, RIGHT, FRONT R. The zone lights up on the outline:
  - **yellow:** light hit (a 2 to 3.5 G spike) ;
  - **orange:** medium hit (3.5 to 6 G) ;
  - **red:** heavy hit (6 G or more).
- The zone **flashes for 15 seconds**, then stays lit, without flashing, until the car is repaired. The bottom of the panel says, for example, "REAR L HIT (medium)".
- It says "HIT", not "wing broken": the overlay knows where the hit came from, not which part is damaged.
- A smaller spike also counts when iRacing adds an incident to your count at the same moment.

### Repairs: official iRacing data
- "REPAIR AVAILABLE" (orange): iRacing reports an optional repair.
- "PIT REQUIRED" (red): a mandatory repair, or the black flag with the orange circle.
- In your pit stall: "Repair 34 s · optional 22 s · fast repairs: 1".

### Front or rear downforce loss (about 2 seconds after the hit)
- **Before the race**, the overlay learns your car's normal ride height, front and rear, by speed, fuel load and acceleration. At high speed, downforce pushes the car down. This learning happens on its own while you drive normally, in practice or qualifying. It is saved for each car and track in `appui_appris.json`. The bottom right of the panel shows "Downforce: learning 40 %", then "Downforce: learned".
- **After a hit**, it waits 1 second for the suspension to settle. Then it compares the real ride height to the normal one for 0.6 seconds. If one axle has lost at least 30 % of the squash that downforce normally gives:
  - the whole panel flashes red for 3 seconds: "DOWNFORCE LOSS", then "FRONT" or "REAR" ;
  - after that, a red band stays at the bottom of the panel, and the front or the rear wing of the outline turns red. They flash for at most 15 seconds after the hit, then stay red, without flashing, until the car is repaired (version 0.11) ;
  - everything stays on until the car is repaired.
- **Speed.** You must be above 130 km/h, because at low speed downforce is too small to measure. After a hit at a hairpin or a spin, the warning comes once you are fast again, on the next straight.
- **Watching.** The overlay watches downforce for 90 seconds after a hit, and for as long as iRacing reports a repair to do.
- **Data used.** Ride height (LFrideHeight...) if the car sends it live; otherwise, shock deflection (LFshockDefl...). If the car sends neither, only the impact zone works, and the panel shows "Downforce: no ride height data".
- **Limits.** This is an estimate, and it can't tell a damaged wing from a lost one. Versions 0.10 and 0.11 have only been tested in the demo so far.

![Downforce loss: the whole panel flashes red](screenshots/downforce_flash.png)

### When it all clears
- The repairs are finished in your pit stall.
- iRacing asks for no repair in your pit stall (it was only a hit with no damage).
- You use a fast repair.
- You go back to the garage or reset the car.
- Right-click > "Clear the impact zones shown".

## Install (Windows)
1. Install **Python 3** from [python.org](https://www.python.org/downloads/). During setup, tick **"Add python.exe to PATH"**.
2. Download this project: green **Code** button > **Download ZIP**, then unzip it anywhere. The Tire/Damage overlay is in the `tire-damage-overlay` folder.
3. Double-click `installer.bat`. It installs `pyirsdk`, `pyttsx3` (voice) and `pyyaml`.

## Use
| File | What it does |
|---|---|
| `demo.bat` | Demo: a simulated race at Spa, sped up 8 times, with a pit stop every 6 laps. A hit at the rear left happens on lap 3, with a rear downforce loss. Nothing is read from iRacing. An orange "DEMO MODE" bar is shown. |
| `lancer.bat` | Starts the overlay with iRacing ("lancer" means "launch"). |
| `demarrage_auto_activer.bat` | Optional: the overlay opens hidden when Windows starts. It appears when you join an iRacing session and hides when you close iRacing. |
| `demarrage_auto_retirer.bat` | Turns that auto-start off. |

iRacing must run in **borderless window** mode so the overlay can show on top of the game.

### Controls
- Left-click and drag: move the overlay.
- [–] [+] or the mouse wheel: change its size.
- **SOUND / MUTE:** turn all sound alerts (beeps and voice) off or on.
- Right-click: compact or detailed view, size, car outline, opacity, sounds, incident warning, damage and downforce loss, clear the calibration, quit.

### Calibrate well (recommended)
1. In practice, drive at least 5 clean laps, then stop in your pit stall.
2. Leave and do it again 2 or 3 times. "Recalibrated: max gap X %" shows each time.

## Settings (`config.json`)
- `alertes`: color thresholds (`seuil_jaune` 70, `seuil_orange` 50, `seuil_rouge` 30).
- `sons`: beeps, voice and volume of each sound.
- `temperature`: cold and overheating thresholds (60 °C and 105 °C to start with).
- `incident_devant`: the incident ahead warning (5 seconds by default).
- `degats` (new in 0.10): `seuil_impact_g` (2.0), `seuil_moyen_g` (3.5), `seuil_fort_g` (6.0), `clignoter_s` (15, the maximum: how long the damage flashes; 0 = 15), `perte_appui` (true), `perte_appui_pct` (30), `vitesse_min_kmh` (130), `attente_s` (1.0), `fenetre_s` (0.6), `surveiller_apres_impact_s` (90), `plein_ecran_s` (3).

If a section is missing from your `config.json`, the default values are used.

## Limits
- All wear, temperature and damage values are estimates. They get better with each pit stop.
- Windows only for live use. The demo also runs elsewhere with Python and Tkinter.
- The code comments, file names, setting names and some lines of `diagnostic.txt` are in French.

## Feedback
This is a hobby project. Bug reports and ideas are welcome in the **Issues** tab. If something goes wrong, please attach your `diagnostic.txt`.

## License
MIT. See [LICENSE](../LICENSE).
