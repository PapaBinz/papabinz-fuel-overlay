# PapaBinZ Icons for the PapaBinZ iRacing overlays (v0.5)

One desktop icon that opens a small frame with all your PapaBinZ overlays. Free, unofficial tool, not affiliated with or endorsed by iRacing.com Motorsport Simulations, LLC. iRacing is a trademark of iRacing.com Motorsport Simulations, LLC.

![The frame: MASTER, ON-OFF and one icon per overlay](screenshots/frame_demo.png)

- **Double-click an icon** to open that overlay. **MASTER** opens all of them.
- **ON-OFF** opens a panel that shows what is running, with open and close buttons.
- **Right-click** the frame to close an overlay, change the size of the frame or lock its position.
- It opens the newest copy of each overlay found on your PC. It does not download or install anything.
- Overlays opened with the icons close by themselves about 30 seconds after you quit iRacing completely. You can turn this off in the ON-OFF panel.

The menus and messages of this tool are **in French** for now.

## Install
1. You need Windows, Python 3 (tick "Add python.exe to PATH") and at least one PapaBinZ overlay already unzipped. **The overlays are not included**: get them from the [releases page](https://github.com/PapaBinz/papabinz-fuel-overlay/releases).
2. Unzip this folder somewhere it can stay, for example in Documents.
3. Double-click **one** of these files:
   - `installer_cadre.bat`: one PapaBinZ icon that opens the frame (recommended);
   - `creer_icones_bureau.bat`: one desktop icon per overlay.

**Good to know:** the installation stops the PapaBinZ overlays from opening by themselves with Windows. Their startup shortcuts are moved to `demarrages_ranges`, not deleted. If you move the folder, run the installation again.

The Radio icon is for PapaBinZ Radio, a [separate download](https://github.com/PapaBinz/papabinz-fuel-overlay/releases/tag/radio-v0.8.4). The Le Mans Ultimate overlay is not part of the frame.

## Legal and privacy
It exchanges nothing with iRacing. It only checks whether the iRacing program is open, like Task Manager does, and it does not modify the overlays. No internet access is needed.

French instructions: [LISEZMOI.txt](LISEZMOI.txt)
