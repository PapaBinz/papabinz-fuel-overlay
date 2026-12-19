# -*- coding: utf-8 -*-
"""
Active ou retire l'ouverture automatique de l'overlay avec iRacing.
  py demarrage_auto.py activer   -> raccourci dans le dossier Demarrage de Windows
  py demarrage_auto.py retirer   -> supprime ce raccourci
Le raccourci lance l'overlay sans fenetre noire (pythonw) avec l'option --auto :
il reste cache jusqu'au lancement du simulateur iRacing.
"""
import os
import subprocess
import sys

DOSSIER = os.path.dirname(os.path.abspath(__file__))
NOM = "PapaBinZ Wind & Draft"
ANCIENS_NOMS = ["PapaBinZ Wind Overlay"]          # nom avant la v0.1 publiee
SCRIPT = "papabinz_vent.py"
ICONE = os.path.join(DOSSIER, "icone_vent.ico")


def dossier_demarrage():
    return os.path.join(os.environ["APPDATA"], "Microsoft", "Windows", "Start Menu", "Programs", "Startup")


def pythonw():
    p = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    return p if os.path.exists(p) else sys.executable


def activer():
    lnk = os.path.join(dossier_demarrage(), NOM + ".lnk")
    env = dict(os.environ, PB_LNK=lnk, PB_EXE=pythonw(),
               PB_ARGS=f'"{os.path.join(DOSSIER, SCRIPT)}" --auto', PB_DIR=DOSSIER,
               PB_DESC=NOM + " - opens with iRacing", PB_ICO=ICONE)
    ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:PB_LNK);"
          "$s.TargetPath=$env:PB_EXE;$s.Arguments=$env:PB_ARGS;"
          "$s.WorkingDirectory=$env:PB_DIR;$s.Description=$env:PB_DESC;"
          "if($env:PB_ICO){$s.IconLocation=$env:PB_ICO};$s.Save()")
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps], env=env)
    if r.returncode != 0 or not os.path.exists(lnk):
        print("ERROR: the shortcut could not be created.")
        return 1
    print(f"Auto-start turned ON for {NOM}.")
    print(f"Shortcut: {lnk}")
    print("It takes effect the next time Windows starts.")
    print("To start it now, double-click that shortcut or restart the PC.")
    return 0


def retirer():
    # retire seulement les raccourcis de demarrage crees par cet overlay (nom actuel et ancien nom)
    trouve = False
    for nom in [NOM] + ANCIENS_NOMS:
        lnk = os.path.join(dossier_demarrage(), nom + ".lnk")
        if os.path.exists(lnk):
            os.remove(lnk)
            trouve = True
    if trouve:
        print(f"Auto-start turned OFF for {NOM}.")
    else:
        print(f"Auto-start was not on for {NOM}.")
    print("If the overlay is still running hidden, it will close at the next restart")
    print("(or right-click the panel while iRacing is running, then Quit).")
    return 0


if __name__ == "__main__":
    if not sys.platform.startswith("win"):
        sys.exit("This script is for Windows.")
    sys.exit(retirer() if "retirer" in sys.argv[1:] else activer())
