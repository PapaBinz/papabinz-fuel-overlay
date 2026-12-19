# -*- coding: utf-8 -*-
"""
Cree le raccourci "PapaBinZ Wind & Draft" (avec l'icone) sur le Bureau.
Ensuite : clic droit sur le raccourci > Epingler a la barre des taches.
Ce script ne supprime rien et ne touche pas a iRacing.
"""
import os
import subprocess
import sys

DOSSIER = os.path.dirname(os.path.abspath(__file__))
NOM = "PapaBinZ Wind & Draft"


def pythonw():
    p = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    return p if os.path.exists(p) else sys.executable


def main():
    ps_bureau = "[Environment]::GetFolderPath('Desktop')"
    bureau = subprocess.run(["powershell", "-NoProfile", "-Command", ps_bureau],
                            capture_output=True, text=True).stdout.strip() \
        or os.path.join(os.environ["USERPROFILE"], "Desktop")
    lnk = os.path.join(bureau, NOM + ".lnk")
    env = dict(os.environ, PB_LNK=lnk, PB_EXE=pythonw(),
               PB_ARGS=f'"{os.path.join(DOSSIER, "papabinz_vent.py")}"', PB_DIR=DOSSIER,
               PB_ICO=os.path.join(DOSSIER, "icone_vent.ico"), PB_DESC=NOM + " - for iRacing")
    ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:PB_LNK);"
          "$s.TargetPath=$env:PB_EXE;$s.Arguments=$env:PB_ARGS;$s.WorkingDirectory=$env:PB_DIR;"
          "$s.IconLocation=$env:PB_ICO;$s.Description=$env:PB_DESC;$s.Save()")
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps], env=env)
    if r.returncode != 0 or not os.path.exists(lnk):
        print("ERREUR / ERROR : le raccourci n'a pas pu etre cree.")
        return 1
    print("Raccourci cree sur le Bureau / Shortcut created on the Desktop :")
    print("  " + lnk)
    print()
    print("Pour l'epingler : clic droit sur le raccourci > Epingler a la barre des taches")
    print("(Windows 11 : clic droit > Afficher d'autres options > Epingler a la barre des taches).")
    print("To pin it: right-click the shortcut > Pin to taskbar.")
    return 0


if __name__ == "__main__":
    if not sys.platform.startswith("win"):
        sys.exit("This script is for Windows.")
    sys.exit(main())
