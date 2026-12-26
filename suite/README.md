# PapaBinZ Suite 1.0

One small frame to open and close the PapaBinZ overlays for iRacing: Fuel (with Pit Exit), Tire-Damage, Wind & Draft, Race Engineer and Radio.

![PapaBinZ Suite: the frame, with an on-track closing question (test view)](screenshots/frame.png)

**Download the complete zip from the [Suite 1.0 release](https://github.com/PapaBinz/papabinz-fuel-overlay/releases/tag/suite-v1.0).** This folder has only the frame's source code: the five overlays are in their own folders of this repository, and the voice files are in the release zip.

Tested in simulation; not yet confirmed on track.

## Install
1. Close any PapaBinZ overlay already running.
2. Extract the whole zip and put the `PapaBinZ-Suite` folder where it will stay.
3. Double-click `installer.bat`. It installs missing modules, copies settings from your earlier overlays, creates a desktop icon and opens the frame.

Python for Windows is required (python.org, tick "Add python.exe to PATH").

## Use
- Click a logo to open an overlay, click again to close it.
- Green ON: open. Grey OFF: closed. Orange WAITING: open, but waiting for iRacing or the track before it shows.
- On track, closing needs a second click within 3 seconds.
- "My overlays" reopens the ones you last used together for at least a minute. "Close all" closes every overlay.
- FR / EN changes the frame only. Right-click for size, lock and other options.
- Nothing opens by itself.

## Good to know
- Earlier folders are only read. Old auto-start shortcuts are moved to `programme\demarrages_ranges`, not deleted.
- Do not run an earlier copy of an overlay alongside the Suite copy.
- Update reminder: once a day the frame reads the public GitHub releases page. An orange box appears when a newer version exists; click it to open the page. Nothing is downloaded or installed automatically. Turn it off with a right-click.
- To update one overlay, close it and copy the new version over its folder in `overlays`. Settings are kept.
- Radio reads fuel data from Fuel: run both.
- The frame reads one value from the official iRacing SDK (whether you are on track) and sends no command to iRacing.

Free, unofficial software, not affiliated with iRacing.com Motorsport Simulations. MIT license.
