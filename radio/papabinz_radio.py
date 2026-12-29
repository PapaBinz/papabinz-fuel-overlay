# -*- coding: utf-8 -*-
"""
PapaBinZ Radio - une voix qui vous parle en piste (iRacing)

Lecture SEULE : le SDK officiel d'iRacing (pyirsdk) et les chiffres deja affiches par
PapaBinZ Fuel et PapaBinZ Tire/Damage sur ce PC. Cette version n'envoie AUCUNE commande a
iRacing (ni puits, ni volant, ni pedales) et n'ecoute pas le micro.

  papabinz_radio.py          avec iRacing
  papabinz_radio.py --demo   une petite course inventee, sans iRacing
  papabinz_radio.py --tout   toutes les phrases de Mike dans la langue choisie, une apres l'autre
"""
import http.client
import json
import math
import os
import sys
import threading
import time
import tkinter as tk
from datetime import datetime

from aspiration import Aspiration, DEFAUT_ASPIRATION
from course import Course
from course_plus import Reperes
from infos_session import InfosSession
from lancement_auto import (Visibilite, avertir_deja_ouvert, demander_premier_plan,
                            ecouter_premier_plan, sortie_sans_console, verrou_instance)
from mike import Pneus, Puits, Spotter
from coach import Coach, est_pratique
import prenom
from phrases_en import PHRASES, NOMMES, Alternance, a_version_crue, joindre, sans_nom, version
from phrases_fr import FR, NIVEAUX
from premier_plan import garder_devant, menu_ouvert
from regles import ETAT_PUITS, SUJETS, File, Regles, nombre
from voix import Voix, duree

VERSION = "0.8.6"
PORT_VERROU = 47835
DOSSIER = os.path.dirname(os.path.abspath(__file__))
F_CONFIG = os.path.join(DOSSIER, "config.json")
F_DEFAUT = os.path.join(DOSSIER, "config_defaut.json")
F_PNEUS = os.path.join(DOSSIER, "temps_pneus.json")
F_REPERES = os.path.join(DOSSIER, "reperes_puits.json")
F_DIAG = os.path.join(DOSSIER, "diagnostic.txt")
WINDOWS = sys.platform.startswith("win")
VERTS = {"sp_libre", "sp_libre_g", "sp_libre_d", "lim_mis", "partez",
         "dr_vert", "pen_fini", "pen_leve", "ry_best", "ry_bon1", "ry_bon2", "po_gagne"}      # bonnes nouvelles : en vert
VALEURS_COURSE = ("SessionNum", "SessionTime", "SessionState", "SessionFlags", "SessionTimeRemain", "PlayerCarIdx",
                  "PlayerTrackSurface", "OnPitRoad", "Speed", "LapDistPct", "LapLastLapTime", "LapBestLapTime",
                  "Precipitation", "WeatherDeclaredWet", "CarIdxLapDistPct", "CarIdxLapCompleted", "CarIdxTrackSurface",
                  "CarIdxOnPitRoad", "CarIdxClass", "CarIdxLastLapTime", "CarIdxBestLapTime",
                  "TrackTempCrew", "TrackTemp", "AirTemp", "PlayerCarMyIncidentCount",
                  "PlayerCarTeamIncidentCount")
COACH_EXEMPLES = ("co_pret", "co_pv+co_p2+co_gaz", "co_pv+co_tard", "co_pv+co_tot", "co_pv+co_p3+co_fort", "co_pv+co_vite",
                  "co_pv+co_levee", "co_pv+co_glisse", "co_pv+co_abs", "co_mieux", "co_top", "co_reg",
                  "rg_ent+bb_54+vg_7", "rg_sous+bb_53+vg_7", "rg_tc+ts_3", "rg_ok", "rg_non+bb_54+vg_2")
POLICE = "Segoe UI" if WINDOWS else "helvetica"


def charger_json(chemin):
    try:
        with open(chemin, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def fusion(defaut, perso):
    out = dict(defaut)
    for k, v in (perso or {}).items():
        out[k] = fusion(defaut[k], v) if isinstance(v, dict) and isinstance(defaut.get(k), dict) else v
    return out


def voiture_proche(c, metres=40.0):
    """0.8 : une voiture en piste a moins de 40 m devant ou derriere : le coach se tait."""
    moi, p, L = c.get("PlayerCarIdx"), c.get("CarIdxLapDistPct"), c.get("longueur_m")
    if moi is None or not p or not L or c.get("LapDistPct") is None:
        return False
    surf, voie = c.get("CarIdxTrackSurface") or [], c.get("CarIdxOnPitRoad") or []
    for i, x in enumerate(p):
        if i == moi or x is None or x < 0 or i in (c.get("pace") or ()) or (i < len(voie) and voie[i]) \
                or (i < len(surf) and surf[i] == -1):
            continue
        d = abs(x - c["LapDistPct"]) % 1.0
        if min(d, 1.0 - d) * L < metres:
            return True
    return False


def infos_fuel(f):
    """0.6 : puits ouverts, alerte et duree d'arret prevue, tels que PapaBinZ Fuel les affiche."""
    f = f or {}
    return {"etat_puits": ETAT_PUITS.get(str((f.get("puits") or [""])[0]).split(" · ")[0].strip().upper()),
            "alerte_pit": bool(f.get("alerte_pit")), "arret_s": nombre((f.get("trafic") or {}).get("case"))}


# ============================================================ sources (lecture seulement)
class LecteurOverlay(threading.Thread):
    """Lit les chiffres d'un overlay PapaBinZ ouvert sur ce PC (127.0.0.1, rien ne sort du PC)."""

    def __init__(self, port, cle):
        super().__init__(daemon=True)
        self.port, self.cle = port, cle
        self._e, self._vu = None, 0.0

    def run(self):
        while True:
            try:
                c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=1.0)
                try:
                    c.request("GET", "/etat")
                    e = json.loads(c.getresponse().read().decode("utf-8")).get(self.cle)
                finally:
                    c.close()
                if isinstance(e, dict):
                    self._e, self._vu = e, time.time()
                time.sleep(0.25)
            except Exception:
                time.sleep(1.0)

    def lire(self):
        e = self._e
        maint = time.time()
        if not e or maint - self._vu > 3 or e.get("demo") or abs(maint - (e.get("t") or maint)) > 3:
            return None
        return e


