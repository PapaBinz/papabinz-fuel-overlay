# -*- coding: utf-8 -*-
"""
PapaBinZ Wind & Draft - vent et aspiration en temps reel (iRacing)
==================================================================
Unofficial tool, not affiliated with iRacing.com Motorsport Simulations, LLC. iRacing is a trademark
of iRacing.com Motorsport Simulations, LLC; the name is only used to say which simulator the tool works with.
Version 0.1 (first version: wind seen from the car, wind-tunnel air lines, slipstream behind the car ahead)

Lecture SEULE du SDK officiel d'iRacing (pyirsdk). Rien n'est envoye au simulateur :
aucune touche, aucun volant, aucune pedale, aucune memoire cachee.

Donnees lues :
  WindDir, WindVel        vent a la ligne de depart/arrivee (iRacing ne donne qu'une valeur pour la piste)
  YawNorth                direction de votre voiture par rapport au nord
  Speed                   votre vitesse
  CarIdxLapDistPct, CarIdxTrackSurface, CarIdxOnPitRoad, PlayerCarIdx, CarLeftRight
                          position des voitures sur le tour (aspiration ; 0.3.9 : voiture a cote)
  TrackTempCrew, Precipitation
                          temperature de la piste et pluie qui tombe maintenant (0.3.4, coins du haut)
                          iRacing ne donne aucune prevision ni "risque de pluie" dans le SDK.
  Skies, SolarAltitude, YawRate
                          ciel (0 degage ... 3 couvert), hauteur du soleil, rotation de la voiture
                          (0.3.7 : dessin meteo et indicateur Face / Arriere / Cote)

Lancement :   python papabinz_vent.py          (avec iRacing)
              python papabinz_vent.py --demo   (simulation, sans iRacing)
              pythonw papabinz_vent.py --auto  (demarrage de Windows : cache sans iRacing)

Clic gauche + glisser : deplacer (si deverrouille)   Clic droit : menu   Molette : taille
"""
import json
import math
import os
import sys
import threading
import time
import tkinter as tk
from datetime import datetime

import barre_taches
import dessin_voiture
import ecoulement
import rendu
from aspiration import Aspiration, DEFAUT_ASPIRATION
from langue_vent import T, POINTS_CARDINAUX
from lancement_auto import (Visibilite, verrou_instance, avertir_deja_ouvert, sortie_sans_console,
                            demander_premier_plan, ecouter_premier_plan)
from maj import VerifMaj
from premier_plan import garder_devant, menu_ouvert
from voiture_cote import VoitureCote
from infos_session import InfosSession

VERSION = "0.3.10"
DOSSIER = os.path.dirname(os.path.abspath(__file__))
F_CONFIG = os.path.join(DOSSIER, "config.json")
F_DEFAUT = os.path.join(DOSSIER, "config_defaut.json")
F_DIAG = os.path.join(DOSSIER, "diagnostic.txt")
D_IMAGES = os.path.join(DOSSIER, "images")
WINDOWS = sys.platform.startswith("win")
POLICE = "Segoe UI" if WINDOWS else "helvetica"


