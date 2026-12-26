# -*- coding: utf-8 -*-
"""
PapaBinZ - Cadre du Bureau : toutes les icones PapaBinZ reunies dans une ligne orange, avec leur etat.
Double-clic : ouvrir. Clic droit : fermer et options. Glisser : deplacer le cadre.
"""
import json
import os
import queue
import sys
import threading
import time
import tkinter as tk
import tkinter.font as tkfont
import webbrowser

import commun
import creer_icones
import panneau

PORT = 47840
F_CADRE = os.path.join(commun.DOSSIER, "cadre.json")
FOND, SURVOL, ORANGE, VERT = "#0e1116", "#202833", "#ff8c1a", "#28be64"
BLANC, GRIS, ROUGE = "#ffffff", "#9aa5b1", "#ff6b6b"
CLE = "#010203"                                # couleur rendue transparente autour des coins ronds
POLICE = panneau.POLICE
TAILLES = {"Petit": 56, "Moyen": 80, "Grand": 104}
DEMARRAGE = "PapaBinZ Cadre.lnk"
AIDE = "Double-clic : ouvrir   |   Clic droit : fermer et options"


class Cadre:
    def __init__(self):
        self.root = r = tk.Tk()
        r.title("PapaBinZ")
        r.overrideredirect(True)
        r.configure(bg=CLE if commun.WINDOWS else FOND)
        if commun.WINDOWS:
            r.attributes("-transparentcolor", CLE)
        self.r = {"x": None, "y": None, "taille": "Moyen", "verrou": False}
        try:
            with open(F_CADRE, encoding="utf-8") as f:
                self.r.update({k: v for k, v in json.load(f).items() if k in self.r})
        except (OSError, ValueError, AttributeError):
            pass
        if self.r["taille"] not in TAILLES:
            self.r["taille"] = "Moyen"
        self.canvas = tk.Canvas(r, bg=r["bg"], highlightthickness=0, bd=0)
        self.canvas.pack()
        self.choix, self.etat, self.attente, self.nouveaux = commun.lire_choix(), {}, {}, {}
        self.note, self.note_fin, self.note_coul = "", 0.0, GRIS
        self.t_choix = 0.0
        self.survol, self.prise, self.bouge = None, None, False
        self.devant, self.dessin = False, None
        self.resultats = queue.Queue()
        self.cellules, self.images = [], {}
        c = self.canvas
        c.bind("<ButtonPress-1>", self._appui)
        c.bind("<B1-Motion>", self._glisser)
        c.bind("<ButtonRelease-1>", self._lacher)
        c.bind("<Double-Button-1>", self._double)
        c.bind("<Button-3>", self._menu)
        c.bind("<Motion>", lambda e: self._survoler(self._sous(e.x)))
        c.bind("<Leave>", lambda e: self._survoler(None))
        self._mesurer()
        self._placer()
        if any(o[0] not in self.choix for o in commun.OVERLAYS if o[0] != "lmu"):
            self._dire("Je cherche vos overlays sur ce PC…", 45)
            threading.Thread(target=lambda: self.resultats.put(commun.chercher()), daemon=True).start()
        self._boucle()

    # ------------------------------------------------------------ mesures et dessin
    def _mesurer(self):
        t = self.t = TAILLES[self.r["taille"]]
        self.cellules = [("master", "MASTER", "master"), ("onoff", "ON-OFF", "onoff")]
        self.cellules += [(o[0], o[1].replace("PapaBinZ ", ""), o[4]) for o in commun.OVERLAYS
                          if o[0] != "lmu" or "lmu" in self.choix]
        self.images = {ico: tk.PhotoImage(file=os.path.join(commun.DOSSIER, "icones", "cadre", f"{ico}_{t}.png"))
                       for _c, _n, ico in self.cellules}
        px = {56: 12, 80: 14, 104: 17}[t]                # taille en pixels : meme rendu sur tous les ecrans
        self.f_nom = tkfont.Font(family=POLICE, size=-px)
        self.f_etat = tkfont.Font(family=POLICE, size=-(px - 1), weight="bold")
        self.f_titre = tkfont.Font(family=POLICE, size=-(px + 4), weight="bold")
        self.f_aide = tkfont.Font(family=POLICE, size=-(px - 1))
        self.pas = max(t, max(self.f_nom.measure(n) for _c, n, _i in self.cellules)) + 22
        self.marge = 16
        self.y_ico = 14 + self.f_titre.metrics("linespace") + 10
        self.y_nom = self.y_ico + t + 6
        self.y_etat = self.y_nom + self.f_nom.metrics("linespace") + 4 + self.f_etat.metrics("linespace") // 2
        self.W = self.marge * 2 + self.pas * len(self.cellules)
        self.H = self.y_etat + self.f_etat.metrics("linespace") // 2 + 14
        self.canvas.configure(width=self.W, height=self.H)
        self.dessin = None

    def _ecran(self):
        """(gauche, haut, droite, bas) de tous les ecrans reunis."""
        if commun.WINDOWS:
            import ctypes
            m = ctypes.windll.user32.GetSystemMetrics
            return m(76), m(77), m(76) + m(78), m(77) + m(79)
        return 0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight()

    def _placer(self):
        x, y = self.r["x"], self.r["y"]
        g, h, d, b = self._ecran()
        ok = isinstance(x, int) and isinstance(y, int) and g - self.W + 80 < x < d - 80 and h <= y < b - 40
        if not ok:                                        # premiere fois, ou ecran debranche depuis
            x, y = max(0, (self.root.winfo_screenwidth() - self.W) // 2), 40
        self.r["x"], self.r["y"] = x, y
        self.root.geometry(f"{self.W}x{self.H}+{x}+{y}")

    def _arrondi(self, x0, y0, x1, y1, r, **k):
        p = [x0 + r, y0, x0 + r, y0, x1 - r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y0 + r, x1, y1 - r, x1, y1 - r,
             x1, y1, x1 - r, y1, x1 - r, y1, x0 + r, y1, x0 + r, y1, x0, y1, x0, y1 - r, x0, y1 - r, x0, y0 + r,
             x0, y0 + r, x0, y0]
        return self.canvas.create_polygon(p, smooth=True, **k)

    def _statut(self, c):
        if c in self.attente:
            return ("OUVERTURE…" if self.attente[c][0] == "on" else "FERMETURE…"), ORANGE
        if c not in self.choix and self.etat.get(c, ("off",))[0] == "off":
            return "ABSENT", GRIS
        return {"on": ("ON", VERT), "cache": ("CACHÉ", ORANGE), "off": ("OFF", GRIS)}[self.etat.get(c, ("off",))[0]]

    def _dessiner(self):
        note = (self.note, self.note_coul) if time.time() < self.note_fin else (AIDE, GRIS)
        vue = (note, self.survol, [self._statut(c) for c, _n, _i in self.cellules[2:]], sorted(self.nouveaux.items()))
        if vue == self.dessin:                            # rien n'a change : on ne redessine pas
            return
        self.dessin = vue
        cv = self.canvas
        cv.delete("all")
        self._arrondi(2, 2, self.W - 3, self.H - 3, 20, fill=FOND, outline=ORANGE, width=3)
        y = 14 + self.f_titre.metrics("linespace") // 2
        cv.create_text(self.marge + 6, y, text="PapaBinZ", anchor="w", fill=ORANGE, font=self.f_titre)
        texte, place = note[0], self.W - 2 * self.marge - self.f_titre.measure("PapaBinZ") - 40
        while self.f_aide.measure(texte) > place and len(texte) > 5:
            texte = texte[:-2].rstrip("…") + "…"
        cv.create_text(self.W - self.marge - 6, y, text=texte, anchor="e", fill=note[1], font=self.f_aide)
        for i, (c, nom, ico) in enumerate(self.cellules):
            cx = self.marge + self.pas * i + self.pas // 2
            if self.survol == c:
                self._arrondi(cx - self.pas // 2 + 3, self.y_ico - 7, cx + self.pas // 2 - 3, self.H - 8, 12,
                              fill=SURVOL, outline="")
            cv.create_image(cx, self.y_ico, image=self.images[ico], anchor="n")
            cv.create_text(cx, self.y_nom, text=nom, anchor="n", fill=BLANC, font=self.f_nom)
            if i > 1:
                s, coul = self._statut(c)
                larg = self.f_etat.measure(s) + 15
                x = cx - larg // 2
                cv.create_oval(x, self.y_etat - 5, x + 10, self.y_etat + 5, fill=coul, outline="")
                cv.create_text(x + 15, self.y_etat, text=s, anchor="w", fill=coul, font=self.f_etat)
            if c in self.nouveaux:                        # mise a jour connue
                bx, by = cx + self.t // 2 - 4, self.y_ico + 4
                cv.create_oval(bx - 10, by - 10, bx + 10, by + 10, fill=ROUGE, outline=FOND, width=2)
                cv.create_text(bx, by, text="!", fill=BLANC, font=self.f_etat)

    def _dire(self, texte, duree=8, coul=ORANGE):
        self.note, self.note_fin, self.note_coul = texte, time.time() + duree, coul

    # ------------------------------------------------------------ souris
    def _sous(self, x):
        i = (x - self.marge) // self.pas
        return self.cellules[i][0] if 0 <= i < len(self.cellules) else None

    def _cellule(self, e):
        return self._sous(e.x) if e.y >= self.y_ico - 7 else None

    def _survoler(self, c):
        if c != self.survol:
            self.survol = c
            self._dessiner()

    def _appui(self, e):
        self.prise, self.bouge = (e.x_root, e.y_root, self.root.winfo_x(), self.root.winfo_y()), False

    def _glisser(self, e):
        if not self.prise or self.r["verrou"]:
            return
        dx, dy = e.x_root - self.prise[0], e.y_root - self.prise[1]
        if self.bouge or abs(dx) + abs(dy) > 8:           # un petit tremblement n'est pas un deplacement
            self.bouge = True
            self.r["x"], self.r["y"] = self.prise[2] + dx, self.prise[3] + dy
            self.root.geometry(f"+{self.r['x']}+{self.r['y']}")

    def _lacher(self, _e):
        if self.bouge:
            self._sauver()
        self.prise, self.bouge = None, False

    def _double(self, e):
        c = self._cellule(e)
        if c == "master":
            self._tout_ouvrir()
        elif c == "onoff":
            self._lancer_panneau()
        elif c:
            self._ouvrir(c)
        self._dessiner()

    # ------------------------------------------------------------ actions
    def _nom(self, c):
        return commun.PAR_CLE[c][1].replace("PapaBinZ ", "")

    def _lancer_panneau(self):
        import subprocess
        subprocess.Popen([commun.pythonw(), os.path.join(commun.DOSSIER, "panneau.py")], cwd=commun.DOSSIER)

    def _ouvrir(self, c, parler=True):
        if c in self.attente:
            return False
        if self.etat.get(c, ("off",))[0] != "off":
            if parler:
                self._dire(self._nom(c) + " est déjà ouvert. Clic droit pour le fermer.")
            return False
        if c not in self.choix:
            if parler:
                self._dire(self._nom(c) + " n'est pas sur ce PC. Décompressez son zip.")
            return False
        commun.ouvrir(c)
        self.attente[c] = ("on", time.time() + 40)
        return True

    def _tout_ouvrir(self):
        ouverts = [self._ouvrir(c, False) for c, _n, _i in self.cellules[2:] if c != "lmu"]
        if not any(ouverts) and not self.attente:
            self._dire("Tous vos overlays sont déjà ouverts." if any(e[0] != "off" for e in self.etat.values())
                       else "Aucun overlay trouvé sur ce PC.")

    def _fermer(self, c):
        etat, pid, propre = self.etat.get(c, ("off", 0, False))
        if etat == "off" or c in self.attente:
            return
        try:
            if propre:
                commun.fermer(c)
            elif etat == "cache" and pid:
                os.kill(pid, 15)                          # cache = iRacing ferme : rien a sauvegarder
            else:
                self._dire(self._nom(c) + " : pas ouvert d'ici. Clic droit sur l'overlay, puis Quitter.", 12)
                return
        except OSError:
            self._dire(self._nom(c) + " ne répond pas. Clic droit sur l'overlay, puis Quitter.", 12)
            return
        self.attente[c] = ("off", time.time() + 10)

    def _tout_fermer(self):
        for c, _n, _i in self.cellules[2:]:
            self._fermer(c)

    def _menu(self, e):
        c = self._cellule(e)
        m = tk.Menu(self.root, tearoff=0)
        if c in commun.PAR_CLE:
            if self.etat.get(c, ("off",))[0] == "off":
                m.add_command(label="Ouvrir " + self._nom(c), command=lambda: self._ouvrir(c))
            else:
                m.add_command(label="Fermer " + self._nom(c), command=lambda: self._fermer(c))
            if c in self.nouveaux:
                v, page = self.nouveaux[c]
                m.add_command(label=f"Page de la nouvelle version {v}", command=lambda: webbrowser.open(page))
            m.add_separator()
        m.add_command(label="Tout ouvrir (MASTER)", command=self._tout_ouvrir)
        m.add_command(label="Tout fermer", command=self._tout_fermer)
        m.add_separator()
        self.v_ir = tk.BooleanVar(value=commun.fermer_avec_iracing())
        m.add_checkbutton(label="Tout fermer quand je quitte iRacing", variable=self.v_ir,
                          command=lambda: self._essayer(lambda: commun.fermer_avec_iracing(self.v_ir.get())))
        self.v_verrou = tk.BooleanVar(value=self.r["verrou"])
        m.add_checkbutton(label="Verrouiller la position du cadre", variable=self.v_verrou,
                          command=lambda: self._regler("verrou", self.v_verrou.get()))
        s = tk.Menu(m, tearoff=0)
        self.v_taille = tk.StringVar(value=self.r["taille"])
        for t in TAILLES:
            s.add_radiobutton(label=t, value=t, variable=self.v_taille, command=lambda t=t: self._regler("taille", t))
        m.add_cascade(label="Grandeur", menu=s)
        if commun.WINDOWS:
            self.v_dem = tk.BooleanVar(value=os.path.exists(self._lnk()))
            m.add_checkbutton(label="Montrer ce cadre au démarrage de Windows", variable=self.v_dem,
                              command=lambda: self._demarrage(self.v_dem.get()))
        m.add_separator()
        m.add_command(label="Fermer le cadre", command=self.quitter)
        m.tk_popup(e.x_root, e.y_root)

    def _lnk(self):
        return os.path.join(commun.dossier_demarrage(), DEMARRAGE)

    def _demarrage(self, oui):
        """Seulement le cadre, jamais les overlays."""
        def faire():
            if oui:
                err = creer_icones.raccourci(self._lnk(), "PapaBinZ Cadre", "cadre.py", "", "cadre")
                self._dire("Option non enregistrée : " + err if err else "Le cadre s'affichera au démarrage de Windows.")
            elif os.path.exists(self._lnk()):
                commun.ranger(self._lnk(), "demarrages_ranges")
                self._dire("Le cadre ne s'affichera plus au démarrage.")
        threading.Thread(target=lambda: self._essayer(faire), daemon=True).start()

    def _essayer(self, action):
        try:
            action()
        except OSError as e:
            self._dire(f"Réglage non enregistré : {e}", 12)

    def _regler(self, cle, valeur):
        self.r[cle] = valeur
        if cle == "taille":
            self._mesurer()
            self._placer()
        self._sauver()
        self._dessiner()

    def _sauver(self):
        def ecrire():
            with open(F_CADRE + ".tmp", "w", encoding="utf-8") as f:
                json.dump(self.r, f)
            os.replace(F_CADRE + ".tmp", F_CADRE)
        self._essayer(ecrire)

    def quitter(self):
        self.root.destroy()

    # ------------------------------------------------------------ boucle
    def _boucle(self):
        try:
            try:
                self.choix = commun.actualiser(self.resultats.get_nowait())
                self._mesurer()
                self._placer()
                self.note_fin = 0.0
            except queue.Empty:
                pass
            self.etat = commun.etats()
            for c, (voulu, fin) in list(self.attente.items()):
                e = self.etat[c][0]
                if (e != "off") == (voulu == "on"):
                    self.attente.pop(c)
                elif time.time() > fin:
                    self.attente.pop(c)
                    self._dire(self._nom(c) + (" ne s'est pas ouvert." if voulu == "on" else " n'est pas encore fermé."))
            if time.time() - self.t_choix > 20:           # mises a jour vues par les overlays
                self.t_choix = time.time()
                n = {}
                for c, a in self.choix.items():
                    v = commun.version_de(os.path.join(a["dossier"], commun.PAR_CLE[c][2]))
                    maj = commun.mise_a_jour(a["dossier"], v)
                    if maj:
                        n[c] = maj
                self.nouveaux = n
            self._dessiner()
            if self.devant:
                self.devant = False
                self.root.attributes("-topmost", True)
                self.root.lift()
                self.root.after(400, lambda: self.root.attributes("-topmost", False))
        except Exception as e:
            print(f"cadre : {e!r}", file=sys.stderr)
            self._dire(f"Erreur : {e}")
        self.root.after(1000, self._boucle)


if __name__ == "__main__":
    if sys.stderr is None:
        sys.stdout = sys.stderr = open(os.path.join(commun.DOSSIER, "erreurs.txt"), "a", encoding="utf-8", buffering=1)
    verrou = panneau.unique(False, PORT)
    if verrou is None:
        sys.exit(0)                                       # deja ouvert : il vient de passer devant
    p = Cadre()
    p.devant = True

    def attendre():
        while True:
            try:
                c = verrou.accept()[0]
                with c:
                    c.settimeout(2)
                    c.recv(16)
                    c.recv(1)
                p.devant = True
            except OSError:
                time.sleep(1)
    if verrou:
        threading.Thread(target=attendre, daemon=True).start()
    p.root.mainloop()