class SourceIRacing:
    """SDK officiel (memoire partagee publique), meme lecture que PapaBinZ Wind & Draft 0.3.10."""

    def __init__(self, cfg):
        import irsdk
        self.ir = irsdk.IRSDK()
        self.cfg = cfg
        self.ok, self._essai, self._t_essai, self._vu, self._noms = False, None, 0.0, 0.0, set()
        self.session = InfosSession()
        self.session.demarrer()
        self.asp = Aspiration(dict(DEFAUT_ASPIRATION))
        self.fuel = LecteurOverlay(cfg["ports"]["fuel"], "carburant")
        self.pneus = LecteurOverlay(cfg["ports"]["pneus"], "pneus")
        self.fuel.start()
        self.pneus.start()

    def _connecter(self):
        try:
            if self.ir.startup():
                self._noms = set(self.ir.var_headers_names)
                self._vu = time.time()
                self.ok = True
        except Exception:
            pass

    def _connexion(self):
        maint = time.time()
        if self._essai is not None:
            if self._essai.is_alive():
                return False
            self._essai = None
        if self.ok:
            if self.ir.is_initialized and self.ir.is_connected:
                self._vu = maint
                self.ir.freeze_var_buffer_latest()
            elif maint - self._vu > 2.0:
                self.ir.shutdown()
                self.ok = False
        elif maint - self._t_essai >= 1.0:
            self._t_essai = maint
            self._essai = threading.Thread(target=self._connecter, daemon=True)
            self._essai.start()
        self.session.connexion(self.ok)
        return self.ok

    def get(self, nom):
        if nom not in self._noms:
            return None
        try:
            return self.ir[nom]
        except Exception:
            return None

    def lire(self):
        """(connecte, fuel, pneus, sdk)"""
        ok = self._connexion()
        f, p = self.fuel.lire(), self.pneus.lire()
        if not ok:
            return False, f, p, {}
        g = self.get
        genre = self.session.types.get(g("SessionNum"))
        sdk = {"en_piste": bool(g("IsOnTrack")) and genre is not None, "voie_puits": bool(g("OnPitRoad")),
               "vitesse": g("Speed"), "lateral": g("LatAccel"), "options_puits": g("PitSvFlags"),
               "litres": g("PitSvFuel"), "pluie": g("Precipitation"),
               "drapeau_vert": g("SessionState") == 4, "course": genre == "Race"}
        if self.cfg["radio"]["sujets"].get("aspiration") and sdk["en_piste"]:
            sdk["aspiration"] = self.asp.mesurer(self, self.session.longueur_km, self.session.pace)["niveau"]
        if sdk["en_piste"]:
            ses, num = self.session, g("SessionNum")
            c = {n: g(n) for n in VALEURS_COURSE}
            c.update(genre=genre, qualif="qual" in genre.lower(), pace=ses.pace, tours_total=ses.tours_total.get(num),
                     longueur_m=ses.longueur_km * 1000.0 if ses.longueur_km else None,
                     eco=bool(((f or {}).get("trafic") or {}).get("eco")), piste=ses.piste,
                     temps_classe=ses.temps_classe, limites_x=ses.limites_x, **infos_fuel(f))
            sdk["mike"] = c
        return True, f, p, sdk


class LecteurRapide:
    """0.4 : les valeurs de Mike, lues toutes les 50 ms avec sa propre connexion au SDK officiel."""

    def __init__(self, src):
        import irsdk
        self.ir, self.src = irsdk.IRSDK(), src
        self.ouvert, self._t_essai, self._noms, self._t_vu = False, 0.0, set(), 0.0

    def lire(self):
        m = time.time()
        if not self.src.ok:
            if self.ouvert:
                self.ir.shutdown()
                self.ouvert = False
            return {}
        if not self.ouvert:
            if m - self._t_essai < 1.0:
                return {}
            self._t_essai = m
            if not self.ir.startup():
                return {}
            self._noms, self.ouvert, self._t_vu = set(self.ir.var_headers_names), True, m
        if not (self.ir.is_initialized and self.ir.is_connected):
            if m - self._t_vu > 2.0:
                self.ir.shutdown()
                self.ouvert = False
            return {}
        self._t_vu = m
        self.ir.freeze_var_buffer_latest()
        g = lambda nom: self.ir[nom] if nom in self._noms else None
        ses = self.src.session
        d, pct = None, g("LapDistPct")
        if ses.boite is not None and ses.longueur_km and pct is not None and pct >= 0:
            d = ((ses.boite - pct) % 1.0) * ses.longueur_km * 1000.0
        moteur = g("EngineWarnings")
        a_limiteur = moteur is not None and "dcPitSpeedLimiterToggle" in self._noms
        return {"en_piste": bool(g("IsOnTrack")), "cotes": g("CarLeftRight"), "voie": g("OnPitRoad"),
                "vitesse": g("Speed"), "surface": g("PlayerTrackSurface"), "boite": g("PlayerCarInPitStall"),
                "limiteur": bool(int(moteur) & 0x10) if a_limiteur else None, "limite": ses.limite_ms,
                "d_boite": d, "actif": g("PitstopActive"), "statut": g("PlayerCarPitSvStatus"),
                "options": g("PitSvFlags"), "litres": g("PitSvFuel"), "fuel": g("FuelLevel"),
                "capacite": ses.capacite, "rep": g("PitRepairLeft"), "rep_opt": g("PitOptRepairLeft"),
                "voiture": ses.voiture,
                # 0.8 : pour le coach et les reglages au volant (lecture seulement)
                "session": g("SessionNum"), "genre": ses.types.get(g("SessionNum")), "piste": ses.piste, "pct": pct,
                "t": g("SessionTime"), "frein": g("Brake"), "gaz": g("Throttle"), "abs": g("BrakeABSactive"),
                "volant": g("SteeringWheelAngle"), "lacet": g("YawRate"), "lateral": g("LatAccel"),
                "drapeaux": g("SessionFlags"), "incidents": g("PlayerCarMyIncidentCount"),
                "m_frein": g("dcBrakeBias"), "m_tc": g("dcTractionControl")}


