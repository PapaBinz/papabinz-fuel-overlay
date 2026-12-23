# -*- coding: utf-8 -*-
"""
PapaBinZ Race Engineer 0.2 - enregistreur + ingenieur (apprend avec vous, et seulement vous)
==========================================================================================
Version 0.2.2 : le menu du clic droit et les petites fenetres restent devant tous les overlays.
Version 0.2.1 : position verrouillee (menu du clic droit) et avis de mise a jour (GitHub, une fois par jour).
Apres chaque relais (retour au stand) : compte rendu ENGINEER / TIRES / DRIVING, un seul changement
de reglage, et la partie pilotage a part. Tout est calcule sur votre PC (aucun credit).
Seul acces internet : la liste publique des versions sur GitHub, une fois par jour, desactivable.
Lancement :   python papabinz_ingenieur.py          (avec iRacing)
              python papabinz_ingenieur.py --demo   (simulation, sans iRacing)
              pythonw papabinz_ingenieur.py --auto  (demarrage de Windows : cache sans iRacing)

Ce qu'il enregistre, dans enregistrements/<date>_<voiture>_<piste>/ :
  - le reglage complet de la voiture (CarSetup) tel que le SDK officiel le donne, a chaque changement ;
  - la liste de ce qui a change (garage, stand, ou molettes du volant en roulant) ;
  - la telemetrie de chaque relais (30 fois par seconde), un fichier compresse par relais ;
  - un resume de chaque tour (propre ou non, et pourquoi) ;
  - les informations de seance (reglage fixe ou libre) et la liste des variables disponibles.

Lecture seule du SDK officiel d'iRacing : il n'envoie rien a iRacing et ne touche a rien.
Clic gauche + glisser : deplacer (si deverrouille)      Clic droit : menu      Molette : taille
"""
import csv
import glob
import gzip
import json
import math
import os
import random
import re
import sys
import threading
import time
import tkinter as tk
import zipfile
from datetime import datetime

from lancement_auto import Visibilite, verrou_instance, avertir_deja_ouvert, sortie_sans_console
import analyse_relais
import conseils
from maj import VerifMaj
from premier_plan import garder_devant, menu_ouvert
from memoire_pilote import MemoirePilote

VERSION = "0.2.2"
DOSSIER = os.path.dirname(os.path.abspath(__file__))
F_CONFIG = os.path.join(DOSSIER, "config.json")
F_MEMOIRE = os.path.join(DOSSIER, "derniers_reglages.json")
D_ENREG = os.path.join(DOSSIER, "enregistrements")
F_DIAG = os.path.join(DOSSIER, "diagnostic.txt")
F_MEMPIL = os.path.join(DOSSIER, "memoire_pilote.json")
F_DERNIER_CR = os.path.join(DOSSIER, "dernier_compte_rendu.txt")
WINDOWS = sys.platform.startswith("win")
POLICE = "Segoe UI" if WINDOWS else "helvetica"

CONFIG_DEFAUT = {
    "affichage": {"x": 200, "y": 560, "echelle": 1.0, "opacite": 0.9, "verrou": True},
    "enregistrement": {"frequence_hz": 30, "ecart_tour_lent_pct": 3.0, "tours_propres_min": 3},
    "ingenieur": {"langue": "en", "apprendre": True, "ouvrir_compte_rendu_au_stand": True},
    "pilote": {"user_id": None, "nom": ""},
}

# Variables enregistrees a chaque echantillon (celles qui manquent restent vides
# et sont listees dans variables_disponibles.txt)
CANAUX = [
    "SessionTime", "LapCompleted", "LapDistPct", "LapCurrentLapTime",
    "Speed", "SteeringWheelAngle", "Throttle", "Brake", "Clutch", "BrakeABSactive", "Gear", "RPM",
    "YawRate", "LatAccel", "LongAccel", "VertAccel", "VelocityX", "VelocityY",
    "LFspeed", "RFspeed", "LRspeed", "RRspeed",
    "LFshockDefl", "RFshockDefl", "LRshockDefl", "RRshockDefl",
    "LFshockVel", "RFshockVel", "LRshockVel", "RRshockVel",
    "LFrideHeight", "RFrideHeight", "LRrideHeight", "RRrideHeight",
    "LFbrakeLinePress", "RFbrakeLinePress", "LRbrakeLinePress", "RRbrakeLinePress",
    "dcBrakeBias", "dcABS", "dcTractionControl", "dcTractionControl2", "dcThrottleShape",
    "FuelLevel", "OnPitRoad", "PlayerTrackSurface", "SessionFlags", "PlayerCarMyIncidentCount",
    "TrackTempCrew", "AirTemp",
]
# Molettes du volant suivies en direct (changements notes avec le tour)
MOLETTES = ["dcBrakeBias", "dcABS", "dcTractionControl", "dcTractionControl2", "dcThrottleShape"]
# Morceaux de noms qui designent une mesure ou un calcul du garage, pas un reglage
MESURES = ("Last", "Tread", "AtSpeed", "Downforce", "ToDrag", "CornerWeight")

JAUNE = 0x8 | 0x100 | 0x4000 | 0x8000      # irsdk_Flags : yellow, yellowWaving, caution, cautionWaving
HORS_PISTE = 0                               # irsdk_TrkLoc : OffTrack


