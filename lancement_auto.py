# -*- coding: utf-8 -*-
"""
PapaBinZ - Ouverture automatique avec iRacing (commun aux overlays)
===================================================================
Quand l'overlay est lance par le demarrage de Windows (option --auto) :
  - il reste cache tant que le simulateur iRacing n'est pas lance ;
  - il apparait des que le SDK officiel d'iRacing repond ;
  - il se cache a nouveau quelques secondes apres la fermeture du simulateur.
Lance a la main (lancer.bat), il reste toujours visible, comme avant.

Une seule copie de chaque overlay peut tourner a la fois (verrou local),
pour eviter deux panneaux identiques si on double-clique lancer.bat.
"""
import os
import socket
import sys
import time

DELAI_CACHER = 5.0          # secondes sans iRacing avant de cacher le panneau


def sortie_sans_console(dossier):
    """Avec pythonw (raccourci de demarrage), il n'y a pas de console :
    les erreurs vont dans erreurs.txt au lieu d'etre perdues."""
    if sys.stderr is None or sys.stdout is None:
        f = open(os.path.join(dossier, "erreurs.txt"), "a", encoding="utf-8", buffering=1)
        f.write(f"\n--- {time.strftime('%Y-%m-%d %H:%M:%S')} demarrage ---\n")
        sys.stdout = sys.stdout or f
        sys.stderr = sys.stderr or f


def verrou_instance(port):
    """Retourne un verrou si aucune autre copie ne tourne, sinon None.
    Le verrou est un port local (127.0.0.1) : rien ne sort de l'ordinateur."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):             # Windows
        s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
    try:
        s.bind(("127.0.0.1", port))
        s.listen(1)
        return s
    except OSError:
        s.close()
        return None


def avertir_deja_ouvert(nom):
    try:
        import tkinter as tk
        from tkinter import messagebox
        r = tk.Tk()
        r.withdraw()
        messagebox.showinfo(nom, f"{nom} est déjà ouvert.\n\n"
                            "S'il est en démarrage automatique, il est caché et "
                            "apparaîtra tout seul quand iRacing sera lancé.")
        r.destroy()
    except Exception:
        print(f"{nom} est deja ouvert.")


class Visibilite:
    """Cache ou montre la fenetre selon la connexion a iRacing (mode --auto seulement)."""

    def __init__(self, root, actif):
        self.root = root
        self.actif = actif
        self.cache = False
        self.vu = 0.0                      # derniere fois qu'iRacing a repondu
        if actif:
            self._cacher()

    def mettre_a_jour(self, connecte):
        if not self.actif:
            return
        maint = time.time()
        if connecte:
            self.vu = maint
            if self.cache:
                self._montrer()
        elif not self.cache and maint - self.vu > DELAI_CACHER:
            self._cacher()

    def _cacher(self):
        self.root.withdraw()
        self.cache = True

    def _montrer(self):
        self.root.deiconify()
        self.root.overrideredirect(True)          # Windows peut remettre la bordure
        self.root.attributes("-topmost", True)
        self.root.lift()
        self.cache = False
