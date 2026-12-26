# -*- coding: utf-8 -*-
"""PapaBinZ ON-OFF : une fenetre qui montre quels overlays sont ouverts, avec un bouton pour chacun."""
import os
import queue
import socket
import sys
import threading
import time
import tkinter as tk
import webbrowser
from tkinter import messagebox

import commun

FOND, LIGNE, TEXTE, GRIS = "#0e1116", "#171c23", "#f2f5f8", "#8b96a3"
VERT, ORANGE, ROUGE, BLEU = "#1fa65a", "#ff8c1a", "#c23b3b", "#5fd4e6"
POLICE = "Segoe UI" if commun.WINDOWS else "DejaVu Sans"
PORT = 47839


class Panneau:
    def __init__(self, tout=False):
        self.root = r = tk.Tk()
        r.title("PapaBinZ ON-OFF")
        r.configure(bg=FOND)
        r.resizable(False, False)
        self.images = {}
        try:
            self.images["app"] = tk.PhotoImage(file=self._png("onoff"))
            r.iconphoto(True, self.images["app"])
        except tk.TclError:
            pass
        self.choix, self.copies, self.etat = commun.lire_choix(), {}, {}
        self.attente = {}                      # cle -> (etat voulu, heure limite)
        self.resultats = queue.Queue()
        self.recherche = False
        self.devant = False
        self.faits = set()
        self.tout = tout                       # icone MASTER : ouvrir tous les overlays
        self.note, self.note_fin = "", 0.0
        self.lignes, self._signature = {}, None
        self.cadre = tk.Frame(r, bg=FOND)
        self.cadre.pack(padx=12, pady=(12, 4))
        bas = tk.Frame(r, bg=FOND)
        bas.pack(fill="x", padx=12, pady=(2, 4))
        self._bouton(bas, "TOUT OUVRIR", VERT, self._tout_ouvrir).pack(side="left", expand=True, fill="x", padx=(0, 4))
        self._bouton(bas, "TOUT FERMER", ROUGE, self._tout_fermer).pack(side="left", expand=True, fill="x", padx=(4, 0))
        self.auto = tk.Frame(r, bg=FOND)
        self.auto_txt = tk.Label(self.auto, bg=FOND, fg=ORANGE, font=(POLICE, 10), justify="left", wraplength=330)
        self.auto_txt.pack(side="left")
        self._bouton(self.auto, "ARRÊTER", "#3a424d", self._arreter_auto).pack(side="right")
        self.pied = tk.Label(r, bg=FOND, fg=GRIS, font=(POLICE, 10), anchor="w", justify="left", wraplength=450)
        self.pied.pack(side="bottom", fill="x", padx=12, pady=(2, 10))
        self.avec_ir = tk.BooleanVar(value=commun.fermer_avec_iracing())
        tk.Checkbutton(r, text="Tout fermer quand je quitte iRacing", variable=self.avec_ir, command=self._option,
                       bg=FOND, fg=TEXTE, selectcolor=LIGNE, activebackground=FOND, activeforeground=TEXTE,
                       font=(POLICE, 11), bd=0, highlightthickness=0, anchor="w"
                       ).pack(side="bottom", fill="x", padx=8, pady=(2, 0))
        self.fin_iracing = 0.0                 # heure ou iRacing a ete quitte (0 = non)
        commun.Veille().surveiller(lambda: setattr(self, "fin_iracing", time.time()))
        self._chercher()
        self._boucle()

    # ------------------------------------------------------------ dessin
    def _png(self, nom):
        return os.path.join(commun.DOSSIER, "icones", nom + ".png")

    def _bouton(self, parent, texte, couleur, action):
        return tk.Button(parent, text=texte, bg=couleur, fg="white", activebackground=couleur, activeforeground="white",
                         relief="flat", bd=0, font=(POLICE, 11, "bold"), padx=12, pady=6, cursor="hand2",
                         command=action)

    def _refaire_lignes(self):
        cles = [o[0] for o in commun.OVERLAYS if o[0] != "lmu" or "lmu" in self.choix]
        if cles == self._signature:
            return
        self._signature = cles
        for w in self.cadre.winfo_children():
            w.destroy()
        self.lignes = {}
        for c in cles:
            o = commun.PAR_CLE[c]
            f = tk.Frame(self.cadre, bg=LIGNE)
            f.pack(fill="x", pady=3)
            f.columnconfigure(1, weight=1)
            try:
                img = self.images[c] = tk.PhotoImage(file=self._png(o[4])).subsample(6)
            except tk.TclError:
                img = None
            tk.Label(f, image=img or "", bg=LIGNE).grid(row=0, column=0, rowspan=2, padx=8, pady=6)
            tk.Label(f, text=o[1].replace("PapaBinZ ", ""), bg=LIGNE, fg=TEXTE, font=(POLICE, 13, "bold"),
                     anchor="w", width=17).grid(row=0, column=1, sticky="sw")
            v = tk.Label(f, bg=LIGNE, fg=GRIS, font=(POLICE, 9), anchor="w")
            v.grid(row=1, column=1, sticky="nw")
            e = tk.Label(f, width=7, font=(POLICE, 13, "bold"), pady=6)
            e.grid(row=0, column=2, rowspan=2, padx=8)
            b = self._bouton(f, "OUVRIR", VERT, lambda c=c: self._clic(c))
            b.configure(width=8)
            b.grid(row=0, column=3, rowspan=2, padx=(0, 8))
            for w in (f, v, e) + tuple(f.winfo_children()):
                w.bind("<Button-3>", lambda ev, c=c: self._menu(ev, c))
            self.lignes[c] = (v, e, b)

    def _dessiner(self):
        self._refaire_lignes()
        for c, (v, e, b) in self.lignes.items():
            etat = self.etat.get(c, ("off",))[0]
            a = self.choix.get(c)
            voulu = self.attente.get(c)
            if voulu and (voulu[0] == etat or (voulu[0] == "on" and etat == "cache") or time.time() > voulu[1]):
                self.attente.pop(c)
                if time.time() > voulu[1]:
                    self._dire(commun.PAR_CLE[c][1] + (" ne s'est pas ouvert." if voulu[0] == "on"
                                                       else " n'est pas encore fermé."))
                voulu = None
            sous = ("version " + a["version"] if a and a.get("version") else "trouvé" if a else
                    "recherche…" if self.recherche else "pas trouvé sur ce PC")
            nouveau = commun.mise_a_jour(a["dossier"], a.get("version")) if a else None
            if nouveau:
                sous = f"v{a['version']} : mise à jour {nouveau[0]}"
            if etat == "cache":
                sous = "caché : attend iRacing"
            v.configure(text=sous, fg=ORANGE if etat == "cache" or nouveau else GRIS)
            e.configure(text={"on": "ON", "cache": "CACHÉ", "off": "OFF"}[etat], fg="white" if etat != "off" else GRIS,
                        bg={"on": VERT, "cache": ORANGE, "off": "#2a313a"}[etat])
            if voulu:
                b.configure(text="…", state="disabled", bg="#3a424d")
            elif etat == "off":
                b.configure(text="OUVRIR", state="normal" if a else "disabled", bg=VERT if a else "#3a424d")
            else:
                b.configure(text="FERMER", state="normal", bg=ROUGE)
        autos = commun.automatiques()
        if autos:
            self.auto_txt.configure(text="S'ouvrent tout seuls avec Windows : " +
                                         ", ".join(commun.PAR_CLE[c][1].replace("PapaBinZ ", "") for c in autos))
            self.auto.pack(fill="x", padx=12, pady=4)
        else:
            self.auto.pack_forget()
        self.pied.configure(wraplength=max(300, self.cadre.winfo_width()), text=self.note if time.time() < self.note_fin else
                            "Clic droit sur une ligne : mise à jour ou autre copie.", fg=BLEU if time.time() < self.note_fin
                            else GRIS)

    def _dire(self, texte, duree=12):
        self.note, self.note_fin = texte, time.time() + duree

    # ------------------------------------------------------------ actions
    def _clic(self, c):
        if self.etat.get(c, ("off",))[0] == "off":
            self._ouvrir(c)
        else:
            self._fermer(c)
        self._dessiner()

    def _ouvrir(self, c):
        if c in self.choix and c not in self.attente:
            commun.ouvrir(c)
            self.attente[c] = ("on", time.time() + 40)

    def _fermer(self, c):
        etat, pid, propre = self.etat.get(c, ("off", 0, False))
        if etat == "off" or c in self.attente:
            return True
        nom = commun.PAR_CLE[c][1]
        try:
            if propre:
                commun.fermer(c)
            elif etat == "cache" and pid:
                os.kill(pid, 15)              # cache = iRacing ferme : rien en cours a sauvegarder
            else:
                self._dire(f"{nom} n'a pas été ouvert avec l'icône : clic droit sur l'overlay, puis Quitter.")
                return False
        except OSError as e:
            self._dire(f"{nom} ne répond pas ({e}). Clic droit sur l'overlay, puis Quitter.")
            return False
        self.attente[c] = ("off", time.time() + 10)
        return True

    def _tout_ouvrir(self):
        for c in self.lignes:
            if c != "lmu" and self.etat.get(c, ("off",))[0] == "off":
                self._ouvrir(c)

    def _option(self):
        try:
            commun.fermer_avec_iracing(self.avec_ir.get())
        except OSError as e:
            self._dire(f"Réglage non enregistré : {e}")

    def _quitter_avec_iracing(self):
        """Les overlays se ferment eux-memes ; le panneau part en dernier, sauf s'il en reste un d'ouvert."""
        restent = [c for c in self.lignes if self.etat[c][0] != "off"]
        if not restent:
            self.root.destroy()
            return True
        if time.time() - self.fin_iracing > 20:
            self.fin_iracing = 0.0
            self._dire("iRacing est fermé. Encore ouverts : " +
                       ", ".join(commun.PAR_CLE[c][1].replace("PapaBinZ ", "") for c in restent) +
                       ". Clic droit sur l'overlay, puis Quitter.", 60)
        return False

    def _master(self):
        """Ouvre tout de suite les overlays connus, puis ceux que la recherche ajoute ; chacun une seule fois."""
        self._refaire_lignes()
        for c in self.lignes:
            if c != "lmu" and c in self.choix and c not in self.faits:
                self.faits.add(c)
                if self.etat[c][0] == "off":
                    self._ouvrir(c)
        if not self.recherche:
            self.tout = False
            if not self.faits:
                self._dire("Aucun overlay trouvé sur ce PC.")

    def _tout_fermer(self):
        refus = [c for c in self.lignes if not self._fermer(c)]
        if len(refus) > 1:
            self._dire("Pas ouverts avec l'icône : " + ", ".join(commun.PAR_CLE[c][1] for c in refus) +
                       ". Clic droit sur chacun, puis Quitter.")

    def _arreter_auto(self):
        if not messagebox.askyesno("PapaBinZ ON-OFF", "Arrêter l'ouverture automatique avec Windows ?\n\n"
                                   "Vous ouvrirez les overlays vous-même. Les raccourcis sont rangés dans le dossier "
                                   "« demarrages_ranges », rien n'est supprimé.", parent=self.root):
            return
        try:
            commun.arreter_automatiques()
        except OSError as e:
            self._dire(f"Impossible de ranger un raccourci : {e}")
            return
        self._dire("Ouverture automatique arrêtée.")

    def _menu(self, ev, c):
        m = tk.Menu(self.root, tearoff=0)
        copies = self.copies.get(c, [])
        a = self.choix.get(c)
        nouveau = commun.mise_a_jour(a["dossier"], a.get("version")) if a else None
        if nouveau:
            m.add_command(label=f"Ouvrir la page de la version {nouveau[0]}",
                          command=lambda: webbrowser.open(nouveau[1]))
            m.add_separator()
        actuel = (self.choix.get(c) or {}).get("dossier")
        for k in copies[:15]:
            m.add_command(label=("● " if k["dossier"] == actuel else "    ") +
                          f"{k['version'] or '?'}   {k['dossier']}", command=lambda k=k: self._choisir(c, k))
        if not copies:
            m.add_command(label="Recherche en cours…" if self.recherche else "Aucune copie trouvée", state="disabled")
        m.add_separator()
        m.add_command(label="Chercher encore sur ce PC", command=self._chercher)
        m.tk_popup(ev.x_root, ev.y_root)

    def _choisir(self, c, k):
        self.choix[c] = dict(k, manuel=True)
        commun.ecrire_choix(self.choix)
        self._dire(f"{commun.PAR_CLE[c][1]} : version {k['version'] or '?'} choisie pour la prochaine ouverture.")

    def _chercher(self):
        if not self.recherche:
            self.recherche = True
            threading.Thread(target=lambda: self.resultats.put(commun.chercher()), daemon=True).start()

    # ------------------------------------------------------------ boucle
    def _boucle(self):
        try:
            self.copies = self.resultats.get_nowait()
            self.recherche = False
            self.choix = commun.actualiser(self.copies)
        except queue.Empty:
            pass
        except OSError as e:
            self._dire(f"Réglage non enregistré : {e}")
        try:
            self.etat = commun.etats()
            for c, a in self.choix.items():        # une mise a jour copiee par-dessus se voit tout de suite
                a["version"] = commun.version_de(os.path.join(a["dossier"], commun.PAR_CLE[c][2]))
            if self.tout:
                self._master()
            if self.fin_iracing and self._quitter_avec_iracing():
                return
            self._dessiner()
        except Exception as e:
            self._dire(f"Erreur : {e}")
            self.pied.configure(text=self.note, fg=ORANGE)
        if self.devant:
            self.devant = False
            self.root.deiconify()
            self.root.attributes("-topmost", True)
            self.root.after(300, lambda: self.root.attributes("-topmost", False))
        self.root.after(1000, self._boucle)


