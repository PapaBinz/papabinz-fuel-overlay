# PapaBinZ Fuel Overlay for iRacing

A small, free fuel overlay for iRacing, written in Python. It measures your fuel use lap after lap, works out how many litres you need at the next stop to finish the race, and **writes that amount into the iRacing pit box for you**. You don't have to touch the fuel box during the race.

![Detailed view](screenshots/detailed.png)

![Banner view](screenshots/banner.png)

**New in 0.9.18:** the top bar shows the full name "PapaBinZ Fuel **iRacing**", like the iRacing Tire/Damage Overlay 0.12, so it is not mixed up with the Le Mans Ultimate overlays. In demo mode it shows "DEMO · PapaBinZ Fuel iRacing", and in compact view "iRacing". Nothing else changes: keep `consommations.json` and your settings, and unzip the new version over the old folder.

![Top bar in 0.9.18: detailed, compact and banner (demo)](screenshots/top_bar.png)

## Also here: PapaBinZ Tire/Damage Overlay for iRacing
This repository also has a free **tyre and damage overlay** in the [`tire-damage-overlay`](tire-damage-overlay) folder. It estimates the wear and temperature of each tyre live, and recalibrates at each pit stop. It also shows the estimated impact zone after a hit, and a red front or rear downforce loss warning about 2 seconds after the hit. Since version 0.11, damage flashes for 15 seconds at most, then stays lit until the car is repaired. See the [iRacing Tire/Damage Overlay README](tire-damage-overlay/README.md), or download it from the [latest iRacing Tire/Damage release](https://github.com/PapaBinz/papabinz-fuel-overlay/releases/tag/tire-v0.12).

![Tire/Damage Overlay: impact zone and downforce loss](tire-damage-overlay/screenshots/damage.png)

## Also here: PapaBinZ Tire/Damage Overlay for Le Mans Ultimate
The [`lmu-tire-damage-overlay`](lmu-tire-damage-overlay) folder has the same tyre and damage panel for **Le Mans Ultimate**. LMU publishes tyre wear, temperatures, dents and front / rear downforce live in its official shared memory, so this version shows the real values instead of estimates. It also shows a torn-off rear wing and punctures. See the [LMU Tire/Damage Overlay README](lmu-tire-damage-overlay/README.md), or download it from the [LMU Tire/Damage release](https://github.com/PapaBinz/papabinz-fuel-overlay/releases/tag/lmu-tire-v0.1). Tested in demo mode only so far.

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
- English or French display (right-click > "Langue / Language").
- Demo mode, so you can try it without iRacing.
- Optional global hotkeys (F13 to F24, Shift+ and Alt+) to control it from a Stream Deck with the built-in "Hotkey" action.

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

## License
MIT. See [LICENSE](LICENSE).
