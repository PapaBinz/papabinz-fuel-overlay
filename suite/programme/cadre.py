# -*- coding: utf-8 -*-
"""
PapaBinZ Suite - le cadre : un clic ouvre un overlay, un autre clic le ferme.
En piste, fermer demande un deuxieme clic dans les 3 secondes. Glisser : deplacer. Clic droit : options.
"""
import json
import os
import sys
import threading
import time
import tkinter as tk
import tkinter.font as tkfont
import webbrowser

import commun
import textes

PORT = 47841
FOND, SURVOL, ORANGE = "#0d1117", "#202833", "#ff8c1a"
BLANC, GRIS, ROUGE = "#ffffff", "#aab4c0", "#ff6b6b"
CLE = "#010203"                                  # couleur rendue transparente autour des coins ronds
STYLES = {"on": ("#10291c", "#2ecc71", "#4ae38a"), "cache": ("#2b210d", "#ffb020", "#ffc04d"),   # fond, bord, texte
          "off": ("", "", GRIS), "attente": ("#2b210d", ORANGE, ORANGE), "question": ("#3a1518", ROUGE, "#ff9a9a")}
POLICE = "Segoe UI" if commun.WINDOWS else "DejaVu Sans"
TAILLES = {"Petit": 56, "Moyen": 80, "Grand": 104}
CLES = [o[0] for o in commun.OVERLAYS]
DEUXIEME, TREMBLE, MEMOIRE = 3.0, 0.4, 60.0      # secondes : deuxieme clic, double-clic d'habitude, choix retenu