class SourceDemo:
    """Une petite course inventee, en quatre minutes, qui passe par les vraies regles de la radio."""
    FIN = 264

    def __init__(self, cfg):
        self.t0 = None
        cfg["radio"]["sujets"] = {k: k != "degats" for k, _n in SUJETS}       # reglages de la demo seulement
        cfg["radio"]["silence"] = False
        cfg["radio"].update(ecart_s=25, temps_tours=2, temp_min_s=20, perles_min=1.5)
        self.x = [0.53, 0.68, 0.40, 0.0]               # moi, devant, derriere (tours)
        self.t_x = None
        self.dernier = self.t_ligne = None

    def lire(self):
        self.t0 = self.t0 or time.time()
        t = time.time() - self.t0
        dans = lambda a, b: a <= t < b
        puits, puits2 = dans(38.5, 71), dans(75, 79)
        f = {"tours": ["6,8" if t < 9 else "5,0" if t < 28 else "0,9" if t < 55 else "22,0", ""],
             "puits": ["TROP TÔT" if t < 18 else "PIT OPEN" if dans(20, 38) else "", ""],
             "alerte_pit": dans(28, 38), "jusqua": "",
             "depart": "RISQUE" if dans(66, 71) else "GO" if dans(77.5, 79) else "",
             "sortie": ["", "", "#ff8c1a" if t < 73 else "#1f7a46", ""]}
        p = {"degats": ["CHOC AVANT DROIT (moyen) 28 %", ""] if t > 86 else None}
        sdk = {"en_piste": t < self.FIN, "voie_puits": puits or puits2, "vitesse": 22 if puits or puits2 else 60,
               "lateral": 0, "options_puits": 0x10 if puits else 0, "litres": 42.0, "course": True,
               "drapeau_vert": True, "pluie": 0.2 if t > 80 else 0.0, "aspiration": 2 if dans(92, 95) else 0}
        if 120 <= t < self.FIN:
            sdk["mike"] = self._piste(t - 130)
        return True, f, p, sdk

    def _piste(self, t):
        """La deuxieme moitie : une piste inventee de 1,5 km, trois voitures (0.5)."""
        dt, self.t_x = t - (self.t_x if self.t_x is not None else t), t
        dans = lambda a, b: a <= t < b
        L, x = 1500.0, self.x
        v = [60.0, 59.4 if t < 52 else 18.0 if t < 60 else 60.0, 60.2, 70.0]
        avant = math.floor(x[0])
        for i in range(4):
            x[i] += v[i] * dt / L
        if math.floor(x[0]) > avant:
            if self.t_ligne is not None:
                self.dernier = t - self.t_ligne
            self.t_ligne = t
        f = 0x20 if dans(8, 12) else 0x8 if dans(13, 16) else 0x80000 if dans(26, 31) else 0x10000 if dans(36, 48) else 0
        n = [math.floor(k) - 1 for k in x]
        if n[0] >= 5:                              # le leader finit au 6e passage
            f = 1
        arretee = (x[0] + 0.30) % 1.0 if t < 18.5 else self.arret
        self.arret = arretee
        vu = dans(18, 26)
        return {"SessionNum": 0, "SessionTime": t, "SessionState": 3 if t < 2 else 5 if f == 1 else 4, "SessionFlags": f,
                "PlayerCarIdx": 0, "PlayerTrackSurface": 2 if dans(45, 47) else 0 if dans(63, 63.8) else 3, "OnPitRoad": False, "Speed": 60.0,
                "LapDistPct": x[0] % 1.0, "LapLastLapTime": self.dernier, "LapBestLapTime": 24.8,
                "CarIdxLapDistPct": [k % 1.0 for k in x] + [arretee if vu else -1],
                "CarIdxLapCompleted": n + [0], "CarIdxTrackSurface": [3, 3, 3, 3, 3 if vu else -1],
                "CarIdxOnPitRoad": [False, dans(52, 60), False, False, False], "CarIdxClass": [1, 1, 1, 3, 2],
                "TrackTempCrew": 31.0 if t < 70 else 34.0, "AirTemp": 22.0, "PlayerCarMyIncidentCount": 9 + (t > 63.3) + 2 * (t > 80) + 2 * (t > 81.5) + (t > 95),
                "limites_x": (17, None, None),
                "temps_classe": {0: 25.0, 1: 25.0, 2: 25.0, 3: 21.4}, "piste": "demo", "arret_s": 14.0,
                "etat_puits": "ouvert" if t > 84 else None, "alerte_pit": False,
                "genre": "Race", "qualif": False, "pace": set(), "tours_total": 5, "longueur_m": L}

    def lire_rapide(self):
        if self.t0 is None:
            return {}
        t = time.time() - self.t0
        dans = lambda a, b: a <= t < b
        voie = dans(38.5, 71) or dans(75, 79)
        # arrivee : 22 m/s jusqu'a la boite, atteinte vers 50 s ; service de 51 a 66 s
        d = max((50 - t) * 22 + 10, 0) if t < 51 else 2000
        cotes = 1
        for a, b, c in ((98, 102.5, 2), (105, 107, 3), (109, 112, 4), (115, 117, 5)):
            if dans(a, b):
                cotes = c
        return {"en_piste": t < self.FIN, "cotes": cotes, "voie": voie, "vitesse": 0 if dans(51, 67) else 22 if voie else 60,
                "surface": 2 if dans(36, 38.5) else 1 if dans(50.5, 67) else 3, "boite": dans(50.5, 67),
                "limiteur": dans(41, 73) or dans(75, 79), "limite": 22.0, "d_boite": d, "actif": dans(51, 66),
                "statut": 1 if dans(51, 66) else 0, "options": 0x10, "litres": 42.0,
                "fuel": 3 + min(max(t - 51, 0) * 2.8, 42), "capacite": 104.0, "rep": 0, "rep_opt": 0, "voiture": "demo"}


