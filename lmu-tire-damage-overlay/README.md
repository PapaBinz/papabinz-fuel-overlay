# PapaBinZ Tire/Damage Overlay for Le Mans Ultimate (LMU 0.2)

**New in LMU 0.2:** Italian display and voice. Right-click > "Language / Lingua" > Italiano. Voice alerts are spoken in Italian if a Windows Italian voice (for example Elsa or Cosimo) is installed; otherwise they stay in English. The right-click menu itself stays in English. Nothing else changes: unzip the new version over the old folder.

![Italian display in LMU 0.2 (demo)](screenshots/italian.png)

The same panel as the [iRacing Tire/Damage Overlay 0.11](../tire-damage-overlay) (top view of the car, tyres drawn as gauges, impact zones, downforce loss, INCIDENT AHEAD warning), rebuilt for **Le Mans Ultimate**.

Versions LMU 0.1 and 0.2 have only been tested in demo mode so far.

![Demo: incident ahead, rear-left hit, rear downforce loss, fresh tyres after the stop](screenshots/demo.png)

## The big difference from iRacing: everything is live
iRacing only shows tyre wear and temperature when the car is stopped in its pit stall, so the iRacing overlay has to **estimate** them and recalibrate at each stop.
LMU publishes these values **all the time** in its official shared memory. So the LMU overlay does not estimate the tyres: it **shows the real values**.

| Data | iRacing version | LMU version |
|---|---|---|
| Wear of each tyre | estimated, recalibrated in the pits | **read live** |
| Temperature (outside, middle, inside) | estimated | **read live** (inner tyre layer, smoothed over 3 s) |
| Impact zones | worked out from the hit | **read live** (LMU publishes dents for 8 zones) |
| Front / rear downforce loss | worked out from ride height | **measured**: LMU publishes front and rear downforce in newtons |
| Rear wing torn off | no | **yes** (LMU reports it) |
| Puncture / detached wheel | no | **yes** ("PUNCTURE REAR L", for example) |
| "~ N laps before red" | from your laps | from your last 5 clean laps, saved per car and track |

What is still learned:
- **the normal downforce** of your car at each speed, to know how much you lost after a hit. It is learned during the first clean laps ("Downforce: learning 88 %", then "Downforce: learned");
- **the wear rate per lap**, for the laps left. It is saved in `calibrations.json` for each car and track.

## Legal
- The overlay only reads the **"LMU_Data"** shared memory built into the game by Studio 397 since version 1.2. It is the same source TinyPedal and other well-known tools use.
- It never creates that memory, never reads any program's memory, and writes nothing to the game.
- It never touches the wheel, the pedals or your account.
- It does not use the LMU local REST API (pit menu): nothing is sent to the game.

## Install (once)
1. Install Python 3.12 from https://www.python.org/downloads/ and **tick "Add python.exe to PATH"**.
2. Double-click `installer.bat` (it only installs the voice module; no iRacing module is needed).
3. In LMU: **Settings > Gameplay > Enable Plugins = ON**, then restart LMU. Without it, the shared memory does not exist and the overlay shows "Waiting for LMU...".
4. In LMU: use **Borderless** (or windowed) display, so the overlay stays on top of the game.

This folder is separate from the iRacing version: its own calibration files, its own screen position. Both can be installed side by side.

## Demo or LMU: how to tell
- **Orange "DEMO MODE · not LMU" bar**: the demo (`demo.bat`), with a rear-left hit on lap 3.
- **Green "LMU" dot**: the overlay is really reading LMU (`lancer.bat`).
- **Red "LMU not connected" dot**, with the reason in the middle:
  - "LMU is not running";
  - "LMU is running: turn on Enable Plugins": the shared memory is missing;
  - "LMU: not in the car": you are in the menus.

## Use
- `demo.bat`: simulation without LMU, 8 times faster.
- `lancer.bat`: the real overlay, before or during your LMU session.
- Mouse: hold the left button to move; mouse wheel or the **–** and **+** buttons for size; **SOUND / MUTE** button; right-click for the menu (compact or detailed, size, outline, transparency, sounds, INCIDENT AHEAD warning, damage, clear, quit).
- The car outline is picked from the car name: GT (LMGT3, GTE) or prototype (Hypercar, LMP2, LMP3).

## Auto-start with LMU (optional)
`demarrage_auto_activer.bat` puts a "PapaBinZ Tire-Damage Overlay LMU" shortcut in the Windows Startup folder. The overlay then starts hidden and **appears** when you are in the car in LMU. `demarrage_auto_retirer.bat` removes it. It does not touch the iRacing version's shortcut.

## Reading the panel
- **Tyre gauge**: empties from top to bottom as the tyre wears. Green above 70 %, yellow 50 to 70 %, orange 30 to 50 %, flashing red below 30 %.
- **Big percentage**: the real remaining tread published by LMU.
- **Temperature and three bands**, read live. Starting thresholds are 60 °C (cold) and 105 °C (overheating), as for iRacing. LMU tyres may have a different ideal range: adjust `seuil_froid` and `seuil_surchauffe` in the `temperature` section of `config.json` if needed.

## Damage
- **Impact zone**: as soon as LMU reports a dent, the zone lights up on the outline (orange = medium, red = heavy). It flashes for 15 seconds at most, then stays lit.
- **Downforce loss**: a few seconds after a hit, the overlay compares measured downforce with normal downforce at the same speed. A big loss shows "REAR DOWNFORCE LOSS" (or FRONT) on the whole panel, then as a red band.
- **Rear wing torn off**: rear downforce loss shown at 100 %.
- **Puncture**: "PUNCTURE REAR L" in red.
- **After repairs** in the pits, when LMU has reported no damage for 3 seconds, everything clears.

## LMU settings (config.json)
| Key | Default | Meaning |
|---|---|---|
| `lmu > inverser_lateral` | `false` | set `true` if cornering forces look reversed (lock-up / wheelspin) |
| `lmu > inverser_longitudinal` | `false` | same for braking and throttle |
| `temperature > lissage_direct_s` | `3` | smoothing of the live temperatures, in seconds |

## Credits
Reading the shared memory uses **pyLMUSharedMemory** by TinyPedal (https://github.com/TinyPedal/pyLMUSharedMemory), MIT licence. The licence is in `pyLMUSharedMemory/License.txt`.