class Cadre:
    def __init__(self):
        self.root = r = tk.Tk()
        r.title("PapaBinZ Suite")
        r.overrideredirect(True)
        r.configure(bg=CLE if commun.WINDOWS else FOND)
        if commun.WINDOWS:
            r.attributes("-transparentcolor", CLE)
        self.r = {"x": None, "y": None, "taille": "Moyen", "verrou": False, "langue": textes.langue(), "choix": [],
                  "maj": True, "maj_vues": {}, "maj_date": 0}
        self.r.update({k: v for k, v in textes.lire_reglages().items() if k in self.r})
        if self.r["taille"] not in TAILLES:
            self.r["taille"] = "Moyen"
        if self.r["langue"] not in ("fr", "en"):
            self.r["langue"] = "en"
        self.r["choix"] = [c for c in CLES if isinstance(self.r["choix"], list) and c in self.r["choix"]]
        if not isinstance(self.r["maj_vues"], dict):
            self.r["maj_vues"] = {}
        if not isinstance(self.r["maj_date"], (int, float)) or self.r["maj_date"] > time.time():
            self.r["maj_date"] = 0
        self.maj_essai, self.maj_recu, self.maj_dire, self.b_maj = 0.0, [], False, None
        self.canvas = tk.Canvas(r, bg=r["bg"], highlightthickness=0, bd=0)
        self.canvas.pack()
        self.etat, self.attente, self.nouveaux = {c: ("off", 0, False) for c in CLES}, {}, {}
        self.note, self.note_fin = "", 0.0
        self.question, self.question_t, self.dernier = None, 0.0, (None, 0.0)
        self.ensemble, self.ensemble_t = None, 0.0
        self.t_maj, self.survol, self.prise, self.bouge = 0.0, None, None, False
        self.devant, self.dessin = False, None
        self.piste = commun.Piste()
        self.piste.demarrer()
        c = self.canvas
        c.bind("<ButtonPress-1>", self._appui)
        c.bind("<B1-Motion>", self._glisser)
        c.bind("<ButtonRelease-1>", self._lacher)
        c.bind("<Button-3>", self._menu)
        c.bind("<Motion>", lambda e: self._survoler(self._sous(e.x, e.y)))
        c.bind("<Leave>", lambda e: self._survoler(None))
        self._mesurer()
        self._placer()
        self._boucle()

    def t(self, cle, *a):
        return textes.t(cle, self.r["langue"], *a)

    # ------------------------------------------------------------ mesures et dessin
    def _mesurer(self):
        t = self.taille = TAILLES[self.r["taille"]]
        d = os.path.join(commun.DOSSIER, "icones", "cadre")
        self.images = {n: tk.PhotoImage(file=os.path.join(d, f"{n}_{t}.png")) for n in ["master"] + CLES}
        self.images.update({n + "_off": tk.PhotoImage(file=os.path.join(d, f"{n}_{t}_off.png")) for n in CLES})
        px = {56: 12, 80: 14, 104: 17}[t]                 # taille en pixels : meme rendu sur tous les ecrans
        self.f_nom = tkfont.Font(family=POLICE, size=-px)
        self.f_etat = tkfont.Font(family=POLICE, size=-(px - 1), weight="bold")
        self.f_aide = tkfont.Font(family=POLICE, size=-(px - 1))
        self.f_titre = tkfont.Font(family=POLICE, size=-(px + 3))
        self.f_suite = tkfont.Font(family=POLICE, size=-(px + 3), weight="bold")
        noms = [o[1] for o in commun.OVERLAYS] + [x for c in ("mes", "mes2") for x in textes.T[c]]
        etats = [x for c in ("cache", "ouverture", "fermeture", "absent", "fermer_q") for x in textes.T[c]]
        self.pas = max([t] + [self.f_nom.measure(n) for n in noms] + [self.f_etat.measure(n) + 15 for n in etats]) + 24
        self.marge, h = 14, self.f_nom.metrics("linespace")
        self.y_haut = 14 + self.f_suite.metrics("linespace") // 2
        self.y_boite = self.y_haut + self.f_suite.metrics("linespace") // 2 + 12
        self.y_ico = self.y_boite + 8
        self.y_nom = self.y_ico + t + 5
        self.y_etat = self.y_nom + h + 3 + self.f_etat.metrics("linespace") // 2
        self.y_bas = self.y_etat + self.f_etat.metrics("linespace") // 2 + 7
        self.W, self.H = self.marge * 2 + self.pas * (len(CLES) + 1), self.y_bas + 12
        # boutons du haut : [TOUT FERMER] a droite, puis FR | EN
        dh = self.f_etat.metrics("linespace") // 2 + 4
        lt = max(self.f_etat.measure(x) for c in ("tout_fermer", "encore") for x in textes.T[c]) + 20
        ll = max(self.f_etat.measure("FR"), self.f_etat.measure("EN")) + 14
        x1 = self.W - self.marge - 5
        self.b_tout = (x1 - lt, self.y_haut - dh, x1, self.y_haut + dh)
        xl = x1 - lt - 12
        self.b_en = (xl - ll, self.y_haut - dh, xl, self.y_haut + dh)
        self.b_fr = (xl - 2 * ll, self.y_haut - dh, xl - ll, self.y_haut + dh)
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
            x = max(0, (self.root.winfo_screenwidth() - self.W) // 2)
            y = max(0, self.root.winfo_screenheight() - self.H - 90)      # en bas : les overlays s'ouvrent plus haut
        self.r["x"], self.r["y"] = x, y
        self.root.geometry(f"{self.W}x{self.H}+{x}+{y}")

    def _arrondi(self, x0, y0, x1, y1, r, **k):
        p = [x0 + r, y0, x0 + r, y0, x1 - r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y0 + r, x1, y1 - r, x1, y1 - r,
             x1, y1, x1 - r, y1, x1 - r, y1, x0 + r, y1, x0 + r, y1, x0, y1, x0, y1 - r, x0, y1 - r, x0, y0 + r,
             x0, y0 + r, x0, y0]
        return self.canvas.create_polygon(p, smooth=True, **k)

    def _statut(self, c):
        """(texte, style)"""
        if self.question in (c, "tout") and self.etat[c][0] != "off" and c not in self.attente:
            return self.t("fermer_q"), "question"
        if c in self.attente:
            return self.t("ouverture" if self.attente[c][0] == "on" else "fermeture"), "attente"
        e = self.etat[c][0]
        if e == "off" and not commun.existe(c):
            return self.t("absent"), "off"
        return self.t(e), e

    def _dessiner(self):
        if self.question and time.time() - self.question_t > DEUXIEME:
            self.question = None
        note = self.note if time.time() < self.note_fin else ""
        statuts = {c: self._statut(c) for c in CLES}
        vue = (note, self.survol, statuts, sorted(self.nouveaux), self.question, self.r["langue"])
        if vue == self.dessin:                            # rien n'a change : on ne redessine pas
            return
        self.dessin = vue
        cv, y = self.canvas, self.y_haut
        cv.delete("all")
        self._arrondi(2, 2, self.W - 3, self.H - 3, 20, fill=FOND, outline=ORANGE, width=3)
        x = self.marge + 6
        cv.create_text(x, y, text="PapaBinZ", anchor="w", fill=ORANGE, font=self.f_titre)
        x += self.f_titre.measure("PapaBinZ ")
        cv.create_text(x, y, text="SUITE", anchor="w", fill=ORANGE, font=self.f_suite)
        self.x_note = x + self.f_suite.measure("SUITE") + 14
        self.b_maj = None
        if self.nouveaux and not note:                    # la case de rappel, a la place de l'aide
            n = len(self.nouveaux)
            texte = self.t("maj_une") if n == 1 else self.t("maj_plus", n)
            x1 = self.b_fr[0] - 12
            self.b_maj = (x1 - self.f_etat.measure(texte) - 20, self.b_fr[1], x1, self.b_fr[3])
            self._arrondi(*self.b_maj, 6, fill="#ffb066" if self.survol == "maj" else ORANGE, outline="")
            cv.create_text((self.b_maj[0] + x1) // 2, y, text=texte, fill="#111111", font=self.f_etat)
        else:
            cv.create_text(self.b_fr[0] - 14, y, text=note or self.t("aide"), anchor="e",
                           fill=(ROUGE if self.question else ORANGE) if note else GRIS, font=self.f_aide)
        for l, b in (("fr", self.b_fr), ("en", self.b_en)):
            oui = self.r["langue"] == l
            cv.create_rectangle(*b, fill=ORANGE if oui else (SURVOL if self.survol == l else FOND), outline="#56606d")
            cv.create_text((b[0] + b[2]) // 2, y, text=l.upper(), fill="#111111" if oui else GRIS, font=self.f_etat)
        q = self.question == "tout"
        self._arrondi(*self.b_tout, 6, fill=ROUGE if q else (SURVOL if self.survol == "tout" else FOND), outline=ROUGE)
        cv.create_text((self.b_tout[0] + self.b_tout[2]) // 2, y, text=self.t("encore" if q else "tout_fermer"),
                       fill="#111111" if q else "#ff8f8f", font=self.f_etat)
        for i, c in enumerate(["mes"] + CLES):
            x0 = self.marge + self.pas * i
            cx = x0 + self.pas // 2
            boite = (x0 + 4, self.y_boite, x0 + self.pas - 4, self.y_bas)
            if c == "mes":
                if self.survol == c:
                    self._arrondi(*boite, 12, fill=SURVOL, outline="")
                cv.create_image(cx, self.y_ico, image=self.images["master"], anchor="n")
                cv.create_text(cx, self.y_nom, text=self.t("mes"), anchor="n", fill=BLANC, font=self.f_nom)
                cv.create_text(cx, self.y_etat, text=self.t("mes2"), fill=GRIS, font=self.f_aide)
                cv.create_line(x0 + self.pas - 1, self.y_boite + 8, x0 + self.pas - 1, self.y_bas - 8, fill="#39424e")
                continue
            texte, style = statuts[c]
            fond, bord, coul = STYLES[style]
            if fond or self.survol == c:
                self._arrondi(*boite, 12, fill=fond or SURVOL, outline=bord, width=2 if bord else 1)
            cv.create_image(cx, self.y_ico, image=self.images[c + ("_off" if style == "off" else "")], anchor="n")
            cv.create_text(cx, self.y_nom, text=commun.PAR_CLE[c][1], anchor="n",
                           fill=GRIS if style == "off" else BLANC, font=self.f_nom)
            x = cx - (self.f_etat.measure(texte) + 15) // 2
            cv.create_oval(x, self.y_etat - 5, x + 10, self.y_etat + 5, fill=bord or "#8a93a0", outline="")
            cv.create_text(x + 15, self.y_etat, text=texte, anchor="w", fill=coul, font=self.f_etat)
            if c in self.nouveaux:                        # mise a jour connue : clic droit
                bx, by = cx + self.taille // 2 - 4, self.y_ico + 4
                cv.create_oval(bx - 10, by - 10, bx + 10, by + 10, fill=ROUGE, outline=FOND, width=2)
                cv.create_text(bx, by, text="!", fill=BLANC, font=self.f_etat)

    def _dire(self, cle, *a, duree=6):
        self.note, self.note_fin = self.t(cle, *a), time.time() + duree

    # ------------------------------------------------------------ souris
    def _sous(self, x, y):
        for c, b in (("tout", self.b_tout), ("fr", self.b_fr), ("en", self.b_en), ("maj", self.b_maj)):
            if b and b[0] <= x <= b[2] and b[1] <= y <= b[3]:
                return c
        i = (x - self.marge) // self.pas
        return (["mes"] + CLES)[i] if self.y_boite <= y <= self.y_bas and 0 <= i <= len(CLES) else None

    def _survoler(self, c):
        if c != self.survol:
            self.survol = c
            self._dessiner()

    def _appui(self, e):
        self.prise = (e.x_root, e.y_root, self.root.winfo_x(), self.root.winfo_y(), self._sous(e.x, e.y))
        self.bouge = False

    def _glisser(self, e):
        if not self.prise:
            return
        dx, dy = e.x_root - self.prise[0], e.y_root - self.prise[1]
        if self.bouge or abs(dx) + abs(dy) > 8:           # un petit tremblement n'est pas un deplacement
            self.bouge = True
            if not self.r["verrou"]:
                self.r["x"], self.r["y"] = self.prise[2] + dx, self.prise[3] + dy
                self.root.geometry(f"+{self.r['x']}+{self.r['y']}")

    def _lacher(self, e):
        prise, bouge = self.prise, self.bouge
        self.prise, self.bouge = None, False
        if bouge:
            if not self.r["verrou"]:
                self._sauver()
        elif prise and prise[4] and prise[4] == self._sous(e.x, e.y):
            self._clic(prise[4])

    def _clic(self, c):
        maint = time.time()
        if c == self.dernier[0] and maint - self.dernier[1] < TREMBLE:
            return                                        # double-clic par habitude : compte pour un seul clic
        self.dernier = (c, maint)
        if self.question and (self.question != c or maint - self.question_t > DEUXIEME):
            self.question, self.note_fin = None, 0.0      # trop tard, ou autre case : on oublie la question
        if c in ("fr", "en"):
            self.r["langue"], self.note_fin = c, 0.0
            self._sauver()
        elif c == "maj":
            self._menu_maj()
        elif c == "mes":
            self._mes_overlays()
        elif c == "tout":
            if all(self.etat[k][0] == "off" for k in CLES):
                self._dire("rien")
            elif self._confirme(c, "piste_tout"):
                self._tout_fermer()
        elif self.etat[c][0] == "off":
            self._ouvrir(c)
        elif c not in self.attente and self._confirme(c, "piste_un"):
            self._fermer(c)
        self._dessiner()

    def _confirme(self, c, texte):
        """Hors piste : tout de suite. En piste : au deuxieme clic, dans les 3 secondes."""
        if self.question == c:
            self.question, self.note_fin = None, 0.0
            return True
        if not self.piste.en_piste:
            return True
        self.question, self.question_t = c, time.time()
        self._dire(texte, duree=DEUXIEME)
        self.root.after(int(DEUXIEME * 1000) + 60, self._dessiner)
        return False

    # ------------------------------------------------------------ actions
    def _ouvrir(self, c):
        if c in self.attente or self.etat[c][0] != "off":
            return False
        if not commun.existe(c):
            self._dire("manque", commun.PAR_CLE[c][1])
            return False
        commun.ouvrir(c, self.r["langue"])
        self.attente[c] = ("on", time.time() + 40)
        return True

    def _mes_overlays(self):
        if not self.r["choix"]:
            self._dire("aucun_choix")
        elif not [c for c in self.r["choix"] if self._ouvrir(c)] and not self.attente and time.time() > self.note_fin:
            self._dire("deja")

    def _fermer(self, c):
        etat, pid, propre = self.etat[c]
        if etat == "off" or c in self.attente:
            return
        try:
            if propre:
                commun.fermer(c)
            elif etat == "cache" and pid:
                os.kill(pid, 15)                          # cache = iRacing ferme : rien a sauvegarder
            else:
                self._dire("ailleurs", commun.PAR_CLE[c][1], duree=12)
                return
        except OSError:
            self._dire("ailleurs", commun.PAR_CLE[c][1], duree=12)
            return
        self.attente[c] = ("off", time.time() + 10)

    def _tout_fermer(self):
        for c in CLES:
            self._fermer(c)

    def _menu(self, e):
        c = self._sous(e.x, e.y)
        m = tk.Menu(self.root, tearoff=0)
        if c in CLES:
            nom = commun.PAR_CLE[c][1]
            if self.etat[c][0] == "off":
                m.add_command(label=self.t("m_ouvrir", nom), command=lambda: self._ouvrir(c))
            else:
                m.add_command(label=self.t("m_fermer", nom), command=lambda: self._fermer(c))
            if commun.WINDOWS and commun.existe(c):
                m.add_command(label=self.t("m_dossier", nom), command=lambda: os.startfile(commun.dossier_de(c)))
            if c in self.nouveaux:
                self._ligne_maj(m, c)
            m.add_separator()
        m.add_command(label=self.t("m_tout"), command=lambda: [self._ouvrir(k) for k in CLES])
        m.add_command(label=self.t("m_tout_fermer"), command=self._tout_fermer)
        m.add_separator()
        self.v_ir = tk.BooleanVar(value=commun.fermer_avec_iracing())
        m.add_checkbutton(label=self.t("m_iracing"), variable=self.v_ir,
                          command=lambda: self._essayer(lambda: commun.fermer_avec_iracing(self.v_ir.get())))
        self.v_maj = tk.BooleanVar(value=bool(self.r["maj"]))
        m.add_checkbutton(label=self.t("m_verif"), variable=self.v_maj, command=lambda: self._regler_maj(self.v_maj.get()))
        self.v_verrou = tk.BooleanVar(value=self.r["verrou"])
        m.add_checkbutton(label=self.t("m_verrou"), variable=self.v_verrou,
                          command=lambda: self._regler("verrou", self.v_verrou.get()))
        s = tk.Menu(m, tearoff=0)
        self.v_taille = tk.StringVar(value=self.r["taille"])
        for t in TAILLES:
            s.add_radiobutton(label=self.t(t), value=t, variable=self.v_taille,
                              command=lambda t=t: self._regler("taille", t))
        m.add_cascade(label=self.t("m_taille"), menu=s)
        m.add_separator()
        m.add_command(label=self.t("m_quitter"), command=self.root.destroy)
        m.tk_popup(e.x_root, e.y_root)

    # ------------------------------------------------------------ rappel des mises a jour
    def _ligne_maj(self, m, c):
        ici, v, page = self.nouveaux[c]
        nom = "PapaBinZ Suite" if c == "suite" else commun.PAR_CLE[c][1]
        m.add_command(label=self.t("m_maj", nom, ici, v), command=lambda: webbrowser.open(page))

    def _menu_maj(self):
        m = tk.Menu(self.root, tearoff=0)
        for c in self.nouveaux:
            self._ligne_maj(m, c)
        m.tk_popup(self.root.winfo_x() + int(self.b_maj[0]), self.root.winfo_y() + int(self.b_maj[3]) + 4)

    def _regler_maj(self, oui):
        self._regler("maj", oui)
        self.t_maj = 0.0
        if oui:                                           # on vient de cocher : verification tout de suite
            self.r["maj_date"], self.maj_essai, self.maj_dire = 0, 0.0, True
            self._dire("maj_cherche", duree=10)
        else:
            self._dire("maj_non")

    def _verifier_maj(self, maint):
        """Au plus une lecture par jour ; sans Internet, nouvel essai une heure plus tard."""
        if self.maj_recu:
            vues = self.maj_recu.pop()
            if vues is not None:
                self.r["maj_vues"], self.r["maj_date"], self.t_maj = vues, int(maint), 0.0
                self._sauver()
            if self.maj_dire:
                self.note_fin = 0.0
                if vues is None:
                    self._dire("maj_rate")
                elif not commun.nouvelles(vues):
                    self._dire("maj_ok")
            self.maj_dire = False
        if self.r["maj"] and maint - self.r["maj_date"] > 86400 and maint - self.maj_essai > 3600:
            self.maj_essai = maint
            threading.Thread(target=lambda: self.maj_recu.append(commun.lire_github()), daemon=True).start()
        if maint - self.t_maj > 20:                       # l'overlay vient peut-etre d'etre mis a jour
            self.t_maj = maint
            self.nouveaux = commun.nouvelles(self.r["maj_vues"]) if self.r["maj"] else {}

    def _essayer(self, action):
        try:
            action()
        except OSError as e:
            print(f"reglage : {e!r}", file=sys.stderr)
            self._dire("non_enregistre", duree=12)

    def _regler(self, cle, valeur):
        self.r[cle] = valeur
        if cle == "taille":
            self._mesurer()
            self._placer()
        self._sauver()
        self._dessiner()

    def _sauver(self):
        def ecrire():
            with open(textes.F_CADRE + ".tmp", "w", encoding="utf-8") as f:
                json.dump(self.r, f)
            os.replace(textes.F_CADRE + ".tmp", textes.F_CADRE)
        self._essayer(ecrire)

    # ------------------------------------------------------------ boucle
    def _retenir(self, maint):
        """« Mes overlays » = ceux qui sont restes ouverts ensemble au moins une minute."""
        ouverts = [c for c in CLES if self.etat[c][0] != "off"]
        if ouverts != self.ensemble or self.attente:
            self.ensemble, self.ensemble_t = ouverts, maint
        elif ouverts and ouverts != self.r["choix"] and maint - self.ensemble_t >= MEMOIRE:
            self.r["choix"] = ouverts
            self._sauver()

    def _boucle(self):
        try:
            maint = time.time()
            self.etat = commun.etats()
            for c, (voulu, fin) in list(self.attente.items()):
                if (self.etat[c][0] != "off") == (voulu == "on"):
                    self.attente.pop(c)
                elif maint > fin:
                    self.attente.pop(c)
                    self._dire("pas_ouvert" if voulu == "on" else "pas_ferme", commun.PAR_CLE[c][1])
            self._retenir(maint)
            self._verifier_maj(maint)
            self._dessiner()
            if self.devant:
                self.devant = False
                self.root.attributes("-topmost", True)
                self.root.lift()
                self.root.after(400, lambda: self.root.attributes("-topmost", False))
        except Exception as e:
            print(f"cadre : {e!r}", file=sys.stderr)
            self._dire("erreur")
        self.root.after(1000, self._boucle)


def attendre(verrou, cadre):
    while True:
        try:
            c = verrou.accept()[0]
            with c:
                c.settimeout(2)
                c.recv(16)
                c.recv(1)
            cadre.devant = True
        except OSError:
            time.sleep(1)


if __name__ == "__main__":
    if sys.stderr is None:                                # pythonw : pas de fenetre noire
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
        sys.stderr = open(os.path.join(commun.DOSSIER, "erreurs.txt"), "a", encoding="utf-8", buffering=1)
    verrou = commun.unique(PORT)
    if verrou is None:
        sys.exit(0)                                       # deja ouvert : il vient de passer devant
    p = Cadre()
    p.devant = True
    if verrou:
        threading.Thread(target=attendre, args=(verrou, p), daemon=True).start()
    p.root.mainloop()
