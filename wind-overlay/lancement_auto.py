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
import struct
import sys
import threading
import time

DELAI_CACHER = 5.0          # secondes sans iRacing avant de cacher le panneau


def sortie_sans_console(dossier):
    """Avec pythonw (raccourci de demarrage), il n'y a pas de console :
    les erreurs vont dans erreurs.txt au lieu d'etre perdues."""
    if sys.stderr is None or sys.stdout is None:
        chemin = os.path.join(dossier, "erreurs.txt")
        try:
            trop_gros = os.path.getsize(chemin) > 500_000    # plus de 500 Ko : on repart d'un fichier neuf
        except OSError:
            trop_gros = False
        f = open(chemin, "w" if trop_gros else "a", encoding="utf-8", buffering=1)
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
        s.listen(4)
        return s
    except OSError:
        s.close()
        return None



# --------------------------------------------------------------------------- deuxieme lancement
# Si on relance l'overlay alors qu'il tourne deja, la nouvelle copie demande a la premiere
# de revenir au premier plan, puis se ferme sans message. Tout passe par le verrou local
# (127.0.0.1) : rien ne sort de l'ordinateur et rien n'est envoye a iRacing.
DEMANDE = b"PAPABINZ-PREMIER-PLAN\n"
REPONSE = b"OK\n"


def demander_premier_plan(port, delai=2.0):
    """Deuxieme copie : demande a la copie deja ouverte de revenir devant.
    True si elle a repondu (on peut alors fermer sans message)."""
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=delai) as c:
            c.settimeout(delai)
            c.sendall(DEMANDE)
            return c.recv(16).startswith(b"OK")
    except OSError:
        return False


def ecouter_premier_plan(verrou, rappel):
    """Premiere copie : attend les demandes sur le verrou et appelle rappel() a chaque fois.
    rappel() est appele depuis un fil secondaire : il doit seulement lever un drapeau."""
    def boucle():
        while True:
            try:
                c, _ = verrou.accept()
            except OSError:
                return                      # verrou ferme : l'overlay se termine
            try:
                c.settimeout(2.0)
                if c.recv(64).startswith(DEMANDE.strip()):
                    rappel()
                    c.sendall(REPONSE)
                    # on laisse la deuxieme copie fermer en premier : sinon le port du verrou
                    # resterait occupe quelques minutes (TIME_WAIT) et un vrai relancement
                    # serait pris pour une copie deja ouverte
                    while c.recv(64):
                        pass
            except OSError:
                pass
            finally:
                try:
                    c.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
                except OSError:
                    pass
                c.close()
    threading.Thread(target=boucle, daemon=True).start()

def avertir_deja_ouvert(nom):
    try:
        import tkinter as tk
        from tkinter import messagebox
        r = tk.Tk()
        r.withdraw()
        messagebox.showinfo(nom, f"{nom} is already open.\n\n"
                            "If it is set to start with Windows, it is hidden and "
                            "will appear on its own when iRacing starts.")
        r.destroy()
    except Exception:
        print(f"{nom} is already open.")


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
        try:                                      # bouton dans la barre des taches (PapaBinZ Wind)
            import barre_taches
            self.root.after(150, lambda: barre_taches.montrer_dans_barre(self.root))
        except ImportError:
            pass
