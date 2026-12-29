# PapaBinZ Suite 1.2

One small frame to open and close the PapaBinZ overlays for iRacing: Fuel (with Pit Exit), Tire-Damage, Wind & Draft, Race Engineer and Spotter (Mike, formerly called Radio).

![PapaBinZ Suite: the frame, with an on-track closing question (test view)](screenshots/frame.png)

**Download the complete zip from the [Suite 1.2 release](https://github.com/PapaBinz/papabinz-overlay-suite/releases/tag/suite-v1.2).** This folder has only the frame's source code and does not run by itself: everything needed is in the release zip.

## New in 1.2
- Radio is now called **Spotter**. It is still Mike.
- Mike calls each incident point (1x, 2x, 4x) as soon as iRacing counts it and, in a race with a limit, how many are left.
- Mike greets you in the language chosen on the frame (FR or EN).

## Install
1. Close any PapaBinZ overlay already running.
2. Extract the whole zip and put the `PapaBinZ-Suite` folder where it will stay.
3. Double-click `installer.bat`. It copies settings from your earlier overlays, creates a desktop icon and opens the frame.

Everything is included: nothing else to install, no Internet needed. If Windows shows a warning, choose More info, then Run anyway.

Coming from Suite 1.0 or 1.1? Do the same in a new folder: your settings, frame position and choices are carried over.

## Use
- Click a logo to open an overlay, click again to close it.
- Green ON: open. Grey OFF: closed. Orange WAITING: open, but waiting for iRacing or the track before it shows.
- On track, closing needs a second click within 3 seconds.
- "My overlays" reopens the ones you last used together for at least a minute. "Close all" closes every overlay.
- FR / EN changes the frame and Mike's voice in Spotter, right away. The other overlays keep their own language. Right-click for size, lock and other options.
- Nothing opens by itself.

## Good to know
- Earlier folders are only read. Old auto-start shortcuts are moved to `programme\demarrages_ranges`, not deleted.
- Do not run an earlier copy of an overlay alongside the Suite copy.
- Update reminder: once a day the frame reads the public GitHub releases page. An orange box appears when a newer version exists; click it to open the page. Nothing is downloaded or installed automatically. Turn it off with a right-click.
- To update one overlay, close it and copy the new version over its folder in `overlays`. Settings are kept.
- Spotter reads fuel data from Fuel: run both.
- The frame reads one value from the official iRacing SDK (whether you are on track) and sends no command to iRacing.

Free, unofficial software, not affiliated with iRacing.com Motorsport Simulations. MIT license.