def charger_json(chemin, defaut):
    try:
        with open(chemin, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return defaut


def sauver_json(chemin, data):
    try:
        with open(chemin, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    except OSError as e:
        print("Sauvegarde impossible :", chemin, e)


def completer(cfg, defaut):
    for k, v in defaut.items():
        if k not in cfg:
            cfg[k] = v
        elif isinstance(v, dict) and isinstance(cfg[k], dict):
            completer(cfg[k], v)
    return cfg


def aplatir(d, prefixe=""):
    """{'Chassis': {'Front': {'ArbBlades': '4'}}} -> {'Chassis > Front > ArbBlades': '4'}"""
    plat = {}
    if isinstance(d, dict):
        for k, v in d.items():
            if k == "UpdateCount":
                continue
            chemin = f"{prefixe} > {k}" if prefixe else str(k)
            plat.update(aplatir(v, chemin))
    elif isinstance(d, list):
        for i, v in enumerate(d):
            plat.update(aplatir(v, f"{prefixe}[{i}]"))
    else:
        plat[prefixe] = "" if d is None else str(d)
    return plat


def est_mesure(chemin):
    feuille = chemin.split(" > ")[-1]
    return any(m in feuille for m in MESURES)


def nom_court(chemin):
    """'Chassis > Front > ArbBlades' -> 'Front ArbBlades' (pour le panneau)."""
    morceaux = chemin.split(" > ")
    return " ".join(morceaux[-2:]) if len(morceaux) >= 2 else chemin


def propre_nom(texte):
    return re.sub(r'[\\/:*?"<>|]+', "", texte).strip()[:60] or "inconnu"


def valeur_csv(v):
    if v is None:
        return ""
    if isinstance(v, bool):
        return int(v)
    if isinstance(v, float):
        return f"{v:.7g}"
    if isinstance(v, (list, tuple)):
        return ""
    return v


# ============================================================ sources de donnees
class SourceIRacing:
    """Lit le SDK officiel d'iRacing via pyirsdk (memoire partagee publique). Lecture seule."""
    demo = False

    def __init__(self):
        import irsdk  # pip install pyirsdk
        self.ir = irsdk.IRSDK()
        self.ok = False
        self._dernier_essai = 0.0

    def actualiser(self):
        if self.ok and not (self.ir.is_initialized and self.ir.is_connected):
            self.ir.shutdown()
            self.ok = False
        if not self.ok:
            if time.time() - self._dernier_essai < 1.0:
                return False
            self._dernier_essai = time.time()
            self.ok = bool(self.ir.startup())
        if self.ok:
            self.ir.freeze_var_buffer_latest()
        return self.ok

    def get(self, nom):
        try:
            return self.ir[nom]
        except Exception:
            return None

    def section(self, nom):
        """Section des informations de seance (CarSetup, WeekendInfo, DriverInfo...)."""
        try:
            return self.ir[nom]
        except Exception:
            return None

    def noms_variables(self):
        try:
            return list(self.ir.var_headers_names or [])
        except Exception:
            return []

    def ecrire_brut(self, chemin):
        """Copie brute des informations de seance + valeur de chaque variable (outil officiel pyirsdk)."""
        try:
            self.ir.parse_to(chemin)
        except Exception as e:
            print("parse_to impossible :", e)


class SourceDemo:
    """Seance d'essai simulee a Spa (McLaren 720S GT3 EVO), acceleree.
    Relais 1 : 5 tours, arret au stand, Front ArbBlades 4 -> 3 au garage.
    Relais 2 : 4 tours, repartition de freinage changee au volant pendant le 2e tour."""
    demo = True
    TOUR = 138.0

    def __init__(self):
        self.acc = float(os.environ.get("PAPABINZ_ACCEL", "8"))
        self.t0 = time.time()
        self.tick = 0
        self.dist = 0.0              # en tours depuis le debut du relais
        self.relais = 1
        self.etat = "piste"          # piste / stand
        self.attente = 0.0
        self.vals = {}
        self.incidents = 0
        self.setup = {
            "UpdateCount": 1,
            "TiresAero": {
                "TireType": {"TireType": "Dry"},
                "LeftFront": {"StartingPressure": "151.7 kPa", "LastHotPressure": "151.7 kPa",
                              "LastTempsOMI": "40C, 40C, 40C", "TreadRemaining": "100%, 100%, 100%"},
                "LeftRear": {"StartingPressure": "151.7 kPa", "LastHotPressure": "151.7 kPa",
                             "LastTempsOMI": "40C, 40C, 40C", "TreadRemaining": "100%, 100%, 100%"},
                "RightFront": {"StartingPressure": "151.7 kPa", "LastHotPressure": "151.7 kPa",
                               "LastTempsIMO": "40C, 40C, 40C", "TreadRemaining": "100%, 100%, 100%"},
                "RightRear": {"StartingPressure": "151.7 kPa", "LastHotPressure": "151.7 kPa",
                              "LastTempsIMO": "40C, 40C, 40C", "TreadRemaining": "100%, 100%, 100%"},
                "AeroBalanceCalc": {"FrontRhAtSpeed": "50.0 mm", "RearRhAtSpeed": "65.0 mm",
                                    "WingSetting": "9.5 deg", "FrontDownforce": "41.20%"},
            },
            "Chassis": {
                "Front": {"ArbBlades": "4", "ToeIn": "-1.2 mm", "BrakePressureBias": "54.0%"},
                "LeftFront": {"CornerWeight": "3145 N", "RideHeight": "52.0 mm", "Camber": "-3.8 deg"},
                "Rear": {"ArbBlades": "3", "FuelLevel": "60.0 L", "WingAngle": "9.5 deg"},
                "InCarDials": {"BrakePressureBias": "54.0%", "AbsSetting": "4 (ABS)",
                               "TractionControlSetting": "4 (TC)"},
            },
            "DEMO": {"Note": "Reglage invente pour la demo, pas celui de la McLaren"},
        }
        self.vals["dcBrakeBias"] = 54.0
        self.vals["dcABS"] = 4.0
        self.vals["dcTractionControl"] = 4.0
        self.vals["dcTractionControl2"] = 4.0

    def actualiser(self):
        maint = time.time()
        dt = (maint - getattr(self, "_der", maint)) * self.acc
        self._der = maint
        self.tick += 1
        t = (maint - self.t0) * self.acc
        v = self.vals
        v["SessionTime"] = t
        tours_relais = 5 if self.relais % 2 == 1 else 4
        if self.etat == "piste":
            pct_prec = self.dist % 1.0
            self.dist += dt / self.TOUR
            pct = self.dist % 1.0
            v["LapDistPct"] = pct
            v["LapCompleted"] = int(self.dist) + 10 * self.relais
            v["LapCurrentLapTime"] = pct * self.TOUR
            if pct < pct_prec:
                v["LapLastLapTime"] = self.TOUR + random.uniform(-0.6, 0.8)
            # profil de vitesse : 12 virages
            k = 12
            vit = 62 - 26 * max(0.0, math.sin(math.pi * k * pct)) ** 3
            freine = math.cos(math.pi * k * pct) > 0.55 and math.sin(math.pi * k * pct) > 0
            v["Speed"] = vit
            v["Throttle"] = 0.0 if freine else min(1.0, 0.4 + 0.6 * (vit / 62))
            v["Brake"] = 0.8 if freine else 0.0
            v["BrakeABSactive"] = bool(freine and random.random() < 0.35)
            v["SteeringWheelAngle"] = 0.6 * math.sin(math.pi * k * pct) ** 2 * (1 if int(k * pct) % 2 else -1)
            v["YawRate"] = v["SteeringWheelAngle"] * vit / 40
            if self.relais == 1 and 0.712 < pct < 0.735 and int(self.dist) in (1, 2, 3):
                v["SteeringWheelAngle"] = -0.15 * (1 if v["YawRate"] > 0 else -1)   # contre-braquage en sortie
            v["LatAccel"] = v["YawRate"] * vit
            v["LongAccel"] = -12.0 if freine else 4.0
            v["VertAccel"] = 9.81
            v["VelocityX"], v["VelocityY"] = vit, 0.02 * vit * math.sin(t)
            for c in ("LF", "RF", "LR", "RR"):
                v[c + "speed"] = vit * (0.97 if freine and c[0] == "L" else 1.0)
                v[c + "shockDefl"] = 0.03 + 0.01 * math.sin(t * 3)
                v[c + "shockVel"] = 0.03 * math.cos(t * 3)
                v[c + "brakeLinePress"] = 60.0 if freine else 0.0
            v["Gear"] = max(2, min(6, int(vit / 11)))
            v["RPM"] = 5000 + (vit % 11) * 300
            v["FuelLevel"] = 60 - 3.5 * self.dist
            entre_stand = self.dist >= tours_relais + 0.95
            v["OnPitRoad"] = self.dist < 0.05 or self.dist > tours_relais + 0.85
            v["PlayerTrackSurface"] = 2 if v["OnPitRoad"] else 3
            v["PlayerCarInPitStall"] = False
            v["IsOnTrack"] = True
            # relais 2, 2e tour : repartition de freinage reculee au volant
            if self.relais % 2 == 0 and 1.5 < self.dist < 1.6:
                v["dcBrakeBias"] = 53.5
            if entre_stand:
                self.etat, self.attente = "stand", 0.0
                v["Speed"] = 0.0
        else:
            self.attente += dt / self.acc      # le stand n'est pas accelere : on voit le compte rendu
            v["Speed"] = 0.0
            v["Throttle"] = v["Brake"] = 0.0
            v["OnPitRoad"] = True
            v["PlayerTrackSurface"] = 1
            v["PlayerCarInPitStall"] = True
            ts = self.setup["TiresAero"]
            if 1.0 < self.attente and ts["LeftFront"]["LastHotPressure"] == ts["LeftFront"]["StartingPressure"]:
                for coin, ordre in (("LeftFront", "LastTempsOMI"), ("LeftRear", "LastTempsOMI"),
                                    ("RightFront", "LastTempsIMO"), ("RightRear", "LastTempsIMO")):
                    ts[coin]["LastHotPressure"] = f"{random.uniform(175, 190):.1f} kPa"
                    ts[coin][ordre] = "{:.0f}C, {:.0f}C, {:.0f}C".format(*(random.uniform(78, 95) for _ in range(3)))
                    ts[coin]["TreadRemaining"] = "97%, 96%, 96%"
                self.setup["UpdateCount"] += 1
            if 6.0 < self.attente and self.relais % 2 == 1 and self.setup["Chassis"]["Front"]["ArbBlades"] == "4":
                self.setup["Chassis"]["Front"]["ArbBlades"] = "3"          # changement au garage
                self.setup["UpdateCount"] += 1
            if self.attente > 30.0:
                self.relais += 1
                self.dist = 0.0
                self.etat = "piste"
                for coin in ("LeftFront", "LeftRear", "RightFront", "RightRear"):
                    ts[coin]["LastHotPressure"] = ts[coin]["StartingPressure"]
        v["SessionTick"] = self.tick
        v["SessionNum"] = 0
        v["SessionFlags"] = 0
        v["PlayerCarMyIncidentCount"] = self.incidents
        v["TrackTempCrew"], v["AirTemp"] = 28.0, 21.0
        return True

    def get(self, nom):
        return self.vals.get(nom)

    def section(self, nom):
        if nom == "CarSetup":
            return json.loads(json.dumps(self.setup))
        if nom == "WeekendInfo":
            return {"TrackDisplayName": "Spa (DEMO)", "TrackConfigName": "Classic Pits", "TrackLength": "7.00 km",
                    "WeekendOptions": {"IsFixedSetup": 0}}
        if nom == "DriverInfo":
            return {"DriverCarIdx": 0, "DriverUserID": 1,
                    "Drivers": [{"CarIdx": 0, "UserName": "Demo Driver", "UserID": 1,
                                 "CarScreenName": "McLaren 720S GT3 EVO"}]}
        if nom == "SessionInfo":
            return {"Sessions": [{"SessionNum": 0, "SessionType": "Practice"}]}
        return None

    def noms_variables(self):
        return sorted(set(self.vals) | {"IsOnTrack", "PlayerCarInPitStall", "LapLastLapTime"})

    def ecrire_brut(self, chemin):
        with open(chemin, "w", encoding="utf-8") as f:
            f.write("# DEMO\n")
            json.dump({k: self.section(k) for k in ("WeekendInfo", "DriverInfo", "CarSetup")}, f, indent=2)


# ============================================================ enregistreur
class Enregistreur(threading.Thread):
    """Lit le SDK et ecrit les fichiers. Tourne dans son propre fil pour suivre 30 echantillons/s
    sans ralentir l'affichage. Le panneau lit seulement self.etat."""

    def __init__(self, src, cfg, demo):
        super().__init__(daemon=True)
        self.src, self.cfg, self.demo = src, cfg, demo
        self.arret = threading.Event()
        self.verrou = threading.Lock()
        self.memoire = charger_json(F_MEMOIRE, {})
        self.etat = {"connecte": False, "texte": "Waiting for iRacing...", "relais": 0, "tour": 0,
                     "propres": 0, "changements": 0, "dernier_changement": "", "fixe": "?",
                     "enregistre": False, "taille": 0, "dossier": "", "voiture": "", "piste": "",
                     "stand": False, "dernier_relais": "", "rapport": None, "rapport_id": 0,
                     "rapport_fichier": "", "apprentissage": "", "analyse_en_cours": False, "message": ("", 0.0)}
        self.analyses = []                    # comptes rendus a faire : (heure, travail)
        self.verrou_analyse = threading.Lock()
        self.pilote = (None, "")
        self.proprietaire = True
        self.longueur_m = None
        self._reinit_connexion()

    # ------------------------------------------------------------ utilitaires
    def _maj(self, **kw):
        with self.verrou:
            self.etat = dict(self.etat, **kw)

    def diag(self, texte):
        ligne = f"{datetime.now():%Y-%m-%d %H:%M:%S}  {texte}"
        print(ligne)
        if self.demo:
            return
        try:
            with open(F_DIAG, "a", encoding="utf-8") as f:
                f.write(ligne + "\n")
        except OSError:
            pass

    def _reinit_connexion(self):
        self.dossier = None
        self.cle = None
        self.setup_plat = None
        self.update_count = None
        self.n_setup = 0
        self.molettes = {}
        self.candidats = {}          # changement de molette en attente de confirmation
        self.debut_zeros = None      # debut d'une suite de lectures toutes a zero
        self.zeros_ignores = 0
        self.zeros_periode = 0
        self.zeros_signale = False
        self.etats_voiture = {}      # IsOnTrack, IsGarageVisible, PlayerCarInPitStall : pour diagnostic.txt
        self.debut_relais = None
        self.relais = 0
        self.en_relais = False
        self.fichier_relais = None
        self.ecrivain = None
        self.dernier_temps = None
        self.dernier_lc = None
        self.tour_info = None
        self.tours_relais = []
        self.attente_tour = None
        self.photos_stand = []
        self.dans_stand = False
        self.dernier_check_setup = 0.0
        self.n_changements = 0

    def _csv(self, nom, entete, ligne):
        chemin = os.path.join(self.dossier, nom)
        neuf = not os.path.exists(chemin)
        with open(chemin, "a", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f, delimiter=";")
            if neuf:
                w.writerow(entete)
            w.writerow(ligne)

    # ------------------------------------------------------------ boucle
    def run(self):
        while not self.arret.is_set():
            try:
                self._etape()
            except Exception as e:
                self.diag(f"ERREUR {e!r}")
                time.sleep(0.5)
            time.sleep(0.008)
        self._fermer_relais("fermeture de l'overlay")

    # Reglages : une molette doit garder sa nouvelle valeur ce temps avant d'etre notee
    DELAI_MOLETTE = 1.0
    # Une lecture ou toutes les molettes valent 0 en meme temps est une lecture vide d'iRacing
    # (hors de la voiture, menu, chargement). Elle n'est jamais notee comme un changement.
    # On la signale dans diagnostic.txt seulement si elle dure plus que ceci.
    DELAI_ZEROS = 1.0
    # Un relais plus court que ceci, sans aucun tour, est un faux depart (stand qui clignote)
    RELAIS_MIN_S = 10.0
    # Temps maximal d'attente du nouveau temps au tour d'iRacing apres la ligne
    ATTENTE_TEMPS_TOUR = 6.0
    # Etats de la voiture notes dans diagnostic.txt a chaque changement
    ETATS = (("IsOnTrack", "Dans la voiture", "Hors de la voiture (ESC ou sortie)"),
             ("IsGarageVisible", "Ecran du garage ouvert", "Ecran du garage ferme"),
             ("PlayerCarInPitStall", "Arrete dans le stand", "Sorti du stand"))

    def _suivre_etats(self, src):
        for nom, oui, non in self.ETATS:
            v = src.get(nom)
            if v is None:
                continue
            v = bool(v)
            avant = self.etats_voiture.get(nom)
            self.etats_voiture[nom] = v
            if avant is None:
                if v:
                    self.diag(f"Etat au depart : {oui.lower()}")
            elif v != avant:
                self.diag(oui if v else non)

    def _lire_molettes(self, src, maint):
        lus = {}
        for nom in MOLETTES:
            v = src.get(nom)
            if v is None:
                continue
            try:
                lus[nom] = float(v)
            except (TypeError, ValueError):
                continue
        if not lus:
            return
        # 1) lecture vide : toutes les molettes a 0 d'un coup -> jamais notee, peu importe la duree
        if all(abs(v) < 1e-6 for v in lus.values()):
            if self.debut_zeros is None:
                self.debut_zeros = maint
                self.zeros_periode = 0
                self.zeros_signale = False
            self.zeros_ignores += 1
            self.zeros_periode += 1
            self.candidats.clear()
            if not self.zeros_signale and maint - self.debut_zeros >= self.DELAI_ZEROS:
                self.zeros_signale = True
                self.diag("Molettes du volant a zero (hors de la voiture ou menu d'iRacing) : lectures ignorees")
            return
        if self.debut_zeros is not None:
            if self.zeros_signale:
                self.diag(f"Molettes du volant revenues apres {maint - self.debut_zeros:.0f} s "
                          f"({self.zeros_periode} lectures a zero ignorees)")
            self.debut_zeros = None
        # 2) changement confirme seulement s'il dure DELAI_MOLETTE secondes
        for nom, v in lus.items():
            avant = self.molettes.get(nom)
            if avant is None:
                self.molettes[nom] = v
                continue
            if abs(v - avant) <= 1e-6:
                self.candidats.pop(nom, None)
                continue
            cand = self.candidats.get(nom)
            if cand is None or abs(cand[0] - v) > 1e-6:
                self.candidats[nom] = (v, maint)
                continue
            if maint - cand[1] >= self.DELAI_MOLETTE:
                ou = f"relais {self.relais} tour {self.etat['tour']}" if self.en_relais else "hors relais"
                self._noter_changement("volant", f"InCarDials (live) > {nom}", f"{avant:g}", f"{v:g}", ou)
                self.molettes[nom] = v
                self.candidats.pop(nom, None)

    def _etape(self):
        src = self.src
        self._analyses_dues()
        if not src.actualiser():
            if self.etat["connecte"]:
                self.diag("iRacing deconnecte")
                if self.en_relais and not self._fermer_relais("iRacing ferme"):
                    self._prevoir_analyse(self.relais, False, None)
                self._reinit_connexion()
                self._maj(connecte=False, texte="Waiting for iRacing...", enregistre=False)
            time.sleep(0.5)
            return
        if not self.etat["connecte"]:
            self._maj(connecte=True, texte="Connected")
            self.diag(f"iRacing connecte (Race Engineer recorder {VERSION})")
        if self.dossier is None:
            self._ouvrir_session()

        maint = time.time()
        if maint - self.dernier_check_setup > 1.0:
            self.dernier_check_setup = maint
            self._surveiller_setup()
        for t_photo, motif in list(self.photos_stand):
            if maint >= t_photo:
                self.photos_stand.remove((t_photo, motif))
                self._photo_setup(motif)

        sur_piste = bool(src.get("IsOnTrack"))
        stand = bool(src.get("PlayerCarInPitStall"))
        pitroad = bool(src.get("OnPitRoad"))
        self._suivre_etats(src)
        lc = src.get("LapCompleted")

        # ----- debut et fin de relais
        if not self.en_relais and sur_piste and not stand:
            self._ouvrir_relais()
        if self.en_relais and (stand or not sur_piste):
            faux = self._fermer_relais("arret au stand" if stand else "sortie de la voiture", maint)
            if stand and not faux:
                # les pneus sont mis a jour a l'arrivee au stand : photos du reglage apres quelques secondes
                self.photos_stand += [(maint + 3.0, "stand +3 s"), (maint + 10.0, "stand +10 s")]
            if not faux:
                self._prevoir_analyse(self.relais, stand, maint)
        if stand != self.dans_stand:
            self.dans_stand = stand
            self._maj(stand=stand)

        # ----- molettes du volant (en direct)
        self._lire_molettes(src, maint)

        if not self.en_relais:
            return

        # ----- tours
        if lc is not None and lc != self.dernier_lc:
            if self.dernier_lc is not None and lc > self.dernier_lc:
                if self.attente_tour:
                    self._terminer_attente(force=True)
                t_ligne = src.get("SessionTime")
                info = self.tour_info
                duree = None
                if info and info.get("t0") is not None and t_ligne is not None and t_ligne > info["t0"]:
                    duree = t_ligne - info["t0"]
                # iRacing publie LapLastLapTime quelques secondes APRES la ligne : on garde l'ancienne
                # valeur et on attend qu'elle change (sinon on ecrirait le temps du tour precedent)
                self.attente_tour = {"limite": maint + self.ATTENTE_TEMPS_TOUR, "info": info,
                                     "pitroad": pitroad, "ancien": src.get("LapLastLapTime"),
                                     "duree": duree, "carburant": src.get("FuelLevel")}
            self.dernier_lc = lc
            self.tour_info = self._nouveau_tour()
        if self.attente_tour:
            self._terminer_attente(force=maint >= self.attente_tour["limite"])
        self._suivre_tour(pitroad)

        # ----- echantillon de telemetrie
        t = src.get("SessionTime")
        hz = float(self.cfg["enregistrement"]["frequence_hz"])
        if t is not None and (self.dernier_temps is None or t - self.dernier_temps >= 1.0 / hz - 1e-4
                              or t < self.dernier_temps):
            self.dernier_temps = t
            self.ecrivain.writerow([self.relais] + [valeur_csv(src.get(c)) for c in CANAUX])
            self.n_echantillons += 1
            if self.n_echantillons % 300 == 0:
                self.fichier_relais.flush()
                try:
                    self._maj(taille=os.path.getsize(self.chemin_relais))
                except OSError:
                    pass

    # ------------------------------------------------------------ session
    def _ouvrir_session(self):
        src = self.src
        try:
            di = src.section("DriverInfo")
            idx = di["DriverCarIdx"]
            voiture = next(d for d in di["Drivers"] if d["CarIdx"] == idx)["CarScreenName"]
        except Exception:
            voiture = "Voiture inconnue"
        try:
            wi = src.section("WeekendInfo")
            piste = f'{wi["TrackDisplayName"]} - {wi.get("TrackConfigName") or ""}'.strip(" -")
        except Exception:
            wi, piste = {}, "Piste inconnue"
        self.cle = f"{voiture} | {piste}"
        nom = f"{datetime.now():%Y-%m-%d_%H%M}_{propre_nom(voiture)}_{propre_nom(piste)}"
        base = D_ENREG if not self.demo else os.path.join(DOSSIER, "demo_enregistrements")
        self.dossier = os.path.join(base, nom)
        os.makedirs(os.path.join(self.dossier, "reglages"), exist_ok=True)
        # reglage fixe ou libre (WeekendOptions, a confirmer avec les vraies donnees)
        fixe = "?"
        try:
            v = (wi.get("WeekendOptions") or {}).get("IsFixedSetup")
            if v is not None:
                fixe = "Yes" if int(v) else "No"
        except Exception:
            pass
        src.ecrire_brut(os.path.join(self.dossier, "session_info_debut.txt"))
        noms = src.noms_variables()
        manquants = [c for c in CANAUX if c not in noms]
        with open(os.path.join(self.dossier, "variables_disponibles.txt"), "w", encoding="utf-8") as f:
            f.write(f"Voiture/piste : {self.cle}\nReglage fixe : {fixe}\n\n")
            f.write("Variables enregistrees ABSENTES pour cette voiture :\n")
            f.write("\n".join("  " + m for m in manquants) or "  (aucune)")
            f.write(f"\n\nToutes les variables disponibles ({len(noms)}) :\n")
            f.write("\n".join("  " + n for n in sorted(noms, key=str.lower)))
        self._identifier_pilote(di if isinstance(di, dict) else {})
        self.longueur_m = None
        try:
            m = re.search(r"([\d.]+)\s*km", str(wi.get("TrackLength", "")))
            if m:
                self.longueur_m = float(m.group(1)) * 1000.0
        except Exception:
            pass
        self.voiture, self.piste = voiture, piste
        self.diag(f"Session : {self.cle}  reglage fixe={fixe}  dossier={self.dossier}")
        if manquants:
            self.diag("Variables absentes : " + ", ".join(manquants))
        self._maj(fixe=fixe, dossier=self.dossier, voiture=voiture, piste=piste)
        self._surveiller_setup(force=True)

    # ------------------------------------------------------------ pilote (apprend seulement avec vous)
    def _identifier_pilote(self, di):
        """Le proprietaire est le premier compte iRacing vu par ce programme (note dans config.json).
        Un autre compte : compte rendu affiche, mais rien n'est appris."""
        uid = di.get("DriverUserID")
        nom = ""
        try:
            idx = di["DriverCarIdx"]
            d = next(d for d in di["Drivers"] if d["CarIdx"] == idx)
            nom = str(d.get("UserName") or "")
            if uid is None:
                uid = d.get("UserID")
        except Exception:
            pass
        uid = None if uid is None else str(uid)
        self.pilote = (uid, nom)
        p = self.cfg.setdefault("pilote", {"user_id": None, "nom": ""})
        if uid and not p.get("user_id") and not self.demo:
            p["user_id"], p["nom"] = uid, nom
            sauver_json(F_CONFIG, self.cfg)
            self.diag(f"Proprietaire de la memoire : {nom} (compte iRacing {uid})")
        proprio = p.get("user_id")
        self.proprietaire = self.demo or not uid or not proprio or uid == str(proprio)
        apprend = bool(self.cfg["ingenieur"].get("apprendre", True))
        if not self.proprietaire:
            txt = f"Learning OFF: {nom or 'other driver'} is not the owner"
            self.diag(f"Autre pilote ({nom}, {uid}) : comptes rendus seulement, rien n'est appris")
        elif not apprend:
            txt = "Learning OFF (config.json)"
        else:
            txt = f"Learning ON · {nom or p.get('nom') or 'you'} only"
        self._maj(apprentissage=txt)

    # ------------------------------------------------------------ compte rendu (ingenieur 0.2)
    DELAI_CR_STAND = 12.0      # attendre la photo du reglage « stand +10 s » (pneus a jour)
    DELAI_CR_AUTRE = 2.0

    def _prevoir_analyse(self, n, stand, maint):
        job = {"n": n, "dossier": self.dossier, "cle": self.cle, "voiture": getattr(self, "voiture", ""),
               "piste": getattr(self, "piste", ""), "longueur": self.longueur_m, "fixe": self.etat.get("fixe") == "Yes",
               "proprio": self.proprietaire, "pilote": self.pilote}
        self.analyses.append(((maint or time.time()) + (self.DELAI_CR_STAND if stand else self.DELAI_CR_AUTRE), job))

    def _analyses_dues(self):
        maint = time.time()
        for quand, job in list(self.analyses):
            if maint >= quand:
                self.analyses.remove((quand, job))
                threading.Thread(target=self._analyser, args=(job,), daemon=True).start()

    def _memoire(self, job):
        if not job["proprio"] or not self.cfg["ingenieur"].get("apprendre", True):
            return None
        uid, nom = job["pilote"]
        chemin = F_MEMPIL if not self.demo else os.path.join(DOSSIER, "demo_memoire_pilote.json")
        return MemoirePilote(chemin, uid or self.cfg.get("pilote", {}).get("user_id") or "proprietaire", nom, job["cle"])

    def _analyser(self, job, afficher=True):
        with self.verrou_analyse:
            self._maj(analyse_en_cours=True)
            try:
                langue = self.cfg["ingenieur"].get("langue", "en")
                mem = self._memoire(job)
                apprendre = mem is not None and not mem.deja_appris(job["dossier"], job["n"])
                note = "" if job["proprio"] else ("Learning OFF: not the owner's iRacing account. Nothing is learned from these laps."
                                                  if langue != "fr" else
                                                  "Apprentissage coupé : ce n'est pas le compte iRacing du propriétaire. Rien n'est appris de ces tours.")
                res = analyse_relais.analyser(job["dossier"], job["n"], mem, langue, self.cfg["enregistrement"],
                                              job["longueur"])
                regles = conseils.charger_regles(job["voiture"])
                rap = conseils.rapport(res, mem, regles, job["fixe"], langue, job["voiture"], job["piste"],
                                       apprendre=apprendre, note_pilote=note)
                texte = conseils.texte_rapport(rap)
                d = os.path.join(job["dossier"], "comptes_rendus")
                os.makedirs(d, exist_ok=True)
                chemin = os.path.join(d, f"run_{job['n']:02d}.txt")
                with open(chemin, "w", encoding="utf-8") as f:
                    f.write(texte)
                if afficher:
                    if not self.demo:
                        with open(F_DERNIER_CR, "w", encoding="utf-8") as f:
                            f.write(texte)
                    self._maj(rapport=rap, rapport_id=self.etat["rapport_id"] + 1, rapport_fichier=chemin)
                c = rap.get("conseil")
                self.diag(f"Compte rendu relais {job['n']} : {res['propres']} tours propres, "
                          f"conseil={c['id'] + ' ' + str(c['avant']) + ' -> ' + str(c['apres']) if c else 'aucun'}, "
                          f"appris={'oui' if apprendre else 'non'}")
                return rap
            except Exception as e:
                import traceback
                self.diag(f"ERREUR compte rendu relais {job['n']} : {e!r}\n{traceback.format_exc()}")
                return None
            finally:
                self._maj(analyse_en_cours=False)

    def apprendre_anciens(self):
        """Relit vos anciens enregistrements (0.1.x et 0.2), du plus vieux au plus recent, pour remplir la memoire."""
        base = D_ENREG if not self.demo else os.path.join(DOSSIER, "demo_enregistrements")
        proprio = str(self.cfg.get("pilote", {}).get("user_id") or "")
        n_ok = n_saut = 0
        for d in sorted(glob.glob(os.path.join(base, "*"))):
            if not os.path.isdir(d):
                continue
            try:
                with open(os.path.join(d, "variables_disponibles.txt"), "r", encoding="utf-8") as f:
                    cle = f.readline().split(":", 1)[1].strip()
            except (OSError, IndexError):
                continue
            info = analyse_relais.lire_session(d)
            if proprio and info["user_id"] and info["user_id"] != proprio:
                n_saut += 1
                continue
            voiture, _, piste = cle.partition(" | ")
            fixe = False
            try:
                with open(os.path.join(d, "variables_disponibles.txt"), "r", encoding="utf-8") as f:
                    fixe = "Reglage fixe : Yes" in f.read(300)
            except OSError:
                pass
            for chemin in sorted(glob.glob(os.path.join(d, "relais_*.csv.gz"))):
                try:
                    n = int(re.search(r"relais_(\d+)", chemin).group(1))
                except (AttributeError, ValueError):
                    continue
                job = {"n": n, "dossier": d, "cle": cle, "voiture": voiture, "piste": piste,
                       "longueur": info["longueur_m"], "fixe": fixe, "proprio": True,
                       "pilote": (proprio or info["user_id"], info["nom"] or "")}
                mem = self._memoire(job)
                if mem is None or mem.deja_appris(d, n):
                    continue
                if self._analyser(job, afficher=False):
                    n_ok += 1
        msg = f"Learned {n_ok} old run(s)" + (f", {n_saut} folder(s) of another driver skipped" if n_saut else "")
        self.diag(f"Apprentissage des anciens enregistrements : {msg}")
        self._maj(message=(msg, time.time() + 10))

    # ------------------------------------------------------------ reglage
    def _surveiller_setup(self, force=False):
        setup = self.src.section("CarSetup")
        if not setup:
            return
        uc = setup.get("UpdateCount")
        if not force and uc == self.update_count:
            return
        self.update_count = uc
        plat = aplatir(setup)
        contexte = ("stand" if self.src.get("PlayerCarInPitStall") else
                    "en piste" if self.src.get("IsOnTrack") else "garage")
        ou = f"relais {self.relais}" if self.relais else "avant le 1er relais"
        if self.setup_plat is None:
            # premier reglage de la session : comparaison avec la derniere fois (autre jour)
            ancien = self.memoire.get(self.cle)
            if ancien:
                self._comparer(ancien, plat, "depuis la derniere session")
        else:
            self._comparer(self.setup_plat, plat, f"{contexte}, {ou}")
        self.setup_plat = plat
        self.memoire[self.cle] = plat
        sauver_json(F_MEMOIRE if not self.demo else os.path.join(DOSSIER, "demo_derniers_reglages.json"),
                    self.memoire)
        self._sauver_setup(setup, f"UpdateCount {uc} ({contexte})")

    def _photo_setup(self, motif):
        setup = self.src.section("CarSetup")
        if setup:
            self._sauver_setup(setup, motif)

    def _sauver_setup(self, setup, motif):
        self.n_setup += 1
        nom = f"setup_{self.n_setup:03d}_{datetime.now():%H%M%S}.json"
        sauver_json(os.path.join(self.dossier, "reglages", nom),
                    {"heure": f"{datetime.now():%Y-%m-%d %H:%M:%S}", "motif": motif, "relais": self.relais,
                     "CarSetup": setup})

    def _comparer(self, avant, apres, contexte):
        n_mesures = 0
        for chemin in sorted(set(avant) | set(apres)):
            a, b = avant.get(chemin), apres.get(chemin)
            if a != b:
                genre = "mesure" if est_mesure(chemin) else "reglage"
                self._noter_changement(genre, chemin, a or "", b or "", contexte)
                n_mesures += genre == "mesure"
        if n_mesures:
            self.diag(f"Mesures du garage recues d'iRacing ({n_mesures} valeurs : pneus, aero...)  [{contexte}]")

    def _noter_changement(self, genre, chemin, avant, apres, contexte):
        self._csv("changements.csv", ["date", "type", "reglage", "avant", "apres", "contexte"],
                  [f"{datetime.now():%Y-%m-%d %H:%M:%S}", genre, chemin, avant, apres, contexte])
        if genre != "mesure":
            self.n_changements += 1
            self._maj(changements=self.n_changements,
                      dernier_changement=f"{nom_court(chemin)}: {avant} -> {apres}")
            self.diag(f"Changement ({genre}) {chemin} : {avant} -> {apres}  [{contexte}]")

    # ------------------------------------------------------------ relais
    def _ouvrir_relais(self):
        self.relais += 1
        self.en_relais = True
        self.chemin_relais = os.path.join(self.dossier, f"relais_{self.relais:02d}.csv.gz")
        self.fichier_relais = gzip.open(self.chemin_relais, "wt", newline="", encoding="utf-8")
        self.ecrivain = csv.writer(self.fichier_relais, delimiter=";")
        self.ecrivain.writerow(["relais"] + CANAUX)
        self.n_echantillons = 0
        self.dernier_temps = None
        self.dernier_lc = self.src.get("LapCompleted")
        self.tours_relais = []
        self.tour_info = self._nouveau_tour(premier=True)
        self.debut_relais = time.time()
        self.diag(f"Debut du relais {self.relais}")
        self._maj(relais=self.relais, tour=0, propres=0, enregistre=True, texte="Recording", taille=0)

    def _terminer_attente(self, force=False):
        """Ferme le tour en attente des que iRacing a publie son temps (ou, apres le delai,
        avec la duree mesuree par l'enregistreur)."""
        att = self.attente_tour
        if not att:
            return
        cur = self.src.get("LapLastLapTime")
        nouveau = (cur is not None and cur > 0
                   and (att["ancien"] is None or abs(cur - att["ancien"]) > 1e-4))
        if not nouveau and not force:
            return
        self.attente_tour = None
        self._fermer_tour(att["info"], att["pitroad"], cur if nouveau else None, att["duree"], att["carburant"])

    def _fermer_relais(self, motif, maint=None):
        """Retourne True si le relais etait un faux depart (efface)."""
        if not self.en_relais:
            return False
        if self.attente_tour:
            self._terminer_attente(force=True)
        self.en_relais = False
        try:
            self.fichier_relais.close()
        except Exception:
            pass
        duree = (maint or time.time()) - (self.debut_relais or 0)
        if not self.tours_relais and duree < self.RELAIS_MIN_S:
            try:
                os.remove(self.chemin_relais)
            except OSError:
                pass
            self.diag(f"Faux depart ignore ({duree:.1f} s hors du stand, aucun tour) : relais {self.relais} efface")
            self.relais -= 1
            self._maj(relais=self.relais, enregistre=False, texte="Connected")
            return True
        propres = [t for t in self.tours_relais if t["propre"]]
        meilleur = min((t["temps"] for t in propres), default=None)
        resume = (f"Run {self.relais}: {len(self.tours_relais)} laps, {len(propres)} clean"
                  + (f", best {meilleur // 60:.0f}:{meilleur % 60:06.3f}" if meilleur else ""))
        mini = int(self.cfg["enregistrement"]["tours_propres_min"])
        if len(propres) < mini:
            resume += f" (less than {mini} clean laps)"
        self.diag(f"Fin du relais {self.relais} ({motif}) : {resume}  echantillons={self.n_echantillons}")
        self._maj(enregistre=False, texte="Saved", dernier_relais=resume)
        return False

    # ------------------------------------------------------------ tours
    def _nouveau_tour(self, premier=False):
        src = self.src
        lc = src.get("LapCompleted")
        return {"numero": None if lc is None else lc + 1, "premier": premier, "hors_piste": False, "jaune": False,
                "incidents": src.get("PlayerCarMyIncidentCount") or 0, "pitroad": bool(src.get("OnPitRoad")),
                "t0": src.get("SessionTime"),
                "vmax": 0.0, "frein": 0, "abs": 0, "carburant": src.get("FuelLevel"),
                "molettes": {n: src.get(n) for n in MOLETTES}}

    def _suivre_tour(self, pitroad):
        info, src = self.tour_info, self.src
        if info is None:
            return
        if src.get("PlayerTrackSurface") == HORS_PISTE:
            info["hors_piste"] = True
        if (src.get("SessionFlags") or 0) & JAUNE:
            info["jaune"] = True
        if pitroad:
            info["pitroad"] = True
        info["vmax"] = max(info["vmax"], src.get("Speed") or 0.0)
        if (src.get("Brake") or 0) > 0.3:
            info["frein"] += 1
            if src.get("BrakeABSactive"):
                info["abs"] += 1

    def _fermer_tour(self, info, fin_sur_pitroad, temps_iracing=None, duree=None, carb=None):
        if info is None:
            return
        src = self.src
        temps, source = temps_iracing, "iRacing"
        if not temps and duree and not info["premier"]:
            # iRacing n'a pas publie de nouveau temps : duree mesuree par l'enregistreur (au 1/10 s)
            temps, source = duree, "mesure"
        if not temps:
            source = ""
        raisons = []
        if info["premier"]:
            raisons.append("tour de sortie")
        if info["pitroad"] or fin_sur_pitroad:
            raisons.append("voie des puits")
        if info["hors_piste"]:
            raisons.append("hors piste")
        if info["jaune"]:
            raisons.append("drapeau jaune")
        if (src.get("PlayerCarMyIncidentCount") or 0) > info["incidents"]:
            raisons.append("incident")
        if not temps or temps <= 0:
            raisons.append("temps invalide")
        propres = [t["temps"] for t in self.tours_relais if t["propre"]]
        lent = float(self.cfg["enregistrement"]["ecart_tour_lent_pct"]) / 100.0
        if temps and propres and temps > min(propres) * (1 + lent):
            raisons.append(f"plus lent de plus de {lent * 100:g} %")
        propre = not raisons
        tour = {"temps": temps or 0.0, "propre": propre}
        self.tours_relais.append(tour)
        if carb is None:
            carb = src.get("FuelLevel")
        abs_pct = 100.0 * info["abs"] / info["frein"] if info["frein"] else 0.0
        self._csv("tours.csv",
                  ["date", "relais", "tour", "temps_s", "propre", "raison", "vitesse_max_kmh",
                   "abs_pct_freinage", "carburant_L", "conso_L", "repartition", "abs", "tc1", "tc2",
                   "duree_mesuree_s", "source_temps"],
                  [f"{datetime.now():%Y-%m-%d %H:%M:%S}", self.relais, info["numero"],
                   f"{temps:.3f}" if temps else "", int(propre), ", ".join(raisons),
                   f"{info['vmax'] * 3.6:.1f}", f"{abs_pct:.0f}",
                   "" if carb is None else f"{carb:.2f}",
                   "" if carb is None or info["carburant"] is None else f"{info['carburant'] - carb:.3f}",
                   valeur_csv(info["molettes"].get("dcBrakeBias")), valeur_csv(info["molettes"].get("dcABS")),
                   valeur_csv(info["molettes"].get("dcTractionControl")),
                   valeur_csv(info["molettes"].get("dcTractionControl2")),
                   f"{duree:.1f}" if duree else "", source])
        n_propres = sum(1 for t in self.tours_relais if t["propre"])
        self._maj(tour=len(self.tours_relais), propres=n_propres)

    # ------------------------------------------------------------ envoi
    def preparer_envoi(self):
        """Un seul zip avec tout ce qu'il faut me renvoyer."""
        base = D_ENREG if not self.demo else os.path.join(DOSSIER, "demo_enregistrements")
        if not os.path.isdir(base):
            return None
        nom = os.path.join(DOSSIER, f"envoi_ingenieur_{datetime.now():%Y%m%d_%H%M}.zip")
        with zipfile.ZipFile(nom, "w", zipfile.ZIP_DEFLATED) as z:
            for racine, _, fichiers in os.walk(base):
                for f in fichiers:
                    chemin = os.path.join(racine, f)
                    z.write(chemin, os.path.relpath(chemin, DOSSIER))
            for f in (F_DIAG, F_CONFIG):
                if os.path.exists(f):
                    z.write(f, os.path.basename(f))
        return nom


# ============================================================ panneau
class Overlay:
    FOND = "#0d1014"
    PANNEAU = "#161b22"
    TRAIT = "#2a313b"
    TEXTE = "#e9edf1"
    GRIS = "#8b949e"
    CYAN = "#5fd4e6"
    VERT = "#2ecc71"
    ROUGE = "#ff3b3b"
    JAUNE = "#f1c40f"
    TAILLE = (330, 176)
    TAILLE_CR = (620, 420)
    ONGLETS = ("ENGINEER", "TIRES", "DRIVING")

    def __init__(self, demo=False, auto=False):
        self.cfg = completer(charger_json(F_CONFIG, {}) or {}, json.loads(json.dumps(CONFIG_DEFAUT)))
        self.demo = demo
        if demo:
            self.src = SourceDemo()
        else:
            try:
                self.src = SourceIRacing()
            except ImportError:
                raise SystemExit("pyirsdk manquant : lancez installer.bat")
        self.enreg = Enregistreur(self.src, self.cfg, demo)
        self.message = ("", 0.0)
        self.clignote = False
        self.boutons = []
        self.vue = "petit"              # petit (en piste) / rapport (au stand)
        self.onglet = "ENGINEER"
        self.defil = 0
        self.vu_rapport = 0
        self.rapport_a_ouvrir = False
        self.etait_en_relais = False
        self.maj = VerifMaj(VERSION, r"^engineer-v(\d+(?:\.\d+)+)$", self.cfg.setdefault("mise_a_jour", {}))
        self._construire_fenetre()
        self.visib = Visibilite(self.root, auto and not demo)

    # ----------------------------------------------------------------- fenetre
    def _construire_fenetre(self):
        a = self.cfg["affichage"]
        self.echelle = a["echelle"]
        self.alpha = a.get("opacite", 0.9)
        self.root = tk.Tk()
        self.root.title("PapaBinZ Race Engineer")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        try:
            self.root.attributes("-alpha", self.alpha)
        except tk.TclError:
            pass
        self.root.geometry(f"+{a['x']}+{a['y']}")
        self.canvas = tk.Canvas(self.root, bg=self.FOND, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<ButtonPress-1>", self._debut_glisser)
        self.canvas.bind("<B1-Motion>", self._glisser)
        self.canvas.bind("<ButtonRelease-1>",
                         lambda e: None if getattr(self, "_sur_bouton", False) else self._sauver())
        self.canvas.bind("<Button-3>", self._menu)
        self.canvas.bind("<MouseWheel>", lambda e: self._molette(1 if e.delta > 0 else -1))
        self.canvas.bind("<Button-4>", lambda e: self._molette(1))
        self.canvas.bind("<Button-5>", lambda e: self._molette(-1))
        self.menu = tk.Menu(self.root, tearoff=0)
        self.menu.add_command(label="Show last report", command=self._montrer_rapport)
        self.menu.add_command(label="Open report file", command=self._ouvrir_rapport)
        langue = tk.Menu(self.menu, tearoff=0)
        langue.add_command(label="English", command=lambda: self._langue("en"))
        langue.add_command(label="Français (explications)", command=lambda: self._langue("fr"))
        self.menu.add_cascade(label="Explanations language", menu=langue)
        self.menu.add_separator()
        self.menu.add_command(label="Learn from my old recordings", command=self._apprendre_anciens)
        self.menu.add_command(label="Forget my memory for this car + track", command=self._oublier)
        self.menu.add_separator()
        taille = tk.Menu(self.menu, tearoff=0)
        for nom, v in (("Very small (50 %)", 0.5), ("Small (70 %)", 0.7), ("Medium (85 %)", 0.85),
                       ("Normal (100 %)", 1.0), ("Large (120 %)", 1.2), ("Very large (150 %)", 1.5)):
            taille.add_command(label=nom, command=lambda v=v: self._zoom(v - self.echelle))
        self.menu.add_cascade(label="Size", menu=taille)
        self.menu.add_command(label="More transparent", command=lambda: self._opacite(-0.08))
        self.menu.add_command(label="Less transparent", command=lambda: self._opacite(0.08))
        self.var_verrou = tk.BooleanVar(self.root, value=self._verrouillee())
        self.menu.add_checkbutton(label="Lock position (the window stays in place)",
                                  variable=self.var_verrou, command=self._basculer_verrou)
        self.menu.add_separator()
        self.menu.add_command(label="Open recordings folder", command=self._ouvrir_dossier)
        self.menu.add_command(label="Prepare files to send (zip)", command=self._preparer_envoi)
        self.menu.add_separator()
        self.var_maj = tk.BooleanVar(self.root, value=bool(self.maj.r.get("actif", True)))
        self.menu.add_checkbutton(label="Check for updates (GitHub, once a day)",
                                  variable=self.var_maj, command=self._basculer_maj)
        self.menu.add_command(label="Update: open the releases page", command=self.maj.ouvrir_page)
        self._menu_maj = self.menu.index("end")
        self.menu.add_separator()
        self.menu.add_command(label="Quit", command=self.quitter)
        self._redimensionner()

    def _taille(self):
        return self.TAILLE_CR if self.vue == "rapport" else self.TAILLE

    def _redimensionner(self):
        s = self.echelle
        tw, th = self._taille()
        self.W, self.H = int(tw * s), int(th * s)
        self.canvas.config(width=self.W, height=self.H)
        self.root.geometry(f"{self.W}x{self.H}")

    def _changer_vue(self, vue):
        if vue != self.vue:
            self.vue = vue
            self.defil = 0
            self._redimensionner()

    def _opacite(self, d):
        self.alpha = round(min(max(self.alpha + d, 0.35), 1.0), 2)
        try:
            self.root.attributes("-alpha", self.alpha)
        except tk.TclError:
            pass
        self._sauver()

    def _debut_glisser(self, e):
        self._dx, self._dy = e.x, e.y
        self._sur_bouton = False
        self._averti = False
        for x1, y1, x2, y2, action in self.boutons:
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
                self.message = ("Position locked: right-click to unlock", time.time() + 3)
            return
        x = self.root.winfo_x() + e.x - self._dx
        y = self.root.winfo_y() + e.y - self._dy
        self.root.geometry(f"+{x}+{y}")

    def _sauver(self):
        a = self.cfg["affichage"]
        if not self._verrouillee():             # verrouillee : la place gardee ne change pas
            a["x"], a["y"] = self.root.winfo_x(), self.root.winfo_y()
        a["echelle"], a["opacite"] = round(self.echelle, 2), self.alpha
        if not self.demo:
            sauver_json(F_CONFIG, self.cfg)

    # ------------------------------------------------------------ position verrouillee (version 0.2.1)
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
        self._sauver()
        self.message = (texte, time.time() + 3)

    def _garder_position(self):
        """Toutes les 2 s : si Windows ou iRacing a deplace la fenetre, elle revient a sa place."""
        try:
            if self._verrouillee() and self.root.winfo_viewable() and not menu_ouvert():     # un menu ouvert reste devant
                a = self.cfg["affichage"]
                if (self.root.winfo_x(), self.root.winfo_y()) != (a["x"], a["y"]):
                    self.root.geometry(f"+{a['x']}+{a['y']}")
                    self.root.lift()
                self.root.attributes("-topmost", True)
        except tk.TclError:
            pass
        self.root.after(2000, self._garder_position)

    # ------------------------------------------------------------ mise a jour (version 0.2.1)
    def _debut_maj(self):
        self._menu_mise_a_jour()
        if self.maj.lancer():
            self.root.after(1000, self._suivre_maj, 30)

    def _suivre_maj(self, essais):
        if self.maj.termine():
            self._sauver()
            self._menu_mise_a_jour()
        elif essais > 0:
            self.root.after(1000, self._suivre_maj, essais - 1)

    def _menu_mise_a_jour(self):
        d = self.maj.disponible()
        self.menu.entryconfig(self._menu_maj, label=(f"Update available: version {d[0]} (open the page)"
                                                      if d else "Update: open the releases page"))

    def _basculer_maj(self):
        self.maj.r["actif"] = not self.maj.r.get("actif", True)
        self.var_maj.set(self.maj.r["actif"])
        self._sauver()
        self.message = ("Updates: check on" if self.maj.r["actif"] else "Updates: check off", time.time() + 3)
        self._menu_mise_a_jour()
        if self.maj.r["actif"] and self.maj.lancer(force=True):
            self.root.after(1000, self._suivre_maj, 30)

    def _zoom(self, d):
        self.echelle = round(min(max(self.echelle + d, 0.4), 3.0), 2)
        self._redimensionner()
        self._sauver()

    def _molette(self, sens):
        if self.vue == "rapport":
            self.defil = max(0, self.defil - 3 * sens)
        else:
            self._zoom(0.1 * sens)

    def _menu(self, e):
        self.menu.tk_popup(e.x_root, e.y_root)

    def _ouvrir(self, chemin):
        try:
            if WINDOWS:
                os.startfile(chemin)
            else:
                print("Ouvrir :", chemin)
        except OSError as e:
            print("Ouverture impossible :", e)

    def _ouvrir_dossier(self):
        d = D_ENREG if not self.demo else os.path.join(DOSSIER, "demo_enregistrements")
        os.makedirs(d, exist_ok=True)
        self._ouvrir(d)

    def _preparer_envoi(self):
        nom = self.enreg.preparer_envoi()
        if nom:
            self.message = (f"Zip ready: {os.path.basename(nom)}", time.time() + 8)
            self._ouvrir(DOSSIER)
        else:
            self.message = ("Nothing recorded yet", time.time() + 5)

    def _montrer_rapport(self):
        if self.enreg.etat.get("rapport"):
            self._changer_vue("rapport")
        else:
            self.message = ("No report yet: drive a run and stop in your pit stall", time.time() + 6)

    def _ouvrir_rapport(self):
        f = self.enreg.etat.get("rapport_fichier")
        if f and os.path.exists(f):
            self._ouvrir(f)
        else:
            self.message = ("No report file yet", time.time() + 5)

    def _langue(self, l):
        self.cfg["ingenieur"]["langue"] = l
        self._sauver()
        self.message = ("Explanations in English from the next report" if l == "en"
                        else "Explications en français dès le prochain compte rendu", time.time() + 6)

    def _apprendre_anciens(self):
        self.message = ("Reading your old recordings...", time.time() + 30)
        threading.Thread(target=self.enreg.apprendre_anciens, daemon=True).start()

    def _oublier(self):
        from tkinter import messagebox
        e = self.enreg
        if not e.cle:
            self.message = ("Open a session first (car + track)", time.time() + 5)
            return
        if messagebox.askyesno("PapaBinZ Race Engineer",
                               f"Forget everything learned for:\n{e.cle} ?\n\n(recordings stay on disk)"):
            job = {"proprio": e.proprietaire, "pilote": e.pilote, "cle": e.cle}
            mem = e._memoire(job)
            if mem:
                mem.effacer_combo()
                self.message = ("Memory cleared for this car + track", time.time() + 6)

    def quitter(self):
        self._sauver()
        self.enreg.arret.set()
        self.enreg.join(timeout=3)
        self.root.destroy()

    # ------------------------------------------------------------ boucle
    def demarrer(self):
        self.enreg.start()
        self.root.after(200, self._boucle)
        self.root.after(2000, self._garder_position)
        garder_devant(self.root)
        if not self.demo:
            self.root.after(8000, self._debut_maj)
        self.root.mainloop()

    def _boucle(self):
        self.clignote = not self.clignote
        with self.enreg.verrou:
            e = dict(self.enreg.etat)
        if e.get("message") and e["message"][1] > self.message[1]:
            self.message = e["message"]
        # nouveau compte rendu : on l'ouvre (au stand) ; depart d'un relais : on revient au petit panneau
        if e["rapport_id"] != self.vu_rapport:
            self.vu_rapport = e["rapport_id"]
            self.rapport_a_ouvrir = self.cfg["ingenieur"].get("ouvrir_compte_rendu_au_stand", True)
        if self.rapport_a_ouvrir and not e["enregistre"]:
            # jamais pendant un relais : s'il est deja reparti, le compte rendu s'ouvrira au prochain arret
            self.rapport_a_ouvrir = False
            self.onglet = "ENGINEER"
            self._changer_vue("rapport")
        if e["enregistre"] and not self.etait_en_relais:
            self._changer_vue("petit")
        self.etait_en_relais = e["enregistre"]
        self.visib.mettre_a_jour(e["connecte"] or self.vue == "rapport")
        if not self.visib.cache:
            try:
                if self.vue == "rapport" and e.get("rapport"):
                    self._dessiner_rapport(e)
                else:
                    self._dessiner(e)
            except Exception as ex:
                print("Erreur affichage :", ex)
        self.root.after(250 if not self.visib.cache else 500, self._boucle)

    # ------------------------------------------------------------ dessin
    def _rrect(self, x1, y1, x2, y2, r, **kw):
        pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
               x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
        return self.canvas.create_polygon(pts, smooth=True, **kw)

    def _bouton(self, x1, y1, x2, y2, txt, action, fond, coul, taille=12):
        c, s = self.canvas, self.echelle
        self._rrect(x1 * s, y1 * s, x2 * s, y2 * s, 5 * s, fill=fond, outline="#3a4350")
        c.create_text((x1 + x2) / 2 * s, (y1 + y2) / 2 * s, text=txt, fill=coul,
                      font=(POLICE, int(taille * s), "bold"))
        self.boutons.append((x1 * s, y1 * s, x2 * s, y2 * s, action))

    def _entete(self, e, titre):
        c, s = self.canvas, self.echelle
        f = lambda t: (POLICE, int(t * s), "bold")
        W = self._taille()[0]
        h = 28
        if self.demo:
            c.create_rectangle(0, 0, self.W, h * s, fill="#ff8c1a", outline="")
            c.create_text(10 * s, h / 2 * s, anchor="w", text="DEMO · not iRacing", fill="#111", font=f(10))
            fb, cb = "#e0761a", "#111"
        else:
            c.create_rectangle(0, 0, self.W, h * s, fill=self.PANNEAU, outline="")
            c.create_oval(10 * s, (h / 2 - 4.5) * s, 19 * s, (h / 2 + 4.5) * s,
                          fill=self.VERT if e["connecte"] else self.ROUGE, outline="")
            c.create_text(25 * s, h / 2 * s, anchor="w",
                          text=titre if e["connecte"] or self.vue == "rapport" else "iRacing not connected",
                          fill=self.TEXTE, font=f(10))
            fb, cb = "#232a33", self.TEXTE
        self._bouton(W - 28, 4, W - 6, h - 4, "+", lambda: self._zoom(0.05), fb, cb)
        self._bouton(W - 54, 4, W - 32, h - 4, "–", lambda: self._zoom(-0.05), fb, cb)
        return h

    def _dessiner(self, e):
        c, s = self.canvas, self.echelle
        f = lambda t, gras=True: (POLICE, int(t * s), "bold" if gras else "normal")
        W = self.TAILLE[0]
        c.delete("all")
        self.boutons = []
        h = self._entete(e, f"Race Engineer {VERSION}")
        if not e["connecte"]:
            c.create_text(self.W / 2, (h + (self.TAILLE[1] - h) / 2) * s, text="Waiting for iRacing...",
                          fill=self.GRIS, font=f(12))
            d = self.maj.disponible()
            msg, fin = self.message
            bas, coul = ((msg, self.CYAN) if time.time() < fin else
                         (f"New version {d[0]} available (right-click)", self.JAUNE) if d else
                         (f"Race Engineer {VERSION}", self.GRIS))
            c.create_text(self.W / 2, 124 * s, text=bas, fill=coul, font=f(9))
            return
        # ligne 1 : etat du relais
        if e["enregistre"]:
            pastille = self.ROUGE if self.clignote else "#7a1d1d"
            c.create_oval(12 * s, 42 * s, 22 * s, 52 * s, fill=pastille, outline="")
            txt = f"Run {e['relais']} · Lap {e['tour']} · {e['propres']} clean"
            c.create_text(30 * s, 47 * s, anchor="w", text=txt, fill=self.TEXTE, font=f(13))
        else:
            txt = "In pit stall" if e["stand"] else ("Ready" if not e["relais"] else "Not on track")
            if e.get("analyse_en_cours") or self.enreg.analyses:
                txt += " · writing report..."
            c.create_text(12 * s, 47 * s, anchor="w", text=txt, fill=self.CYAN, font=f(13))
        mini = int(self.cfg["enregistrement"]["tours_propres_min"])
        if e["enregistre"] and e["propres"] < mini:
            c.create_text((W - 12) * s, 47 * s, anchor="e", text=f"need {mini}", fill=self.GRIS, font=f(9, False))
        # ligne 2 : dernier relais + bouton du compte rendu
        c.create_text(12 * s, 70 * s, anchor="w", text=(e["dernier_relais"] or "No run saved yet")[:44],
                      fill=self.GRIS if not e["dernier_relais"] else self.TEXTE, font=f(9, False))
        if e.get("rapport"):
            self._bouton(W - 70, 61, W - 10, 79, "Report", lambda: self._changer_vue("rapport"),
                         "#1d3b2a", self.VERT, 9)
        c.create_line(10 * s, 84 * s, self.W - 10 * s, 84 * s, fill=self.TRAIT)
        # ligne 3 : conseil en cours (ou changements)
        rap = e.get("rapport")
        cons = rap.get("conseil") if rap else None
        if cons:
            c.create_text(12 * s, 98 * s, anchor="w", text="Next change:", fill=self.TEXTE, font=f(10))
            nom = conseils.nom_garage(cons["chemin"]).split(" > ")[-1]
            c.create_text(12 * s, 116 * s, anchor="w", text=f"{nom}: {cons['avant']} → {cons['apres']}"[:50],
                          fill=self.JAUNE, font=f(9))
        else:
            n = e["changements"]
            c.create_text(12 * s, 98 * s, anchor="w", text=f"Setup changes detected: {n}", fill=self.TEXTE, font=f(10))
            if e["dernier_changement"]:
                c.create_text(12 * s, 116 * s, anchor="w", text=("Last: " + e["dernier_changement"])[:48],
                              fill=self.JAUNE, font=f(9, False))
        c.create_line(10 * s, 130 * s, self.W - 10 * s, 130 * s, fill=self.TRAIT)
        # ligne 4 : infos
        hz = self.cfg["enregistrement"]["frequence_hz"]
        mo = e["taille"] / 1e6
        c.create_text(12 * s, 144 * s, anchor="w",
                      text=f"Fixed setup: {e['fixe']}  ·  {hz} Hz" + (f"  ·  {mo:.1f} MB" if e["enregistre"] else ""),
                      fill=self.GRIS, font=f(9, False))
        msg, fin = self.message
        actif = time.time() < fin
        bas = msg if actif else (e.get("apprentissage") or "Engineer: report after each run in your pit stall")
        coul = self.CYAN if actif else (self.ROUGE if "OFF" in bas else "#7f8a95")
        d = self.maj.disponible()
        if d and not actif and not e["enregistre"]:      # jamais pendant un relais
            bas, coul = f"New version {d[0]} available (right-click)", self.JAUNE
        c.create_text(12 * s, 162 * s, anchor="w", text=bas[:58], fill=coul, font=f(8, False))

    STYLES = {"titre": ("TEXTE", 10, True), "sous": ("CYAN", 9, True), "normal": ("TEXTE", 9, False),
              "gris": ("GRIS", 9, False), "jaune": ("JAUNE", 9, True), "vert": ("VERT", 9, True),
              "rouge": ("ROUGE", 9, True), "cyan": ("CYAN", 9, False), "change": ("JAUNE", 10, True)}

    def _dessiner_rapport(self, e):
        c, s = self.canvas, self.echelle
        W, H = self.TAILLE_CR
        c.delete("all")
        self.boutons = []
        rap = e["rapport"]
        h = self._entete(e, f"Race Engineer · REPORT · Run {rap['relais']}")
        # onglets
        x = 10
        for nom in self.ONGLETS:
            actif = nom == self.onglet
            larg = 92 if nom != "ENGINEER" else 104
            self._bouton(x, h + 6, x + larg, h + 28, nom, lambda n=nom: self._choisir_onglet(n),
                         "#2b3644" if actif else "#161b22", self.TEXTE if actif else self.GRIS, 9)
            if nom == "ENGINEER" and rap.get("conseil"):
                c.create_oval((x + larg - 12) * s, (h + 9) * s, (x + larg - 5) * s, (h + 16) * s,
                              fill=self.JAUNE, outline="")
            x += larg + 6
        self._bouton(W - 128, h + 6, W - 72, h + 28, "File", self._ouvrir_rapport, "#232a33", self.TEXTE, 9)
        self._bouton(W - 66, h + 6, W - 10, h + 28, "Hide", lambda: self._changer_vue("petit"),
                     "#232a33", self.TEXTE, 9)
        haut = h + 36
        c.create_line(10 * s, haut * s, (W - 10) * s, haut * s, fill=self.TRAIT)
        # lignes de l'onglet (retour a la ligne automatique, molette pour defiler)
        lignes = rap["onglets"].get(self.onglet, [])
        mono = self.onglet == "TIRES"
        police = ("Consolas" if WINDOWS else "courier") if mono else POLICE
        y = haut + 8
        bas = H - 22
        self.defil = min(self.defil, max(0, len(lignes) - 3))
        cache = 0
        for texte, style in lignes[self.defil:]:
            coul, taille, gras = self.STYLES.get(style, self.STYLES["normal"])
            if not texte:
                y += 7
                continue
            if style == "change":
                pass
            item = c.create_text(14 * s, y * s, anchor="nw", text=texte, fill=getattr(self, coul),
                                 width=(W - 28) * s, font=(police, int(taille * s), "bold" if gras else "normal"))
            x1, y1, x2, y2 = c.bbox(item)
            if style == "change":
                fond = c.create_rectangle(x1 - 4, y1 - 2, x2 + 4, y2 + 2, fill="#3a3210", outline=self.JAUNE)
                c.tag_lower(fond, item)
            y = y2 / s + 4
            if y > bas:
                c.delete(item)
                cache += 1
                break
        if cache or self.defil:
            c.create_text((W - 12) * s, (H - 10) * s, anchor="e", text="mouse wheel: scroll",
                          fill="#5c6670", font=(POLICE, int(8 * s)))
        msg, fin = self.message
        pied = msg if time.time() < fin else (e.get("apprentissage") or "")
        c.create_text(12 * s, (H - 10) * s, anchor="w", text=pied, fill=self.CYAN if time.time() < fin else "#7f8a95",
                      font=(POLICE, int(8 * s)))

    def _choisir_onglet(self, nom):
        self.onglet = nom
        self.defil = 0


if __name__ == "__main__":
    demo = "--demo" in sys.argv
    if demo:
        F_DIAG = os.path.join(DOSSIER, "demo_diagnostic.txt")
    auto = "--auto" in sys.argv
    sortie_sans_console(DOSSIER)
    verrou = None
    if not demo:
        verrou = verrou_instance(47833)            # une seule copie a la fois
        if verrou is None:
            avertir_deja_ouvert("PapaBinZ Race Engineer")
            sys.exit(0)
    Overlay(demo=demo, auto=auto).demarrer()
