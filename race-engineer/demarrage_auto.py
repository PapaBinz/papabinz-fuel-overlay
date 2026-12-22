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
NOM = "PapaBinZ Race Engineer"
SCRIPT = "papabinz_ingenieur.py"


def dossier_demarrage():
    return os.path.join(os.environ["APPDATA"], "Microsoft", "Windows", "Start Menu", "Programs", "Startup")


def pythonw():
    p = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    return p if os.path.exists(p) else sys.executable


def activer():
    lnk = os.path.join(dossier_demarrage(), NOM + ".lnk")
    env = dict(os.environ, PB_LNK=lnk, PB_EXE=pythonw(),
               PB_ARGS=f'"{os.path.join(DOSSIER, SCRIPT)}" --auto', PB_DIR=DOSSIER,
               PB_DESC=NOM + " - s'ouvre avec iRacing")
    ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:PB_LNK);"
          "$s.TargetPath=$env:PB_EXE;$s.Arguments=$env:PB_ARGS;"
          "$s.WorkingDirectory=$env:PB_DIR;$s.Description=$env:PB_DESC;$s.Save()")
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps], env=env)
    if r.returncode != 0 or not os.path.exists(lnk):
        print("ERREUR : le raccourci n'a pas pu etre cree.")
        return 1
    print(f"Ouverture automatique ACTIVEE pour {NOM}.")
    print(f"Raccourci : {lnk}")
    print("Il prendra effet au prochain demarrage de Windows.")
    print("Pour l'avoir tout de suite, double-cliquez ce raccourci ou redemarrez le PC.")
    return 0


def retirer():
    lnk = os.path.join(dossier_demarrage(), NOM + ".lnk")
    if os.path.exists(lnk):
        os.remove(lnk)
        print(f"Ouverture automatique RETIREE pour {NOM}.")
    else:
        print(f"L'ouverture automatique n'etait pas activee pour {NOM}.")
    print("Si l'overlay tourne encore cache, il se fermera au prochain redemarrage")
    print("(ou : clic droit sur le panneau quand iRacing est lance, puis Quitter).")
    return 0


if __name__ == "__main__":
    if not sys.platform.startswith("win"):
        sys.exit("Ce script est fait pour Windows.")
    sys.exit(retirer() if "retirer" in sys.argv[1:] else activer())