# ============================================================ fenetre
class Radio:
    FOND, TRAIT, TEXTE, GRIS = "#0d1014", "#2a313b", "#e9edf1", "#8b949e"
    VERT, ORANGE, ROUGE, CYAN = "#3ee6a8", "#ffb03c", "#ff4a4a", "#7fd6ff"
    W, H = 380, 124

    def __init__(self, demo=False, auto=False, tout=False, coach=False):
        self.demo = demo
        self.alternance = Alternance()
        defaut = charger_json(F_DEFAUT)
        if defaut is None:
            raise SystemExit("config_defaut.json manque : decompressez tout le zip dans un dossier.")
        self.cfg = fusion(defaut, charger_json(F_CONFIG))
        if not demo:                                 # la langue du cadre Suite ; sans le cadre, toujours l'anglais
            self.cfg["voix"]["langue"] = "fr_mike" if os.environ.get("PAPABINZ_LANGUE") == "fr" else "en"
        if tout and not self._mike():
            self.cfg["voix"]["langue"] = "en"           # la liste demande une voix enregistree
        self.liste = [(k, i) for k in PHRASES
                      if not k.startswith("litres_") or k in ("litres_1", "litres_42", "litres_105")
                      if not k.startswith("s_") or k in ("s_4", "s_32", "s_120")
                      if not k.startswith(("pos_", "deg_", "lt_", "dx_")) or k in ("pos_8", "deg_34", "lt_1_42", "dx_3")
                      if not k.startswith(("xr_", "xt_")) or k in ("xr_8", "xt_5")
                      if not k.startswith(("co_", "rg_", "bb_", "vg_", "ts_"))
                      for i in ((0, 1) if a_version_crue(k, self._code()) else (0,))] if tout else None
        if tout:
            fin = [(k, None) for k in COACH_EXEMPLES]
            self.liste = fin if coach else self.liste + fin
        self.tour = self.nom_tour = None             # « Pilote » : au plus une fois par tour
        self.nom_quand = 0.0
        self.r = self.cfg["radio"]
        self.voix = Voix(self.cfg["voix"], self._diag)
        try:
            self.src = SourceDemo(self.cfg) if demo else SourceIRacing(self.cfg)
        except ImportError:
            raise SystemExit("Il manque pyirsdk : double-cliquez sur installer.bat.")
        self.regles, self.file = Regles(self.r, self.cfg.get("prenom", "")), File(self.r)
        self.etats = (False, False, False)
        self.son_dit = None
        self.derniere = ("", False, 0.0)             # texte, urgent, heure
        self.niveau = 0                              # importance de la phrase en cours (3 = spotter)
        self.verrou_voix = threading.RLock()
        self.en_cours = None                         # (phrase, debut, duree) : reprise si Mike la coupe
        self.coupees, self.attente = [], []
        self.spotter = Spotter()
        self.puits = Puits(Pneus(None if demo else F_PNEUS), self._diag)
        self.rapide = None if tout else self.src.lire_rapide if demo else LecteurRapide(self.src).lire
        self.course = Course(self.r, self._diag, Reperes(None if demo else F_REPERES))
        self.coach = Coach(self.r, self._diag, self._duree_son)
        self._erreurs_mike = 0
        self._droite = self._appui = 0.0
        self._assez = False
        self._erreurs = 0
        self._devant = False
        self._bonjour = not demo and not auto     # ouverte a la main : elle dit "Radio check"
        self._debut = self._fin_phrase = time.time()
        self._fenetre()
        self._sauver()
        self._diag(f"--- PapaBinZ Spotter {VERSION}, langue {self.cfg['voix']['langue']} ---")
        self.visib = Visibilite(self.root, auto and not demo)

    # ------------------------------------------------------------ dessin
    coach_permis = False                            # vrai seulement en pratique

    def _fenetre(self):
        self.e = 1.0
        if WINDOWS:
            try:
                import ctypes
                ctypes.windll.shcore.SetProcessDpiAwareness(1)
            except Exception:
                pass
        self.root = tk.Tk()
        if WINDOWS:
            self.e = min(max(self.root.winfo_fpixels("1i") / 96.0, 1.0), 4.0)
        a = self.cfg["affichage"]
        self.root.title("PapaBinZ Spotter")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.geometry(f"{int(self.W * self.e)}x{int(self.H * self.e)}+{a['x']}+{a['y']}")
        self.c = tk.Canvas(self.root, bg=self.FOND, highlightthickness=0)
        self.c.pack(fill="both", expand=True)
        self.c.bind("<ButtonPress-1>", self._presse)
        self.c.bind("<B1-Motion>", self._glisse)
        self.c.bind("<ButtonRelease-1>", lambda _e: self._place())
        self.c.bind("<Button-3>", self._menu)
        self._bouton = self._bouton_cru = self._bouton_coach = (0, 0, 0, 0)
        self._sur_bouton = False

    def _dessiner(self):
        c, s = self.c, self.e
        c.delete("all")
        px = lambda n: -int(n * s)
        muet = self.r.get("silence")
        c.create_rectangle(1, 1, self.W * s - 2, self.H * s - 2, outline=self.TRAIT)
        c.create_text(12 * s, 18 * s, anchor="w", text="PapaBinZ SPOTTER", fill=self.CYAN, font=(POLICE, px(13), "bold"))
        b = self._bouton = [v * s for v in (self.W - 98, 7, self.W - 10, 30)]
        c.create_rectangle(*b, fill=self.ROUGE if muet else "#1d242d", outline=self.TRAIT)
        c.create_text((b[0] + b[2]) / 2, (b[1] + b[3]) / 2, text="SILENCE", font=(POLICE, px(12), "bold"),
                      fill="#ffffff" if muet else self.GRIS)
        if self._mike():
            b, cru = [v * s for v in (self.W - 158, 7, self.W - 104, 30)], self.r.get("crus")
            c.create_rectangle(*b, fill=self.ORANGE if cru else "#1d242d", outline=self.TRAIT)
            c.create_text((b[0] + b[2]) / 2, (b[1] + b[3]) / 2, text="CRU", font=(POLICE, px(12), "bold"),
                          fill="#14181d" if cru else self.GRIS)
            self._bouton_cru = b
            # COACH : vert = il travaille (pratique) ; contour vert = allume, mais muet hors pratique ; gris = eteint
            b, co = [v * s for v in (self.W - 224, 7, self.W - 164, 30)], self.r["sujets"].get("coach", True)
            actif = co and self.coach_permis
            c.create_rectangle(*b, fill=self.VERT if actif else "#1d242d", outline=self.VERT if co else self.TRAIT)
            c.create_text((b[0] + b[2]) / 2, (b[1] + b[3]) / 2, text="COACH", font=(POLICE, px(12), "bold"),
                          fill="#14181d" if actif else self.VERT if co else self.GRIS)
            self._bouton_coach = b
        else:
            self._bouton_cru = self._bouton_coach = (0, 0, 0, 0)
        x = 12
        for nom, ok, larg in zip(("iRacing", "Fuel", "Pneus/Dégâts"), self.etats, (72, 54, 100)):
            c.create_oval(x * s, 40 * s, (x + 9) * s, 49 * s, fill=self.VERT if ok else "#4a525c", outline="")
            c.create_text((x + 14) * s, 44.5 * s, anchor="w", text=nom, fill=self.TEXTE if ok else self.GRIS,
                          font=(POLICE, px(12)))
            x += larg
        c.create_text((self.W - 12) * s, 44.5 * s, anchor="e", text="démo" if self.demo else f"v{VERSION}",
                      fill=self.GRIS, font=(POLICE, px(11)))
        texte, urgent, quand = self.derniere
        if muet:
            t, coul = "Mike se tait.", self.GRIS
        elif self.voix.etat == "sans_francais" and not self._mike():
            t, coul = "Aucune voix française dans Windows : voir LISEZMOI.txt", self.ORANGE
        elif self.voix.etat == "erreur" and not self._mike() and not (texte and time.time() - quand < 6):
            t, coul = "La voix de Windows ne répond pas : voir diagnostic.txt", self.ORANGE
        elif texte:
            t = texte
            coul = (self.VERT if self.son_dit in VERTS else self.ROUGE if urgent else self.TEXTE) if time.time() - quand < 6 else self.GRIS
        else:
            t, coul = self._attente(), self.GRIS
        if self._mike() and t is texte:
            c.create_text(12 * s, 64 * s, anchor="w", text="Mike", fill=self.CYAN if coul != self.GRIS else self.GRIS,
                          font=(POLICE, px(12), "bold"))
        o = c.create_text(12 * s, 96 * s, anchor="w", text=t, fill=coul, font=(POLICE, px(17), "bold"),
                          width=(self.W - 24) * s)
        for taille in (16, 15, 14, 13, 12, 11, 10):   # phrase longue : lettres plus petites, jamais coupee
            z = c.bbox(o)
            if not z or z[3] - z[1] <= 48 * s:
                break
            c.itemconfigure(o, font=(POLICE, px(taille), "bold"))

    def _attente(self):
        if self.voix.etat == "demarrage":
            return "Préparation de la voix…"
        if not self.etats[0]:
            return "En attente d'iRacing."
        if not self.etats[1]:
            return "Ouvrez PapaBinZ Fuel pour les messages d'essence."
        return "Prête. Montez dans la voiture."

    def _anglais(self):
        return self.cfg["voix"].get("langue", "en") == "en"

    # ------------------------------------------------------------ souris et menu
    def _presse(self, e):
        self._dx, self._dy = e.x, e.y
        b = self._bouton
        self._sur_bouton = b[0] <= e.x <= b[2] and b[1] <= e.y <= b[3]
        if self._sur_bouton:
            self._silence()
            return
        b = self._bouton_cru
        self._sur_bouton = b[2] > 0 and b[0] <= e.x <= b[2] and b[1] <= e.y <= b[3]
        if self._sur_bouton:
            self._crus()
            return
        b = self._bouton_coach
        self._sur_bouton = b[2] > 0 and b[0] <= e.x <= b[2] and b[1] <= e.y <= b[3]
        if self._sur_bouton:
            self._sujet("coach")

    def _glisse(self, e):
        if not self._sur_bouton and not self.cfg["affichage"].get("verrou"):
            self.root.geometry(f"+{self.root.winfo_x() + e.x - self._dx}+{self.root.winfo_y() + e.y - self._dy}")

    def _place(self):
        a = self.cfg["affichage"]
        if not a.get("verrou"):
            a["x"], a["y"] = self.root.winfo_x(), self.root.winfo_y()
        self._sauver()

    def _silence(self):
        self.r["silence"] = not self.r.get("silence")
        if self.r["silence"]:
            self.voix.couper()
            self.file.vider()
        self._sauver()

    def _crus(self):
        self.r["crus"] = not self.r.get("crus")
        self._sauver()

    def _mike(self):
        """Voix enregistree de Mike, en anglais ou en francais."""
        return self._anglais() or self._francais_mike()

    def _code(self):
        return "en" if self._anglais() else "fr"

    def _nom_permis(self):
        if not prenom.propre(self.cfg.get("prenom")):
            return False                             # aucun prenom dans config.json
        return not self.nom_quand or self.tour != self.nom_tour and time.time() - self.nom_quand > 45

    def _francais_mike(self):
        return self.cfg["voix"].get("langue") == "fr_mike"

    def _force(self, cle):
        self.r["force_sacres"] = cle
        self._sauver()

    def _langue(self, langue):
        self.voix.couper()
        self.file.vider()
        self._regler(lambda: self.cfg["voix"].__setitem__("langue", langue))

    def _menu(self, ev):
        m = self.menu = tk.Menu(self.root, tearoff=0)
        self._v = []                                 # garde les variables du menu en vie

        def coche(menu, nom, valeur, action):
            v = tk.BooleanVar(self.root, value=bool(valeur))
            self._v.append(v)
            menu.add_checkbutton(label=nom, variable=v, command=action)

        qui = prenom.propre(self.cfg.get("prenom"))
        m.add_command(label=f"Votre nom / Your name : {qui or 'aucun'}…", command=self._case_nom)
        m.add_command(label="Tester la voix", command=lambda: self._annoncer("Radio. Essai de la voix.", son="essai"))
        coche(m, "Silence (ne rien dire)", self.r.get("silence"), self._silence)
        if self._mike():
            coche(m, "Termes crus (en alternance)", self.r.get("crus"), self._crus)
        m.add_separator()
        langues = tk.Menu(m, tearoff=0)
        coche(langues, "Anglais (voix de Mike)", self._anglais(), lambda: self._langue("en"))
        coche(langues, "Français (voix de Mike)", self._francais_mike(), lambda: self._langue("fr_mike"))
        coche(langues, "Français (voix de Windows)", not self._anglais() and not self._francais_mike(), lambda: self._langue("fr"))
        m.add_cascade(label="Langue", menu=langues)
        if self._francais_mike():
            force = tk.Menu(m, tearoff=0)
            for cle, nom in NIVEAUX:
                coche(force, nom, self.r.get("force_sacres", "moyen") == cle, lambda k=cle: self._force(k))
            m.add_cascade(label="Force des sacres", menu=force)
        sujets = tk.Menu(m, tearoff=0)
        for cle, nom in SUJETS:
            coche(sujets, nom, self.r["sujets"].get(cle), lambda k=cle: self._sujet(k))
        m.add_cascade(label="Sujets", menu=sujets)
        coche(m, "Attendre une ligne droite (messages normaux)", self.r.get("ligne_droite", True), self._ligne_droite)
        voix = tk.Menu(m, tearoff=0)
        for i, nom, _r in self.voix.francaises():
            coche(voix, nom, nom == self.voix.nom, lambda i=i, n=nom: self._regler(lambda: self.voix.choisir(i, n)))
        if not self.voix.francaises():
            voix.add_command(label="Aucune voix française trouvée", state="disabled")
        if not self._mike():
            m.add_cascade(label="Voix", menu=voix)
        sorties = tk.Menu(m, tearoff=0)
        for i, nom in self.voix.sorties:
            coche(sorties, nom, nom == self.cfg["voix"].get("nom_sortie"),
                  lambda i=i, n=nom: self._regler(lambda: self.voix.choisir_sortie(i, n)))
        if self.voix.sorties:
            m.add_cascade(label="Haut-parleur ou casque", menu=sorties)
        for titre, cle, choix in (("Volume", "volume", [(f"{n} %", n) for n in (100, 80, 60, 40, 30, 20, 10, 5)]),
                                  ("Vitesse", "vitesse", [("Lente", -1), ("Normale", 0), ("Un peu rapide", 1),
                                                          ("Rapide", 3)])):
            if cle == "vitesse" and self._mike():
                continue                             # vitesse fixee a l'enregistrement
            sous = tk.Menu(m, tearoff=0)
            for nom, val in choix:
                coche(sous, nom, self.cfg["voix"].get(cle) == val, lambda k=cle, v=val: self._regler(
                    lambda: (self.cfg["voix"].__setitem__(k, v), self.voix.regler())))
            m.add_cascade(label=titre, menu=sous)
        m.add_separator()
        coche(m, "Verrouiller la position", self.cfg["affichage"].get("verrou"), self._verrou)
        m.add_command(label="Lecture seule : aucune commande envoyée à iRacing. Outil non officiel.", state="disabled")
        m.add_command(label="Quitter", command=self.quitter)
        m.tk_popup(ev.x_root, ev.y_root)

    # ------------------------------------------------------------ le nom du pilote
    def _case_nom(self):
        """La petite fenetre ou l'on ecrit son nom."""
        if getattr(self, "f_nom", None) is not None and self.f_nom.winfo_exists():
            self.f_nom.lift()
            return
        s = self.e
        f = self.f_nom = tk.Toplevel(self.root, bg=self.FOND)
        f.title("PapaBinZ Spotter")
        f.resizable(False, False)
        f.attributes("-topmost", True)
        police = lambda n, *g: (POLICE, -int(n * s), *g)
        marge = dict(padx=int(16 * s))
        tk.Label(f, text="Votre nom / Your name", bg=self.FOND, fg=self.CYAN, font=police(15, "bold")).pack(
            anchor="w", pady=(int(14 * s), int(6 * s)), **marge)
        v = tk.StringVar(f, value=prenom.propre(self.cfg.get("prenom")))
        case = tk.Entry(f, textvariable=v, width=22, font=police(18), bg="#1d242d", fg=self.TEXTE,
                        insertbackground=self.TEXTE, relief="flat", highlightthickness=1,
                        highlightbackground=self.TRAIT, highlightcolor=self.CYAN)
        case.pack(fill="x", ipady=int(5 * s), **marge)
        info = tk.Label(f, bg=self.FOND, fg=self.GRIS, font=police(12), justify="left", anchor="w",
                        wraplength=int(330 * s), height=3)
        info.pack(fill="x", pady=int(6 * s), **marge)
        rang = tk.Frame(f, bg=self.FOND)
        rang.pack(fill="x", pady=(0, int(14 * s)), **marge)

        def etat(*_):
            n = prenom.propre(v.get())
            if not n:
                t = "Case vide : Mike ne dit aucun nom.\nEmpty: Mike says no name."
            elif prenom.de_mike(n, self._code()):
                t = f"« {n} » : dit par la voix de Mike.\nSpoken in Mike's voice."
            elif prenom.son(n, self._code()):
                t = f"« {n} » : dit par la voix de Windows, puis Mike.\nSpoken by a Windows voice, then Mike."
            elif (n, self._code()) in self.voix.noms_rates:
                t = "Windows n'a pas pu dire ce nom : Mike s'en passera.\nWindows could not say it: no name."
            else:
                t = "Mike n'a pas ce nom : la voix de Windows le dira.\nNot in Mike's list: a Windows voice will say it."
            info.configure(text=t)
        v.trace_add("write", etat)

        def essayer(n, reste):
            """Attend le son de Windows (2 ou 3 secondes au plus), puis fait entendre le resultat."""
            if not f.winfo_exists():
                return
            if n and not prenom.son(n, self._code()) and (n, self._code()) not in self.voix.noms_rates and reste > 0:
                f.after(200, lambda: essayer(n, reste - 1))
                return
            etat()
            self.nom_quand = 0.0                     # permet le nom tout de suite
            self._annoncer("Radio. Essai de la voix.", son="essai")

        def garder(*_):
            n = prenom.propre(v.get())
            v.set(n)
            self.cfg["prenom"] = n
            self._sauver()
            if n:
                self.voix.preparer_nom(n)
            essayer(n, 25)

        def bouton(texte, action, fond, encre):
            tk.Button(rang, text=texte, command=action, bg=fond, fg=encre, activebackground=fond, activeforeground=encre,
                      relief="flat", bd=0, font=police(12, "bold"), padx=int(10 * s), pady=int(5 * s)).pack(
                side="left", padx=(0, int(8 * s)))
        bouton("ENREGISTRER ET ÉCOUTER / SAVE", garder, self.VERT, "#14181d")
        bouton("FERMER / CLOSE", f.destroy, "#1d242d", self.TEXTE)
        case.bind("<Return>", garder)
        case.bind("<Escape>", lambda _e: f.destroy())
        etat()
        f.update_idletasks()
        x = min(max(self.root.winfo_x(), 0), max(f.winfo_screenwidth() - f.winfo_reqwidth(), 0)) \
            if 0 <= self.root.winfo_x() < f.winfo_screenwidth() else self.root.winfo_x()
        y = self.root.winfo_y() + self.root.winfo_height() + int(8 * s)
        if y + f.winfo_reqheight() > f.winfo_screenheight():
            y = max(self.root.winfo_y() - f.winfo_reqheight() - int(40 * s), 0)
        f.geometry(f"+{x}+{y}")
        case.focus_force()
        case.select_range(0, "end")

    def _regler(self, action):
        action()
        self._sauver()
        self.root.after(300, lambda: self._annoncer("Voilà ma voix.", son="voix"))

    def _sujet(self, cle):
        self.r["sujets"][cle] = not self.r["sujets"].get(cle)
        self._sauver()

    def _ligne_droite(self):
        self.r["ligne_droite"] = not self.r.get("ligne_droite", True)
        self._sauver()

    def _verrou(self):
        a = self.cfg["affichage"]
        a["x"], a["y"] = self.root.winfo_x(), self.root.winfo_y()
        a["verrou"] = not a.get("verrou")
        self._sauver()

    def _sauver(self):
        try:
            with open(F_CONFIG, "w", encoding="utf-8") as f:
                json.dump(self.cfg, f, indent=2, ensure_ascii=False)
        except OSError:
            pass

    def _diag(self, texte):
        try:
            if os.path.exists(F_DIAG) and os.path.getsize(F_DIAG) > 500_000:
                return
            with open(F_DIAG, "a", encoding="utf-8") as f:
                f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S}  {'[demo] ' if self.demo else ''}{texte}\n")
        except OSError:
            pass

    def quitter(self):
        self.voix.fermer()
        self.root.destroy()

    def _duree_son(self, son, texte):
        """Duree reelle d'une phrase : le coach doit finir avant le virage."""
        try:
            if self._mike():
                return sum(duree(version(k, False, self._code())[1]) for k in son.split("+"))
        except Exception:
            pass
        return 0.8 + len(texte) / 13.0

    # ------------------------------------------------------------ boucle
    def _annoncer(self, texte, urgent=False, interrompre=False, son=None, cru=None, niveau=None, phrase=None):
        if self.r.get("silence"):
            return
        chemin = None
        nom = self._nom_permis()
        if self._mike():
            force = self.r.get("force_sacres", "moyen")
            if cru is None:
                exact, chemin = self.alternance.choisir(son, self.r.get("crus"), self._code(), force, nom)
            else:
                exact, chemin = version(son, cru, self._code(), force)
            texte = exact or texte
            if nom and chemin and son and son.split("+")[0] in NOMMES:
                qui = prenom.propre(self.cfg.get("prenom"))
                p = prenom.son(qui, self._code())
                if p:                                # le nom, puis la phrase
                    try:
                        chemin, texte = joindre([p, chemin]), f"{qui}. {texte}"
                        self.nom_tour, self.nom_quand = self.tour, time.time()
                    except Exception as e:
                        self._diag(f"Nom non joue : {e!r}")
        else:
            if son and son.startswith(("sa_", "ra_")):
                texte = FR[son][0]                    # voix de Windows : le vrai conseil
            if not nom or not son or son.split("+")[0] not in NOMMES:
                texte = sans_nom(texte)
        if "Pilote" in texte:
            self.nom_tour, self.nom_quand = self.tour, time.time()
            texte = texte.replace("Pilote", prenom.propre(self.cfg.get("prenom")))
        self.son_dit = son
        self.derniere = (texte, urgent, time.time())
        self.niveau = int(urgent) if niveau is None else niveau
        self.en_cours = None
        if phrase is not None and chemin:
            try:
                self.en_cours = (phrase, time.time(), duree(chemin))
            except Exception:
                pass
        if self._mike():
            dit = bool(chemin) and self.voix.jouer(chemin, interrompre)
        else:
            dit = self.voix.dire(texte, interrompre)
        if son != "sp_la":
            self._diag(("Dit : " if dit else "Affiche seulement : ") + texte)

    # ------------------------------------------------------------ Mike : lecture a part, toutes les 50 ms
    def _boucle_mike(self):
        while self.voix.etat != "fin":
            debut = time.perf_counter()
            try:
                self._etape_mike(time.time())
            except Exception as e:
                self._erreurs_mike += 1
                if self._erreurs_mike % 200 == 1:
                    self._diag(f"ERREUR Mike {e!r} (total {self._erreurs_mike})")
            time.sleep(max(0.05 - (time.perf_counter() - debut), 0.005))

    def _etape_mike(self, m):
        s = self.rapide()
        self.coach.noter(s)
        if self.r.get("silence"):
            self.attente = []
        nouvelles = self.spotter.etape(m, s, self.voix.parle) + self.puits.etape(m, s)
        if self.r.get("silence"):
            return
        self.attente = [p for p in self.attente if p.expire > m] + \
                       [p for p in nouvelles if self.r["sujets"].get(p.sujet, True)]
        if not self.attente:
            return
        p = max(self.attente, key=lambda x: (x.niveau, x.ne))
        with self.verrou_voix:
            parle = self.voix.parle
            if parle and self.niveau > p.niveau:
                return                                # le spotter finit d'abord
            if parle and self.en_cours:
                ph, t0, d = self.en_cours
                if m - t0 < 0.7 * d:
                    self.coupees.append(ph)
            self.attente = [x for x in self.attente if x.niveau < p.niveau]
            self._annoncer(p.texte, True, parle, p.son, niveau=p.niveau)

    def _etape(self):
        if self.demo and self.voix.etat == "demarrage" and time.time() - self._debut < 15:
            return                                    # la demo attend que la voix soit prete
        if self.liste is not None:
            self.voix.suivre()
            if not self.voix.parle and time.time() - self._fin_phrase > 0.6 and self.liste:
                cle, cru = self.liste.pop(0)
                if not cru or self.r.get("crus"):
                    self._annoncer("", son=cle, cru=cru)
            if self.voix.parle:
                self._fin_phrase = time.time()
            elif not self.liste and time.time() - self._fin_phrase > 1.5:
                self.derniere = ("Liste terminée.", False, 0)
            return
        ok, fuel, pneus, sdk = self.src.lire()
        etats = (ok, fuel is not None, pneus is not None)
        if etats != self.etats:
            self._diag("iRacing {} / Fuel {} / Pneus {}".format(*("oui" if x else "non" for x in etats)))
            self.etats = etats
        maint = time.time()
        self.voix.suivre()
        c = sdk.get("mike")
        sdk["assez"] = bool(c) and self.course.assez(nombre(((fuel or {}).get("tours") or [""])[0]), self._assez)
        if sdk["assez"] != self._assez:
            self._assez = sdk["assez"]
            self._diag(f"Essence jusqu'a la fin : {'oui' if self._assez else 'non'} ; tours a rouler {self.course.reste()}")
        self.file.ajouter(self.regles.etape(maint, fuel, pneus, sdk))
        lat = sdk.get("lateral")
        if lat is not None and abs(lat) >= 4:
            self._droite = maint
        if lat is not None and abs(lat) >= 8:      # le coach peut parler des que la voiture se redresse
            self._appui = maint
        if c:
            c["assez"] = sdk["assez"]
            try:
                self.tour = c["CarIdxLapCompleted"][c["PlayerCarIdx"]]
            except (KeyError, IndexError, TypeError):
                pass
            c["droite"] = maint - self._droite > 0.4 or not self.r.get("ligne_droite", True)
        self.file.ajouter(self.course.etape(maint, c))
        if c:
            self.coach_permis = est_pratique(c.get("genre"))
            self.file.ajouter(self.coach.etape(maint, {
                "genre": c.get("genre"), "pct": c.get("LapDistPct"), "vitesse": c.get("Speed"), "longueur_m": c.get("longueur_m"),
                "reste": (self.course.reste() or (None,))[0], "droite": maint - self._appui > 0.4, "proche": self.spotter.a_cote or voiture_proche(c), "voie": c.get("OnPitRoad"),
                "drapeaux": c.get("SessionFlags"), "mouille": bool(c.get("WeatherDeclaredWet"))}))
        else:
            self.coach_permis = False
        if not sdk.get("en_piste"):
            self.file.vider()
            self.coupees = []
            return
        with self.verrou_voix:
            while self.coupees:
                self.file.remettre(self.coupees.pop(0))
            if self.puits.compte or self.attente:     # rien par-dessus un compte a rebours
                return
            calme = maint - self._droite > 0.4 and not self.spotter.a_cote
            p, couper = self.file.suivante(maint, self.voix.parle, self.niveau, calme)
            if p:
                if couper and self.en_cours and self.en_cours[0].cle != p.cle and maint - self.en_cours[1] < 0.7 * self.en_cours[2]:
                    self.file.remettre(self.en_cours[0])
                self._annoncer(p.texte, p.urgent, couper, p.son, niveau=p.niveau, phrase=p)

    def _boucle(self):
        try:
            self._etape()
            self.visib.mettre_a_jour(self.etats[0])
            if self._devant:
                self._devant = False
                self._bonjour = True               # icone double-cliquee alors qu'elle tourne deja
                self.visib.actif = False
                self.visib._montrer()
            if self._bonjour and (self.voix.etat != "demarrage" or time.time() - self._debut > 15):
                self._bonjour = False
                if not self.voix.parle:
                    self._annoncer("Radio. Essai de la voix.", son="essai")
            if not self.visib.cache:
                self._dessiner()
        except Exception as e:
            self._erreurs += 1
            if self._erreurs % 100 == 1:
                self._diag(f"ERREUR {e!r} (total {self._erreurs})")
        finally:
            self.root.after(100, self._boucle)

    def _garder(self):
        try:
            a = self.cfg["affichage"]
            if not self.visib.cache and not menu_ouvert():
                if a.get("verrou") and (self.root.winfo_x(), self.root.winfo_y()) != (a["x"], a["y"]):
                    self.root.geometry(f"+{a['x']}+{a['y']}")
                self.root.attributes("-topmost", True)
        except tk.TclError:
            pass
        self.root.after(2000, self._garder)

    def demarrer(self):
        self.root.after(100, self._boucle)
        self.root.after(2000, self._garder)
        garder_devant(self.root)
        if self.rapide:
            threading.Thread(target=self._boucle_mike, daemon=True).start()
        self.root.mainloop()


if __name__ == "__main__":
    coach = "--coach" in sys.argv
    tout = coach or "--tout" in sys.argv
    demo = tout or "--demo" in sys.argv
    sortie_sans_console(DOSSIER)
    verrou = None
    if demo:
        F_CONFIG = os.path.join(DOSSIER, "demo_config.json")     # la demo ne touche pas a vos reglages
    else:
        verrou = verrou_instance(PORT_VERROU)
        if verrou is None:
            if not demander_premier_plan(PORT_VERROU):
                avertir_deja_ouvert("PapaBinZ Spotter")
            sys.exit(0)
    r = Radio(demo=demo, auto="--auto" in sys.argv, tout=tout, coach=coach)
    if verrou is not None:
        ecouter_premier_plan(verrou, lambda: setattr(r, "_devant", True))
    r.demarrer()
