# -*- coding: utf-8 -*-
"""
Cree le raccourci "PapaBinZ Radio" (avec l'icone) sur le Bureau.
Ce script ne supprime rien et ne touche pas a iRacing.
"""
import os
import subprocess
import sys

DOSSIER = os.path.dirname(os.path.abspath(__file__))
NOM = "PapaBinZ Radio"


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
               PB_ARGS=f'"{os.path.join(DOSSIER, "papabinz_radio.py")}"', PB_DIR=DOSSIER,
               PB_ICO=os.path.join(DOSSIER, "icone_radio.ico"), PB_DESC=NOM + " - ingenieur vocal pour iRacing")
    ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:PB_LNK);"
          "$s.TargetPath=$env:PB_EXE;$s.Arguments=$env:PB_ARGS;$s.WorkingDirectory=$env:PB_DIR;"
          "$s.IconLocation=$env:PB_ICO;$s.Description=$env:PB_DESC;$s.Save()")
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps], env=env)
    if r.returncode != 0 or not os.path.exists(lnk):
        print("ERREUR : le raccourci n'a pas pu etre cree.")
        return 1
    print("L'icone PapaBinZ Radio est sur votre Bureau :")
    print("  " + lnk)
    print("Double-cliquez dessus : la voix dit \"Radio check\" et la petite fenetre apparait.")
    print("Gardez ce dossier a la meme place, sinon refaites creer_icone_bureau.bat.")
    return 0


if __name__ == "__main__":
    if not sys.platform.startswith("win"):
        sys.exit("Ce programme est pour Windows.")
    sys.exit(main())
