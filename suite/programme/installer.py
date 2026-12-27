# -*- coding: utf-8 -*-
"""PapaBinZ Suite - installation : modules, reglages deja appris, icone du Bureau. Ne supprime rien."""
import importlib
import os
import shutil
import socket
import subprocess
import sys
import time

import commun
from textes import langue, t

L = langue()
MODULES = ["tkinter", "irsdk", "yaml", "PIL.ImageTk", "pyttsx3", "comtypes", "pythoncom"]
NOM = "PapaBinZ Suite"
# ce que chaque overlay a appris ou enregistre chez l'utilisateur ; jamais ses programmes
DONNEES = {
    "fuel": ["config.json", "consommations.json", "journal_carburant.csv", "puits.json"],
    "tire": ["config.json", "calibrations.json", "journal_calibration.csv", "journal_temperature.csv",
             "appui_appris.json"],
    "wind": ["config.json"],
    "engineer": ["config.json", "derniers_reglages.json", "memoire_pilote.json", "dernier_compte_rendu.txt",
                 "enregistrements"],
    "radio": ["config.json", "temps_pneus.json", "reperes_puits.json", "prenoms"],
}


def powershell(code, env=None):
    return subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", code],
                          env=dict(os.environ, **(env or {})), capture_output=True, text=True,
                          encoding="utf-8", errors="replace",
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def bureau_windows():
    b = powershell("[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
                   "[Environment]::GetFolderPath('Desktop')").stdout.strip()
    return b if os.path.isdir(b) else os.path.join(os.environ["USERPROFILE"], "Desktop")


def icone():
    """Rend "" si l'icone est sur le Bureau, sinon l'erreur."""
    lnk = os.path.join(bureau_windows(), NOM + ".lnk")
    r = powershell("$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:PB_LNK);"
                   "$s.TargetPath=$env:PB_EXE;$s.Arguments=$env:PB_ARGS;$s.WorkingDirectory=$env:PB_DIR;"
                   "$s.IconLocation=$env:PB_ICO;$s.Description=$env:PB_NOM;$s.Save()",
                   {"PB_LNK": lnk, "PB_EXE": commun.pythonw(), "PB_NOM": NOM, "PB_DIR": commun.DOSSIER,
                    "PB_ARGS": f'{" ".join(commun.OPTIONS)} "{os.path.join(commun.DOSSIER, "cadre.py")}"',
                    "PB_ICO": os.path.join(commun.DOSSIER, "icones", "cadre.ico")})
    return "" if r.returncode == 0 and os.path.exists(lnk) else (r.stderr.strip() or f"PowerShell ({r.returncode})")[:300]


def modules():
    """Tout est inclus : on verifie seulement que le zip a ete decompresse au complet."""
    rates = [o[4] for o in commun.OVERLAYS if not commun.existe(o[0])]
    for m in MODULES:
        try:
            importlib.import_module(m)
        except Exception as e:
            rates.append(f"{m} ({e})")
    return (t("i_echec", L, ", ".join(rates)), False) if rates else (t("i_presents", L), True)


def attendre_fermeture():
    """Tant qu'un overlay ou le cadre est ouvert, ses derniers reglages ne sont pas encore enregistres."""
    while True:
        noms = [commun.PAR_CLE[c][1] for c, e in commun.etats().items() if e[0] != "off"]
        s = socket.socket()
        s.settimeout(1)
        if s.connect_ex(("127.0.0.1", 47841)) == 0:
            noms.append(t("i_cadre", L))
        s.close()
        if not noms:
            return
        print(t("i_fermez", L, ", ".join(noms)))
        try:
            input("   " + t("i_entree", L))
        except EOFError:
            return
        print()


def reprendre_cadre(ou=None):
    """Position, langue et « Mes overlays » d'une Suite precedente. Elle n'est que lue."""
    if os.path.exists(os.path.join(commun.DOSSIER, "cadre.json")):
        return True
    mieux, debut = (0, ""), time.time()
    for racine, prof in ou or commun.racines():
        base = racine.rstrip("\\/").count(os.sep)
        for d, sous, _f in os.walk(racine):
            if time.time() - debut > 40:
                break
            c = os.path.join(d, "programme", "cadre.json")
            if "programme" in sous and "overlays" in sous and os.path.isfile(c):
                mieux = max(mieux, (os.path.getmtime(c), os.path.join(d, "programme")))
                sous[:] = []
            if d.count(os.sep) - base >= prof:
                sous[:] = []
            sous[:] = [s for s in sous if s.lower() not in commun.IGNORER and not s.startswith(".")]
    if mieux[1]:
        for n in ("cadre.json", "options.json"):
            a, b = os.path.join(mieux[1], n), os.path.join(commun.DOSSIER, n)
            if os.path.isfile(a) and not os.path.exists(b):
                shutil.copy2(a, b)
        print("   [OK] " + t("i_repris", L, mieux[1]))
    return True


