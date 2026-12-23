# PapaBinZ Race Engineer — for iRacing (v0.2.2)

Free, unofficial tool, not affiliated with or endorsed by iRacing.com Motorsport Simulations, LLC. iRacing is a trademark of iRacing.com Motorsport Simulations, LLC.

(Version française complète : [LISEZMOI.md](LISEZMOI.md))

A small panel that records your runs, then writes a report when you stop in your pit stall: what happened, whether your last setup change helped, and **one single change** to try next.

![Report after a run (demo)](screenshots/report_demo.png)

![Tire readings in the pits (demo)](screenshots/tires_demo.png)

![Small panel while driving (demo)](screenshots/panel_demo.png)

> **Young version.** The measurements were calibrated on the author's own real runs at Watkins Glen (McLaren 720S GT3 EVO). The advice in 0.2 is not yet confirmed on track, so keep a copy of your setup. The rules are written for that McLaren; for now, other cars use exactly the same rules, not adapted to them, so take that advice with care.

**New in 0.2.2:** the right-click menu stays in front of all the PapaBinZ overlays.

**New in 0.2.1:** the window position can be locked (right-click menu, locked by default), and the panel tells you when a new version is on GitHub. The advice rules did not change.

## What it does
- **Records each run** from the official SDK: speed, steering, pedals, ABS, wheel dials, fuel, plus the garage setup before and after each pit stop.
- **Report about 12 seconds after you stop in your pit stall**, with three tabs:
  - `ENGINEER`: laps, clean laps, best and median lap, result of the last change, next change with its confidence (High, Medium, Low) and the reason.
  - `TIRES`: cold and hot pressures, temperatures and remaining tread, as measured by iRacing in the pits.
  - `DRIVING`: where you lose time, corner by corner, compared with your own best pass of each corner in that run.
- **One change at a time.** On the next run it compares the median of your clean laps: 0.10 s faster = helped, 0.10 s slower = worse (it suggests going back), in between = to confirm, or keep it if the car is better balanced.
- **Fixed setups:** it only suggests the dials you are allowed to use (TC, ABS, brake bias).
- **Learns only from you.** The first iRacing account it sees becomes the owner. Another driver on the same PC still gets a report, but nothing is learned.

You need at least 3 clean laps in a run for a useful report. Out laps, in laps, incidents, off-tracks, yellow flags and laps more than 3 % slower do not count.

## Install
1. Install Python 3 from python.org (tick "Add python.exe to PATH").
2. Unzip the folder where you want, then double-click `installer.bat` (installs `pyirsdk` and `pyyaml`).
3. `demo.bat` shows a fake session at Spa, without iRacing. `lancer.bat` runs it with iRacing.
4. Optional: `demarrage_auto_activer.bat` starts it with Windows (it only appears while iRacing is running). `demarrage_auto_retirer.bat` removes it.

**Updating from 0.1.x or 0.2:** close it, then unzip over the old folder. Your settings, memory and recordings are not in the zip, so they are not replaced. If you edited the files in `regles`, keep a copy first.

**With PapaBinZ Wind & Draft:** use version 0.3.5 or later. Older versions will not open while Race Engineer is running.

## Use
- The position is locked by default: right-click, untick "Lock position", drag it, then tick it again. Mouse wheel or [–] [+] changes the size (on the report, the wheel scrolls).
- `Report` opens the last report, `File` opens it as text, `Hide` goes back to the small panel.
- Right-click for the menu. "Explanations language" switches the explanations between English and French; titles stay in English.
- "Learn from my old recordings" fills the memory from runs you already recorded.
- The rules are plain text files in `regles`. You can edit them with Notepad.

## Limits (please read)
- It is a set of simple rules applied to real measurements, not a real engineer. It helps with clear problems (rear sliding, too much ABS, a tire too hot on the inside), much less with fine details.
- The McLaren 720S GT3 EVO does not give individual wheel speeds in the SDK, so wheel lock and wheelspin are deduced from countersteer, ABS and car rotation.
- Fuel, tire wear and track evolution also change lap times, so comparing two runs is never perfect.
- Windows only for live use. Code comments and file names are in French.

## Legal and privacy
- Read-only: it uses only the official iRacing SDK (via [pyirsdk](https://github.com/kutu/pyirsdk)). It never sends anything to iRacing, never changes a setup by itself, never touches the wheel or pedals, and never reads hidden memory. You make every change yourself.
- Your data stays on your PC. No account. The only internet access is one public request per day to GitHub to read the list of versions; nothing is downloaded or installed by itself, and you can turn it off in the right-click menu.
- The recordings contain your iRacing name and customer number. "Prepare files to send (zip)" only creates a file on your PC; look inside before attaching it to a public GitHub issue.

## License
MIT. See [LICENSE](https://github.com/PapaBinz/papabinz-fuel-overlay/blob/main/LICENSE).
