# -*- coding: utf-8 -*-
"""Place les icones PapaBinZ sur le Bureau. Ne supprime rien et ne touche ni aux overlays ni a iRacing."""
import os
import subprocess
import sys

import commun

MASTER, ONOFF, CADRE = "PapaBinZ MASTER", "PapaBinZ ON-OFF", "PapaBinZ"


def powershell(code, env=None):
    return subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", code],
                          env=dict(os.environ, **(env or {})), capture_output=True, text=True,
                          encoding="utf-8", errors="replace",
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def bureau_windows():
    b = powershell("[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
                   "[Environment]::GetFolderPath('Desktop')").stdout.strip()
    return b if os.path.isdir(b) else os.path.join(os.environ["USERPROFILE"], "Desktop")


def raccourci(lnk, nom, script, option, ico):
    """Cree un raccourci Windows. Rend "" si tout va bien, sinon l'erreur."""
    r = powershell("$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:PB_LNK);"
                   "$s.TargetPath=$env:PB_EXE;$s.Arguments=$env:PB_ARGS;$s.WorkingDirectory=$env:PB_DIR;"
                   "$s.IconLocation=$env:PB_ICO;$s.Description=$env:PB_NOM;$s.Save()",
                   {"PB_LNK": lnk, "PB_EXE": commun.pythonw(), "PB_NOM": nom, "PB_DIR": commun.DOSSIER,
                    "PB_ARGS": f'"{os.path.join(commun.DOSSIER, script)}"' + (" " + option if option else ""),
                    "PB_ICO": os.path.join(commun.DOSSIER, "icones", ico + ".ico")})
    return "" if os.path.exists(lnk) else (r.stderr or "raccourci absent").strip()[:300]


def main(cadre=False):
    bureau = bureau_windows()
    print("Je cherche vos overlays sur ce PC (moins d'une minute)...\n")
    choix = commun.actualiser(commun.chercher())
    separees = [(MASTER, "panneau.py", "tout", "master"), (ONOFF, "panneau.py", "", "onoff")]
    separees += [(o[1], "ouvrir.py", o[0], o[4]) for o in commun.OVERLAYS if o[0] in choix]
    rates = 0
    for nom, script, option, ico in ([(CADRE, "cadre.py", "", "cadre")] if cadre else separees):
        lnk = os.path.join(bureau, nom + ".lnk")
        if os.path.exists(lnk):
            commun.ranger(lnk, "anciens_raccourcis")
        erreur = raccourci(lnk, nom, script, option, ico)
        rates += bool(erreur)
        print(("  [ERREUR] " if erreur else "  [OK]     ") + nom)
        if erreur:
            print("           " + erreur)
    if cadre and not rates:                    # les icones separees sont maintenant dans le cadre
        for nom in [MASTER, ONOFF] + [o[1] for o in commun.OVERLAYS]:
            lnk = os.path.join(bureau, nom + ".lnk")
            if os.path.exists(lnk):
                try:
                    commun.ranger(lnk, "anciens_raccourcis")
                    print(f"  [RANGE]  {nom} : icone retiree du Bureau, gardee dans anciens_raccourcis")
                except OSError as e:
                    print(f"  [LAISSE] {nom} : {e}")
    print()
    for o in commun.OVERLAYS:
        if o[0] in choix:
            print(f"  {o[1]} {choix[o[0]]['version'] or '?'} : {choix[o[0]]['dossier']}")
        elif o[0] != "lmu":
            print(f"  [ABSENT] {o[1]} : pas trouve. Decompressez son zip, puis recommencez.")
    try:
        autos = commun.arreter_automatiques()
        print("\nOuverture automatique des overlays avec Windows : " +
              ("arretee pour " + ", ".join(autos) + ".\n  Raccourcis ranges dans demarrages_ranges, rien n'est supprime."
               if autos else "aucune, c'est vous qui ouvrez."))
    except OSError as e:
        rates += 1
        print(f"\n  [ERREUR] Ouverture automatique non arretee : {e}")
    print("\nDouble-cliquez sur l'icone PapaBinZ du Bureau pour ouvrir le cadre." if cadre else
          "\nPapaBinZ MASTER ouvre tout. PapaBinZ ON-OFF montre ce qui est ouvert.")
    print("Laissez ce dossier a la meme place :\n  " + commun.DOSSIER)
    return 1 if rates else 0


if __name__ == "__main__":
    if not commun.WINDOWS:
        sys.exit("Ce programme est pour Windows.")
    sys.exit(main("cadre" in sys.argv[1:]))