def unique(tout=False, port=PORT):
    """Une seule fenetre : un deuxieme double-clic ramene la premiere devant (et MASTER lui dit de tout ouvrir)."""
    for _ in range(3):
        s = socket.socket()
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        else:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind(("127.0.0.1", port))
            s.listen(2)
            return s
        except OSError:
            s.close()
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=2) as c:
                c.sendall(b"TOUT" if tout else b"VOIR")
            return None                        # la fenetre deja ouverte a recu la demande
        except OSError:
            time.sleep(0.5)
    return False                               # port bloque : on ouvre quand meme la fenetre


if __name__ == "__main__":
    if sys.stderr is None:
        sys.stdout = sys.stderr = open(os.path.join(commun.DOSSIER, "erreurs.txt"), "a", encoding="utf-8", buffering=1)
    master = "tout" in sys.argv[1:]
    verrou = unique(master)
    if verrou is None:
        sys.exit(0)
    p = Panneau(master)

    def attendre():
        while True:
            try:
                c = verrou.accept()[0]
                with c:
                    c.settimeout(2)
                    if c.recv(16) == b"TOUT":
                        p.faits = set()
                        p.tout = True
                    c.recv(1)                  # l'autre cote ferme en premier : le port reste libre
                p.devant = True
            except OSError:
                time.sleep(1)
    if verrou:
        threading.Thread(target=attendre, daemon=True).start()
    p.root.mainloop()