def usage(dossier, cle):
    """Derniere fois que cette copie a servi (0 = jamais)."""
    dates = [0]
    for n in DONNEES[cle]:
        try:
            dates.append(os.path.getmtime(os.path.join(dossier, n)))
        except OSError:
            pass
    return max(dates)


def anciennes(ou=None, duree_max=40):
    """{cle: dossier} de la copie utilisee en dernier, hors de cette Suite."""
    scripts, res, debut = {o[2]: o[0] for o in commun.OVERLAYS}, {}, time.time()
    ici = os.path.normcase(commun.SUITE)
    for racine, prof in ou or commun.racines():
        base = racine.rstrip("\\/").count(os.sep)
        for d, sous, fichiers in os.walk(racine):
            if time.time() - debut > duree_max:
                break
            if os.path.normcase(d) == ici:
                sous[:] = []
                continue
            if d.count(os.sep) - base >= prof:
                sous[:] = []
            sous[:] = [s for s in sous if s.lower() not in commun.IGNORER and not s.startswith(".")]
            for f in fichiers:
                c = scripts.get(f.lower())
                if c:
                    u = usage(d, c)
                    if u and u > res.get(c, (0, ""))[0]:
                        res[c] = (u, d)
    return {c: d for c, (_u, d) in res.items()}


def copier(cle, ancien):
    """Copie les reglages dans la Suite, a cote. L'ancien dossier n'est que lu."""
    n, but = 0, commun.dossier_de(cle)
    for nom in DONNEES[cle]:
        a, b = os.path.join(ancien, nom), os.path.join(but, nom)
        if os.path.exists(b):
            continue
        if os.path.isdir(a):
            shutil.copytree(a, b + ".tmp", dirs_exist_ok=True)
            n += sum(len(f) for _d, _s, f in os.walk(b + ".tmp"))
        elif os.path.isfile(a):
            shutil.copy2(a, b + ".tmp")
            n += 1
        else:
            continue
        os.replace(b + ".tmp", b)                          # jamais de fichier a moitie copie
    return n


def reglages(ou=None):
    a_faire = [c for c in commun.PAR_CLE if commun.existe(c) and not usage(commun.dossier_de(c), c)]
    trouves, ok = {}, True
    if a_faire:
        print("   " + t("i_cherche", L))
        trouves = anciennes(ou)
    for c, o in commun.PAR_CLE.items():
        if c not in a_faire:
            print("   [OK] " + t("i_garde", L, o[1]))
        elif c not in trouves:
            print("   [OK] " + t("i_neuf", L, o[1]))
        else:
            try:
                print("   [OK] " + t("i_copie", L, o[1], copier(c, trouves[c]), trouves[c]))
            except OSError as e:
                ok = False
                print(f"   [ERREUR] {o[1]} : {e}")
    if trouves:
        print("   " + t("i_intact", L))
    return ok


def main():
    print(f"{t('i_titre', L)} {commun.VERSION}\n" + "=" * 36 + "\n")
    print(t("i_modules", L))
    texte, ok = modules()
    print(("   [OK] " if ok else "   [ERREUR] ") + texte + "\n")
    if not ok:
        return 1
    print(t("i_reglages", L))
    attendre_fermeture()
    ok = reglages()
    try:
        reprendre_cadre()
    except OSError as e:
        print(f"   [ERREUR] {e}")
    print("\n" + t("i_auto", L))
    try:
        noms = commun.arreter_automatiques()
        print("   [OK] " + (t("i_auto_oui", L, ", ".join(noms)) if noms else t("i_auto_non", L)))
    except OSError as e:
        ok = False
        print(f"   [ERREUR] {e}")
    print("\n" + t("i_icone", L))
    e = icone()
    print("   [ERREUR] " + e if e else "   [OK]")
    print()
    if e or not ok:
        print(t("i_rate", L))
    else:
        print(t("i_fin", L))
    print(t("i_place", L) + "\n  " + commun.SUITE + "\n")
    subprocess.Popen([commun.pythonw(), *commun.OPTIONS, os.path.join(commun.DOSSIER, "cadre.py")], cwd=commun.DOSSIER)
    return 1 if e or not ok else 0


if __name__ == "__main__":
    if not commun.WINDOWS:
        sys.exit("Windows.")
    sys.exit(main())
