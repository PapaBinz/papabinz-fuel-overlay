# -*- coding: utf-8 -*-
"""
Ouvre un overlay PapaBinZ : pythonw ouvrir.py fuel
L'overlay tourne tel quel, sans modification. On ajoute seulement une ecoute locale (127.0.0.1)
pour que le cadre puisse lui demander son propre "Quitter".
"""
import os
import runpy
import socket
import sys
import threading
import time
import tkinter as tk

import commun
from textes import langue, lire_reglages, t


def message(titre, texte):
    from tkinter import messagebox
    r = tk.Tk()
    r.withdraw()
    r.attributes("-topmost", True)
    messagebox.showerror(titre, texte, parent=r)
    r.destroy()


def ecouter(port, demande):
    def boucle():
        s = None
        while s is None:                       # Windows garde parfois le port occupe un moment
            s = socket.socket()
            if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            else:
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                s.bind(("127.0.0.1", port))
                s.listen(2)
            except OSError:
                s.close()
                s = None
                time.sleep(1)
        while not demande.is_set():
            try:
                c, _ = s.accept()
                with c:
                    c.settimeout(2)
                    if c.recv(64) == commun.MOT:
                        demande.set()
                    c.recv(1)                  # l'autre cote ferme en premier : le port reste libre
            except OSError:
                pass
        s.close()
    threading.Thread(target=boucle, daemon=True).start()


MIKE = {"fr": "fr_mike", "en": "en"}


def accorder_mike(app, racine):
    """Spotter : Mike commence dans la langue du bouton FR / EN (PAPABINZ_LANGUE), puis suit ses changements."""
    vue = [lire_reglages().get("langue")]

    def suivre():
        try:
            l = lire_reglages().get("langue")
            if l in MIKE and l != vue[0]:        # fichier illisible un instant : on ne change rien
                vue[0] = l
                if app.cfg["voix"].get("langue") != MIKE[l]:
                    app._langue(MIKE[l])               # comme son menu Langue : il repond dans la nouvelle langue
        finally:
            racine.after(700, suivre)
    racine.after(700, suivre)


def main(cle):
    _c, nom, script, port, _d, _a = commun.PAR_CLE[cle]
    nom, dossier, lang = "PapaBinZ " + nom, commun.dossier_de(cle), langue()
    if not commun.existe(cle):
        message(nom, t("o_absent", lang, nom))
        return 1
    if os.environ.get("PAPABINZ_LANGUE") not in MIKE:
        os.environ["PAPABINZ_LANGUE"] = lang
    demande, d_origine = threading.Event(), tk.Misc.mainloop

    def mainloop(racine, n=0):
        app = sys._getframe(1).f_locals.get("self")        # l'overlay qui demarre sa fenetre
        if callable(getattr(app, "quitter", None)):
            ecouter(port + commun.DECALAGE, demande)
            commun.Veille().surveiller(demande.set)            # iRacing quitte : l'overlay fait son Quitter

            def suivre():
                if demande.is_set():
                    app.quitter()                          # le meme Quitter que son clic droit
                else:
                    racine.after(300, suivre)
            racine.after(300, suivre)
            if cle == "radio":
                accorder_mike(app, racine)
        d_origine(racine, n)
    tk.Misc.mainloop = mainloop
    chemin = os.path.join(dossier, script)
    os.chdir(dossier)
    sys.path[0] = dossier
    sys.argv = [chemin]
    try:
        runpy.run_path(chemin, run_name="__main__")
    except ImportError as e:
        message(nom, t("o_module", lang, nom, e.name))
        return 1
    except SystemExit as e:
        if isinstance(e.code, str):            # l'overlay explique pourquoi il s'arrete
            message(nom, f"{e.code}\n\n{dossier}")
            return 1
        return e.code or 0
    except Exception as e:
        import traceback
        detail = os.path.join(commun.DOSSIER, "erreurs.txt")
        with open(detail, "a", encoding="utf-8") as f:
            f.write(f"\n--- {nom} ---\n" + traceback.format_exc())
        message(nom, t("o_arret", lang, nom, e, detail))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