def charger_json(chemin, defaut):
    try:
        with open(chemin, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return defaut


def sauver_json(chemin, data):
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def fusion(defaut, perso):
    """Reglages de l'utilisateur gardes ; les nouveaux reglages par defaut sont ajoutes."""
    out = dict(defaut)
    for k, v in (perso or {}).items():
        out[k] = fusion(defaut[k], v) if isinstance(v, dict) and isinstance(defaut.get(k), dict) else v
    return out


def charger_config():
    """config_defaut.json vient avec le zip ; config.json (vos reglages) n'est JAMAIS dans le zip :
    il est cree au premier lancement, donc une mise a jour ne remet pas vos reglages a zero."""
    defaut = charger_json(F_DEFAUT, None)
    if defaut is None:
        raise SystemExit("config_defaut.json is missing or invalid.")
    perso = charger_json(F_CONFIG, None)
    cfg = fusion(defaut, perso)
    if perso is None:
        sauver_json(F_CONFIG, cfg)
    return cfg


# ============================================================ sources de donnees
class SourceIRacing:
    """Lit le SDK officiel d'iRacing via pyirsdk (memoire partagee publique)."""

    COUPURE_S = 2.0              # 0.3.10 : coupure plus courte que cela = on garde les dernieres valeurs

    def __init__(self):
        import irsdk  # pip install pyirsdk
        self.ir = irsdk.IRSDK()
        self.ok = False
        self._dernier_essai = 0.0
        self._vu = 0.0
        self._noms = None
        self.coupures = 0
        self._essai = None                 # connexion en cours, dans un fil separe
        self.session = InfosSession()
        self.session.demarrer()

    def _connecter(self):
        try:
            if self.ir.startup():
                self._noms = set(self.ir.var_headers_names)
                self._vu = time.time()
                self.ok = True
        except Exception:
            pass

    def actualiser(self):
        maint = time.time()
        if self._essai is not None:
            if self._essai.is_alive():
                return False
            self._essai = None
        if self.ok:
            if self.ir.is_initialized and self.ir.is_connected:
                self._vu = maint
                self.ir.freeze_var_buffer_latest()
            elif maint - self._vu > self.COUPURE_S:
                self.coupures += 1
                self.ir.shutdown()
                self.ok = False
        elif maint - self._dernier_essai >= 1.0:
            self._dernier_essai = maint
            self._essai = threading.Thread(target=self._connecter, daemon=True)
            self._essai.start()
        self.session.connexion(self.ok)
        return self.ok

    def get(self, nom):
        # une donnee absente de cette voiture serait cherchee dans tout le texte de session, a chaque image
        if self._noms is None or nom not in self._noms:
            return None
        try:
            return self.ir[nom]
        except Exception:
            return None

    def voiture_piste(self):
        return self.session.voiture, self.session.piste

    def numeros(self):
        """{CarIdx: numero}."""
        return self.session.numeros

    def infos(self):
        """{CarIdx: "nom chemin classe"} pour choisir la silhouette (DriverInfo, SDK officiel)."""
        return self.session.info

    def pace_cars(self):
        return self.session.pace

    def longueur_piste_km(self):
        return self.session.longueur_km

    def vent_session(self):
        """Texte du vent dans les infos de session (pour verifier la convention)."""
        return self.session.vent


class SourceDemo:
    """Simulation d'une piste en rectangle de 3,8 km (4 virages a droite) : la voiture tourne,
    donc le vent passe de face, de cote, puis de dos. Une voiture devant se rapproche,
    vous aspire, roule a cote de vous (gauche, droite, des deux cotes), puis s'eloigne (cycle de 65 s)."""
    TRACE = [(1000, 0), (150, 90), (600, 0), (150, 90), (1000, 0), (150, 90), (600, 0), (150, 90)]
    LONGUEUR = sum(l for l, _ in TRACE)

    def __init__(self):
        self.t0 = time.time()
        self.t_prec = self.t0
        self.dist = 0.0
        self.v = 60.0
        self.vals = {}

    def _segment(self, s):
        s %= self.LONGUEUR
        cap = 0.0
        for l, virage in self.TRACE:
            if s < l:
                return cap + virage * s / l, virage != 0
            s -= l
            cap += virage
        return cap, False

    def reference_air_libre(self, tranches=200):
        """Demo : vitesse en air libre a chaque endroit du tour, calculee en roulant 2 tours
        virtuels sans aspiration (meme acceleration que la demo), pour un gain realiste."""
        v, dist, dt = 60.0, 0.0, 0.05
        somme, nb = [0.0] * tranches, [0] * tranches
        while dist < 2 * self.LONGUEUR:
            _, virage = self._segment(dist)
            cible = 38.0 if virage else 72.0
            v += (cible - v) * min(1.0, dt * 1.5)
            dist += v * dt
            if dist >= self.LONGUEUR:              # 2e tour seulement : vitesse stabilisee
                i = min(int((dist % self.LONGUEUR) / self.LONGUEUR * tranches), tranches - 1)
                somme[i] += v
                nb[i] += 1
        return [somme[i] / nb[i] if nb[i] else self.vitesse_base((i + 0.5) / tranches) for i in range(tranches)]

    def vitesse_base(self, pct):
        _, virage = self._segment(pct * self.LONGUEUR)
        return 38.0 if virage else 72.0

    def actualiser(self):
        maint = time.time()
        dt = min(maint - self.t_prec, 0.2)
        self.t_prec = maint
        t = maint - self.t0
        c = t % 65.0
        lr, autre = 1, None                 # signal du spotter ; ecart d'une 2e voiture (m)
        if c < 12:
            ecart = 90 - 50 * c / 12
        elif c < 25:
            ecart = 40 - 31 * (c - 12) / 13
        elif c < 35:
            ecart = 9.0
        elif c < 37:
            ecart = 9.0 - 5.0 * (c - 35) / 2
        elif c < 43:
            ecart, lr = 4.0 - 7.0 * (c - 37) / 6, 2                  # vous la depassez : elle est a gauche
        elif c < 45:
            ecart = -4.5
        elif c < 51:
            ecart, lr = -3.5 + 4.0 * (c - 45) / 6, 3                 # elle revient a droite
        elif c < 55:
            ecart, autre, lr = 0.5, -2.0 + (c - 51) / 2, 4           # une 2e voiture arrive a gauche
        else:
            ecart = 5.0 + 85.0 * (c - 55) / 10
        cap, virage = self._segment(self.dist)
        cible = 38.0 if virage else 72.0
        if not virage and c < 35:
            cible += (6.0 if ecart < 25 else 2.0 if ecart < 70 else 0.0) / 3.6
        self.v += (cible - self.v) * min(1.0, dt * 1.5)
        self.dist += self.v * dt
        mon_pct = (self.dist % self.LONGUEUR) / self.LONGUEUR
        self.vals = {
            "WindDir": math.radians(30.0), "WindVel": 6.0 + 0.8 * math.sin(t / 7.0),
            "YawNorth": math.radians(cap), "Speed": self.v, "IsOnTrack": True,
            "PlayerCarIdx": 0, "CarIdxLapDistPct": [mon_pct, (mon_pct + ecart / self.LONGUEUR) % 1.0,
                                 -1.0 if autre is None else (mon_pct + autre / self.LONGUEUR) % 1.0],
            "CarIdxTrackSurface": [3, 3, -1 if autre is None else 3], "CarIdxOnPitRoad": [False] * 3,
            "CarLeftRight": lr,
            "TrackTempCrew": 31.0 + 1.5 * math.sin(t / 30.0),
            "Precipitation": max(0.0, math.sin((t - 20.0) / 12.0)) * 0.35 if t > 20 else 0.0,
            "SolarAltitude": 0.6,
        }
        # ciel de la demo : soleil, puis nuageux, puis couvert quand il pleut
        self.vals["Skies"] = 3 if self.vals["Precipitation"] > 0 else (1 if (t // 40) % 2 == 0 else 2)
        return True

    def get(self, nom):
        return self.vals.get(nom)

    def voiture_piste(self):
        return "McLaren 720S GT3 EVO", "Demo"

    def numeros(self):
        return {0: "7", 1: "12", 2: "24"}

    INFOS = {0: "McLaren 720S GT3 EVO mclaren720sgt3 GT3", 1: "Porsche 911 GT3 R (992) porsche992rgt3 GT3",
             2: "BMW M4 GT3 bmwm4gt3 GT3"}

    def infos(self):
        return self.INFOS

    def pace_cars(self):
        return set()

    def longueur_piste_km(self):
        return self.LONGUEUR / 1000.0

    def vent_session(self):
        return "demo"


NOMS_SILHOUETTES = (("gt", "GT (GT3, GT4, Porsche Cup)"), ("proto", "Prototype (GTP, LMP)"),
                    ("formule", "Open-wheel (formula, IndyCar)"), ("tourisme", "Touring / stock car (MX-5, TCR, NASCAR)"))


# ============================================================ overlay
class Overlay:
    FOND = "#0d1014"
    ZONE = "#0b0e12"
    PANNEAU = "#161b22"
    TRAIT = "#2a313b"
    TEXTE = "#e9edf1"
    GRIS = "#8b949e"
    CYAN = "#7fd6ff"
    VERT = "#3ee6a8"
    JAUNE = "#ffd23c"
    TITRE_VENT = "#7fd6ff"     # 0.3.2 : bleu clair au lieu du jaune
    W0, H0 = 300, 430
    K = 0.42                  # echelle du dessin de la voiture
    CX, CY = 150, 236         # centre de votre voiture (avant l'echelle d'affichage)
    HAUT_TEXTE = 304

    def __init__(self, demo=False, auto=False):
        self.cfg = charger_config()
        self.cfg["aspiration"] = fusion(DEFAUT_ASPIRATION, self.cfg.get("aspiration"))
        self.maj = VerifMaj(VERSION, r"^wind-v(\d+(?:\.\d+)+)$", self.cfg.setdefault("mise_a_jour", {}))
        self.demo = demo
        if demo:
            self.src = SourceDemo()
        else:
            try:
                self.src = SourceIRacing()
            except ImportError:
                raise SystemExit("pyirsdk is missing: run installer.bat")
        self.asp = Aspiration(self.cfg["aspiration"])
        if demo:
            self.asp.ref = self.src.reference_air_libre(200)
        self.cote = VoitureCote()    # 0.3.9 : voiture a cote de vous
        self._cote_y = {}            # decalage dessine (lisse) par cote
        self.connecte = False
        self.voiture = self.piste = ""
        self._t_vp = 0.0
        self._t_diag = 0.0
        self._t_vent = 0.0
        self._t_boucle = None        # 0.3.10 : plus long arret de l'affichage (diagnostic.txt)
        self._arret_max = 0.0
        self._erreurs = 0
        self.vent = None           # (angle relatif lisse en degres, vitesse km/h)
        self._vx = self._vy = None
        self.indic = None            # 0.3.7 : "head" / "tail" / "left" / "right", fige en virage
        self._indic_cand = (None, 0.0)
        self._yaw_prec = None
        self._t_droit = 0.0
        self._images = {}
        self.message = ("", 0.0)
        a = self.cfg["affichage"]
        self.ech = a.get("echelle", 1.0)        # taille choisie (100 % = taille normale)
        self.dpi = 1.0                           # mise a l'echelle de Windows (1,25 = 125 %...)
        self.alpha = a.get("opacite", 0.9)
        self.langue = a.get("langue") if a.get("langue") in ("en", "fr", "it") else "fr"
        self._construire_fenetre()
        self.visib = Visibilite(self.root, auto and not demo)
        if not self.visib.cache:
            self.root.after(150, lambda: barre_taches.montrer_dans_barre(self.root))
        self._demande_devant = False       # leve par une deuxieme copie (fil du verrou)
        threading.Thread(target=self._precalculer, daemon=True).start()

    def t(self, texte, **v):
        return T(texte, self.langue, **v)

    @property
    def echelle(self):
        """Echelle de dessin a l'ecran = taille choisie x mise a l'echelle de Windows."""
        return self.ech * self.dpi

    @staticmethod
    def _precalculer():
        for a in range(0, 360, 5):
            ecoulement.lignes(a)

    # ----------------------------------------------------------------- fenetre
    def _construire_fenetre(self):
        a = self.cfg["affichage"]
        barre_taches.preparer_processus()
        net = WINDOWS and rendu.rendre_net_sous_windows()
        self.root = tk.Tk()
        if net:
            try:
                self.dpi = min(max(self.root.winfo_fpixels("1i") / 96.0, 1.0), 4.0)
            except tk.TclError:
                self.dpi = 1.0
            if not a.get("position_ecran_reelle"):
                # avant 0.3, la position etait en pixels "agrandis" par Windows : conversion unique
                a["x"], a["y"] = int(a["x"] * self.dpi), int(a["y"] * self.dpi)
                a["position_ecran_reelle"] = True
                sauver_json(F_CONFIG, self.cfg)
        self.root.title("PapaBinZ Wind & Draft")
        barre_taches.poser_icone(self.root)
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        try:
            self.root.attributes("-alpha", self.alpha)
        except tk.TclError:
            pass
        self.root.geometry(f"+{a['x']}+{a['y']}")
        self.canvas = rendu.Toile(tk.Canvas(self.root, bg=self.FOND, highlightthickness=0),
                                  lisse=bool(a.get("dessin_lisse", True)))
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<ButtonPress-1>", self._debut_glisser)
        self.canvas.bind("<B1-Motion>", self._glisser)
        self.canvas.bind("<ButtonRelease-1>",
                         lambda e: None if getattr(self, "_sur_bouton", False) else self._sauver_position())
        self.canvas.bind("<Button-3>", self._menu)
        self.canvas.bind("<MouseWheel>", lambda e: self._zoom(0.1 if e.delta > 0 else -0.1))
        self.canvas.bind("<Button-4>", lambda e: self._zoom(0.1))
        self.canvas.bind("<Button-5>", lambda e: self._zoom(-0.1))
        self.var_verrou = tk.BooleanVar(self.root, value=bool(a.get("verrou", True)))
        self.var_maj = tk.BooleanVar(self.root, value=bool(self.maj.r.get("actif", True)))
        self.var_cote = tk.BooleanVar(value=self.cfg["affichage"].get("voiture_cote", True))
        self.var_asp = tk.BooleanVar(self.root, value=bool(self.cfg["aspiration"].get("actif", True)))
        self.var_face = tk.BooleanVar(self.root, value=bool(self.cfg["vent"].get("inverser_face_arriere")))
        self.var_lr = tk.BooleanVar(self.root, value=bool(self.cfg["vent"].get("inverser_gauche_droite")))
        self.var_sil = tk.StringVar(self.root, value=self._choix_silhouette())
        self.var_lisse = tk.BooleanVar(self.root, value=self.canvas.lisse)
        self.var_meteo = tk.BooleanVar(self.root, value=bool(self.cfg["affichage"].get("meteo_coins", True)))
        self.var_chaleur = tk.BooleanVar(self.root, value=bool(self.cfg["aspiration"].get("couleurs_chaleur", True)))
        self.var_discret = tk.BooleanVar(self.root, value=bool(self.cfg["affichage"].get("lignes_discretes", True)))
        self.var_lignes = tk.BooleanVar(self.root, value=bool(self.cfg["affichage"].get("lignes_vent", False)))
        self._construire_menu()
        self._redimensionner()

    def _construire_menu(self):
        """Menu dans la langue choisie (reconstruit quand la langue change)."""
        t = self.t
        self.menu = tk.Menu(self.root, tearoff=0)
        langue = tk.Menu(self.menu, tearoff=0)
        langue.add_command(label="Français", command=lambda: self._choisir_langue("fr"))
        langue.add_command(label="English", command=lambda: self._choisir_langue("en"))
        langue.add_command(label="Italiano", command=lambda: self._choisir_langue("it"))
        self.menu.add_cascade(label=t("Language / Lingua / Langue"), menu=langue)
        taille = tk.Menu(self.menu, tearoff=0)
        for nom, v in (("Very small (50 %)", 0.5), ("Small (70 %)", 0.7), ("Medium (85 %)", 0.85),
                       ("Normal (100 %)", 1.0), ("Large (120 %)", 1.2), ("Very large (150 %)", 1.5)):
            taille.add_command(label=t(nom), command=lambda v=v: self._zoom(v - self.ech))
        self.menu.add_cascade(label=t("Size"), menu=taille)
        self.menu.add_checkbutton(label=t("Lock position (stays in place when iRacing opens)"),
                                  variable=self.var_verrou, command=self._basculer_verrou)
        self.menu.add_command(label=t("More transparent"), command=lambda: self._opacite(-0.08))
        self.menu.add_command(label=t("Less transparent"), command=lambda: self._opacite(0.08))
        forme = tk.Menu(self.menu, tearoff=0)
        for cle, nom in (("auto", "Automatic (from the car category)"),) + NOMS_SILHOUETTES:
            forme.add_radiobutton(label=t(nom), value=cle, variable=self.var_sil,
                                  command=lambda c=cle: self._choisir_silhouette(c))
        self.menu.add_cascade(label=t("Car shape"), menu=forme)
        self.menu.add_checkbutton(label=t("Smooth drawing (sharper edges)"), variable=self.var_lisse,
                                  command=self._basculer_lisse,
                                  state="normal" if rendu.PILLOW else "disabled")
        self.menu.add_checkbutton(label=t("Air lines and arrows around the car (old display)"),
                                  variable=self.var_lignes, command=self._basculer_lignes)
        self.menu.add_checkbutton(label=t("Discreet air lines"), variable=self.var_discret,
                                  command=self._basculer_discret)
        self.menu.add_separator()
        self.menu.add_checkbutton(label=t("Car alongside (red car)"), variable=self.var_cote,
                                  command=self._basculer_cote)
        self.menu.add_checkbutton(label=t("Slipstream: on / off"), variable=self.var_asp,
                                  command=self._basculer_asp)
        self.menu.add_checkbutton(label=t("Slipstream colours: yellow > orange > red"), variable=self.var_chaleur,
                                  command=self._basculer_chaleur)
        self.menu.add_checkbutton(label=t("Track temp and rain (top corners)"), variable=self.var_meteo,
                                  command=self._basculer_meteo)
        self.menu.add_checkbutton(label=t("Wind check: flip head / tail"), variable=self.var_face,
                                  command=lambda: self._basculer_vent("inverser_face_arriere"))
        self.menu.add_checkbutton(label=t("Wind check: flip left / right"), variable=self.var_lr,
                                  command=lambda: self._basculer_vent("inverser_gauche_droite"))
        self.menu.add_separator()
        self.menu.add_checkbutton(label=t("Check for updates (GitHub, once a day)"),
                                  variable=self.var_maj, command=self._basculer_maj)
        self.menu.add_command(label=t("Update: open the releases page"), command=self.maj.ouvrir_page)
        self._menu_maj = self.menu.index("end")
        self.menu.add_separator()
        self.menu.add_command(label=t("Unofficial tool, not affiliated with iRacing (iRacing is a trademark of "
                                      "iRacing.com Motorsport Simulations, LLC)"), state="disabled")
        self.menu.add_command(label=t("Quit"), command=self.quitter)
        self._annoncer_maj(silencieux=True)

    def _redimensionner(self):
        s = self.echelle
        self.W, self.H = int(self.W0 * s), int(self.H0 * s)
        self.canvas.config(width=self.W, height=self.H)
        self.root.geometry(f"{self.W}x{self.H}")

    def _opacite(self, d):
        self.alpha = round(min(max(self.alpha + d, 0.35), 1.0), 2)
        try:
            self.root.attributes("-alpha", self.alpha)
        except tk.TclError:
            pass
        self._sauver_position()
        self._message(self.t("Opacity {p} %", p=int(self.alpha * 100)))

    def _zoom(self, d):
        self.ech = round(min(max(self.ech + d, 0.4), 3.0), 2)
        self._redimensionner()
        self._sauver_position()
        self._message(self.t("Size {p} %", p=int(round(self.ech * 100))), 2)

    def _basculer_chaleur(self):
        a = self.cfg["aspiration"]
        a["couleurs_chaleur"] = not a.get("couleurs_chaleur", True)
        self.var_chaleur.set(a["couleurs_chaleur"])
        sauver_json(F_CONFIG, self.cfg)

    def _basculer_discret(self):
        a = self.cfg["affichage"]
        a["lignes_discretes"] = not a.get("lignes_discretes", True)
        self.var_discret.set(a["lignes_discretes"])
        sauver_json(F_CONFIG, self.cfg)

    def _basculer_lignes(self):
        a = self.cfg["affichage"]
        a["lignes_vent"] = not a.get("lignes_vent", False)
        self.var_lignes.set(a["lignes_vent"])
        sauver_json(F_CONFIG, self.cfg)

    def _basculer_lisse(self):
        a = self.cfg["affichage"]
        a["dessin_lisse"] = not self.canvas.lisse
        self.canvas.lisse = a["dessin_lisse"] and rendu.PILLOW
        self.canvas.c.delete("all")
        self.canvas._item = None
        self.var_lisse.set(self.canvas.lisse)
        sauver_json(F_CONFIG, self.cfg)
        self._message(self.t("Smooth drawing on" if self.canvas.lisse else "Smooth drawing off"), 3)

    def _debut_glisser(self, e):
        self._dx, self._dy = e.x, e.y
        self._sur_bouton = False
        self._averti = False
        for x1, y1, x2, y2, action in getattr(self, "boutons", []):
            if x1 <= e.x <= x2 and y1 <= e.y <= y2:
                self._sur_bouton = True
                action()
                return

    def _glisser(self, e):
        if getattr(self, "_sur_bouton", False):
            return
        if self._verrouillee():
            if abs(e.x - self._dx) + abs(e.y - self._dy) > 12 and not self._averti:
                self._averti = True
                self._message(self.t("Position locked: right-click to unlock"), 3)
            return
        x = self.root.winfo_x() + e.x - self._dx
        y = self.root.winfo_y() + e.y - self._dy
        self.root.geometry(f"+{x}+{y}")

    def _verrouillee(self):
        return bool(self.cfg["affichage"].get("verrou", True))

    def _basculer_verrou(self):
        a = self.cfg["affichage"]
        if not self._verrouillee():
            a["x"], a["y"] = self.root.winfo_x(), self.root.winfo_y()
            a["verrou"] = True
            texte = "Position locked"
        else:
            a["verrou"] = False
            texte = "Position unlocked: drag to move"
        self.var_verrou.set(self._verrouillee())
        sauver_json(F_CONFIG, self.cfg)
        self._message(self.t(texte), 3)

    def _garder_position(self):
        """Toutes les 2 s : si Windows ou iRacing a deplace la fenetre, elle revient a sa place.
        Seulement la fenetre de l'overlay : rien n'est envoye a iRacing."""
        try:
            if self._verrouillee() and self.root.winfo_viewable() and not menu_ouvert():     # un menu ouvert reste devant
                a = self.cfg["affichage"]
                if (self.root.winfo_x(), self.root.winfo_y()) != (a["x"], a["y"]):
                    self.root.geometry(f"+{a['x']}+{a['y']}")
                    self.root.update_idletasks()
                    self.root.lift()
                self.root.attributes("-topmost", True)
        except tk.TclError:
            pass
        self.root.after(2000, self._garder_position)
        self.root.after(250, self._surveiller_devant)

    def _sauver_position(self):
        a = self.cfg["affichage"]
        if not self._verrouillee():
            a["x"], a["y"] = self.root.winfo_x(), self.root.winfo_y()
        a["echelle"] = round(self.ech, 2)
        a["opacite"] = self.alpha
        a["langue"] = self.langue
        sauver_json(F_CONFIG, self.cfg)

    def _choisir_langue(self, langue):
        self.langue = langue
        self._sauver_position()
        self._construire_menu()
        self._message(self.t("Language: English"), 3)

    def _menu(self, e):
        self.menu.tk_popup(e.x_root, e.y_root)

    # ---------------------------------------------------- silhouette de la voiture
    def _choix_silhouette(self):
        v = self.cfg["affichage"].get("silhouette", "auto")
        return v if v in ("auto",) + dessin_voiture.CATEGORIES else "auto"

    def _silhouette(self, idx):
        """Categorie d'une voiture d'apres DriverInfo (nom, dossier, classe). Inconnue -> la votre."""
        cat = dessin_voiture.categorie(self.src.infos().get(idx, ""))
        return cat or self._silhouette_joueur()

    def _silhouette_joueur(self):
        choix = self._choix_silhouette()
        if choix != "auto":
            return choix
        return dessin_voiture.categorie(self.src.infos().get(self.src.get("PlayerCarIdx"), ""), self.voiture) or "gt"

    def _nom_silhouette(self, cle):
        return self.t(dict(NOMS_SILHOUETTES).get(cle, "GT (GT3, GT4, Porsche Cup)"))

    def _choisir_silhouette(self, cle):
        self.cfg["affichage"]["silhouette"] = cle
        self.var_sil.set(cle)
        sauver_json(F_CONFIG, self.cfg)
        if cle == "auto":
            self._message(self.t("Car shape: {n} (automatic)", n=self._nom_silhouette(self._silhouette_joueur())), 4)
        else:
            self._message(self.t("Car shape: {n}", n=self._nom_silhouette(cle)), 4)

    def _basculer_cote(self):
        a = self.cfg["affichage"]
        a["voiture_cote"] = not a.get("voiture_cote", True)
        self.var_cote.set(a["voiture_cote"])
        sauver_json(F_CONFIG, self.cfg)
        self._message(self.t("Car alongside on" if a["voiture_cote"] else "Car alongside off"), 3)

    def _basculer_asp(self):
        r = self.cfg["aspiration"]
        r["actif"] = not r.get("actif", True)
        self.var_asp.set(r["actif"])
        sauver_json(F_CONFIG, self.cfg)
        self._message(self.t("Slipstream on" if r["actif"] else "Slipstream off"), 3)

    def _basculer_vent(self, cle):
        v = self.cfg["vent"]
        v[cle] = not v.get(cle, False)
        (self.var_face if cle == "inverser_face_arriere" else self.var_lr).set(v[cle])
        sauver_json(F_CONFIG, self.cfg)
        self._vx = self._vy = None
        if cle == "inverser_face_arriere":
            self._message(self.t("Head / tail flipped" if v[cle] else "Head / tail: normal"), 3)
        else:
            self._message(self.t("Left / right flipped" if v[cle] else "Left / right: normal"), 3)

    def _surveiller_devant(self):
        """Toutes les 0,25 s : une deuxieme copie a-t-elle demande de ramener l'overlay devant ?"""
        if self._demande_devant:
            self._demande_devant = False
            self._ramener_devant()
        self.root.after(250, self._surveiller_devant)

    def _ramener_devant(self):
        """Ramene la fenetre de l'overlay au premier plan (seulement notre fenetre, rien vers iRacing)."""
        try:
            if self.visib.cache or self.visib.actif:
                # lance a la main : on le veut visible tout de suite, meme si iRacing n'est pas ouvert
                self.visib.actif = False
                if self.visib.cache:
                    self.visib._montrer()
            if self.root.state() != "normal":
                self.root.deiconify()
                self.root.overrideredirect(True)
            a = self.cfg["affichage"]
            self.root.geometry(f"+{a['x']}+{a['y']}")
            self.root.attributes("-topmost", True)
            self.root.lift()
            try:
                self.root.focus_force()
            except tk.TclError:
                pass
            barre_taches.montrer_dans_barre(self.root)
            self._message(self.t("Already open: brought to the front"), 4)
        except tk.TclError:
            pass

    def _message(self, texte, duree=4.0):
        self.message = (texte, time.time() + duree)

    def _diag(self, texte):
        if self.demo:
            return
        try:
            if os.path.exists(F_DIAG) and os.path.getsize(F_DIAG) > 500_000:
                return
            with open(F_DIAG, "a", encoding="utf-8") as f:
                f.write(f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}  {texte}\n")
        except OSError:
            pass

    def quitter(self):
        self._sauver_position()
        self.root.destroy()

    # ------------------------------------------------------------ mise a jour
    def _debut_maj(self):
        self._annoncer_maj()
        if self.maj.lancer():
            self.root.after(1000, self._suivre_maj, 30)

    def _suivre_maj(self, essais):
        if self.maj.termine():
            sauver_json(F_CONFIG, self.cfg)
            self._annoncer_maj()
        elif essais > 0:
            self.root.after(1000, self._suivre_maj, essais - 1)

    def _annoncer_maj(self, silencieux=False):
        d = self.maj.disponible()
        try:
            self.menu.entryconfig(self._menu_maj, label=(self.t("Update available: version {v} (open the page)", v=d[0])
                                                          if d else self.t("Update: open the releases page")))
        except tk.TclError:
            pass
        if d and not silencieux:
            self._message(self.t("New version {v} available (right-click)", v=d[0]), 8)

    def _basculer_maj(self):
        self.maj.r["actif"] = not self.maj.r.get("actif", True)
        self.var_maj.set(self.maj.r["actif"])
        sauver_json(F_CONFIG, self.cfg)
        if self.maj.r["actif"]:
            self._message(self.t("Updates: check on"), 3)
            if self.maj.lancer(force=True):
                self.root.after(1000, self._suivre_maj, 30)
        else:
            self._message(self.t("Updates: check off"), 3)
            self._annoncer_maj()

    # ------------------------------------------------------------ boucle
    def demarrer(self):
        self.root.after(100, self._boucle)
        self.root.after(2000, self._garder_position)
        garder_devant(self.root)              # version 0.3.8
        self.root.after(8000, self._debut_maj)
        self.root.mainloop()

    def _boucle(self):
        """0.3.10 : la prochaine image est toujours programmee, meme apres une erreur."""
        delai = 33
        t = time.perf_counter()
        if self._t_boucle is not None:
            self._arret_max = max(self._arret_max, t - self._t_boucle)
        try:
            try:
                self._etape()
            except Exception as e:
                self._noter_erreur("ERROR", e)
            self.visib.mettre_a_jour(self.connecte)
            if self.visib.cache:
                delai = 500
                self._t_boucle = None
            else:
                self._dessiner()
                self._t_boucle = t
        except Exception as e:
            self._noter_erreur("ERROR drawing", e)
        finally:
            self.root.after(delai, self._boucle)

    def _noter_erreur(self, genre, e):
        """Une erreur repetee est notee 1 fois sur 300 (environ 10 s), pour ne pas ralentir."""
        self._erreurs += 1
        if self._erreurs % 300 == 1:
            self._diag(f"{genre} {e!r} (total {self._erreurs})")
            print("Erreur :", repr(e))

    def _etape(self):
        self.connecte = bool(self.src.actualiser())
        if not self.connecte:
            self.vent = None
            self.cote.reinitialiser()
            return
        maint = time.time()
        if maint - self._t_vp > 1:
            self._t_vp = maint
            vp = self.src.voiture_piste()
            if all(vp) and vp != (self.voiture, self.piste):
                self.voiture, self.piste = vp
                if not self.demo:
                    self.asp.reinitialiser()
                if vp[0] and self._choix_silhouette() == "auto":
                    self._message(self.t("Car shape: {n} (automatic)",
                                         n=self._nom_silhouette(self._silhouette_joueur())), 4)
        wd, wv, yaw = self.src.get("WindDir"), self.src.get("WindVel"), self.src.get("YawNorth")
        if wd is None or wv is None or yaw is None:
            if maint - self._t_vent > 2.0:      # 0.3.10 : une seule lecture ratee n'efface plus l'ecran
                self.vent = None
            return
        self._t_vent = maint
        rel = math.degrees(wd - yaw)
        if self.cfg["vent"].get("inverser_face_arriere"):
            rel += 180.0
        if self.cfg["vent"].get("inverser_gauche_droite"):
            rel = -rel
        rel = (rel + 180.0) % 360.0 - 180.0
        # lissage (vecteur unitaire, pour passer proprement de -180 a +180)
        ux, uy = math.sin(math.radians(rel)), math.cos(math.radians(rel))
        if self._vx is None:
            self._vx, self._vy = ux, uy
        else:
            self._vx += 0.25 * (ux - self._vx)
            self._vy += 0.25 * (uy - self._vy)
        self.vent = (math.degrees(math.atan2(self._vx, self._vy)), wv * 3.6, math.degrees(wd) % 360.0)
        self._indicateur(rel, yaw, maint)
        if self.cfg["aspiration"].get("actif", True):
            self.asp.mesurer(self.src, self.src.longueur_piste_km(), self.src.pace_cars())
        else:
            self.asp.etat = None
        if self.cfg["affichage"].get("voiture_cote", True):
            avant = {k: v["n"] for k, v in self.cote.etat.items()}
            self.cote.mesurer(self.src, self.src.longueur_piste_km(), self.src.pace_cars(), maint)
            apres = {k: v["n"] for k, v in self.cote.etat.items()}
            if apres != avant and not self.demo:
                self._diag("alongside " + (", ".join(
                    f"{'left' if k == 'g' else 'right'} x{v['n']} car {v['idx']} {v['m']:+.1f} m"
                    for k, v in self.cote.etat.items()) or "none") + f" | CarLeftRight {self.src.get('CarLeftRight')}")
            if self.cote.etat and self.asp.etat is not None:      # a cote = pas d'aspiration
                self.asp.etat["cote_a_cote"] = True
                self.asp.etat["niveau"] = 0
        elif self.cote.etat:
            self.cote.reinitialiser()
        if maint - self._t_diag > 30:
            self._t_diag = maint
            self._diag(f"wind WindDir {math.degrees(wd) % 360:.0f} deg ({self._cardinal(math.degrees(wd))}) "
                       f"WindVel {wv * 3.6:.1f} km/h | YawNorth {math.degrees(yaw) % 360:.0f} deg | "
                       f"relative {rel:+.0f} deg | session {self.src.vent_session()} | "
                       f"speed {(self.src.get('Speed') or 0) * 3.6:.0f} km/h | "
                       f"drawing {getattr(self, '_t_dessin', 0):.1f} ms ({'smooth' if self.canvas.lisse else 'basic'}) "
                       f"| Windows scale {self.dpi * 100:.0f} %")
            if not self.demo:
                ea = self.asp.etat or {}
                self._diag(f"health | longest display stop {self._arret_max * 1000:.0f} ms | errors {self._erreurs} | "
                           f"session reads missed {self.src.session.rates} | disconnections {self.src.coupures} | "
                           f"track {self.src.longueur_piste_km()} km | cars {len(self.src.numeros())} | "
                           f"slipstream level {ea.get('niveau')} gap {ea.get('ecart_s')} s slow {ea.get('lent')} "
                           f"alongside {ea.get('cote_a_cote')}")
                self._arret_max = 0.0
            # valeurs brutes de la meteo, telles que le SDK les donne (pour verifier l'echelle de la pluie)
            def brut(nom):
                v = self.src.get(nom)
                return "n/a" if v is None else (f"{v:.3f}" if isinstance(v, float) else str(v))
            self._diag(f"weather raw | Precipitation {brut('Precipitation')} | TrackWetness {brut('TrackWetness')} | "
                       f"WeatherDeclaredWet {brut('WeatherDeclaredWet')} | TrackTempCrew {brut('TrackTempCrew')} | "
                       f"TrackTemp {brut('TrackTemp')} | AirTemp {brut('AirTemp')} | Skies {brut('Skies')} | "
                       f"SolarAltitude {brut('SolarAltitude')} | indicator {self.indic} | picture {self._meteo_dessin()} | shown: rain {'n/a' if self._pluie_pct() is None else f'{self._pluie_pct():.0f} %'}")

    # 0.3.7 : indicateur Face / Arriere / Cote, change seulement en ligne droite
    INDIC_DELAI_S = 2.0          # le nouvel etat doit durer 2 s avant d'etre affiche
    INDIC_ROTATION_MAX = 4.0     # degres par seconde : au-dessus, la voiture tourne (virage)
    INDIC_MARGE = 10.0           # degres de marge autour des limites (evite le va-et-vient)
    INDIC_VENT_MIN = 8.0         # km/h : en dessous, aucun dessin (sauf pluie ou nuage calme)
    INDIC_VENT_CALME = 8.0       # km/h : jour sans pluie, ciel degage, moins de 8 km/h -> nuage souriant sans souffle

    @staticmethod
    def _secteur_indic(rel, actuel=None, marge=0.0):
        """Face : vent a moins de 45 degres du nez. Arriere : a plus de 135 degres. Sinon cote.
        rel > 0 = vent qui vient de la droite. Avec une marge, l'etat actuel est garde pres des limites."""
        a = abs(rel)
        if actuel == "head" and a <= 45 + marge:
            return "head"
        if actuel == "tail" and a >= 135 - marge:
            return "tail"
        if actuel in ("left", "right") and 45 - marge < a < 135 + marge and (rel < 0) == (actuel == "left"):
            return actuel
        if a <= 45:
            return "head"
        if a >= 135:
            return "tail"
        return "right" if rel > 0 else "left"

    def _indicateur(self, rel, yaw, maint):
        """Lecture seule : rel = vent par rapport au nez (non lisse), yaw = YawNorth.
        La rotation vient de YawRate (SDK) ou, a defaut, de la variation de YawNorth."""
        rot = self.src.get("YawRate")
        if isinstance(rot, (int, float)):
            rot = abs(math.degrees(rot))
        elif self._yaw_prec is not None and maint > self._yaw_prec[1]:
            d = (math.degrees(yaw - self._yaw_prec[0]) + 180.0) % 360.0 - 180.0
            rot = abs(d) / (maint - self._yaw_prec[1])
        else:
            rot = 0.0
        self._yaw_prec = (yaw, maint)
        vitesse = (self.src.get("Speed") or 0.0) * 3.6
        if rot <= self.INDIC_ROTATION_MAX and vitesse > 40:
            self._t_droit = self._t_droit or maint
        else:
            self._t_droit = 0.0
        nouveau = self._secteur_indic(rel, self.indic, self.INDIC_MARGE)
        if self.indic is None:
            self.indic = nouveau          # premiere lecture : affichee tout de suite
            self._indic_cand = (None, 0.0)
            return
        if nouveau == self.indic:
            self._indic_cand = (None, 0.0)
            return
        if not self._t_droit:
            self._indic_cand = (None, 0.0)   # en virage : on garde l'etat affiche
            return
        cand, t0 = self._indic_cand
        if cand != nouveau:
            self._indic_cand = (nouveau, maint)
        elif maint - t0 >= self.INDIC_DELAI_S:
            self.indic = nouveau
            self._indic_cand = (None, 0.0)

    def _meteo_dessin(self):
        """Toujours un nuage : c'est un repere visuel qui se lit plus vite que des mots.
        Pluie qui tombe maintenant (Precipitation) -> nuage gris avec pluie.
        Ciel tres nuageux ou couvert (Skies 2 ou 3) -> nuage gris.
        Nuit (SolarAltitude negative) -> nuage gris (pas de soleil la nuit).
        Sinon (ciel degage, peu nuageux, ou ciel non donne par iRacing) -> nuage avec soleil."""
        pct = self._pluie_pct()
        if pct is not None and pct >= 1:
            return "pluie"
        ciel = self.src.get("Skies")
        if isinstance(ciel, (int, float)) and not isinstance(ciel, bool) and 2 <= ciel <= 3:
            return "nuageux"
        sol = self.src.get("SolarAltitude")
        if isinstance(sol, (int, float)) and not isinstance(sol, bool) and sol < 0:
            return "nuageux"
        return "soleil"

    def _image(self, nom, hauteur):
        if not rendu.PILLOW:
            return None
        cle = (nom, int(hauteur))
        if cle not in self._images:
            try:
                from PIL import Image
                im = Image.open(os.path.join(D_IMAGES, f"meteo_{nom}.png")).convert("RGBA")
                # dans une boite de 64 de large x 76 de haut (x echelle) : ni sur le faisceau, ni sur la jauge
                f = min(hauteur / im.height, hauteur * 0.84 / im.width)
                taille = (max(1, int(round(im.width * f))), max(1, int(round(im.height * f))))
                self._images[cle] = im.resize(taille, Image.LANCZOS)
            except Exception as e:
                self._diag(f"image {nom}: {e!r}")
                self._images[cle] = None
        return self._images[cle]

    def _dessiner_indicateur(self, kmh, calme):
        """En haut a droite, sous la pluie : dessin meteo (vent >= 8 km/h, ou pluie a toute vitesse de vent), mot, km/h."""
        if self.indic is None:
            return
        c, s = self.canvas, self.echelle
        cx = 226                  # 0.3.9 : sous "Pluie", pour laisser la place a la voiture de droite
        kmh_aff = round(kmh)      # les seuils suivent le chiffre affiche (7,6 km/h affiche 8 = 8 km/h)
        if calme:
            mot, coul = self.t("CALM"), self.GRIS
        else:
            mot = self.t({"head": "HEAD", "tail": "TAIL", "left": "SIDE L", "right": "SIDE R"}[self.indic])
            coul = self.TITRE_VENT if kmh_aff >= self.INDIC_VENT_MIN else self.GRIS
        # toujours un nuage. Vent sous 8 km/h : nuage souriant qui ne souffle pas (avec soleil ou gris).
        nom = self._meteo_dessin()
        if nom == "soleil" and kmh_aff < self.INDIC_VENT_CALME:
            nom = "calme"
        elif nom == "nuageux" and kmh_aff < self.INDIC_VENT_CALME:
            nom = "calme_gris"
        if nom:
            h = 60 * s
            im = self._image(nom, h)
            if im is not None:
                c.coller_image(cx * s - im.width / 2, 114 * s - im.height, im, (nom, im.size))
        c.create_text(cx * s, 124 * s, text=mot, font=(POLICE, int(12 * s), "bold"), fill="#05070a")
        c.create_text(cx * s, 123 * s, text=mot, font=(POLICE, int(12 * s), "bold"), fill=coul)
        c.create_text(cx * s, 139 * s, text=f"{kmh:.0f} km/h", font=(POLICE, int(9 * s), "bold"), fill=self.TEXTE)

    def _cardinal(self, deg):
        return POINTS_CARDINAUX[self.langue][int(((deg % 360) + 22.5) // 45) % 8]

    # ------------------------------------------------------------ dessin
    def _tr(self, cx, cy):
        s, k = self.echelle, self.K
        return lambda x, y: ((cx + x * k) * s, (cy + y * k) * s)

    def _rrect(self, x1, y1, x2, y2, r, **kw):
        r = min(r, (x2 - x1) / 2, (y2 - y1) / 2)
        pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
               x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
        return self.canvas.create_polygon(pts, smooth=True, **kw)

    def _pastille(self, x, y, texte, couleur, gras=False):
        c, s = self.canvas, self.echelle
        t = c.create_text(x * s, y * s, text=texte, fill=couleur, font=(POLICE, int(9 * s), "bold" if gras else "normal"))
        x1, y1, x2, y2 = c.bbox(t)
        r = self._rrect(x1 - 5 * s, y1 - 2 * s, x2 + 5 * s, y2 + 2 * s, 4 * s, fill="#0b0e12", outline=self.TRAIT)
        c.tag_raise(t, r)

    def _dessiner(self):
        t0 = time.perf_counter()
        self.canvas.debut(self.W, self.H, self.ZONE)
        try:
            self._dessiner_contenu()
        finally:
            self.canvas.fin()
        # temps de dessin moyen (pour diagnostic.txt : verifier que l'overlay reste leger)
        dt = (time.perf_counter() - t0) * 1000
        self._t_dessin = dt if not hasattr(self, "_t_dessin") else self._t_dessin + 0.05 * (dt - self._t_dessin)
        # garde-fou : si le dessin lisse prend trop de temps (ordinateur tres occupe), on revient
        # au dessin de base pour ne jamais voler d'images par seconde a iRacing
        if self.canvas.lisse:
            self._lent = getattr(self, "_lent", 0) + 1 if self._t_dessin > 25 else 0
            if self._lent > 300:                                  # environ 10 s de suite
                self._lent = 0
                self.canvas.lisse = False
                self.canvas.c.delete("all")
                self.canvas._item = None
                if hasattr(self, "var_lisse"):
                    self.var_lisse.set(False)
                self._message(self.t("Smooth drawing off: computer too busy"), 6)

    def _dessiner_contenu(self):
        c, s = self.canvas, self.echelle
        if not self.connecte or self.vent is None:
            self._entete()
            c.create_text(self.W / 2, self.H / 2, text=self.t("Waiting for iRacing..."), fill=self.GRIS,
                          font=(POLICE, int(12 * s), "bold"))
            return
        rel, kmh, wd_deg = self.vent
        e = self.asp.etat
        calme = kmh < 2.0
        tr = self._tr(self.CX, self.CY)
        # voiture devant (si assez proche pour etre dessinee)
        devant = None
        if e and e.get("ecart_s") is not None and e["ecart_s"] < 1.5 and not e["cote_a_cote"]:
            g = min(e["ecart_s"], 1.2) / 1.2
            ecart_d = 14 + g * 150                       # ecart dessine (pas a l'echelle)
            yc = -(280 + ecart_d)
            arriere = yc + 140
            longueur = ecart_d + 330 if e["niveau"] else ecart_d * 0.55
            devant = (yc, arriere, longueur, ecart_d)
        # aucune couleur sans aspiration : le sillage n'est dessine que s'il y a une vraie aspiration
        aspire = bool(devant) and bool(e["niveau"]) and not e.get("lent")
        if aspire:
            self._sillage(tr, devant[1], devant[2], self._coul_asp(e), True)
        # lignes d'air
        sil = (devant[1], devant[1] + devant[2]) if aspire else None
        lignes = bool(self.cfg["affichage"].get("lignes_vent", False))
        if lignes:
            self._lignes(tr, 0.0 if calme else rel, calme, sil, self._coul_asp(e) if aspire else None)
        if devant:
            num = self.src.numeros().get(e["idx"], "")
            dessin_voiture.dessiner(c, self._tr(self.CX, self.CY + devant[0] * self.K), self.K * s,
                                    carrosserie="#4a6fa5", bord="#8fb3e6", numero=num,
                                    silhouette=self._silhouette(e["idx"]))
        dessin_voiture.dessiner(c, tr, self.K * s, numero=self.src.numeros().get(self.src.get("PlayerCarIdx"), "7"),
                                silhouette=self._silhouette_joueur())
        self._voitures_cote()
        if lignes and not calme:
            self._cote_frappe(tr, rel, kmh)
        if devant:
            yc, arriere, longueur, ecart_d = devant
            y_haut = self.CY + arriere * self.K
            y_bas = self.CY - 140 * self.K
            c.create_line(58 * s, (y_haut + 2) * s, 58 * s, (y_bas - 2) * s, fill=self.GRIS, dash=(3, 3))
            self._pastille(58, (y_haut + y_bas) / 2, f"{e['ecart_m']:.0f} m", self.TEXTE, gras=True)
            # sous la ligne meteo du haut, pour ne jamais la chevaucher
            self._pastille(40, max(62, self.CY + devant[0] * self.K), self.t("ahead"), "#8fb3e6")
        self._pastille(26 if "g" in self.cote.etat else 40, self.CY, self.t("you"), "#ffb066")
        if e is not None:
            self._jauge(e)
        self._meteo()
        self._dessiner_indicateur(kmh, calme)
        self._entete()
        self._textes(rel, kmh, wd_deg, calme, e)

    def _meteo(self):
        """0.3.4 : coin haut gauche = temperature de la piste, coin haut droit = pluie maintenant.
        Lecture seule du SDK : TrackTempCrew (ou TrackTemp) et Precipitation (pluie a la ligne
        de depart/arrivee). iRacing ne publie pas de prevision : c'est la pluie qui tombe maintenant,
        avec une petite fleche si elle augmente ou diminue depuis environ 2 minutes."""
        if not self.cfg["affichage"].get("meteo_coins", True):
            return
        c, s = self.canvas, self.echelle
        y = 42
        f = (POLICE, int(9 * s), "bold")
        temp = self.src.get("TrackTempCrew")
        if temp is None:
            temp = self.src.get("TrackTemp")
        if isinstance(temp, (int, float)) and -40 < temp < 90:
            c.create_text(8 * s, y * s, anchor="w", font=f, fill=self.TEXTE,
                          text=self.t("Track {t} °C", t=f"{temp:.0f}"))
        pct = self._pluie_pct()
        if pct is not None:
            # tendance : comparaison avec la valeur d'il y a environ 2 minutes
            maint = time.time()
            hist = getattr(self, "_hist_pluie", None)
            if hist is None:
                hist = self._hist_pluie = []
            if not hist or maint - hist[-1][0] > 5:
                hist.append((maint, pct))
                while hist and maint - hist[0][0] > 130:
                    hist.pop(0)
            fleche = ""
            if len(hist) > 1 and maint - hist[0][0] > 60:
                d = pct - hist[0][1]
                fleche = " \u2191" if d > 2 else " \u2193" if d < -2 else ""
            coul = self.GRIS if pct < 1 else self.TITRE_VENT
            c.create_text((self.W0 - 8) * s, y * s, anchor="e", font=f, fill=coul,
                          text=self.t("Rain {p} %", p=f"{pct:.0f}") + fleche)

    def _pluie_pct(self):
        """Precipitation du SDK : fraction de 0 a 1 (0,27 = 27 %), comme Throttle ou RelativeHumidity."""
        v = self.src.get("Precipitation")
        if not isinstance(v, (int, float)) or v < 0:
            return None
        return min(100.0, v * 100.0)

    def _basculer_meteo(self):
        a = self.cfg["affichage"]
        a["meteo_coins"] = not a.get("meteo_coins", True)
        self.var_meteo.set(a["meteo_coins"])
        sauver_json(F_CONFIG, self.cfg)

    # largeur du sillage dessine (demi-largeur au debut et a la fin, unites du dessin de voiture)
    SILLAGE_L0, SILLAGE_L1 = 48, 100

    @staticmethod
    def _melange(c1, c2, t):
        a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
        b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
        return "#%02x%02x%02x" % tuple(int(round(x + (y - x) * t)) for x, y in zip(a, b))

    def _coul_asp(self, e):
        """Couleur de l'aspiration selon l'ecart : jaune (faible) -> orange -> rouge (forte).
        Si l'option est coupee : le vert d'avant."""
        if not self.cfg["aspiration"].get("couleurs_chaleur", True):
            return self.VERT
        ec = e.get("ecart_s") if e else None
        faible = self.cfg["aspiration"].get("faible_s", 1.0)
        if ec is None:
            return "#ffd23f"
        t = min(max((faible - ec) / max(0.05, faible - 0.2), 0.0), 1.0)   # 0 a 1,0 s ... 1 a 0,2 s
        if t < 0.5:
            return self._melange("#ffd23f", "#ff8c1a", t / 0.5)              # jaune -> orange
        return self._melange("#ff8c1a", "#ff3030", (t - 0.5) / 0.5)          # orange -> rouge

    COTE_X = 63                # ecart de cote dessine : toujours le meme (iRacing ne le donne pas)
    COTE_PX_M = 24.0           # pixels par metre devant / derriere (longueur d'une voiture : environ 4,7 m)
    COTE_MAX_AVANT = 30.0      # reste sous le nuage
    COTE_MAX_ARRIERE = 55.0

    def _voitures_cote(self):
        """0.3.9 : voiture(s) rouge(s) a cote de la votre. Dessin fixe, sans clignotement."""
        etat = self.cote.etat
        for k in [k for k in self._cote_y if k not in etat]:
            del self._cote_y[k]
        for k, v in etat.items():
            cible = max(-self.COTE_MAX_AVANT, min(self.COTE_MAX_ARRIERE, -v["m"] * self.COTE_PX_M))
            y = self._cote_y.get(k)
            y = self._cote_y[k] = cible if y is None else y + 0.3 * (cible - y)
            num = self.src.numeros().get(v["idx"], "") if v["idx"] is not None and y < 18 else ""
            dessin_voiture.dessiner(self.canvas, self._tr(self.CX + (-self.COTE_X if k == "g" else self.COTE_X), self.CY + y),
                                    self.K * self.echelle, carrosserie="#c01818", bord="#ff6a6a", numero=num,
                                    silhouette=self._silhouette(v["idx"]) if v["idx"] is not None else "gt")

    def _texte_cote(self):
        etat = self.cote.etat
        if len(etat) == 2:
            return self.t("Cars on both sides")
        if "g" in etat:
            return self.t("2 cars on the left" if etat["g"]["n"] > 1 else "Car on the left")
        if "d" in etat:
            return self.t("2 cars on the right" if etat["d"]["n"] > 1 else "Car on the right")
        return ""

    def _sillage(self, tr, y0, longueur, coul_asp=None, actif=True):
        """Zone d'air calme derriere la voiture devant : couleur de l'aspiration, qui s'estompe."""
        c = self.canvas
        coul_asp = coul_asp or self.VERT
        # degrade doux en 12 bandes : vif pres de la voiture devant, puis vers le fond
        n = 12
        vif = 0.12 if actif else 0.6                    # hors aspiration : plus pale
        couleurs = [self._melange(coul_asp, self.ZONE, vif + (0.72 - vif) * (i / (n - 1)) ** 1.4) for i in range(n)]
        L0, L1 = self.SILLAGE_L0, self.SILLAGE_L1
        for i, coul in enumerate(couleurs):
            a, b = y0 + longueur * i / n, y0 + longueur * (i + 1) / n
            wa, wb = L0 + (L1 - L0) * i / n, L0 + (L1 - L0) * (i + 1) / n
            pts = [*tr(-wa, a), *tr(wa, a), *tr(wb, b), *tr(-wb, b)]
            c.create_polygon(pts, fill=coul, outline="")
        s = self.echelle
        for i in range(4):
            yy = y0 + 30 + i * 34
            if yy > y0 + longueur - 30:
                break
            xx = -12 if i % 2 else 12
            x1, y1 = tr(xx - 10, yy)
            x2, y2 = tr(xx + 10, yy + 6)
            c.create_arc(x1, y1 - 6 * s, x2, y2 + 6 * s, start=20, extent=250, style="arc",
                         outline=self._melange(coul_asp, "#ffffff", 0.25), width=max(1, int(1.3 * s)))

    def _lignes(self, tr, rel, calme, sillage, coul_asp=None):
        c, s = self.canvas, self.echelle
        # lignes d'air discretes (0.3, par defaut) : couleurs plus sombres et traits plus fins
        discret = self.cfg["affichage"].get("lignes_discretes", True)
        vive = "#4f9fc4" if discret else self.CYAN
        for d, pts in ecoulement.lignes(rel):
            proche = abs(d) < 100
            if calme:
                coul, larg, tiret = ("#203e4a" if discret else "#2f5566"), 1, (4, 5)
            elif proche:
                coul, larg, tiret = vive, max(1, round((1.1 if discret else 1.6) * s)), None
            else:
                coul, larg, tiret = ("#294b5c" if discret else "#3f6f86"), 1, (5, 4)
            ecran = [tr(x, y) for x, y in pts]
            ecran = [p for p in ecran if 30 * s <= p[1] <= self.HAUT_TEXTE * s + 4 and -5 <= p[0] <= self.W + 5]
            if len(ecran) < 2:
                continue
            # dans l'air calme de la voiture devant, la ligne devient pale
            morceaux, actuel, dedans = [], [], None
            for (x, y), (X, Y) in zip(pts, [tr(*p) for p in pts]):
                if not (30 * s <= Y <= self.HAUT_TEXTE * s + 4 and -5 <= X <= self.W + 5):
                    continue
                dans = bool(sillage) and sillage[0] <= y <= sillage[1] and \
                    abs(x) < self.SILLAGE_L0 + (self.SILLAGE_L1 - self.SILLAGE_L0) * (y - sillage[0]) / max(1, sillage[1] - sillage[0])
                if dedans is None or dans == dedans:
                    actuel.append((X, Y))
                else:
                    actuel.append((X, Y))
                    morceaux.append((dedans, actuel))
                    actuel = [(X, Y)]
                dedans = dans
            if actuel:
                morceaux.append((dedans, actuel))
            for dans, m in morceaux:
                if len(m) < 2:
                    continue
                coul_dans = self._melange(coul_asp or self.VERT, self.ZONE, 0.45 if discret else 0.3)
                kw = {"fill": coul_dans if dans else coul, "width": larg}
                if tiret and not dans:
                    kw["dash"] = tiret
                c.create_line(*[v for p in m for v in p], **kw)
            if proche and not calme and len(ecran) > 12:
                (x1, y1), (x2, y2) = ecran[4], ecran[6]
                c.create_line(x1, y1, x2, y2, fill=vive, width=larg, arrow="last",
                              arrowshape=(7 * s, 8 * s, 3 * s))

    def _cote_frappe(self, tr, rel, kmh):
        """0.3.3 : plus de contour en couleur. De minuscules fleches blanches arrivent sur le cote
        de la voiture que le vent frappe ; plus le vent est fort, plus elles sont longues."""
        import math
        c, s = self.canvas, self.echelle
        wx, wy = ecoulement.direction_air(rel)
        morceaux = dessin_voiture.contour_cote_frappe(wx, wy, ecart=4.0, seuil=0.6,
                                                      silhouette=self._silhouette_joueur())
        longueur = 14 if kmh < 8 else 19 if kmh < 18 else 24     # unites du dessin de voiture
        pas = 46                                                 # une fleche tous les 30 unites de contour
        coul = "#ffffff"
        larg = max(2, round(2.0 * s))
        fond = "#05070a"          # fin bord sombre : la fleche se voit sur la carrosserie comme sur le fond
        for m in morceaux:
            # points espaces regulierement le long du morceau, en evitant les extremites
            dist, total = [0.0], 0.0
            for a, b in zip(m, m[1:]):
                total += math.dist(a, b)
                dist.append(total)
            if total < 8:
                continue
            n = max(1, int(total // pas))
            for k in range(n):
                cible = total * (k + 0.5) / n
                idx = next(i for i, d in enumerate(dist) if d >= cible)
                px, py = m[idx]
                x1, y1 = tr(px - wx * longueur, py - wy * longueur)
                x2, y2 = tr(px, py)
                c.create_line(x1, y1, x2, y2, fill=fond, width=larg + 2 * s, arrow="last",
                              arrowshape=(9 * s, 10 * s, 5 * s), capstyle="round")
                c.create_line(x1, y1, x2, y2, fill=coul, width=larg, arrow="last",
                              arrowshape=(7 * s, 8 * s, 3.5 * s), capstyle="round")

    def _jauge(self, e):
        c, s = self.canvas, self.echelle
        x1, x2, y1, y2 = 276, 290, 66, 236
        self._rrect((x1 - 5) * s, (y1 - 6) * s, (x2 + 5) * s, (y2 + 24) * s, 5 * s, fill="#0b0e12", outline=self.TRAIT)
        c.create_rectangle(x1 * s, y1 * s, x2 * s, y2 * s, fill="#1c232c", outline="")
        niv = {0: 0.05, 1: 0.45, 2: 0.92}[e["niveau"]]
        if e["niveau"] == 0 and e.get("ecart_s") is not None and e["ecart_s"] < 2.0 and not e["cote_a_cote"]:
            niv = 0.12
        aspire = bool(e["niveau"]) and not e.get("lent")
        # sans aspiration : petit repere gris, aucune couleur
        coul = self._coul_asp(e) if aspire else "#3a4450"
        c.create_rectangle(x1 * s, (y2 - (y2 - y1) * niv) * s, x2 * s, y2 * s, fill=coul, outline="")
        c.create_text((x1 + x2) / 2 * s, (y2 + 12) * s, text=self.t("SLIP."), fill=self.GRIS, font=(POLICE, int(7 * s)))

    def _entete(self):
        c, s = self.canvas, self.echelle
        h = 30
        f = lambda t, g="bold": (POLICE, int(t * s), g)
        # place libre a gauche des boutons - et + (et de la pastille de mise a jour)
        limite = (self.W0 - 54 - (22 if self.maj.disponible() else 0) - 4) * s
        if self.demo:
            c.create_rectangle(0, 0, self.W, h * s, fill="#ff8c1a", outline="")
            x0, titre, coul1, coul2, taille, ecart = 10, "DEMO · PapaBinZ Wind & Draft", "#111", "#fff", 8, 4
        else:
            c.create_rectangle(0, 0, self.W, h * s, fill=self.PANNEAU, outline="")
            c.create_oval(10 * s, (h / 2 - 4.5) * s, 19 * s, (h / 2 + 4.5) * s,
                          fill="#2ecc71" if self.connecte else "#ff3b3b", outline="")
            x0, titre, taille, ecart = 25, "PapaBinZ Wind & Draft", 9, 5
            coul1, coul2 = ("#5fd4e6" if self.connecte else self.GRIS), self.TEXTE
        # le titre et "pour iRacing" rapetissent ensemble s'ils ne tiennent pas
        for tt in range(taille, 5, -1):
            t1 = c.create_text(x0 * s, h / 2 * s, anchor="w", text=titre, fill=coul1, font=f(tt))
            t2 = c.create_text(c.bbox(t1)[2] + ecart * s, h / 2 * s, anchor="w", text=self.t("for iRacing"),
                               fill=coul2, font=f(tt, "normal"))
            if c.bbox(t2)[2] <= limite or tt == 6:
                break
            c.delete(t1, t2)
        self.boutons = []
        x = self.W0 - 6
        for txt, action in (("+", lambda: self._zoom(0.05)), ("–", lambda: self._zoom(-0.05))):
            x1 = x - 22
            self._rrect(x1 * s, 4 * s, x * s, (h - 4) * s, 5 * s, fill="#e0761a" if self.demo else "#232a33",
                        outline="#111" if self.demo else "#3a4350")
            c.create_text((x1 + 11) * s, h / 2 * s, text=txt, fill="#111" if self.demo else "#fff", font=f(12))
            self.boutons.append((x1 * s, 4 * s, x * s, (h - 4) * s, action))
            x = x1 - 4
        if self.maj.disponible():
            # pastille bleue permanente : une nouvelle version existe (clic = page des versions)
            r, cx = 5, x - 9
            c.create_oval((cx - r) * s, (h / 2 - r) * s, (cx + r) * s, (h / 2 + r) * s,
                          fill="#5fd4e6", outline="#111" if self.demo else "#0b0e12", width=max(1, int(s)))
            self.boutons.append(((cx - 9) * s, 4 * s, (cx + 9) * s, (h - 4) * s, self.maj.ouvrir_page))

    def _texte_ajuste(self, x, y, texte, couleur, taille, graisse="normal"):
        """Draws a left-anchored line, shrinking the font until it fits inside the window."""
        c, s = self.canvas, self.echelle
        largeur_max = self.W - x - 8 * s
        t = None
        for tt in range(taille, 6, -1):
            if t is not None:
                c.delete(t)
            t = c.create_text(x, y, anchor="w", text=texte, fill=couleur, font=(POLICE, int(tt * s), graisse))
            b = c.bbox(t)
            if b and b[2] - b[0] <= largeur_max:
                break
        return t

    def _secteur(self, rel):
        a = abs(rel)
        cote = "left" if rel < 0 else "right"
        if a <= 30:
            return "head-on"
        if a <= 70:
            return "front " + cote
        if a <= 110:
            return "from the " + cote
        if a <= 150:
            return "rear " + cote
        return "tailwind"

    def _textes(self, rel, kmh, wd_deg, calme, e):
        c, s = self.canvas, self.echelle
        y0 = self.HAUT_TEXTE
        c.create_rectangle(0, y0 * s, self.W, self.H, fill="#141920", outline="")
        c.create_line(0, y0 * s, self.W, y0 * s, fill=self.TRAIT)
        f = lambda t, g="normal": (POLICE, int(t * s), g)
        x = 12 * s
        if calme:
            l1 = self.t("Calm wind")
            l2 = ""
        else:
            l1 = self.t("Wind {v} km/h · {d}", v=f"{kmh:.0f}", d=self.t(self._secteur(rel)))
            face = kmh * math.cos(math.radians(rel))
            lat = kmh * math.sin(math.radians(rel))
            p1 = self.t("Head {a} km/h", a=f"{face:.0f}") if face >= 0 else self.t("Tail {a} km/h", a=f"{-face:.0f}")
            p2 = self.t("Cross {c} km/h from the right" if lat >= 0 else "Cross {c} km/h from the left",
                        c=f"{abs(lat):.0f}")
            l2 = f"{p1} · {p2}"
        # titre du vent en bleu clair (couleur de l'air), pour ne pas le confondre avec le faisceau jaune
        self._texte_ajuste(x, (y0 + 16) * s, l1, self.TITRE_VENT, 13, "bold")
        self._texte_ajuste(x, (y0 + 36) * s, l2, self.GRIS, 9)
        # aspiration
        l3, c3, l4, c4 = "", self.GRIS, "", self.GRIS
        if e is not None:
            if e["cote_a_cote"]:
                l3 = self.t("Side by side: no slipstream")
            elif e["lent"]:
                l3 = self.t("Too slow for slipstream")
            elif e["niveau"]:
                cle = "Strong slipstream · {s} s ({m} m)" if e["niveau"] == 2 else "Light slipstream · {s} s ({m} m)"
                l3 = self.t(cle, s=self._sec(e["ecart_s"]), m=f"{e['ecart_m']:.0f}")
                c3 = self._coul_asp(e)
                if e.get("gain_kmh") is not None:
                    l4 = self.t("{g} km/h vs your clean-air laps", g=f"{e['gain_kmh']:+.0f}")
                    c4 = c3
                elif self.asp.tours_appris_pct() < 95:
                    l4 = self.t("Learning your clean-air speed: {p} %", p=f"{self.asp.tours_appris_pct():.0f}")
                if e["niveau"] == 2 and not l4:
                    l4 = self.t("Less front grip in corners (dirty air)")
            elif e.get("ecart_s") is not None and e["ecart_s"] < 60:
                l3 = self.t("Clean air · {s} s ({m} m) to #{n}", s=self._sec(e["ecart_s"]),
                            m=f"{e['ecart_m']:.0f}", n=self.src.numeros().get(e["idx"], "?"))
            else:
                l3 = self.t("Clean air")
        if not l4 and not calme:
            a = abs(rel)
            if kmh >= 8 and a <= 35:
                l4 = self.t("Headwind: less top speed")
            elif kmh >= 8 and a >= 145:
                l4 = self.t("Tailwind: brake a bit earlier")
            elif kmh >= 10 and 55 <= a <= 125:
                l4 = self.t("Crosswind: the car may drift {s}", s=self.t("left" if rel > 0 else "right"))
        cote = self._texte_cote()
        if cote:
            l3, c3 = cote, "#ff4a4a"
        self._texte_ajuste(x, (y0 + 60) * s, l3, c3, 13 if cote else 11, "bold")
        self._texte_ajuste(x, (y0 + 80) * s, l4, c4, 9)
        msg, fin = self.message
        if time.time() < fin:
            c.create_text(x, (y0 + 104) * s, anchor="w", text=msg, fill="#5fd4e6", font=f(9))
        else:
            info = self.t("From {p} · S/F line", p=self._cardinal(wd_deg))
            if self.src.get("IsOnTrack") is False:
                info = self.t("Get in the car to see the wind")
            c.create_text(x, (y0 + 104) * s, anchor="w", text=info, fill="#5c6670", font=f(8))

    def _sec(self, v):
        txt = f"{v:.2f}" if v < 1 else f"{v:.1f}"
        return txt.replace(".", ",") if self.langue in ("fr", "it") else txt


if __name__ == "__main__":
    demo = "--demo" in sys.argv
    auto = "--auto" in sys.argv
    sortie_sans_console(DOSSIER)
    if demo:
        # la demo garde ses propres reglages : elle ne touche pas a votre config.json
        F_CONFIG = os.path.join(DOSSIER, "demo_config.json")
    verrou = None
    if not demo:
        verrou = verrou_instance(47834)            # une seule copie a la fois (47831 Fuel, 47832 Tire, 47833 Race Engineer)
        if verrou is None:
            # deja ouvert : on ramene simplement la premiere copie devant, sans message
            if not demander_premier_plan(47834):
                avertir_deja_ouvert("PapaBinZ Wind & Draft")   # seulement si elle ne repond pas
            sys.exit(0)
    o = Overlay(demo=demo, auto=auto)
    if verrou is not None:
        ecouter_premier_plan(verrou, lambda: setattr(o, "_demande_devant", True))
    o.demarrer()
