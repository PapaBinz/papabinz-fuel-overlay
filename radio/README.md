# PapaBinZ Radio (Mike) for iRacing: v0.8.4

A voice spotter, race engineer and practice coach for iRacing. Mike speaks **English or French**. Free, unofficial tool, not affiliated with or endorsed by iRacing.com Motorsport Simulations, LLC. iRacing is a trademark of iRacing.com Motorsport Simulations, LLC.

![Radio window and the name box](screenshots/name_box.png)

## What Mike says
- **Spotter:** car left, car right, three wide, still there, clear.
- **Race:** flags, penalties, position, gaps, lap times, incidents ahead, last laps.
- **Pits:** limiter reminders, countdown to your box, pit open or closed.
- **Fuel:** "Box next lap", then "Box this lap for fuel", only when you need fuel to finish.
- **Coach (practice only):** compares your recent laps with your own best pass through each corner.
- **Wheel settings (McLaren 720S GT3 only):** brake bias and TC suggestions. You turn the dials yourself.

## Your name
Right-click the window, choose **Votre nom / Your name**, type your name and save. More than 200 common first names are recorded in Mike's voice. For any other name, a Windows voice says the name, then Mike continues, so the voice changes for that word. Leave the box empty and Mike says no name.

## Strong language
The **CRU** button turns strong language on or off. It is **off** when you first start. The spotter, coach and settings advice never swear.

## Install
1. You need Windows and Python 3 (tick "Add python.exe to PATH").
2. Download the zip from the [Radio 0.8.4 release](https://github.com/PapaBinz/papabinz-fuel-overlay/releases/tag/radio-v0.8.4) and unzip it in its own folder. **The code here does not include the voice files**; they are only in the release zip.
3. Double-click `installer.bat` once, then `demo.bat` to hear a short invented race without iRacing.
4. Start Radio with `lancer.bat`, or create a desktop icon with `creer_icone_bureau.bat`.

## Good to know
- Fuel and pit advice need [PapaBinZ Fuel](https://github.com/PapaBinz/papabinz-fuel-overlay) running.
- The menus are mostly in French for now.
- The coach, the early fuel calls and the name box are new and have been tested in simulation, not on track yet. Names spoken by a Windows voice have not been tested on a real Windows PC yet; if one does not work, please open an [issue](https://github.com/PapaBinz/papabinz-fuel-overlay/issues).
- Run only one spotter at a time. If you use CrewChief, keep it installed until you trust Mike.
- A spotter can be wrong. Always look.

## Legal and privacy
Radio only reads the official iRacing SDK and the numbers shown by your PapaBinZ overlays on the same PC. It sends no command to iRacing, does not use the microphone and sends nothing over the Internet. Mike is an AI-generated voice; no CrewChief recording is used.

French instructions: [LISEZMOI.txt](LISEZMOI.txt)
