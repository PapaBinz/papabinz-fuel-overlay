# -*- coding: utf-8 -*-
"""
Outil non officiel, non affilie a iRacing.com Motorsport Simulations, LLC. iRacing est une marque
d'iRacing.com Motorsport Simulations, LLC ; le nom sert seulement a dire avec quel simulateur l'outil fonctionne.
Version 0.9.32 : le menu du clic droit et les petites fenetres restent devant tous les overlays.
Version 0.9.31 : plus aucun clignotement rapide quand le fuel est bas ; seul le PIT rouge, 2 s toutes les 15 s.
Version 0.9.30 : dernier tour de fuel, un seul flash PIT de 2 s toutes les 15 s ; le bandeau reste visible entre deux.
Version 0.9.29 : essai et qualification, PIT clignote toujours au dernier tour de fuel, même à 0 L.
Version 0.9.28 : bandeau PIT OPEN, temps de course et temps de fuel, plancher de sécurité en course.
Version 0.9.27 : avis de mise à jour (GitHub, 1 fois par jour, menu du clic droit, désactivable).
Version 0.9.26 : position verrouillée (Fuel et Pit Exit restent à leur place, menu du clic droit).
Version 0.9.23 : page web pour tablette (menu « Tablette »), lecture seulement.
Version 0.9.22 : affichage en italien (menu Langue / Language / Lingua).
Version 0.9.21 : « pour iRacing » dans la barre du haut, notice de non-affiliation dans le menu.

PapaBinZ Fuel Overlay - Carburant en temps reel et reglage automatique de la boite noire (iRacing)
==================================================================================================
Version 0.3 (ouverture automatique avec iRacing, memoire de consommation corrigee, course fictive qui repart seule en essai, bouton MANUEL jaune,
barre de niveau, alertes visuelles seulement, sans son)
Lancement :   python papabinz_carburant.py          (avec iRacing)
              python papabinz_carburant.py --demo   (simulation, sans iRacing)
              pythonw papabinz_carburant.py --auto  (demarrage de Windows : cache sans iRacing)

Clic gauche + glisser : deplacer      Clic droit : menu
Molette : agrandir / reduire

Legalite : l'overlay lit seulement la telemetrie publique du SDK officiel d'iRacing.
La seule chose qu'il envoie est la commande officielle de la boite noire des arrets
(ajouter du carburant / decocher le carburant), comme RaceLab ou Crew Chief.
Il n'agit jamais sur le volant, les pedales ni les commandes de la voiture.
"""
import csv
import json
import math
import os
import random
import sys
import time
import tkinter as tk
from datetime import datetime
from tkinter import simpledialog, messagebox

from lancement_auto import Visibilite, verrou_instance, avertir_deja_ouvert, sortie_sans_console
from modele_carburant import (ModeleCarburant, distance_restante, plan_arret,
                              niveau_alerte, decision_envoi, fmt, FIN_ILLIMITEE)
from sortie_puits import SortiePuits, DEFAUT as DEFAUT_SORTIE, nb_pneus
from langue import traduire
from incident_devant import DetecteurIncident, DEFAUT_INCIDENT
from stream_deck import RaccourcisStreamDeck, TOUCHES_DEFAUT, PLAN as PLAN_DECK, ACTIONS as ACTIONS_DECK
from pneus_deck import CommandesPneus
from economie import Economie
from serveur_web import ServeurWeb
from maj import VerifMaj
from premier_plan import garder_devant, menu_ouvert

VERSION = "0.9.32"
NOTICE = "Outil non officiel, non affilié à iRacing (iRacing est une marque d'iRacing.com Motorsport Simulations, LLC)"
DOSSIER = os.path.dirname(os.path.abspath(__file__))
F_CONFIG = os.path.join(DOSSIER, "config.json")
F_MEMOIRE = os.path.join(DOSSIER, "consommations.json")
F_JOURNAL = os.path.join(DOSSIER, "journal_carburant.csv")
F_PUITS = os.path.join(DOSSIER, "puits.json")
F_DIAG = os.path.join(DOSSIER, "diagnostic.txt")
WINDOWS = sys.platform.startswith("win")
POLICE = "Segoe UI" if WINDOWS else "helvetica"

FUEL_FILL = 0x10          # irsdk_PitSvFlags : case carburant cochee
PNEUS = 0x0F              # irsdk_PitSvFlags : changement des pneus AVG, AVD, ARG, ARD
CAUTION = 0x4000 | 0x8000  # irsdk_Flags : drapeau jaune de toute la piste (voiture de securite)

CONFIG_DEFAUT = {
    "affichage": {"x": 200, "y": 200, "echelle": 1.0, "opacite": 0.9, "mode": "detaille"},
    "reglages": {"marge_tours": 1.0, "seuil_alerte_tours": 2, "auto": True,
                 "flash_pit_s": 15},
    "calcul": {"tours_moyenne": 5, "mode_prudent": False, "conso_prudente": True, "ecart_tour_lent_pct": 10,
               # version 0.9.19 : course au temps, le damier suit le leader
               "fin_au_leader": True, "tour_de_plus_auto": True, "tour_de_plus_seuil_s": 10},
    "envoi": {"ecart_min_litres": 0.5, "decocher_si_suffisant": True, "essai_litres": 10,
              "suivre_boite_noire": True, "plancher_course": True},     # version 0.9.16 : garder ce que le pilote change ailleurs (Stream Deck)
    "stream_deck": {"actif": True, "touches": dict(TOUCHES_DEFAUT)},   # "plan" ajoute au demarrage     # version 0.9.15
    "pneus": {"unite_pression": "kpa", "kpa_par_dixieme": 1.0},     # version 0.9.17 : touches -0.1 ... +0.3
    "sortie_puits": dict(DEFAUT_SORTIE),
    # version 0.9.20 : fenetre separee pour la sortie des puits et le trafic
    "affichage_trafic": {"x": 620, "y": 200, "echelle": 1.0, "opacite": 0.9, "mode": "detaille", "visible": True},
    "incident_devant": dict(DEFAUT_INCIDENT),
    # version 0.9.23 : page web pour tablette (lecture seulement)
    "web": {"actif": True, "port": 8765},
}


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
    """Ajoute les reglages manquants (config.json d'une ancienne version)."""
    for k, v in defaut.items():
        if k not in cfg:
            cfg[k] = v
        elif isinstance(v, dict) and isinstance(cfg[k], dict):
            completer(cfg[k], v)
    return cfg


# ============================================================ sources de donnees
class SourceIRacing:
    """Lit le SDK officiel d'iRacing via pyirsdk (memoire partagee publique)."""
    demo = False

    def __init__(self):
        import irsdk  # pip install pyirsdk
        self.irsdk = irsdk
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

    def voiture_piste(self):
        try:
            di = self.ir["DriverInfo"]
            idx = di["DriverCarIdx"]
            voiture = next(d for d in di["Drivers"] if d["CarIdx"] == idx)["CarScreenName"]
            wi = self.ir["WeekendInfo"]
            piste = f'{wi["TrackDisplayName"]} - {wi.get("TrackConfigName") or ""}'.strip(" -")
            return voiture, piste
        except Exception:
            return "Voiture inconnue", "Piste inconnue"

    def numeros(self):
        """{CarIdx: numero de voiture} et voitures de securite, relus toutes les 10 s."""
        if time.time() - getattr(self, "_t_num", 0) > 10:
            self._t_num = time.time()
            self._num, self._pace = {}, set()
            try:
                for d in self.ir["DriverInfo"]["Drivers"]:
                    self._num[d["CarIdx"]] = str(d.get("CarNumber", d["CarIdx"]))
                    if d.get("CarIsPaceCar") or d.get("IsSpectator"):
                        self._pace.add(d["CarIdx"])
            except Exception:
                pass
        return self._num

    def pace_cars(self):
        self.numeros()
        return getattr(self, "_pace", set())

    def piste_puits(self):
        """(longueur de la piste en m, vitesse limite dans les puits en m/s), lues dans WeekendInfo."""
        if time.time() - getattr(self, "_t_pp", 0) > 10:
            self._t_pp = time.time()
            self._pp = (None, None)
            try:
                wi = self.ir["WeekendInfo"]
                lg = str(wi.get("TrackLength", "")).lower().split()
                vt = str(wi.get("TrackPitSpeedLimit", "")).lower().split()
                longueur = float(lg[0]) * (1609.344 if "mi" in lg[1] else 1000.0)
                vitesse = float(vt[0]) / (2.23694 if "mph" in vt[1] else 3.6)
                self._pp = (longueur, vitesse)
            except Exception:
                pass
        return self._pp

    def capacite(self):
        """Carburant maximal permis : taille du reservoir x limite de la serie."""
        try:
            di = self.ir["DriverInfo"]
            cap = float(di["DriverCarFuelMaxLtr"])
            pct = float(di.get("DriverCarMaxFuelPct") or 1.0)
            return cap * (pct if 0 < pct <= 1 else 1.0)
        except Exception:
            return None

    def info_session(self):
        """Type de seance et limites (tours, temps) lues dans les infos de session."""
        info = {"type": "", "tours_total": None, "temps_restant": self.get("SessionTimeRemain"),
                "tours_restants_ex": self.get("SessionLapsRemainEx")}
        try:
            num = self.get("SessionNum")
            ses = next(x for x in self.ir["SessionInfo"]["Sessions"] if x["SessionNum"] == num)
            info["type"] = str(ses.get("SessionType", ""))
            tours = str(ses.get("SessionLaps", "")).strip().lower()
            if tours and tours != "unlimited":
                info["tours_total"] = int(float(tours))
            temps = str(ses.get("SessionTime", "")).strip().lower()
            if temps.startswith("unlimited"):
                info["temps_restant"] = None
        except Exception:
            pass
        return info

    def pit_command(self, mode, litres=0):
        """Commande officielle de la boite noire (fonctionne seulement pilote dans la voiture)."""
        # version 0.9.17 : aussi pneus, pression (kPa), tear-off, reparation rapide, type de pneu
        modes = {"clear": 0, "ws": 1, "fuel": 2, "lf": 3, "rf": 4, "lr": 5, "rr": 6, "clear_tires": 7,
                 "fr": 8, "clear_ws": 9, "clear_fr": 10, "clear_fuel": 11, "tc": 12}
        self.ir.pit_command(modes[mode], int(litres))

    def gommes(self):
        """[(numero, type)] des pneus de la voiture (ex. (0, 'Hard'), (1, 'Wet'))."""
        try:
            return [(int(t["TireIndex"]), str(t.get("TireCompoundType", "")))
                    for t in self.ir["DriverInfo"]["DriverTires"]]
        except Exception:
            return []


class SourceDemo:
    """Course simulee de 40 minutes (acceleree x8), McLaren 720S GT3 EVO a Spa.
    Version 0.9.19 : un leader plus rapide (#23) decide du damier, comme dans iRacing.
    Les valeurs sont inventees pour la demo : reservoir de 100 L, environ 3,55 L par tour,
    2 tours sous voiture de securite, un arret au puits. La boite noire est simulee :
    rien n'est envoye a iRacing."""
    demo = True
    ACCEL = float(os.environ.get("PAPABINZ_ACCEL", "8"))
    TEMPS_TOUR = 138.0
    CONSO = 3.55
    CAPACITE = 100.0
    DUREE = 2400.0

    def __init__(self):
        self._nouvelle_course()

    def _nouvelle_course(self):
        self.dernier = time.time()
        self.session = 0.0
        self.fuel = 38.0
        self.tours = 0
        self.pct = 0.0
        self.temps_dans_tour = 0.0
        self.duree_tour = self.TEMPS_TOUR
        self.conso_tour = self.CONSO
        self.derniere_duree = -1.0
        self.pitsv_fuel = self.CAPACITE       # iRacing : plein par defaut
        self.pitsv_flags = FUEL_FILL | PNEUS  # demo : plein et 4 pneus
        self.pressions = {"lf": 165.0, "rf": 165.0, "lr": 162.0, "rr": 162.0}   # demo, kPa
        self.gomme = 0
        self.tour_de_puits = False
        self.arret_fini = False
        self.arret_jusqua = None
        self.sur_pitroad = False
        self.damier = False
        self.fin_damier = None
        # 15 autres voitures de la meme classe, reparties sur le tour (trafic de la demo)
        rnd = random.Random(7)
        self.ia = [[rnd.random(), rnd.uniform(135.0, 143.0), 0] for _ in range(15)]
        for v in self.ia:          # les voitures au-dela de 60 % du tour partent derriere nous
            if v[0] > 0.6:
                v[2] = -1
        # version 0.9.19 : un leader plus rapide (voiture #23), parti devant nous a 20 % du tour.
        # Le damier tombe quand LUI passe la ligne apres la fin du chrono, comme dans iRacing.
        self.LEADER = 1
        self.ia[self.LEADER][:] = [float(os.environ.get("PAPABINZ_LEADER_PCT", "0.20")),
                                   float(os.environ.get("PAPABINZ_LEADER_TOUR", "134.0")), 0]
        self.leader_fini = False
        self.meilleurs = [-1.0] * (len(self.ia) + 1)
        # version 0.9.8 : une voiture part en tete-a-queue devant nous au 2e tour et reste arretee
        self.incident_idx = None
        self.incident_fin = None
        self.incident_fait = False
        self._tirer_tour()

    def _tirer_tour(self):
        jaune = self.tours in (4, 5)
        self.jaune = jaune
        self.duree_tour = (190.0 if jaune else self.TEMPS_TOUR) + random.uniform(-1.5, 1.5)
        self.conso_tour = self.CONSO * (0.55 if jaune else 1.0) + random.uniform(-0.12, 0.12)

    def actualiser(self):
        maint = time.time()
        dt = (maint - self.dernier) * self.ACCEL
        self.dernier = maint
        if not self.incident_fait and self.tours == 1 and 0.2 < self.pct < 0.3:
            # une voiture s'arrete hors piste a 35 % du tour devant nous (environ 6 s en demo)
            i = 3
            self.ia[i][0] = (self.pct + 0.35) % 1.0
            self.incident_idx, self.incident_fin, self.incident_fait = i, self.session + 120.0, True
        if self.incident_fin is not None and self.session > self.incident_fin:
            self.incident_idx = self.incident_fin = None
        for i, v in enumerate(self.ia):
            if i == self.incident_idx:
                continue
            v[0] += dt / v[1]
            if v[0] >= 1.0:
                v[0] -= 1.0
                v[2] += 1
                self.meilleurs[i + 1] = v[1]
                if i == self.LEADER and self.session >= self.DUREE and not self.leader_fini:
                    self.leader_fini = True          # damier : le leader passe la ligne apres 0
        if self.fin_damier is not None:
            if maint > self.fin_damier:
                self._nouvelle_course()
            return True
        self.session += dt
        if self.arret_jusqua is not None:                  # arret en cours
            if self.pitsv_flags & FUEL_FILL and self.ajoute < self.pitsv_fuel:
                d = min(3.0 * dt, self.pitsv_fuel - self.ajoute, self.CAPACITE - self.fuel)
                self.fuel += d
                self.ajoute += d
            if self.session >= self.arret_jusqua:
                self.arret_jusqua = None
                self.arret_fini = True
            return True
        self.temps_dans_tour += dt
        avance = dt / self.duree_tour
        # version 0.9.25 : conso plus forte dans les lignes droites (pas la meme partout sur le tour),
        # et un pilote qui leve le pied (environ -6 %) quand la fleche ECO est montree
        profil = 1.0 + 0.35 * math.sin(2 * math.pi * self.pct)
        eco = 0.94 if getattr(self, "economie", False) and not self.jaune else 1.0
        self.fuel = max(self.fuel - self.conso_tour * avance * profil * eco, 0.0)
        self.pct += avance
        if self.tour_de_puits and not self.arret_fini and self.pct >= 0.96:
            self.pct = 0.96
            litres = min(self.pitsv_fuel if self.pitsv_flags & FUEL_FILL else 0.0, self.CAPACITE - self.fuel)
            pneus = sum(1 for k in (1, 2, 4, 8) if self.pitsv_flags & k)
            self.arret_jusqua = self.session + 6.0 + litres / 3.0 + 10.0 * ((pneus + 1) // 2)
            self.ajoute = 0.0
        if self.pct >= 1.0:
            self.pct -= 1.0
            self.tours += 1
            self.derniere_duree = self.temps_dans_tour
            self.temps_dans_tour = 0.0
            if self.arret_fini:
                self.tour_de_puits = False
                self.arret_fini = False
            if self.leader_fini:                # notre passage apres le damier du leader
                self.damier = True
                self.fin_damier = maint + 12.0
            self._tirer_tour()
            # le pilote de la demo rentre quand il lui reste moins de 1,9 tour
            if not self.damier and self.fuel < self.CONSO * 1.9 and self.session < self.DUREE - 300:
                self.tour_de_puits = True
        self.sur_pitroad = (self.tour_de_puits and self.pct > 0.9) or \
                           (self.arret_fini and self.pct < 0.05)
        return True

    def get(self, nom):
        en_arret = self.arret_jusqua is not None
        v = {
            "FuelLevel": self.fuel, "LapCompleted": self.tours, "Lap": self.tours + 1,
            "LapDistPct": self.pct, "LapLastLapTime": self.derniere_duree,
            "OnPitRoad": self.sur_pitroad or en_arret, "PitstopActive": en_arret,
            "SessionFlags": CAUTION if self.jaune else 0,
            "SessionTimeRemain": max(self.DUREE - self.session, 0.0),
            "SessionLapsRemainEx": FIN_ILLIMITEE, "SessionNum": 0,
            "SessionState": 5 if (self.damier or self.leader_fini) else 4,
            "PitSvFuel": self.pitsv_fuel, "PitSvFlags": self.pitsv_flags,
            "PitSvLFP": self.pressions["lf"], "PitSvRFP": self.pressions["rf"],
            "PitSvLRP": self.pressions["lr"], "PitSvRRP": self.pressions["rr"], "PitSvTireCompound": self.gomme,
            "dpFuelAutoFillEnabled": 0, "IsOnTrack": True,
            "PlayerCarIdx": 0, "SessionTime": self.session,
            "CarIdxLapDistPct": [self.pct] + [a[0] for a in self.ia],
            "CarIdxOnPitRoad": [self.sur_pitroad or en_arret] + [False] * len(self.ia),
            "CarIdxTrackSurface": [1 if en_arret else 3] + [0 if i == self.incident_idx else 3
                                                             for i in range(len(self.ia))],
            "CarIdxClass": [1] * (len(self.ia) + 1),
            "CarIdxLastLapTime": [self.TEMPS_TOUR] + [a[1] for a in self.ia],
            "CarIdxBestLapTime": self.meilleurs,
            "CarIdxLapCompleted": [self.tours + 1] + [a[2] + 1 for a in self.ia],
            "CarIdxClassPosition": self._classement(),
        }
        return v.get(nom)

    def _classement(self):
        prog = [self.tours + self.pct] + [a[2] + a[0] for a in self.ia]
        ordre = sorted(range(len(prog)), key=lambda i: -prog[i])
        pos = [0] * len(prog)
        for rang, i in enumerate(ordre, 1):
            pos[i] = rang
        return pos

    def voiture_piste(self):
        return "McLaren 720S GT3 EVO", "Spa - Classic Pits (DÉMO)"

    def numeros(self):
        return {i: str(n) for i, n in enumerate([7, 23, 12, 44, 3, 88, 16, 5, 31, 9, 72, 18, 64, 2, 27, 55])}

    def pace_cars(self):
        return set()

    def piste_puits(self):
        # la voiture de la demo roule a la vitesse de course dans la voie des puits
        return 7004.0, 7004.0 / self.TEMPS_TOUR / 0.95

    def capacite(self):
        return self.CAPACITE

    def info_session(self):
        if os.environ.get("PAPABINZ_DEMO_ESSAI"):     # test interne : demo en seance d'essai
            return {"type": "Practice", "tours_total": None, "temps_restant": 99999.0,
                    "tours_restants_ex": FIN_ILLIMITEE}
        return {"type": "Race", "tours_total": None,
                "temps_restant": max(self.DUREE - self.session, 0.0),
                "tours_restants_ex": FIN_ILLIMITEE}

    def pit_command(self, mode, litres=0):
        bits = {"lf": 0x01, "rf": 0x02, "lr": 0x04, "rr": 0x08, "ws": 0x20, "fr": 0x40}
        if mode == "fuel":
            self.pitsv_fuel = float(litres)
            self.pitsv_flags |= FUEL_FILL
        elif mode == "clear_fuel":
            self.pitsv_flags &= ~FUEL_FILL
        elif mode in bits:
            self.pitsv_flags |= bits[mode]
            if mode in self.pressions and litres:
                self.pressions[mode] = float(litres)
        elif mode == "clear_tires":
            self.pitsv_flags &= ~PNEUS
        elif mode == "clear_ws":
            self.pitsv_flags &= ~0x20
        elif mode == "clear_fr":
            self.pitsv_flags &= ~0x40
        elif mode == "clear":
            self.pitsv_flags = 0
        elif mode == "tc":
            self.gomme = int(litres)
            self.pitsv_flags |= PNEUS

    def gommes(self):
        return [(0, "Hard"), (1, "Wet")]


# ================================================================ application
class Overlay:
    COULEURS = ["#2ecc71", "#ff8c1a", "#ff3b3b", "#ff3b3b"]   # vert orange rouge rentrer
    FOND = "#0d1014"
    PANNEAU = "#161b22"
    TRAIT = "#2a313b"
    TEXTE = "#e9edf1"
    GRIS = "#8b949e"
    CYAN = "#5fd4e6"
    JAUNE = "#f1c40f"
    TAILLES = {"detaille": (380, 380), "compact": (250, 250), "banderole": (1050, 124)}   # version 0.9.28 (bandeau PIT OPEN)
    NOM_LONG, NOM_COMPACT, DEMO_COMPACT = "PapaBinZ Fuel", None, "DÉMO · pour iRacing"

    def __init__(self, demo=False, auto=False):
        self.cfg = completer(charger_json(F_CONFIG, {}) or {}, json.loads(json.dumps(CONFIG_DEFAUT)))
        # version 0.9.27 : avis de mise a jour (etiquettes v0.9.x du depot GitHub)
        self.maj = VerifMaj(VERSION, r"^v(\d+(?:\.\d+)+)$", self.cfg.setdefault("mise_a_jour", {}))
        self.memoires = charger_json(F_MEMOIRE, {})
        self.puits = charger_json(F_PUITS, {})
        self.sortie = None
        self._t_sortie = 0.0
        self.incident = DetecteurIncident(self.cfg["incident_devant"],   # version 0.9.8
                                          SourceDemo.ACCEL if demo else 1.0)
        self._incident_idx = None
        self.demo = demo
        if demo:
            self.src = SourceDemo()
        else:
            try:
                self.src = SourceIRacing()
            except ImportError:
                raise SystemExit("pyirsdk manquant : lancez installer.bat")
        r = self.cfg["reglages"]
        self.marge = float(r["marge_tours"])
        self.seuil = int(r["seuil_alerte_tours"])
        self.auto = bool(r["auto"])

        self.connecte = False
        self.cle = None
        self.modele = None
        self.voiture = self.piste = ""
        self.dernier_lc = None
        self.dernier_fuel = None
        self.session_num = None
        self.attente_ligne = None          # (fuel, heure) : passage de ligne a traiter
        self.sur_pitroad = False
        self.arret_actif = False
        self.tours_fictifs = 0             # tours depuis la sortie des puits (essai)
        self.fuel_setup = None             # version 0.9.7 : carburant du setup (montee dans la voiture)
        self._sur_piste_avant = False
        self.calc = {}
        self.niveau = 0
        self._fen_ouverte = False        # version 0.9.28 : fenetre d'arret (PIT OPEN)
        self._t_ouverte = 0.0
        self._arret_suffisait = False    # l'arret en cours devait suffire pour finir
        self._manque_suivi = False       # reparti du puits avec trop peu ?
        self._rappels_plancher = 0
        self.alerte_pit = False          # bandeau PIT : reste allume jusqu'a l'entree des puits
        self.signal_depart = False       # service fini au stand : carre GO / RISQUE / ATTENTION jusqu'a la sortie
                # boite noire
        self.dernier_envoi = None          # (mode, litres, heure)
        self.dernier_pitsv = None
        self.changements_etrangers = 0
        self.dernier_case = None           # version 0.9.16 : case Begin Fueling au tour de boucle precedent
        self._t_monte = 0.0                # heure ou le pilote est monte dans la voiture
        self.fixe_l = None                 # version 0.9.13 : quantite tapee au clavier en course (litres)
        self.correction_l = 0              # version 0.9.9 : boutons - / + a cote de A AJOUTER (litres)
        self.message = ("", 0.0)
        self.clignote = False
        self._t_flash = 0.0              # version 0.9.30 : debut du dernier flash PIT
        self.boutons = []
        self._construire_fenetre()
        self.trafic = FenetreTrafic(self)          # version 0.9.20 : sortie des puits dans sa propre fenetre
        self.visib = Visibilite(self.root, auto and not demo)
        self.cache_manuel = False          # version 0.9.15 : touche CACHER / MONTRER du Stream Deck
        sd = self.cfg["stream_deck"]
        if sd.get("plan") != PLAN_DECK:          # version 0.9.17 : nouveau plan des touches (profil PapaBinZ Puits)
            sd["plan"], sd["touches"] = PLAN_DECK, dict(TOUCHES_DEFAUT)
            self._sauver()
        for k, v in TOUCHES_DEFAUT.items():       # version 0.9.25 : nouvelles touches (ECO) sans toucher aux autres
            sd["touches"].setdefault(k, v)
        self.eco = Economie(self.cfg)              # version 0.9.25 : fleche d'economie en direct
        self.pneus = CommandesPneus(self.src, self.cfg["pneus"])
        self.essai_nz = int(self.cfg["envoi"].get("essai_litres") or 10) or 10   # pour la touche POMPE
        self.deck = RaccourcisStreamDeck(sd["touches"], self._diag) if sd.get("actif", True) else None
        self.web = ServeurWeb("carburant", self.cfg["web"].get("port", 8765))   # version 0.9.23
        self._t_web = 0.0
        if self.cfg["web"].get("actif"):
            if self.web.demarrer():
                self._message({"fr": "Tablette : ", "en": "Tablet: ", "it": "Tablet: "}[self.langue] + self.web.adresse(), 20)
            else:
                self._diag(f"Tablette : port {self.web.port} occupe ({self.web.erreur})")

    # ----------------------------------------------------------------- fenetre
    def _construire_fenetre(self):
        a = self.cfg["affichage"]
        self.echelle = a["echelle"]
        self.mode = a.get("mode", "detaille")
        if self.mode not in self.TAILLES:
            self.mode = "detaille"
        self.alpha = a.get("opacite", 0.9)
        self.langue = a.get("langue", "fr") if a.get("langue") in ("fr", "en", "it") else "fr"
        self.root = tk.Tk()
        self.root.title("PapaBinZ Fuel Overlay")
        self.var_verrou = tk.BooleanVar(self.root, value=self._verrouillee())   # version 0.9.26
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        try:
            self.root.attributes("-alpha", self.alpha)
        except tk.TclError:
            pass
        self.root.geometry(f"+{a['x']}+{a['y']}")
        self.canvas = tk.Canvas(self.root, bg=self.FOND, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        # langue : chaque texte est traduit juste avant d'etre dessine (les calculs ne changent pas)
        dessiner_texte = self.canvas.create_text

        def create_text_traduit(*args, **kw):
            if "text" in kw:
                kw["text"] = traduire(kw["text"], self.langue)
            return dessiner_texte(*args, **kw)
        self.canvas.create_text = create_text_traduit
        self.canvas.bind("<ButtonPress-1>", self._debut_glisser)
        self.canvas.bind("<B1-Motion>", self._glisser)
        self.canvas.bind("<ButtonRelease-1>", self._relacher)
        self.canvas.bind("<Motion>", self._curseur)
        self.canvas.bind("<Button-3>", self._menu)
        self.canvas.bind("<MouseWheel>", self._molette)
        self.canvas.bind("<Button-4>", lambda e: self._zoom(0.1))
        self.canvas.bind("<Button-5>", lambda e: self._zoom(-0.1))
        self.menu = tk.Menu(self.root, tearoff=0)
        affichage = tk.Menu(self.menu, tearoff=0)
        for nom, v in (("Détaillé", "detaille"), ("Compact", "compact"),
                       ("Banderole (haut de l'écran)", "banderole")):
            affichage.add_command(label=nom, command=lambda v=v: self._choisir_mode(v))
        self.menu.add_cascade(label="Affichage", menu=affichage)
        langue = tk.Menu(self.menu, tearoff=0)
        langue.add_command(label="Français", command=lambda: self._choisir_langue("fr"))
        langue.add_command(label="English", command=lambda: self._choisir_langue("en"))
        langue.add_command(label="Italiano", command=lambda: self._choisir_langue("it"))
        self.menu.add_cascade(label="Langue / Language / Lingua", menu=langue)
        taille = tk.Menu(self.menu, tearoff=0)
        for nom, v in (("Très petit (50 %)", 0.5), ("Petit (70 %)", 0.7), ("Moyen (85 %)", 0.85),
                       ("Normal (100 %)", 1.0), ("Grand (120 %)", 1.2), ("Très grand (150 %)", 1.5)):
            taille.add_command(label=nom, command=lambda v=v: self._taille(v))
        self.menu.add_cascade(label="Taille", menu=taille)
        self.menu.add_command(label="Plus haut", command=lambda: self._hauteur(0.05))
        self.menu.add_command(label="Moins haut", command=lambda: self._hauteur(-0.05))
        self.menu.add_command(label="Plus large", command=lambda: self._plus_large(0.05))
        self.menu.add_command(label="Moins large", command=lambda: self._plus_large(-0.05))
        self.menu.add_command(label="Plus transparent", command=lambda: self._opacite(-0.08))
        self.menu.add_command(label="Moins transparent", command=lambda: self._opacite(0.08))
        self.menu.add_separator()
        self.menu.add_command(label="Envoi automatique : AUTO / MANUEL", command=self._basculer_auto)
        self.menu.add_command(label="À AJOUTER : taper la quantité au clavier", command=self._saisir_quantite)
        self.menu.add_command(label="À AJOUTER : remettre la correction à 0", command=self._remettre_correction)
        self.menu.add_command(label="Effacer la mémoire de consommation (voiture + piste)",
                              command=self._effacer_memoire)
        self.menu.add_separator()
        # version 0.9.26 : position verrouillee (Fuel et Pit Exit), cochee par defaut
        self.menu.add_checkbutton(label="Position verrouillée (les fenêtres restent à leur place)",
                                  variable=self.var_verrou, command=self._basculer_verrou)
        self.menu.add_command(label="Fenêtre Pit Exit (sortie des puits) : montrer / cacher",
                              command=lambda: self.trafic.basculer_visible())
        self._menu_eco(self.menu)
        self.menu.add_separator()
        self.menu.add_command(label="Tablette (page web) : activer / désactiver", command=self._basculer_web)
        self.menu.add_command(label="Tablette : afficher l'adresse à taper", command=self._adresse_web)
        self.menu.add_separator()
        self.menu.add_command(label="Stream Deck : liste des touches", command=self._liste_touches)
        self.menu.add_separator()
        # version 0.9.27 : mise a jour
        self.var_maj = tk.BooleanVar(self.root, value=bool(self.maj.r.get("actif", True)))
        self.menu.add_checkbutton(label="Vérifier les mises à jour (GitHub, 1 fois par jour)",
                                  variable=self.var_maj, command=self._basculer_maj)
        self.menu.add_command(label="Mise à jour : ouvrir la page des versions", command=self.maj.ouvrir_page)
        self._menu_maj = self.menu.index("end")
        self.menu.add_separator()
        self.menu.add_command(label=NOTICE, state="disabled")       # version 0.9.21
        self.menu.add_command(label="Quitter", command=self.quitter)
        self._redimensionner()

    LARGEUR_MIN, LARGEUR_MAX = 1.0, 2.5   # largeur en plus du dessin ; jamais plus etroit que le texte
    HAUTEUR_MIN, HAUTEUR_MAX = 1.0, 3.0   # version 0.9.6 : hauteur etiree, le texte garde sa taille

    def _aff(self):
        """Section de config.json de cette fenetre (version 0.9.20 : chaque fenetre a la sienne)."""
        return self.cfg["affichage"]

    # ------------------------------------------------------------ position verrouillee (version 0.9.26)
    def _verrouillee(self):
        """Un seul reglage pour Fuel et Pit Exit, verrouille par defaut."""
        return bool(self.cfg["affichage"].get("verrou", True))

    def _basculer_verrou(self):
        app = getattr(self, "app", self)
        if not app._verrouillee():
            # on verrouille : la place actuelle des deux fenetres devient la place a garder
            app.cfg["affichage"]["x"], app.cfg["affichage"]["y"] = app.root.winfo_x(), app.root.winfo_y()
            if app.trafic.montree:
                t = app.trafic._aff()
                t["x"], t["y"] = app.trafic.root.winfo_x(), app.trafic.root.winfo_y()
            app.cfg["affichage"]["verrou"] = True
            texte = "Position verrouillée"
        else:
            app.cfg["affichage"]["verrou"] = False
            texte = "Position libre : glissez pour déplacer"
        app.var_verrou.set(app._verrouillee())
        sauver_json(F_CONFIG, app.cfg)
        self._message(texte, 3)

    def _garder_position(self):
        """Toutes les 2 s : si Windows ou iRacing a deplace la fenetre, elle revient a sa place
        et reste au premier plan. Seulement la fenetre de l'overlay : rien n'est envoye a iRacing."""
        try:
            if self._verrouillee() and self.root.winfo_viewable() and not menu_ouvert():     # un menu ouvert reste devant
                a = self._aff()
                x, y = a.get("x"), a.get("y")
                if x is not None and y is not None and (self.root.winfo_x(), self.root.winfo_y()) != (x, y):
                    self.root.geometry(f"+{x}+{y}")
                    self.root.update_idletasks()
                    self.root.lift()
                self.root.attributes("-topmost", True)
        except tk.TclError:
            pass
        self.root.after(2000, self._garder_position)

    def _largeur(self):
        """Facteur de largeur du mode actuel (1,0 = largeur juste pour le texte)."""
        v = self._aff().get("largeur", {}).get(self.mode, 1.0)
        return min(max(float(v), self.LARGEUR_MIN), self.LARGEUR_MAX)

    def _hauteur_fy(self):
        """Facteur de hauteur du mode actuel (1,0 = hauteur juste pour le texte)."""
        v = self._aff().get("hauteur", {}).get(self.mode, 1.0)
        return min(max(float(v), self.HAUTEUR_MIN), self.HAUTEUR_MAX)

    def _redimensionner(self):
        s = self.echelle
        w, h = self.TAILLES[self.mode]
        self.W, self.H = int(w * s), int(h * s)        # dessin (logique)
        self.fx = self._largeur()
        self.fy = self._hauteur_fy()
        self.WR = int(self.W * self.fx)                # largeur reelle de la fenetre
        self.HR = int(self.H * self.fy)                # hauteur reelle de la fenetre
        self.canvas.config(width=self.WR, height=self.HR)
        self.root.geometry(f"{self.WR}x{self.HR}")

    def _regler_hauteur(self, fy, message=True):
        fy = round(min(max(fy, self.HAUTEUR_MIN), self.HAUTEUR_MAX), 3)
        self._aff().setdefault("hauteur", {})[self.mode] = fy
        self._redimensionner()
        if message:
            if fy <= self.HAUTEUR_MIN:
                self._message("Hauteur minimale (place du texte)", 2)
            else:
                self._message(f"Hauteur {int(round(fy * 100))} %", 2)

    def _regler_largeur(self, fx, message=True):
        fx = round(min(max(fx, self.LARGEUR_MIN), self.LARGEUR_MAX), 3)
        self._aff().setdefault("largeur", {})[self.mode] = fx
        self._redimensionner()
        if message:
            if fx <= self.LARGEUR_MIN:
                self._message("Largeur minimale (place du texte)", 2)
            else:
                self._message(f"Largeur {int(round(fx * 100))} %", 2)

    def _hauteur(self, d):
        """Plus haut / moins haut (version 0.9.6) : la boite s'etire en hauteur,
        le texte garde sa taille (la taille du texte se regle avec [-] [+])."""
        self._regler_hauteur(self.fy + d)
        self._sauver()

    def _plus_large(self, d):
        self._regler_largeur(self.fx + d)
        self._sauver()

    def _basculer_mode(self):
        ordre = ["detaille", "compact", "banderole"]
        self._choisir_mode(ordre[(ordre.index(self.mode) + 1) % len(ordre)])

    def _choisir_mode(self, mode):
        self.mode = mode
        self._redimensionner()
        self._sauver()

    # ------------------------------------------------------- Stream Deck (version 0.9.15)
    def _action_deck(self, nom):
        """Une touche du Stream Deck (ou du clavier F13 a F24) a ete pressee."""
        self._diag(f"Stream Deck : {nom}")
        pas = {"moins_1": -1, "plus_1": 1, "moins_5": -5, "plus_5": 5, "moins_10": -10, "plus_10": 10,
               "moins_25": -25, "plus_25": 25, "moins_50": -50, "plus_50": 50}
        if nom == "pompe":
            self._pompe()
        elif nom in ("info_susp", "info_body"):
            self._message("Pas de commande iRacing : utilisez RÉPARATION", 3)
        elif nom.startswith(("pneu", "pression_")) or nom in ("tear_off", "reparation", "pluie", "sec",
                                                                "annuler_options"):
            if not self.connecte or not self.src.get("IsOnTrack"):
                self._message("Boîte noire : seulement dans la voiture", 2)
                return
            texte = self.pneus.action(nom)
            if texte:
                self._diag(f"Puits : {texte}")
                self._message(texte + (" (simulé)" if self.demo else ""), 2)
        elif nom in pas:
            if not self.connecte:
                self._message("iRacing non connecté", 2)
            self._corriger(pas[nom])
        elif nom.startswith("q") and nom[1:].isdigit():
            self._quantite_deck(int(nom[1:]))
        elif nom == "zero":
            self._quantite_deck(0)
        elif nom == "plein":
            cap = self.src.capacite()
            if cap:
                self._quantite_deck(int(math.floor(cap)))
            else:
                self._message("Réservoir inconnu", 2)
        elif nom == "calcul":
            if self._seance_course():
                self._remettre_correction()
                if self.fixe_l is None and not self.correction_l:
                    self._message("Retour au calcul de l'overlay", 2)
            else:
                self._message("Hors course : c'est votre quantité", 2)
        elif nom == "saisie":
            self._saisir_quantite()
        elif nom == "auto":
            self._basculer_auto()
        elif nom == "affichage":
            self._basculer_mode()
            self._message({"detaille": "Affichage détaillé", "compact": "Affichage compact",
                           "banderole": "Affichage banderole"}[self.mode], 2)
        elif nom == "marge_moins":
            self._regler_marge(-0.1)
        elif nom == "marge_plus":
            self._regler_marge(0.1)
        elif nom == "taille_moins":
            self._zoom(-0.1)
        elif nom == "taille_plus":
            self._zoom(0.1)
        elif nom == "economie":
            self._basculer_eco()
        elif nom == "langue":
            # Stream Deck : francais -> anglais -> italien -> francais
            self._choisir_langue({"fr": "en", "en": "it"}.get(self.langue, "fr"))
        elif nom == "cacher":
            self.cache_manuel = not self.cache_manuel
            if self.cache_manuel:
                self.root.withdraw()
            else:
                self.root.deiconify()
                self.root.overrideredirect(True)
                self.root.attributes("-topmost", True)
                self.root.lift()
            self.trafic.visibilite()           # la fenetre Pit Exit suit la touche

    def _pompe(self):
        """Touche POMPE (jaune) : Begin Fueling coche / decoche, en gardant la quantite de l'overlay."""
        if not self.connecte:
            self._message("iRacing non connecté", 2)
            return
        if self._case_cochee():
            self._quantite_deck(0)
        elif self._seance_course():
            if self.fixe_l is not None:
                self._liberer_saisie()            # retour au calcul de l'overlay (envoie le calcul)
            elif not self._envoyer("touche pompe"):
                self._message("Pompe : rien à ajouter selon le calcul", 2)
        else:
            self._choisir_essai(self.essai_nz)

    def _quantite_deck(self, litres):
        """Quantite fixe pour le prochain arret (meme regle que la saisie au clavier)."""
        if not self.connecte:
            self._message("iRacing non connecté", 2)
            return
        self._appliquer_saisie(litres, litres, "L")

    def _liste_touches(self):
        touches = self.cfg["stream_deck"]["touches"]
        lignes = [f"{touches.get(nom, '-'):<9}  {desc}" for nom, _t, _x, desc in ACTIONS_DECK]
        etat = ""
        if self.deck and self.deck.refusees:
            etat = "\n\nRefusées : " + ", ".join(self.deck.refusees)
        elif not self.deck:
            etat = "\n\nTouches désactivées dans config.json (stream_deck > actif)."
        messagebox.showinfo("Touches du Stream Deck",
                            "Action « Raccourci clavier » du Stream Deck :\n\n" + "\n".join(lignes) + etat,
                            parent=self.root)

    def _opacite(self, d):
        self.alpha = round(min(max(self.alpha + d, 0.35), 1.0), 2)
        self._alpha_actuel = self.alpha
        try:
            self.root.attributes("-alpha", self.alpha)
        except tk.TclError:
            pass
        self._sauver()
        self._message(f"Opacité {int(self.alpha * 100)} %")

    COIN = 18     # pixels du coin a tirer, en bas a droite

    def _sur_coin(self, x, y):
        return x >= self.WR - self.COIN and y >= self.HR - self.COIN

    def _debut_glisser(self, e):
        self._dx, self._dy = e.x, e.y
        self._sur_bouton = False
        self._bloque = False
        self._coin = None
        if self._sur_coin(e.x, e.y):
            # coin (version 0.9.6) : etire la boite comme une fenetre Windows.
            # Vers la droite = plus large, vers le bas = plus haut ; le texte garde sa taille.
            self._coin = (e.x_root, e.y_root, self.WR, self.HR)
            return
        ex, ey = e.x / (self.fx or 1.0), e.y / (self.fy or 1.0)
        for x1, y1, x2, y2, action in self.boutons:
            if x1 <= ex <= x2 and y1 <= ey <= y2:
                self._sur_bouton = True
                action()
                return
        if self._verrouillee():
            self._bloque = True                 # version 0.9.26 : position verrouillee

    def _glisser(self, e):
        if getattr(self, "_sur_bouton", False):
            return
        if getattr(self, "_coin", None):
            x0, y0, wr0, hr0 = self._coin
            larg, haut = wr0 + e.x_root - x0, hr0 + e.y_root - y0
            if abs(larg - self.WR) >= 2 or abs(haut - self.HR) >= 2:
                self._aff().setdefault("largeur", {})[self.mode] = round(
                    min(max(larg / self.W, self.LARGEUR_MIN), self.LARGEUR_MAX), 3)
                self._aff().setdefault("hauteur", {})[self.mode] = round(
                    min(max(haut / self.H, self.HAUTEUR_MIN), self.HAUTEUR_MAX), 3)
                self._redimensionner()
                self._dessiner()
            return
        if getattr(self, "_bloque", False):
            if abs(e.x - self._dx) + abs(e.y - self._dy) > 12 and not getattr(self, "_averti", False):
                self._averti = True
                self._message("Position verrouillée : clic droit pour la libérer", 3)
            return
        x = self.root.winfo_x() + e.x - self._dx
        y = self.root.winfo_y() + e.y - self._dy
        self.root.geometry(f"+{x}+{y}")

    def _relacher(self, e):
        if getattr(self, "_coin", None):
            self._coin = None
            self._sauver()
            self._message(f"Hauteur {int(round(self.fy * 100))} % · largeur {int(round(self.fx * 100))} %", 2)
            return
        self._averti = False
        if not getattr(self, "_sur_bouton", False):
            self._sauver()

    def _curseur(self, e):
        """Fleche de redimensionnement sur le coin."""
        c = "size_nw_se" if self._sur_coin(e.x, e.y) else ""
        if getattr(self, "_curseur_actuel", None) != c:
            self._curseur_actuel = c
            try:
                self.canvas.config(cursor=c)
            except tk.TclError:
                pass

    def _sauver(self):
        a = self.cfg["affichage"]
        if not self._verrouillee():             # version 0.9.26 : verrouillee, la place ne change pas
            a["x"], a["y"] = self.root.winfo_x(), self.root.winfo_y()
        a["echelle"], a["mode"], a["opacite"] = round(self.echelle, 2), self.mode, self.alpha
        a["langue"] = self.langue
        r = self.cfg["reglages"]
        r["marge_tours"], r["seuil_alerte_tours"], r["auto"] = round(self.marge, 1), self.seuil, self.auto
        sauver_json(F_CONFIG, self.cfg)

    def _choisir_langue(self, langue):
        """Langue de l'affichage (fr / en / it). Le menu du clic droit reste en francais."""
        self.langue = langue
        self._sauver()
        self._redimensionner()
        self._message({"fr": "Langue : français", "en": "Language: English", "it": "Lingua: italiano"}[langue], 3)

    def _molette(self, e):
        self._zoom(0.1 if e.delta > 0 else -0.1)

    def _zoom(self, d):
        self.echelle = round(min(max(self.echelle + d, 0.4), 3.0), 2)
        self._redimensionner()
        self._sauver()
        self._message(f"Taille {int(round(self.echelle * 100))} %", 2)

    def _taille(self, valeur):
        self._zoom(valeur - self.echelle)

    def _menu(self, e):
        self.menu.tk_popup(e.x_root, e.y_root)

    def _basculer_auto(self):
        self.auto = not self.auto
        self._sauver()
        if self.auto:
            self._message("AUTO : l'overlay règle la boîte noire")
            self._envoyer("activation AUTO")
        else:
            self._message("MANUEL : la boîte noire n'est plus touchée")

    def _appliquer_correction(self, plan, fuel):
        """Version 0.9.9 : ajoute la correction manuelle (boutons - / +) a la quantite calculee.
        Jamais moins de 0 L, jamais plus que la place libre dans le reservoir."""
        plan = dict(plan, a_base=plan.get("a_ajouter"), suffisant_base=plan.get("suffisant"), remonte=False)
        if plan.get("a_ajouter") is None or (not self.correction_l and self.fixe_l is None):
            return plan
        if self.fixe_l is not None:
            a = self.fixe_l                # quantite tapee : elle ne bouge plus avec le calcul
        else:
            base = 0 if plan.get("suffisant") else plan["a_ajouter"]
            a = base + self.correction_l
        choix = a
        cap = self.src.capacite()
        if cap and fuel is not None:
            a = min(a, int(math.floor(max(cap - fuel, 0.0))))
        a = max(int(a), 0)
        # version 0.9.28 : plancher de securite. En course et en AUTO, jamais moins que le calcul.
        plancher = 0 if plan["suffisant_base"] else plan["a_base"]
        remonte = (self.auto and self._seance_course() and choix < plancher
                   and self.cfg["envoi"].get("plancher_course", True))
        if remonte:
            a = max(a, plancher)
        return dict(plan, a_ajouter=a, suffisant=(a == 0), remonte=remonte)

    def _base_essai(self):
        """Quantite hors course (essai, qualification, warmup) : 10 L par defaut (version 0.9.14)."""
        try:
            return max(int(self.cfg["envoi"].get("essai_litres", 10)), 0)
        except (TypeError, ValueError):
            return 0

    def _corriger(self, d):
        """Bouton - / + de A AJOUTER : 1 L par clic.
        AUTO : corrige le calcul de l'overlay (gardee jusqu'a la fin du prochain arret).
        MANUEL : change directement la quantite de la boite noire d'iRacing."""
        if not self.connecte:
            return
        if not self.auto:
            if not self.src.get("IsOnTrack") or self.src.get("PitstopActive"):
                self._message("Boîte noire : seulement en roulant", 2)
                return
            actuel = self.src.get("PitSvFuel") if self._case_cochee() else 0.0
            litres = max(int(round((actuel or 0.0) + d)), 0)
            try:
                if litres > 0:
                    self.src.pit_command("fuel", litres)
                else:
                    self.src.pit_command("clear_fuel", 0)
            except Exception as ex:
                self._diag(f"ENVOI ECHOUE (bouton manuel) : {ex!r}")
                self._message("Envoi à la boîte noire impossible")
                return
            self.dernier_envoi = ("fuel" if litres else "clear_fuel", litres, time.time())
            self._diag(f"Bouton manuel {d:+d} L : boite noire {litres} L")
            self._message(f"Boîte noire : {litres} L" if litres else "Boîte noire : case décochée", 2)
            return
        if not self._seance_course():
            # version 0.9.11 : hors course, la quantite est entierement celle du pilote.
            # Elle est gardee dans config.json (envoi.essai_litres) d'une seance a l'autre.
            self._choisir_essai(self._base_essai() + d)
            return
        if self.fixe_l is not None:
            self.fixe_l = max(self.fixe_l + d, 0)
            c = self.calc
            if c.get("a_base") is not None:
                plan = dict(c, a_ajouter=c["a_base"], suffisant=c.get("suffisant_base"))
                c.update(self._appliquer_correction(plan, c.get("fuel")))
            self._diag(f"Quantite tapee ajustee : {self.fixe_l} L -> a ajouter {c.get('a_ajouter')}")
            self._message(f"Votre quantité : {c.get('a_ajouter')} L", 2)
            self._envoyer("quantite tapee")
            return
        self.correction_l = int(max(min(self.correction_l + d, 100), -100))
        c = self.calc
        if c.get("a_base") is not None:
            plan = dict(c, a_ajouter=c["a_base"], suffisant=c.get("suffisant_base"))
            c.update(self._appliquer_correction(plan, c.get("fuel")))
        self._diag(f"Correction manuelle : {self.correction_l:+d} L  -> a ajouter {c.get('a_ajouter')}")
        self._message(f"Correction {self.correction_l:+d} L" if self.correction_l else "Correction remise à 0", 2)
        self._envoyer("correction manuelle")

    def _choisir_essai(self, litres):
        """Hors course : quantite choisie par le pilote pour le prochain arret (0 = case decochee)."""
        cap = self.src.capacite()
        haut = int(math.floor(cap)) if cap else 200
        litres = int(min(max(litres, 0), haut))
        self.cfg["envoi"]["essai_litres"] = litres
        if litres:
            self.essai_nz = litres
        self._sauver()
        c = self.calc
        c.update(a_ajouter=litres, a_base=litres, suffisant=(litres == 0), suffisant_base=(litres == 0),
                 deux_arrets=False, besoin=None, genre="essai")
        self._diag(f"Essai : quantite choisie {litres} L")
        self._message(f"Votre quantité : {litres} L" if litres else "Votre quantité : 0 L (case décochée)", 2)
        self._envoyer("choix du pilote")

    def _remettre_correction(self):
        if not self._seance_course():
            self._choisir_essai(0)          # bouton du milieu hors course : 0 L d'un clic
            return
        if self.fixe_l is not None:
            self._liberer_saisie()
        elif self.correction_l:
            self._corriger(-self.correction_l)

    def _liberer_saisie(self):
        """Retour au calcul de l'overlay apres une quantite tapee au clavier."""
        self.fixe_l = None
        self.correction_l = 0
        c = self.calc
        if c.get("a_base") is not None:
            c.update(a_ajouter=c["a_base"], suffisant=c.get("suffisant_base"))
        self._diag("Quantite tapee annulee : retour au calcul")
        self._message("Retour au calcul de l'overlay", 2)
        self._envoyer("retour au calcul")

    LITRES_PAR_GALLON = 3.78541

    def _quantite_prevue(self):
        """Quantite que l'overlay mettra au prochain arret (litres), ou None."""
        c = self.calc
        if not self.auto:
            return int(round(self.src.get("PitSvFuel") or 0)) if self._case_cochee() else 0
        if c.get("a_ajouter") is None:
            return None
        return 0 if c.get("suffisant") else int(c["a_ajouter"])

    def _saisir_quantite(self):
        """Version 0.9.13 : case du milieu = saisie au clavier de la quantite a ajouter
        au prochain arret, en litres ou en gallons (convertie en litres pour iRacing)."""
        if not self.connecte:
            return
        if getattr(self, "fen_saisie", None) is not None:
            try:
                self.fen_saisie.lift(); self.fen_saisie.focus_force()
                return
            except tk.TclError:
                self.fen_saisie = None
        T = lambda t: traduire(t, self.langue)
        aff = self.cfg.setdefault("affichage", {})
        unite = tk.StringVar(value=aff.get("unite_saisie", "L"))
        prevue = self._quantite_prevue()
        fen = tk.Toplevel(self.root)
        self.fen_saisie = fen
        fen.title(T("Quantité à ajouter"))
        fen.configure(bg=self.FOND)
        fen.attributes("-topmost", True)
        fen.resizable(False, False)
        px = min(max(self.root.winfo_pointerx() - 120, 0), max(self.root.winfo_screenwidth() - 320, 0))
        py = min(max(self.root.winfo_pointery() + 20, 0), max(self.root.winfo_screenheight() - 180, 0))
        fen.geometry(f"+{px}+{py}")
        lab = dict(bg=self.FOND, fg=self.TEXTE, font=(POLICE, 10, "bold"))
        tk.Label(fen, text=T("Quantité à ajouter au prochain arrêt"), **lab).grid(
            row=0, column=0, columnspan=3, padx=10, pady=(10, 6), sticky="w")
        champ = tk.Entry(fen, width=7, font=(POLICE, 16, "bold"), justify="center",
                         bg="#0d1014", fg=self.TEXTE, insertbackground=self.TEXTE, relief="flat")
        champ.grid(row=1, column=0, padx=(10, 6), pady=4)
        if prevue is not None:
            v = prevue if unite.get() == "L" else round(prevue / self.LITRES_PAR_GALLON, 1)
            champ.insert(0, fmt(v) if isinstance(v, float) else str(v))
        champ.select_range(0, "end")
        avant = [unite.get()]

        def changer_unite():
            # convertit le chiffre deja tape quand on passe de litres a gallons (ou l'inverse)
            if unite.get() == avant[0]:
                return
            try:
                v = float(champ.get().strip().replace(",", "."))
            except ValueError:
                avant[0] = unite.get()
                return
            v = round(v / self.LITRES_PAR_GALLON, 1) if unite.get() == "gal" else int(round(v * self.LITRES_PAR_GALLON))
            champ.delete(0, "end")
            champ.insert(0, fmt(v) if isinstance(v, float) else str(v))
            avant[0] = unite.get()
            champ.focus_set()

        rad = dict(variable=unite, command=changer_unite, bg=self.FOND, fg=self.TEXTE, selectcolor="#232a33",
                   activebackground=self.FOND, activeforeground=self.TEXTE, font=(POLICE, 10, "bold"))
        tk.Radiobutton(fen, text=T("Litres"), value="L", **rad).grid(row=1, column=1, sticky="w")
        tk.Radiobutton(fen, text=T("Gallons"), value="gal", **rad).grid(row=1, column=2, sticky="w", padx=(0, 10))
        erreur = tk.Label(fen, text="", bg=self.FOND, fg="#ff5a5a", font=(POLICE, 9, "bold"))
        erreur.grid(row=2, column=0, columnspan=3, padx=10, sticky="w")

        def fermer(_e=None):
            self.fen_saisie = None
            fen.destroy()

        def valider(_e=None):
            texte = champ.get().strip().replace(",", ".")
            try:
                v = float(texte)
                if v < 0 or v != v:
                    raise ValueError
            except ValueError:
                erreur.config(text=T("Entrez un nombre (0 ou plus)"))
                return
            litres = v * self.LITRES_PAR_GALLON if unite.get() == "gal" else v
            aff["unite_saisie"] = unite.get()
            self._sauver()
            fermer()
            self._appliquer_saisie(int(round(litres)), v, unite.get())

        boutons = tk.Frame(fen, bg=self.FOND)
        boutons.grid(row=3, column=0, columnspan=3, padx=10, pady=(4, 10), sticky="ew")
        bt = dict(bg="#232a33", fg=self.TEXTE, activebackground="#3a4350", activeforeground=self.TEXTE,
                  relief="flat", font=(POLICE, 10, "bold"), padx=10)
        tk.Button(boutons, text=T("OK"), command=valider, **bt).pack(side="left")
        if self.auto and self._seance_course():
            def calcul():
                fermer()
                self._remettre_correction()
            tk.Button(boutons, text=T("Calcul de l'overlay"), command=calcul, **bt).pack(side="left", padx=6)
        tk.Button(boutons, text=T("Annuler"), command=fermer, **bt).pack(side="right")
        fen.protocol("WM_DELETE_WINDOW", fermer)
        fen.bind("<Return>", valider)
        fen.bind("<KP_Enter>", valider)
        fen.bind("<Escape>", fermer)
        fen.after(50, lambda: (fen.focus_force(), champ.focus_set()))

    def _appliquer_saisie(self, litres, v, unite):
        """Quantite tapee au clavier, deja convertie en litres entiers."""
        cap = self.src.capacite()
        if cap:
            litres = min(litres, int(math.floor(cap)))
        litres = max(litres, 0)
        tape = f"{fmt(v)} gal = {litres} L" if unite == "gal" else f"{litres} L"
        self._diag(f"Saisie clavier : {tape}")
        if not self.auto:
            actuel = self.src.get("PitSvFuel") if self._case_cochee() else 0.0
            self._corriger(litres - int(round(actuel or 0.0)))
            return
        if not self._seance_course():
            self._choisir_essai(litres)
            return
        c = self.calc
        if c.get("a_base") is None:
            self._message("Calcul pas encore prêt", 2)
            return
        self.correction_l = 0
        self.fixe_l = litres
        plan = dict(c, a_ajouter=c["a_base"], suffisant=c.get("suffisant_base"))
        c.update(self._appliquer_correction(plan, c.get("fuel")))
        self._diag(f"Quantite tapee en course : {tape} -> a ajouter {c.get('a_ajouter')}")
        self._message(f"Prochain arrêt : {tape}" if unite == "gal" else f"Votre quantité : {c.get('a_ajouter')} L", 3)
        self._envoyer("quantite tapee")

    def _boutons_correction(self, x, y1, y2):
        """Trois boutons : [-] [correction] [+]. Le chiffre du milieu remet la correction a 0."""
        # version 0.9.13 : la case du milieu ouvre la saisie au clavier (litres ou gallons)
        if self.auto and self.calc.get("type") and not self._seance_course():
            val = str(self._base_essai())   # hors course : la quantite choisie
        else:
            if self.auto and self.fixe_l is not None:
                val = str(self.fixe_l)
            else:
                val = f"{self.correction_l:+d}" if (self.auto and self.correction_l) else "123"
        self._bouton(x, y1, x + 18, y2, "-", lambda: self._corriger(-1))
        self._bouton(x + 20, y1, x + 52, y2, val, self._saisir_quantite, fond="#0d1014",
                     coul=self.JAUNE if (self.correction_l or self.fixe_l is not None) and self.auto else None, taille=10)
        self._bouton(x + 54, y1, x + 72, y2, "+", lambda: self._corriger(1))

    def _regler_marge(self, d):
        self.marge = round(min(max(self.marge + d, 0.0), 5.0), 1)
        self._sauver()
        self._message(f"Marge de sécurité : {fmt(self.marge)} tour", 2)

    def _regler_seuil(self, d):
        self.seuil = int(min(max(self.seuil + d, 1), 10))
        self._sauver()
        self._message(f"Alerte à {self.seuil} tours restants", 2)

    def _saisir_marge(self):
        v = simpledialog.askfloat("Marge de sécurité", "Marge en tours (de 0 à 5) :",
                                  initialvalue=self.marge, minvalue=0.0, maxvalue=5.0, parent=self.root)
        if v is not None:
            self.marge = 0.0
            self._regler_marge(v)

    def _saisir_seuil(self):
        v = simpledialog.askinteger("Seuil d'alerte", "Alerte à combien de tours restants (de 1 à 10) :",
                                    initialvalue=self.seuil, minvalue=1, maxvalue=10, parent=self.root)
        if v is not None:
            self.seuil = 0
            self._regler_seuil(v)

    def _effacer_memoire(self):
        if self.cle and self.cle in self.memoires:
            del self.memoires[self.cle]
            sauver_json(F_MEMOIRE, self.memoires)
        if self.cle:
            self.memoires[self.cle] = {}
            self.modele = ModeleCarburant(self.cfg, self.memoires[self.cle])
            self.eco.changer_memoire(self.memoires[self.cle])
        self._message("Mémoire de consommation effacée")

    def _diag(self, texte):
        if self.demo:
            return
        try:
            with open(F_DIAG, "a", encoding="utf-8") as f:
                f.write(f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}  {texte}\n")
        except OSError:
            pass

    def _journal(self, ligne):
        nouveau = not os.path.exists(F_JOURNAL)
        try:
            with open(F_JOURNAL, "a", newline="", encoding="utf-8") as f:
                w = csv.writer(f, delimiter=";")
                if nouveau:
                    w.writerow(["date", "voiture_piste", "tour", "carburant_L", "conso_tour_L", "propre",
                                "raison", "conso_moyenne_L", "temps_tour_s", "distance_tours", "genre",
                                "marge_tours", "a_ajouter_L", "boite_noire_L", "case_cochee", "envoi"])
                w.writerow(ligne)
        except OSError:
            pass

    def _message(self, texte, duree=4.0):
        self.message = (texte, time.time() + duree)

    # ------------------------------------------------------------ tablette (version 0.9.23)
    def _basculer_web(self):
        if self.web.actif:
            self.web.arreter()
            self.cfg["web"]["actif"] = False
            self._message({"fr": "Tablette : arrêtée", "en": "Tablet: off", "it": "Tablet: spento"}[self.langue], 4)
        elif self.web.demarrer():
            self.cfg["web"]["actif"] = True
            self._adresse_web()
        else:
            self._message({"fr": "Tablette : port occupé", "en": "Tablet: port in use",
                           "it": "Tablet: porta occupata"}[self.langue], 6)
            self._diag(f"Tablette : port {self.web.port} occupe ({self.web.erreur})")
        self._sauver()

    def _adresse_web(self):
        if not self.web.actif:
            messagebox.showinfo("PapaBinZ - Tablette",
                                "La page tablette est arrêtée.\nClic droit > « Tablette (page web) : activer / désactiver ».")
            return
        adr = self.web.adresse()
        self._message({"fr": "Tablette : ", "en": "Tablet: ", "it": "Tablet: "}[self.langue] + adr, 10)
        messagebox.showinfo("PapaBinZ - Tablette",
                            f"Sur la tablette, ouvrez le navigateur et tapez :\n\n{adr}\n\n"
                            "La tablette doit être sur le même Wi-Fi que ce PC.\n"
                            "La première fois, Windows demande d'autoriser Python sur le réseau : "
                            "acceptez pour « Réseaux privés ».")

    def _publier_web(self):
        """Chiffres deja calcules, mis en texte pour la page (lecture seulement)."""
        T = lambda t: traduire(t, self.langue)
        d = self.calc
        e = {"langue": self.langue, "version": VERSION, "demo": self.demo, "connecte": self.connecte,
             "voiture": self.voiture, "piste": self.piste}
        if self.connecte and self.modele:
            t, ct = self._texte_tours()
            tt, ctt, pt = self._texte_temps()
            g, cg, pg = self._texte_ajout()
            b, cb = self._texte_boite()
            genre = {"tours": "aux tours", "temps": "au temps", "essai": "essai", "damier": "terminée"}.get(d.get("genre"), "")
            dist = d.get("distance")
            sg, sd_, sf, sc = self._texte_sortie()
            al = self.incident.alerte
            msg, fin = self.message
            e.update({
                "fuel": T(f"{fmt(d.get('fuel'))} L"),
                "tours": [T(t), ct], "jusqua": T("jusqu'à l'arrivée") if d.get("suffisant") and d.get("genre") not in ("damier", "essai") else "",
                "temps": [T(tt), ctt, T(pt)], "temps_fuel": list(self._texte_temps_fuel()),
                "puits": [T(x) for x in self._etat_puits()[:2]] + list(self._etat_puits()[2:]),
                "ajout": [T(g), cg, T(pg)], "boite": [T(b), cb],
                "conso_der": T(f"{fmt(self.modele.derniere_conso, 2)} L"),
                "conso_moy": T(f"{fmt(d.get('conso'), 2)} L") if d.get("conso") else T("mesure en cours"),
                "course": T(f"{fmt(dist)} tours · {genre}") if dist is not None else "--",
                "sortie": [T(sg), T(sd_), sf, sc],
                "trafic": self._web_trafic(T),          # 0.9.24 : la fenetre Pit Exit sur la tablette
                "avert": T(self._avertissement()), "avert_coul": self._coul_avert(self._avertissement()),
                "message": T(msg) if time.time() < fin and not self._manque() else "",
                "alerte_pit": bool(self.alerte_pit), "flash_pit": self._flash_pit(), "niveau": self.niveau,
                "incident": ({"num": self.src.numeros().get(al["idx"], "?"), "s": round(al["secondes"])} if al else None),
                "depart": (self.SIGNAL_DEPART[self.sortie.resultat["etat"]][0]
                           if self.signal_depart and self.sortie and self.sortie.resultat.get("etat") in self.SIGNAL_DEPART else ""),
                "auto": self.auto, "marge": T(fmt(self.marge)), "seuil": self.seuil,
            })
            if e["depart"]:
                e["depart"] = T(e["depart"])
        self.web.publier(e)

    # ------------------------------------------------ economie de carburant (version 0.9.25)
    def _menu_eco(self, menu, commande=None):
        commande = commande or (lambda f, *a: f(*a))
        menu.add_command(label="Fuel saving : flèche en direct oui / non (Stream Deck Ctrl+F13)",
                         command=lambda: commande(self._basculer_eco))
        mode = tk.Menu(menu, tearoff=0)
        mode.add_command(label="Manuel : seulement avec la touche ou ce menu",
                         command=lambda: commande(self._mode_eco, "manuel"))
        mode.add_command(label="Automatique : aussi quand économiser évite le dernier arrêt",
                         command=lambda: commande(self._mode_eco, "auto"))
        menu.add_cascade(label="Fuel saving : mode", menu=mode)

    def _basculer_eco(self):
        actif = self.eco.basculer()
        self._sauver()
        self._message("Économie : flèche affichée" if actif else "Économie : flèche cachée", 3)

    def _mode_eco(self, mode):
        self.eco.changer_mode(mode)
        self._sauver()
        self._message("Économie : mode manuel" if mode == "manuel" else "Économie : automatique en fin de course", 4)

    def _eco_visible(self):
        return bool(self.connecte and self.modele and self.eco.visible(self.calc, self.marge))

    def _textes_eco(self):
        """(fleche, couleur, ligne 1, ligne 2, texte de la cible, couleur de la cible, ligne courte)."""
        d = self.calc
        e = self.eco.etat(d.get("fuel"), d.get("pct") or 0.0, d, self.marge, self._eco_visible())
        if e["ecart"] is None:
            l1 = "mesure au prochain tour" if not self.eco.valide else "début du tour : mesure en cours"
            l2 = ""
        else:
            sg = "-" if e["ecart"] < 0 else "+"
            l1 = f"{sg}{fmt(abs(e['ecart']), 2)} L vs habitude"
            l2 = f"ce tour ~{fmt(e['tour'], 2)} L"
        if e["cible"] is None:
            ct, cc = "", self.GRIS
        elif e.get("hors"):
            ct, cc = "un arrêt reste nécessaire", self.GRIS
        elif e["suffisant"] or (e["besoin"] is not None and e["besoin"] <= 0):
            ct, cc = "déjà assez pour finir", "#2ecc71"
        else:
            ct, cc = f"cible {fmt(e['cible'], 2)} L/tour", self.TEXTE
        if not e["courbe"] and e["ecart"] is not None:
            l2 = (l2 + " · " if l2 else "") + "apprentissage"
        court = " · ".join(x for x in (l1 if e["ecart"] is not None else "", ct) if x) or l1
        return e["fleche"], e["coul"], l1, l2, ct, cc, court

    def _web_trafic(self, T):
        """Fenetre Pit Exit pour la tablette : memes textes que _lignes_rivaux et la case Arret
        (lecture seulement, rien de nouveau n'est calcule)."""
        if not self.cfg["sortie_puits"].get("actif", True):
            return {"inactif": T("Sortie des puits désactivée")}
        r = self.sortie.resultat if self.sortie else {}
        rivaux = {x["cote"]: x for x in r.get("rivaux") or []}
        lignes, attente = [], ""
        if r.get("etat") not in ("vert", "orange", "rouge"):
            attente = "Compétiteurs : en attente de la sortie des puits"
        elif not rivaux:
            attente = "Compétiteurs : classement pas encore connu"
        else:
            for cote, fleche in (("devant", "▲"), ("derriere", "▼")):
                x = rivaux.get(cote)
                if not x:
                    txt = "vous êtes en tête de votre classe" if cote == "devant" else "personne derrière vous"
                    lignes.append([f"{fleche} {T(txt)}", "", self.GRIS])
                    continue
                if x["aux_puits"]:
                    txt, coul = "dans la voie des puits", self.GRIS
                else:
                    e = x["ecart"]
                    txt = f"{'devant' if e >= 0 else 'derrière'} de {abs(e):.0f} s à votre sortie"
                    coul = self.TEXTE
                    if cote == "devant" and e < 0:
                        coul = "#2ecc71"
                    elif cote == "derriere" and e > 0:
                        coul = "#ff8c1a"
                if x.get("arrets"):
                    txt += " · déjà arrêté"
                lignes.append([f"{fleche} P{x['position']} #{x['num']}", T(txt), coul])
        case, _taille, info, mesures = self._case_arret()
        return {"titre": T("COMPÉTITEURS À VOTRE SORTIE DES PUITS"), "attente": T(attente) if attente else "",
                "lignes": lignes, "arret_lbl": T("Arrêt"), "case": T(case) if case else "",
                "info": T(info), "mesures": T(mesures) if mesures else "",
                "contour": self._couleur_contour() or "",
                "eco": (dict(zip(("fleche", "coul", "l1", "l2", "cible", "ccoul"),
                                 [T(x) if i in (2, 3, 4) else x for i, x in enumerate(self._textes_eco()[:6])]),
                             titre=T("ÉCONOMIE")) if self._eco_visible() else None)}

    def quitter(self):
        self.web.arreter()
        if self.deck:
            self.deck.arreter()
        self.trafic._sauver()
        self._sauver()
        if self.cle:
            sauver_json(F_MEMOIRE, self.memoires)
        self.root.destroy()

    # ------------------------------------------------------------ boucle
    def demarrer(self):
        self.root.after(100, self._boucle)
        self.root.after(350, self._clignoter)
        self.root.after(2000, self._garder_position)          # version 0.9.26
        garder_devant(self.root)                             # version 0.9.32
        self.root.after(2100, self.trafic._garder_position)
        self.root.after(8000, self._debut_maj)                # version 0.9.27
        self.root.mainloop()

    # ------------------------------------------------------------ mise a jour (version 0.9.27)
    def _debut_maj(self):
        self._annoncer_maj()               # version deja connue (verification d'un autre jour)
        if self.maj.lancer():
            self.root.after(1000, self._suivre_maj, 30)

    def _suivre_maj(self, essais):
        if self.maj.termine():
            sauver_json(F_CONFIG, self.cfg)
            self._annoncer_maj()
        elif essais > 0:
            self.root.after(1000, self._suivre_maj, essais - 1)

    def _annoncer_maj(self):
        d = self.maj.disponible()
        try:
            self.menu.entryconfig(self._menu_maj, label=(f"Mise à jour disponible : version {d[0]} (ouvrir la page)"
                                                          if d else "Mise à jour : ouvrir la page des versions"))
        except tk.TclError:
            pass
        if d:
            self._message(f"Nouvelle version {d[0]} disponible (clic droit)", 8)

    def _basculer_maj(self):
        self.maj.r["actif"] = not self.maj.r.get("actif", True)
        self.var_maj.set(self.maj.r["actif"])
        sauver_json(F_CONFIG, self.cfg)
        if self.maj.r["actif"]:
            self._message("Mises à jour : vérification activée", 3)
            if self.maj.lancer(force=True):
                self.root.after(1000, self._suivre_maj, 30)
        else:
            self._message("Mises à jour : vérification désactivée", 3)
        self._annoncer_maj() if not self.maj.r["actif"] else None

    def _clignoter(self):
        self.clignote = not self.clignote
        self.root.after(350, self._clignoter)

    def _boucle(self):
        if self.deck:
            for nom in self.deck.lire():
                try:
                    self._action_deck(nom)
                except Exception as e:
                    self._diag(f"ERREUR touche Stream Deck {nom} : {e!r}")
        try:
            self._etape()
        except Exception as e:
            print("Erreur :", e)
            self._diag(f"ERREUR {e!r}")
        self.visib.mettre_a_jour(self.connecte)
        self.trafic.visibilite()
        if self.web.actif and time.time() - self._t_web > 0.25:      # version 0.9.23 : tablette
            self._t_web = time.time()
            try:
                self._publier_web()
            except Exception as e:
                self._diag(f"ERREUR tablette {e!r}")
        if self.visib.cache:                       # iRacing pas lance : on attend sans dessiner
            self.root.after(500, self._boucle)
            return
        try:
            self._dessiner()
        except Exception as e:
            print("Erreur affichage :", e)
        try:
            if self.trafic.montree:
                self.trafic._dessiner()
        except Exception as e:
            print("Erreur affichage Pit Exit :", e)
            self._diag(f"ERREUR affichage Pit Exit {e!r}")
        self.root.after(50, self._boucle)

    # ------------------------------------------------------------ logique
    def _seance_course(self):
        return "race" in str(self.calc.get("type", "")).lower()

    def _etape(self):
        src = self.src
        if not src.actualiser():
            if self.connecte:
                self._diag("iRacing deconnecte")
            self.connecte = False
            return
        if not self.connecte:
            self.connecte = True
            self._diag(f"iRacing connecte (overlay carburant {VERSION})")
        voiture, piste = src.voiture_piste()
        cle = f"{voiture} | {piste}"
        if cle != self.cle:
            self.cle, self.voiture, self.piste = cle, voiture, piste
            self.memoires.setdefault(cle, {})
            self.modele = ModeleCarburant(self.cfg, self.memoires[cle])
            self.eco.changer_memoire(self.memoires[cle])
            mp = self.puits.setdefault(cle, {})
            if self.demo and not mp:
                mp.update(entree=0.9, sortie=0.0, source_entree="moi", source_sortie="moi")
            self.sortie = SortiePuits(mp)
            self.sortie.cfg_regle = self.cfg["sortie_puits"].get("regle_pneus", "auto")
            self.signal_depart = False
            self.dernier_lc = None
            self.incident.reinitialiser()
            m = self.memoires[cle]
            self._diag(f"Voiture/piste : {cle}  capacite={src.capacite()}  memoire={m}")

        fuel = src.get("FuelLevel")
        lc = src.get("LapCompleted")
        # carburant du setup : niveau au moment ou le pilote monte dans la voiture
        # (le carburant ne monte ensuite qu'au puits ou a une remise au stand)
        sur_piste = bool(src.get("IsOnTrack"))
        if sur_piste and not self._sur_piste_avant:
            self._t_monte = time.time()
        if sur_piste and fuel is not None:
            if not self._sur_piste_avant or self.fuel_setup is None:
                self.fuel_setup = fuel
            else:
                self.fuel_setup = max(self.fuel_setup, fuel)
        self._sur_piste_avant = sur_piste
        pct = src.get("LapDistPct") or 0.0
        sur_pitroad = bool(src.get("OnPitRoad"))
        arret = bool(src.get("PitstopActive"))
        flags = src.get("SessionFlags") or 0
        num = src.get("SessionNum")
        maint = time.time()

        if num != self.session_num:                    # nouvelle seance
            if self.session_num is not None:
                self._diag(f"Nouvelle seance {num}")
            self.session_num = num
            self.modele.fuel_debut = None
            self.modele.marquer_invalide("nouvelle séance")
            self.eco.invalider()
            self.dernier_lc = None
            self.tours_fictifs = 0
            self.fuel_setup = fuel if sur_piste else None
            self._t_monte = time.time()
            self.changements_etrangers = 0
            self.correction_l = 0
            self.fixe_l = None
            self.signal_depart = False
            self._fen_ouverte = self._manque_suivi = self._arret_suffisait = False
            self.alerte_pit = False
            if self.sortie:
                self.sortie.arrets.clear()

        if fuel is None or lc is None:
            return
        # 1) passage de la ligne d'abord : ce qui arrive ensuite appartient au nouveau tour.
        #    Le temps du tour arrive un instant apres : on attend 1 s pour le lire.
        if self.dernier_lc is not None and lc > self.dernier_lc:
            etat_tour = self.modele.fermer_tour(fuel)
            self.attente_ligne = (etat_tour, maint, lc)
            self.eco.nouveau_tour(fuel, self.eco.valide and not etat_tour[1],
                                  (etat_tour[0] - fuel) if etat_tour[0] is not None else None)
        elif self.dernier_lc is not None and lc < self.dernier_lc:
            self.modele.fuel_debut = fuel
            self.modele.marquer_invalide("remise à zéro")
            self.eco.invalider()
        self.dernier_lc = lc

        # 2) evenements du tour en cours
        if self.dernier_fuel is not None and fuel > self.dernier_fuel + 0.05:   # le carburant ne monte qu'au puits
            self.modele.ravitaillement(fuel)
            self.eco.invalider()
        self.dernier_fuel = fuel
        if sur_pitroad:
            self.modele.marquer_invalide("puits")
            self.eco.invalider()
        if flags & CAUTION:
            self.modele.marquer_invalide("drapeau jaune")
            self.eco.invalider()
        self.eco.suivre(fuel, pct)
        if self.demo:
            self.src.economie = self._eco_visible()     # la demo simule un pilote qui leve le pied
        if self.modele.fuel_debut is None:
            self.modele.fuel_debut = fuel

        self._calculer(fuel, lc, pct)
        self._suivre_sortie(maint)
        if self.attente_ligne and maint - self.attente_ligne[1] >= (0.15 if self.demo else 1.0):
            self._ligne(*self.attente_ligne)
            self.attente_ligne = None

        # entree / sortie de la voie des puits
        if sur_pitroad and not self.sur_pitroad:
            self._diag(f"Entree voie des puits  carburant={fuel:.2f}")
            self._rappels_plancher = 0
            self._envoyer("entrée des puits")
        if not sur_pitroad and self.sur_pitroad:
            self.tours_fictifs = 0
            self._diag(f"Sortie voie des puits  carburant={fuel:.2f}")
            if self.signal_depart:
                self._diag("Signal de depart eteint (ligne de sortie des puits)")
            self.signal_depart = False
        self.sur_pitroad = sur_pitroad
        if arret and not self.arret_actif and self.sortie:
            self.sortie.service_debut(src.get("SessionTime"), fuel, (src.get("PitSvFlags") or 0) & PNEUS)
        if self.arret_actif and not arret and self.sortie:
            sv = self.sortie.service_fin(src.get("SessionTime"), fuel)
            if sv:
                self._diag(f"Service au stand : {sv['service_s']} s, {sv['litres']} L, {sv['pneus']} pneu(s)")
        if arret and not self.arret_actif:
            self._arret_suffisait = self._seance_course() and self._fenetre()[0] is True
            self._manque_suivi = False
        if self.arret_actif and not arret:
            self._manque_suivi = self._arret_suffisait
            self.changements_etrangers = 0
            if self._seance_course() and self.correction_l:
                self._diag(f"Correction manuelle remise a 0 apres l'arret (etait {self.correction_l:+d} L)")
            if self._seance_course() and self.fixe_l is not None:
                self._diag(f"Quantite tapee remise au calcul apres l'arret (etait {self.fixe_l} L)")
            if self._seance_course():         # en essai, la correction reste pour toute la seance
                self.correction_l = 0
                self.fixe_l = None
            self.dernier_pitsv = src.get("PitSvFuel")
            self._diag(f"Fin de l'arret  carburant={fuel:.2f}")
            sp = self.cfg["sortie_puits"]
            if sur_pitroad and self.sortie and sp.get("actif", True) and sp.get("signal_depart", True):
                self.signal_depart = True
                self.sortie.fin_service = src.get("SessionTime")
                self._t_sortie = 0.0                     # prevision tout de suite
                self._diag("Signal de depart allume (service termine)")
        self.arret_actif = arret

        self._surveiller_incident(sur_pitroad)
        self._surveiller_boite_noire(maint)
        self._alertes(maint)

    def _surveiller_incident(self, sur_pitroad):
        """Version 0.9.8 : voiture arretee, lente ou hors piste devant, atteinte dans N secondes."""
        src = self.src
        al = self.incident.actualiser(
            src.get("SessionTime"),
            src.get("PlayerCarIdx"), src.get("CarIdxLapDistPct"),
            src.get("CarIdxTrackSurface"), src.get("CarIdxOnPitRoad"), src.piste_puits()[0],
            ignorer=src.pace_cars(), ma_vitesse=src.get("Speed"),
            moi_dans_puits=sur_pitroad or not src.get("IsOnTrack"))
        # seulement en roulant sous drapeau vert : pas sur la grille, ni derriere la voiture
        # de securite, ni apres le damier (tout le monde ralentit, ce ne sont pas des incidents)
        etat_seance = src.get("SessionState")
        if (etat_seance is not None and etat_seance != 4) or (src.get("SessionFlags") or 0) & CAUTION:
            al = self.incident.alerte = None
        idx = al["idx"] if al else None
        if idx is not None and idx != self._incident_idx:
            num = src.numeros().get(idx, "?")
            self._diag(f"Incident devant : voiture #{num} {al['raison']} a {al['metres']:.0f} m "
                       f"({al['secondes']:.1f} s)")
        elif idx is None and self._incident_idx is not None:
            self._diag("Incident devant : alerte eteinte")
        self._incident_idx = idx

    def _infos_session(self, lc):
        info = self.src.info_session()
        self.calc["type"] = info.get("type", "")
        if not self._seance_course():
            # version 0.9.5 : plus de course fictive en essai. Hors course, aucune fin a calculer :
            # l'overlay mesure la consommation mais laisse le carburant du setup a iRacing.
            info["tours_total"] = info["temps_restant"] = info["tours_restants_ex"] = None
        return info

    def _relancer_course_fictive(self):
        """En essai : quand la course fictive arrive a 0 tour, une nouvelle repart aussitot."""
        return                      # version 0.9.5 : course fictive retiree
        if self.tours_fictifs >= n:
            self.tours_fictifs = 0
            self._diag(f"Course fictive terminee : nouvelle course fictive de {n} tours")
            self._message(f"Nouvelle course fictive de {n} tours", 6.0)

    def _leader(self, temps):
        """Version 0.9.19 : le leader au general (la voiture la plus avancee en tours + portion
        du tour), lu dans la telemetrie publique du SDK : CarIdxLapCompleted, CarIdxLapDistPct,
        CarIdxLastLapTime, CarIdxBestLapTime. Retourne dict(idx, pct, temps, moi) ou None."""
        src = self.src
        lcs, pcts = src.get("CarIdxLapCompleted"), src.get("CarIdxLapDistPct")
        if not lcs or not pcts:
            return None
        derniers = src.get("CarIdxLastLapTime") or []
        meilleurs = src.get("CarIdxBestLapTime") or []
        pace = src.pace_cars()
        moi = src.get("PlayerCarIdx")
        meilleur, idx = None, None
        for i, (n, p) in enumerate(zip(lcs, pcts)):
            if i in pace or p is None or p < 0 or n is None or n < 0:
                continue
            prog = n + p
            if meilleur is None or prog > meilleur:
                meilleur, idx = prog, i
        if idx is None:
            return None
        t = derniers[idx] if idx < len(derniers) else None
        best = meilleurs[idx] if idx < len(meilleurs) else None
        if best and best > 0 and (not t or t <= 0 or t > best * 1.10):
            t = best * 1.01           # tour du leader au puits ou sous drapeau jaune : on prend son rythme normal
        if not t or t <= 0:
            t = temps
        if idx == moi:
            t = temps                 # c'est nous : notre propre moyenne
        return {"idx": idx, "pct": pcts[idx], "temps": t, "moi": idx == moi}

    def _calculer(self, fuel, lc, pct):
        info = self._infos_session(lc)
        conso = self.modele.conso_moyenne()
        temps = self.modele.temps_moyen() or self.src.get("LapLastLapTime")
        if temps is not None and temps <= 0:
            temps = None
        details = {}
        if self._seance_course() and info.get("temps_restant") is not None and temps:
            c = self.cfg["calcul"]
            if c.get("fin_au_leader", True):
                info["leader"] = self._leader(temps)
            info["tour_de_plus_auto"] = bool(c.get("tour_de_plus_auto", True))
            info["seuil_tour_de_plus_s"] = float(c.get("tour_de_plus_seuil_s", 10))
        distance, genre = distance_restante(info, lc, pct, temps, details)
        proche = bool(details.get("proche")) and genre == "temps"
        if proche != self.calc.get("tour_de_plus", False):
            if proche:
                ld = info.get("leader") or {}
                num = self.src.numeros().get(ld.get("idx"), "?")
                self._diag(f"Tour de plus possible : leader #{num}, damier dans {details['t_damier_s']:.0f} s "
                           f"(leader {details['ecart_leader_s']:.1f} s apres 0, nous "
                           + ("--" if details.get("ecart_moi_s") is None else f"{details['ecart_moi_s']:.1f} s")
                           + " apres lui) ; tour ajoute=" + str(bool(details.get("tour_ajoute"))))
            else:
                self._diag("Tour de plus possible : alerte eteinte")
        self.calc["tour_de_plus"] = proche
        self.calc["leader_info"] = details
        if self.src.get("SessionState") == 5:          # damier
            distance, genre = 0.0, "damier"
        conso_plan = self.modele.conso_plan()
        plan = plan_arret(fuel, conso_plan, distance, self.marge, self.src.capacite())
        if conso and fuel is not None:
            plan["tours_carburant"] = fuel / conso        # l'affichage garde la moyenne
        if not self._seance_course() and fuel is not None:
            # version 0.9.11 : hors course, quantite choisie par le pilote avec - / + (gardee d'une
            # seance a l'autre ; 0 L par defaut, version 0.9.12). Le setup d'iRacing n'est jamais touche.
            a = self._base_essai()
            plan = dict(plan, a_ajouter=a, suffisant=(a == 0), deux_arrets=False, besoin=None)
            genre = "essai"
        plan = self._appliquer_correction(plan, fuel)
        # temps restant en course : le chrono d'iRacing si la course est au temps,
        # sinon une estimation (tours restants x temps moyen au tour)
        if genre == "damier":
            temps_course, exact = 0.0, True
        elif genre == "temps" and info.get("temps_restant") is not None:
            temps_course, exact = max(float(info["temps_restant"]), 0.0), True
        elif distance is not None and temps:
            temps_course, exact = distance * temps, False
        else:
            temps_course, exact = None, False
        self.calc.update(plan, fuel=fuel, conso=conso, conso_plan=conso_plan, distance=distance, genre=genre, pct=pct,
                         temps_course=temps_course, temps_exact=exact,
                         temps_fuel=(plan["tours_carburant"] * temps
                                     if plan.get("tours_carburant") is not None and temps else None))
        # version 0.9.29 : hors course, sans moyenne encore, le dernier tour mesure sert a l'alerte
        conso_alerte = conso or (self.modele.derniere_conso if genre == "essai" else None)
        self.niveau_calc = niveau_alerte(fuel, conso_alerte, pct, self.seuil,
                                         # version 0.9.28 : en essai, 0 L a ajouter ne veut pas dire « assez »
                                         (plan["suffisant"] and genre != "essai") or genre == "damier")
        self._suivre_fenetre()

    def _ligne(self, etat, heure, lc):
        fuel = etat[3]
        temps = self.src.get("LapLastLapTime")
        conso, propre, raison = self.modele.valider_tour(etat, temps)
        self.tours_fictifs += 1
        self._relancer_course_fictive()
        if propre:
            sauver_json(F_MEMOIRE, self.memoires)
        self._calculer(self.src.get("FuelLevel"), lc, self.src.get("LapDistPct") or 0.0)
        li = self.calc.get("leader_info") or {}
        if self.calc.get("genre") == "temps" and li:
            self._diag(f"Fin au leader : chrono {max(self.src.get('SessionTimeRemain') or 0, 0):.0f} s, "
                       f"damier du leader dans {li['t_damier_s']:.0f} s, distance {self.calc['distance']:.2f} tours"
                       + (" (tour de plus ajoute)" if li.get("tour_ajoute") else ""))
        envoi = self._envoyer("ligne")
        c = self.calc
        self._journal([datetime.now().strftime("%Y-%m-%d %H:%M:%S"), self.cle, lc, f"{fuel:.2f}",
                       "" if conso is None else f"{conso:.3f}", int(propre), raison,
                       "" if c.get("conso") is None else f"{c['conso']:.3f}",
                       "" if not temps or temps < 0 else f"{temps:.3f}",
                       "" if c.get("distance") is None else f"{c['distance']:.2f}", c.get("genre", ""),
                       self.marge, "" if c.get("a_ajouter") is None else c["a_ajouter"],
                       self.src.get("PitSvFuel"), int(self._case_cochee()), envoi or ""])

    def _suivre_sortie(self, maint):
        """Reperage de l'entree / sortie des puits et prediction du trafic a la sortie (4 fois par s)."""
        if not self.sortie or not self.cfg["sortie_puits"].get("actif", True):
            return
        src = self.src
        moi = src.get("PlayerCarIdx")
        appris = self.sortie.observer(src, moi, src.get("SessionTime"))
        if appris:
            for a in appris:
                self._diag("Sortie des puits : " + a)
            sauver_json(F_PUITS, self.puits)
        if maint - self._t_sortie >= 0.25:
            self._t_sortie = maint
            temps = self.modele.temps_moyen() or src.get("LapLastLapTime")
            longueur, vitesse = src.piste_puits()
            r = self.sortie.predire(src, moi, temps, self.cfg["sortie_puits"], src.pace_cars(),
                                    depart=self.signal_depart, longueur_m=longueur, vitesse_ms=vitesse,
                                    litres=self.calc.get("a_ajouter"), pneus=self._pneus_coches())
            if self.signal_depart and r.get("etat") != getattr(self, "_etat_depart", None):
                self._etat_depart = r.get("etat")
                self._diag(f"Signal de depart : {r.get('etat')}  derriere={r.get('derriere')}  devant={r.get('devant')}")

    def _effacer_arret(self):
        """Efface l'arret mesure de cette voiture | piste (par exemple un arret rate). La case redevient vide."""
        if not self.sortie:
            return
        if not messagebox.askyesno("Effacer l'arrêt mesuré",
                                   f"Effacer l'arrêt mesuré pour {self.voiture} · {self.piste} ?\n"
                                   "La case Arrêt restera vide jusqu'au prochain arrêt au puits.",
                                   parent=self.root):
            return
        for k in ("reference", "services", "pneus_paires", "pneus_attente", "regle_pneus_vue",
                  "mesure_s", "arret_s", "arret_s_t"):
            self.sortie.m.pop(k, None)
        sauver_json(F_PUITS, self.puits)
        self._message("Arrêt mesuré effacé", 3)

    def _dessiner_case_arret(self, x1, y1, x2, y2, x_aide, y_aide, f):
        """Case Arret : le chiffre mesure par l'overlay, ou vide. On ne peut pas l'ecrire a la main."""
        c, s = self.canvas, self.echelle
        case, taille, info, mesures = self._case_arret()
        # vert avec chiffre (arret vraiment mesure), rouge vide (aucun arret mesure)
        fond = "#1f7a46" if case else "#e00000"
        self._rrect(x1 * s, y1 * s, x2 * s, y2 * s, 5 * s, fill=fond, outline=fond)
        if case:
            c.create_text((x1 + x2) / 2 * s, (y1 + y2) / 2 * s, text=case, fill="#ffffff",
                          font=(POLICE, int(taille * s), "bold"))
        if mesures:     # deux lignes : le calcul, puis ce que l'arret test a mesure
            c.create_text(x_aide * s, (y_aide - 6) * s, anchor="w", text=info, fill=self.GRIS, font=f(8, False))
            c.create_text(x_aide * s, (y_aide + 6) * s, anchor="w", text=mesures, fill="#2ecc71", font=f(8, False))
        else:
            c.create_text(x_aide * s, y_aide * s, anchor="w", text=info, fill=self.GRIS, font=f(8, False))

    def _case_arret(self):
        """(texte de la case, taille, texte d'aide) pour la case Arret."""
        vide = ("", 11, "vide · faites un arrêt au puits pour le mesurer", "")
        if not self.sortie:
            return vide
        r = self.sortie.temps_arret(self.calc.get("a_ajouter"), self._pneus_coches())
        if r["prevu"] is None:
            return vide
        case = f"{fmt(r['prevu'])} s"
        if r["voie"] is not None:
            n = r["pneus"] or 0
            pneus = (f"{n} pneus {'' if r['pneus_mesure'] else '~'}{fmt(r['pneus_s'])} s" if n else "sans pneus")
            lien = " + " if r["regle"] == "apres" else " | "
            plein = f"{fmt(r['litres'], 0)} L {fmt(r['plein'])} s" if (r["litres"] or 0) >= 0.5 else "sans plein"
            aide = f"voie {fmt(r['voie'])} + {plein}{lien if n else ' · '}{pneus}"
        else:
            aide = f"arrêt mesuré {fmt(r['base'])} s"
        return case, 11, aide, self._texte_mesures(r)

    def _texte_mesures(self, r):
        """Resultat des arrets mesures : debit de la pompe et temps des pneus (~ = pas encore mesure)."""
        m = self.sortie.m
        if r["debit"]:
            pompe = f"pompe {'' if m.get('services') else '~'}{fmt(r['debit'])} L/s"
        else:
            pompe = "pompe à mesurer"
        paire, mesure = self.sortie.temps_paire()
        if mesure:
            pneus = f"pneus {fmt(2 * paire)} s (4)"
        else:
            pneus = "pneus à mesurer"
        return f"mesuré : {pompe} · {pneus}"

    def _pneus_coches(self):
        """Nombre de pneus coches dans la boite noire pour le prochain arret."""
        return nb_pneus((self.src.get("PitSvFlags") or 0) & PNEUS)

    def _regle_pneus(self, v):
        self.cfg["sortie_puits"]["regle_pneus"] = v
        if self.sortie:
            self.sortie.cfg_regle = v
        self._sauver()
        noms = {"auto": "repérée seule (après le plein par défaut)", "apres": "pneus après le plein",
                "ensemble": "pneus et plein en même temps"}
        self._message("Pneus : " + noms[v], 3)

    def _basculer_classe(self):
        sp = self.cfg["sortie_puits"]
        sp["classe_seulement"] = not sp.get("classe_seulement", True)
        self._sauver()
        self._message("Sortie des puits : " + ("votre classe seulement" if sp["classe_seulement"]
                                                else "toutes les classes"), 3)

    def _texte_sortie(self, court=False):
        """(texte gauche, texte droite, couleur de fond, couleur du texte)"""
        r = self.sortie.resultat if self.sortie else {"etat": "gris", "texte": ""}
        fonds = {"vert": "#1f7a46", "orange": "#ff8c1a", "rouge": "#e00000", "gris": "#232a33"}
        textes = {"vert": "#ffffff", "orange": "#111111", "rouge": "#ffffff", "gris": self.GRIS}
        etat = r.get("etat", "gris")
        gauche = "SORTIE : " + (r.get("texte") or "--")
        droite = ""
        if etat != "gris":
            der, dev = r.get("derriere"), r.get("devant")
            if court:
                droite = f"{der:.0f} s" if der is not None else ""
            else:
                morceaux = []
                if der is not None:
                    morceaux.append(f"derr. #{r.get('num_derriere')} {der:.0f} s")
                if dev is not None:
                    morceaux.append(f"dev. #{r.get('num_devant')} {dev:.0f} s")
                droite = " · ".join(morceaux)
        return gauche, droite, fonds[etat], textes[etat]

    def _case_cochee(self):
        return bool((self.src.get("PitSvFlags") or 0) & FUEL_FILL)

    def _envoi_permis(self):
        if not self.auto:
            return False
        if not self.src.get("IsOnTrack"):              # pilote pas dans la voiture
            return False
        if self.src.get("PitstopActive"):              # l'equipe travaille : on ne touche a rien
            return False
        if self.src.get("SessionState") == 5:
            return False
        # version 0.9.7 : hors course, la quantite sert seulement a remettre le carburant du setup.
        # En course, jamais avant le drapeau vert : iRacing garde le carburant du setup au depart.
        if not self._seance_course():
            return True
        etat = self.src.get("SessionState")
        if etat is not None and etat < 4:
            return False
        return True

    def _envoyer(self, motif):
        """Inscrit la quantite dans la boite noire si necessaire. Retourne le texte de l'envoi."""
        if not self.modele or not self._envoi_permis():
            return None
        e = self.cfg["envoi"]
        d = decision_envoi(self.calc, self.src.get("PitSvFuel"), self._case_cochee(),
                           e.get("ecart_min_litres", 0.5), e.get("decocher_si_suffisant", True))
        if not d:
            return None
        mode, litres = d
        try:
            self.src.pit_command(mode, litres)
        except Exception as ex:
            self._diag(f"ENVOI ECHOUE {mode} {litres} : {ex!r}")
            self._message("Envoi à la boîte noire impossible")
            return None
        self.dernier_envoi = (mode, litres, time.time())
        texte = f"{litres} L" if mode == "fuel" else "case décochée"
        self._diag(f"Envoi ({motif}) : {mode} {litres}  calcul={self.calc.get('a_ajouter')}  "
                   f"distance={self.calc.get('distance')}  conso={self.calc.get('conso')}")
        self._message(f"Envoyé : {texte}" + (" (simulé)" if self.demo else ""), 3)
        return f"{mode} {litres} ({motif})"

    def _surveiller_boite_noire(self, maint):
        """Detecte un changement de la boite noire qui ne vient pas de l'overlay.
        Version 0.9.16 : si le pilote change le carburant avec son Stream Deck (son module iRacing),
        dans la boite noire ou avec un autre outil, l'overlay garde ce chiffre comme le choix du pilote
        au lieu de le remplacer (comme s'il l'avait tape au clavier)."""
        pitsv = self.src.get("PitSvFuel")
        case = self._case_cochee()
        if pitsv is None or self.arret_actif:
            self.dernier_case = case
            return
        change = self.dernier_pitsv is not None and (
            abs(pitsv - self.dernier_pitsv) >= 0.5 or
            (self.dernier_case is not None and case != self.dernier_case))
        if change:
            recent = self.dernier_envoi and maint - self.dernier_envoi[2] < 2.0
            if not recent:
                self._diag(f"Boite noire modifiee hors overlay : {self.dernier_pitsv:.1f} -> {pitsv:.1f}"
                           f"  case {'cochee' if case else 'decochee'}")
                if not self._adopter_boite_noire(pitsv, case, maint):
                    self.changements_etrangers += 1
        self.dernier_pitsv = pitsv
        self.dernier_case = case

    def _adopter_boite_noire(self, pitsv, case, maint):
        """Garde la quantite changee hors de l'overlay. Retourne True si elle est gardee."""
        if not self.cfg["envoi"].get("suivre_boite_noire", True) or not self.auto:
            return False
        if not self.src.get("IsOnTrack") or self.src.get("PitstopActive") or self.src.get("dpFuelAutoFillEnabled"):
            return False
        if maint - self._t_monte < 3.0:         # iRacing remet la boite noire en montant dans la voiture
            return False
        litres = max(int(round(pitsv)), 0) if case else 0
        c = self.calc
        if not self._seance_course():
            cap = self.src.capacite()
            if cap:
                litres = min(litres, int(math.floor(cap)))
            self.cfg["envoi"]["essai_litres"] = litres
            self._sauver()
            if c.get("type"):
                c.update(a_ajouter=litres, a_base=litres, suffisant=(litres == 0), suffisant_base=(litres == 0),
                         deux_arrets=False, besoin=None, genre="essai")
        else:
            self.correction_l = 0
            self.fixe_l = litres
            if c.get("a_base") is not None:
                plan = dict(c, a_ajouter=c["a_base"], suffisant=c.get("suffisant_base"))
                c.update(self._appliquer_correction(plan, c.get("fuel")))
        self._diag(f"Quantite gardee (changee hors overlay) : {litres} L")
        if c.get("remonte"):
            self._message(f"Minimum gardé : {c['a_ajouter']} L", 5)
            # deja dans la voie des puits : il n'y aura plus de passage de ligne avant l'arret
            if self.src.get("OnPitRoad") and self._rappels_plancher < 3:
                self._rappels_plancher += 1
                self._envoyer("plancher")
            return True
        self._message(f"Votre quantité : {litres} L" if litres else "Votre quantité : 0 L (case décochée)", 3)
        return True

    def _alertes(self, maint):
        """Alertes visuelles seulement (aucun son, choix du pilote)."""
        self.niveau = getattr(self, "niveau_calc", 0)
        c = self.calc
        if c.get("genre") == "essai":
            # version 0.9.29 : essai, qualification et warmup, quelle que soit la quantite choisie (meme 0 L)
            self.alerte_pit = bool(self.niveau == 3 and self.src.get("IsOnTrack")
                                   and not self.src.get("OnPitRoad"))
        elif self.src.get("PitstopActive") or c.get("suffisant") or c.get("genre") == "damier":
            self.alerte_pit = False      # arret au puits commence (ou plus besoin) : on eteint
        elif self.niveau == 3:
            self.alerte_pit = True       # une fois allume, il reste jusqu'a l'arret au puits

    # ------------------------------------------------------------ dessin
    def _rrect(self, x1, y1, x2, y2, r, **kw):
        pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
               x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
        return self.canvas.create_polygon(pts, smooth=True, **kw)

    def _bouton(self, x1, y1, x2, y2, txt, action, fond="#232a33", coul=None, taille=9):
        c, s = self.canvas, self.echelle
        self._rrect(x1 * s, y1 * s, x2 * s, y2 * s, 5 * s, fill=fond,
                    outline="#111" if self.demo and fond != "#232a33" else "#3a4350")
        c.create_text((x1 + x2) / 2 * s, (y1 + y2) / 2 * s, text=txt, fill=coul or self.TEXTE,
                      font=(POLICE, int(taille * s), "bold"))
        self.boutons.append((x1 * s, y1 * s, x2 * s, y2 * s, action))

    def _entete(self, compact):
        c, s = self.canvas, self.echelle
        f = lambda t: (POLICE, int(t * s), "bold")
        h = 24 if compact else 30
        # version 0.9.18 : le nom complet avec le simulateur, comme l'overlay pneus iRacing 0.12
        if self.demo:
            c.create_rectangle(0, 0, self.W, h * s, fill="#ff8c1a", outline="")
            if compact:
                c.create_text(10 * s, h / 2 * s, anchor="w", text=self.DEMO_COMPACT, fill="#111", font=f(10))
            else:
                t = c.create_text(10 * s, h / 2 * s, anchor="w", text="DÉMO · " + self.NOM_LONG,
                                  fill="#111", font=f(9))
                c.create_text(c.bbox(t)[2] + 4 * s, h / 2 * s, anchor="w", text="pour iRacing",
                              fill="#ffffff", font=f(10))
        else:
            c.create_rectangle(0, 0, self.W, h * s, fill=self.PANNEAU, outline="")
            c.create_oval(10 * s, (h / 2 - 4.5) * s, 19 * s, (h / 2 + 4.5) * s,
                          fill="#2ecc71" if self.connecte else "#ff3b3b", outline="")
            x = 25 * s
            nom = self.NOM_COMPACT if compact else self.NOM_LONG
            if nom:
                t = c.create_text(x, h / 2 * s, anchor="w", text=nom,
                                  fill=self.CYAN if self.connecte else self.GRIS, font=f(9))
                x = c.bbox(t)[2] + 4 * s
            c.create_text(x, h / 2 * s, anchor="w", text="pour iRacing", fill=self.TEXTE, font=f(10))   # version 0.9.21
        x = (self.W / s) - 6
        bh = h - 8
        for txt, bw, action, actif in (("+", 22, lambda: self._zoom(0.05), False),
                                       ("–", 22, lambda: self._zoom(-0.05), False)):
            fond = "#ff3b3b" if actif else ("#e0761a" if self.demo else "#232a33")
            coul = "#ffffff" if actif or not self.demo else "#111"
            self._bouton(x - bw, 4, x, 4 + bh, txt, action, fond, coul, 9 if len(txt) > 1 else 12)
            x -= bw + 4

    def _texte_tours(self):
        c = self.calc
        if c.get("genre") == "damier":
            return "damier", self.GRIS
        if c.get("tours_carburant") is None:
            return "--", self.GRIS
        coul = self.COULEURS[self.niveau]
        return fmt(c["tours_carburant"]), coul

    def _texte_temps(self):
        """(texte, couleur, petit texte) pour le temps restant en course."""
        c = self.calc
        if c.get("genre") == "damier":
            return "0:00", self.GRIS, "terminée"
        t = c.get("temps_course")
        if t is None:
            return "--", self.GRIS, ""
        t = int(round(t))
        h, reste = divmod(t, 3600)
        m, sec = divmod(reste, 60)
        texte = f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}"
        if c.get("temps_exact"):
            return texte, self.TEXTE, "chrono de course"
        return "~" + texte, self.TEXTE, "estimé"

    def _texte_temps_fuel(self):
        """(texte, couleur) : temps avant le reservoir vide = tours restants x temps moyen au tour."""
        t = self.calc.get("temps_fuel")
        if t is None or self.calc.get("genre") == "damier":
            return "--", self.GRIS
        h, reste = divmod(int(max(t, 0)), 3600)
        m, sec = divmod(reste, 60)
        return "~" + (f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}"), self._texte_tours()[1]

    def _texte_ajout(self):
        """(grand texte, couleur, petit texte)"""
        g, coul, petit = self._texte_ajout_base()
        if self.calc.get("remonte"):
            return g, coul, "minimum pour finir" if self._fenetre()[0] is True else "minimum de sécurité"
        if self.auto and self.fixe_l is not None and self.calc.get("a_base") is not None and self._seance_course():
            petit = f"votre quantité · calcul {self.calc['a_base']} L"
            coul = self.JAUNE
            if self.fixe_l == 0:
                g = "0 L"                  # 0 tape : case decochee, pas « carburant suffisant »
        elif self.auto and self.correction_l and self.calc.get("a_base") is not None:
            mot = "base" if self.calc.get("genre") == "essai" else "calcul"
            petit = f"{mot} {self.calc['a_base']} L · correction {self.correction_l:+d} L"
            coul = self.JAUNE
        return g, coul, petit

    def _texte_ajout_base(self):
        c = self.calc
        if c.get("genre") == "damier":
            return "Course terminée", self.GRIS, ""
        if c.get("genre") == "essai" and c.get("a_ajouter") is not None:
            if c["suffisant"]:
                return "0 L", self.GRIS, "case carburant décochée"
            return f"{c['a_ajouter']} L", self.CYAN, "votre choix"
        if c.get("conso") is None:
            return "mesure en cours", self.GRIS, "après 1 tour propre"
        if c.get("a_ajouter") is None:
            return "--", self.GRIS, "séance sans fin de course"
        if c["suffisant"]:
            return "Carburant suffisant", "#2ecc71", "aucun ajout"
        if c["deux_arrets"]:
            return f"Plein {c['a_ajouter']} L", self.JAUNE, "2 arrêts nécessaires"
        return f"{c['a_ajouter']} L", self.CYAN, ""

    def _texte_boite(self):
        """Etat de la boite noire : (texte, couleur)."""
        pitsv = self.src.get("PitSvFuel")
        coche = self._case_cochee()
        c = self.calc
        suffixe = " (simulé)" if self.demo else ""
        if pitsv is None:
            return "Boîte noire : --", self.GRIS
        if not coche:
            ok = c.get("suffisant")
            if ok:
                return "Boîte noire : case décochée · confirmé" + suffixe, "#2ecc71"
            if self.auto and self._envoi_permis() and c.get("a_ajouter") is not None:
                return "Boîte noire : case décochée · au prochain tour", self.GRIS
            return "Boîte noire : case décochée" + suffixe, self.JAUNE
        txt = f"Boîte noire : {pitsv:.0f} L"
        if c.get("a_ajouter") is not None and not c.get("suffisant") and abs(pitsv - c["a_ajouter"]) < 0.5:
            return txt + " · confirmé" + suffixe, "#2ecc71"
        if self.auto and self._envoi_permis() and c.get("a_ajouter") is not None:
            return txt + " · au prochain tour", self.GRIS
        return txt + suffixe, self.JAUNE

    def _avertissement(self):
        if self.src.get("dpFuelAutoFillEnabled"):
            return "AutoFuel iRacing actif : le désactiver"
        if self.changements_etrangers >= 2:
            return "Un autre outil modifie le carburant"
        if self._manque():
            return f"IL MANQUE {self._manque()} L POUR FINIR"
        if self.calc.get("type") and not self._seance_course():
            return self.ZERO_L if self._oubli_fuel() else "Essai : votre quantité"
        if self.calc.get("tour_de_plus") and self.calc.get("genre") == "temps":
            return "TOUR DE PLUS POSSIBLE"          # version 0.9.19, sans son
        return ""

    ZERO_L = "0 L : AJOUTER DU FUEL"

    def _oubli_fuel(self):
        """Version 0.9.29 : hors course, le fuel baisse et aucune quantite n'est demandee au puits."""
        if self.calc.get("genre") != "essai" or self.niveau < 1:
            return False
        if self.auto:
            return not self.calc.get("a_ajouter")
        return not self._case_cochee() or not self.src.get("PitSvFuel")

    def _coul_avert(self, av):
        return "#ff3b3b" if av.startswith("IL MANQUE") else self.GRIS if av.startswith("Essai") else "#ff8c1a"

    def _flash_pit(self):
        """Version 0.9.30 : vrai pendant 2 s, puis pause (15 s d'un flash a l'autre, config flash_pit_s)."""
        if not (self.alerte_pit and self.connecte):
            return False
        maint = time.time()
        try:
            pas = max(float(self.cfg["reglages"].get("flash_pit_s", 15)), 3.0)
        except (TypeError, ValueError):
            pas = 15.0
        if maint - self._t_flash >= pas or maint < self._t_flash:
            self._t_flash = maint
        return maint - self._t_flash < 2.0

    def _plein_ecran_pit(self):
        """Dernier tour sans assez de carburant : tout le carre devient rouge opaque avec PIT en blanc.
        Version 0.9.30 : 2 s rouge PIT toutes les 15 s, jusqu'a l'arret au puits.
        Version 0.9.8 : incident devant -> jaune opaque clignotant (prioritaire, c'est la securite)."""
        al = self.incident.alerte if self.connecte else None
        if al:
            jaune = int(time.time() * 3) % 2 == 0      # 3 changements par seconde
            alpha = 1.0 if jaune else self.alpha
            if getattr(self, "_alpha_actuel", None) != alpha:
                self._alpha_actuel = alpha
                try:
                    self.root.attributes("-alpha", alpha)
                except tk.TclError:
                    pass
            if not jaune:
                return False
            self._dessiner_incident(al)
            return True
        # version 0.9.20 : le signal GO / RISQUE / ATTENTION est dans la fenetre Pit Exit
        rouge = self._flash_pit()
        alpha = 1.0 if rouge else self.alpha
        if getattr(self, "_alpha_actuel", None) != alpha:
            self._alpha_actuel = alpha
            try:
                self.root.attributes("-alpha", alpha)
            except tk.TclError:
                pass
        if not rouge:
            return False
        c = self.canvas
        c.create_rectangle(0, 0, self.W, self.H, fill="#e00000", outline="")
        c.create_text(self.W / 2, self.H / 2, text="PIT", fill="#ffffff",
                      font=(POLICE, -int(min(self.HR * 0.55, self.WR * 0.42)), "bold"))
        if self._oubli_fuel():
            bas = self.mode == "banderole"           # bande basse : le texte va a gauche de PIT
            c.create_text(self.W * (0.2 if bas else 0.5), self.H * (0.5 if bas else 0.88), text=self.ZERO_L, fill="#ffffff",
                          font=(POLICE, -int(min(self.HR * 0.12, self.WR * 0.065)), "bold"))
        return True

    def _dessiner_incident(self, al):
        c = self.canvas
        c.create_rectangle(0, 0, self.W, self.H, fill="#ffd200", outline="")
        num = self.src.numeros().get(al["idx"], "?")
        sec = f"{al['secondes']:.0f} s".replace(".", ",")
        if self.mode == "banderole":
            taille = -int(self.HR * 0.42)
            c.create_text(self.W / 2, self.H * 0.42, text="INCIDENT DEVANT", fill="#000000",
                          font=(POLICE, taille, "bold"))
            c.create_text(self.W / 2, self.H * 0.82, text=f"#{num} · {sec}", fill="#000000",
                          font=(POLICE, -int(self.HR * 0.2), "bold"))
        else:
            c.create_text(self.W / 2, self.H * 0.38, text="INCIDENT", fill="#000000",
                          font=(POLICE, -int(min(self.HR * 0.2, self.WR * 0.17)), "bold"))
            c.create_text(self.W / 2, self.H * 0.58, text="DEVANT", fill="#000000",
                          font=(POLICE, -int(min(self.HR * 0.14, self.WR * 0.13)), "bold"))
            c.create_text(self.W / 2, self.H * 0.78, text=f"#{num} · {sec}", fill="#000000",
                          font=(POLICE, -int(min(self.HR * 0.09, self.WR * 0.09)), "bold"))

    # meme ecriture que le carre PIT du carburant : mot blanc en gras, centre, sur fond opaque
    SIGNAL_DEPART = {"vert": ("GO", "#1f9d55"),
                     "orange": ("RISQUE", "#ff8c1a"),
                     "rouge": ("ATTENTION", "#e00000")}

    def _signal_depart_visible(self):
        """Service fini au stand : le carre clignote opaque dans la couleur de la sortie,
        1 s sur 2 comme le carre PIT, jusqu'a la ligne de sortie des puits."""
        if not (self.signal_depart and self.connecte and self.sortie):
            return False
        if self.sortie.resultat.get("etat") not in self.SIGNAL_DEPART:
            return False
        return int(time.time()) % 2 == 0

    def _dessiner_depart(self):
        texte, fond = self.SIGNAL_DEPART[self.sortie.resultat["etat"]]
        c = self.canvas
        c.create_rectangle(0, 0, self.W, self.H, fill=fond, outline="")
        # meme taille que PIT pour 3 lettres, reduite pour les mots plus longs
        taille = int(min(self.HR * 0.55, self.WR * 0.42 * 3 / max(len(texte), 3)))
        c.create_text(self.W / 2, self.H / 2, text=texte, fill="#ffffff", font=(POLICE, -taille, "bold"))

    def _manque(self):
        """Version 0.9.28 : litres qui manquent pour finir (sans la marge) apres un arret qui devait suffire."""
        c = self.calc
        if not self._manque_suivi or not self._seance_course() or c.get("genre") == "damier":
            return 0
        if c.get("fuel") is None or not c.get("conso") or c.get("distance") is None:
            return 0
        return max(int(math.ceil(c["distance"] * c["conso"] - c["fuel"] - 0.05)), 0)

    def _suivre_fenetre(self):
        ouv = self._fenetre()[0] is True
        if ouv and not self._fen_ouverte:
            self._t_ouverte = time.time()
            self._diag(f"PIT OPEN : un arret suffit pour finir (a mettre {self.calc.get('a_ajouter')} L)")
        self._fen_ouverte = ouv

    def _etat_puits(self):
        """Version 0.9.28 : bandeau PIT OPEN. Retour (grand texte, petit texte, fond, couleur du texte)."""
        c = self.calc
        GRIS_F, VERT, ORANGE = "#232a33", "#1f9d55", "#ff8c1a"
        if not self._seance_course() and self.alerte_pit:
            return "PIT", "dernier tour de fuel", ORANGE, "#111111"      # version 0.9.30
        if not self._seance_course() or c.get("genre") == "damier":
            return "", "", GRIS_F, self.GRIS
        if self.src.get("PitsOpen") is False:
            return "PIT CLOSED", "puits fermés par la course", "#7a1f1f", "#ffffff"
        if c.get("suffisant"):
            return "", "aucun arrêt nécessaire", GRIS_F, "#c4ccd4"
        ouv, avant = self._fenetre()
        if ouv is True:
            blanc = time.time() - self._t_ouverte < 2      # version 0.9.31 : une seule fois, 2 s, a l'ouverture
            return ("PIT OPEN", f"{c.get('a_ajouter')} L pour finir",
                    "#ffffff" if blanc else VERT, VERT if blanc else "#ffffff")
        if ouv is False:
            if self.niveau >= 2:
                return "PIT", "un autre arrêt sera nécessaire", ORANGE, "#111111"
            n = max(int(math.ceil(avant - 1e-6)), 1)        # nombre d'entrees des puits a laisser passer
            return "TROP TÔT", ("PIT OPEN au prochain tour" if n == 1 else f"PIT OPEN dans {n} tours"), GRIS_F, self.TEXTE
        return "", "mesure en cours", GRIS_F, self.GRIS

    def _bandeau_puits(self, x1, y1, x2, y2, tg, tp):
        """Le bandeau, sur toute la largeur : lisible au premier coup d'oeil."""
        c, s = self.canvas, self.echelle
        grand, petit, fond, coul = self._etat_puits()
        if not (grand or petit):
            return
        c.create_rectangle(x1 * s, y1 * s, x2 * s, y2 * s, fill=fond, outline="")
        f = lambda t: (POLICE, int(t * s), "bold")
        ym = (y1 + y2) / 2 * s
        if grand:
            c.create_text((x1 + 8) * s, ym, anchor="w", text=grand, fill=coul, font=f(tg))
            c.create_text((x2 - 8) * s, ym, anchor="e", text=petit, fill=coul, font=f(tp))
        else:
            c.create_text((x1 + x2) / 2 * s, ym, text=petit, fill=coul, font=f(tp))

    def _fenetre(self):
        """Fenetre d'arret : un seul arret fait maintenant suffit-il pour finir ?
        Retour (True, 0) ouverte ; (False, tours avant l'ouverture) ; (None, None) inconnu ou pas d'arret.
        Carburant necessaire depuis l'arret jusqu'a l'arrivee (marge comprise) <= reservoir plein."""
        c = self.calc
        if c.get("suffisant") or c.get("genre") == "damier":
            return None, None
        besoin, conso = c.get("besoin"), c.get("conso_plan") or c.get("conso")
        if besoin is None or not conso:
            return None, None
        cap = self.src.capacite()
        if not cap:
            return True, 0.0
        E = self.sortie.m.get("entree") if self.sortie else None
        d_entree = ((E - (c.get("pct") or 0.0)) % 1.0) if E is not None else 0.0
        a_l_arret = besoin - d_entree * conso
        # version 0.9.28 : une fois ouverte, elle ne se referme pas pour quelques decilitres
        # (au plus la moitie de la marge, donc il reste toujours assez pour finir)
        jeu = min(0.5, self.marge * 0.5) * conso if self._fen_ouverte else 0.0
        if a_l_arret <= cap + jeu:
            return True, 0.0
        return False, (a_l_arret - cap) / conso

    def _couleur_contour(self):
        """En course, tant qu'un ravitaillement est encore necessaire : contour vert si la sortie
        des puits serait libre maintenant, orange sinon. Jamais rouge (trop distrayant) :
        le rouge de la sortie (dans le trafic) s'affiche aussi en orange."""
        sp = self.cfg["sortie_puits"]
        if not (sp.get("actif", True) and sp.get("contour_course", True)):
            return None
        if not (self.connecte and self.sortie) or self.signal_depart or self.alerte_pit:
            return None
        if self.src.get("OnPitRoad") or self.calc.get("suffisant") or self.calc.get("genre") == "damier":
            return None
        if not self.calc.get("a_ajouter"):
            return None
        if self._fenetre()[0] is not True:     # trop tot : un arret maintenant ne suffirait pas
            return None
        etat = self.sortie.resultat.get("etat")
        if etat == "vert":
            return "#2ecc71"
        if etat in ("orange", "rouge"):
            return "#ff8c1a"
        return None

    def _dessiner(self):
        self._dessiner_contenu()
        c = self.canvas
        if getattr(self, "fx", 1.0) != 1.0 or getattr(self, "fy", 1.0) != 1.0:
            c.scale("all", 0, 0, self.fx, self.fy)   # les positions s'ecartent, le texte garde sa taille
        # coin a tirer : trois petits traits en bas a droite
        x, y = self.WR - 3, self.HR - 3
        for k in (5, 10, 15):
            c.create_line(x - k, y, x, y - k, fill="#6b7682", width=1)

    def _dessiner_contenu(self):
        c, s = self.canvas, self.echelle
        c.delete("all")
        self.boutons = []
        compact = self.mode == "compact"
        if self._plein_ecran_pit():
            return
        # cadre rouge fixe quand le carburant est bas (version 0.9.31 : il ne clignote plus)
        if self.niveau >= 2:
            c.create_rectangle(1, 1, self.W - 2, self.H - 2, outline="#ff3b3b", width=max(2, int(4 * s)))
        # version 0.9.20 : le contour vert / orange (bon moment pour passer au puits ?) est dans Pit Exit
        self._entete(compact)
        if not self.connecte or not self.modele:
            c.create_text(self.W / 2, self.H / 2, text="En attente d'iRacing...",
                          fill=self.GRIS, font=(POLICE, int(12 * s), "bold"))
            c.create_text(self.W / 2, self.H / 2 + 22 * s, text=f"Fuel {VERSION}",      # version 0.9.31
                          fill=self.GRIS, font=(POLICE, int(9 * s)))
            return
        if not self.src.get("IsOnTrack") and not self.demo:
            c.create_text(self.W / 2, self.H / 2, text="Montez dans la voiture",
                          fill=self.GRIS, font=(POLICE, int(12 * s), "bold"))
            return
        if compact:
            self._dessiner_compact()
        elif self.mode == "banderole":
            self._dessiner_banderole()
        else:
            self._dessiner_detaille()

    def _barre_niveau(self, x1, y1, x2, y2):
        """Barre horizontale : carburant a bord par rapport au reservoir.
        Le trait blanc marque le carburant necessaire pour finir (marge comprise)."""
        c, s = self.canvas, self.echelle
        d = self.calc
        cap = self.src.capacite() or 0
        fuel = d.get("fuel")
        x1, y1, x2, y2 = x1 * s, y1 * s, x2 * s, y2 * s
        c.create_rectangle(x1, y1, x2, y2, fill="#232a33", outline="#3a4350")
        if not cap or fuel is None:
            return
        larg = x2 - x1
        for q in (0.25, 0.5, 0.75):                      # graduations a 1/4, 1/2, 3/4
            xq = x1 + larg * q
            c.create_line(xq, y1, xq, y2, fill="#3a4350")
        frac = min(max(fuel / cap, 0.0), 1.0)
        if d.get("conso") is None:
            coul = self.CYAN                              # pas encore de mesure
        else:
            coul = self.COULEURS[self.niveau]
        if frac > 0:
            c.create_rectangle(x1 + 1, y1 + 1, x1 + max(larg * frac, 2), y2, fill=coul, outline="")
        besoin = d.get("besoin")
        if besoin is not None and d.get("genre") != "damier" and 0 < besoin <= cap:
            xb = x1 + larg * besoin / cap
            c.create_line(xb, y1 - 3 * s, xb, y2 + 3 * s, fill="#ffffff", width=max(2, int(2 * s)))

    def _decaler(self, depuis, dy):
        """Descend de dy tout ce qui a ete dessine apres l'objet 'depuis' (boutons compris)."""
        s = self.echelle
        for i in self.canvas.find_all():
            if i > depuis:
                self.canvas.move(i, 0, dy * s)
        self.boutons = [(a, b + dy * s, c2, d + dy * s, f) if k >= self._nb_boutons else (a, b, c2, d, f)
                        for k, (a, b, c2, d, f) in enumerate(self.boutons)]

    def _bandeau_rentrer(self, y1, y2):
        c, s = self.canvas, self.echelle
        fond, coul = "#e00000", "#ffffff"          # version 0.9.30 : fixe entre deux flashs
        c.create_rectangle(8 * s, y1 * s, self.W - 8 * s, y2 * s, fill=fond, outline="")
        c.create_text(self.W / 2, (y1 + y2) / 2 * s, text="PIT-PIT-PIT-PIT-PIT", fill=coul,
                      font=(POLICE, int(13 * s), "bold"))

    def _dessiner_detaille(self):
        c, s = self.canvas, self.echelle
        f = lambda t, gras=True: (POLICE, int(t * s), "bold" if gras else "normal")
        W = self.W / s
        d = self.calc
        # ligne 1 : a bord / tours restants
        c.create_text(14 * s, 44 * s, anchor="w", text="À BORD", fill=self.GRIS, font=f(9))
        c.create_text(14 * s, 72 * s, anchor="w", text=f"{fmt(d.get('fuel'))} L", fill=self.TEXTE, font=f(22))
        c.create_text(138 * s, 44 * s, anchor="w", text="TOURS RESTANTS", fill=self.GRIS, font=f(9))
        t, coul = self._texte_tours()
        c.create_text(138 * s, 72 * s, anchor="w", text=t, fill=coul, font=f(22))
        if d.get("suffisant") and d.get("genre") not in ("damier", "essai"):
            c.create_text(138 * s, 94 * s, anchor="w", text="jusqu'à l'arrivée", fill="#2ecc71", font=f(8, False))
        c.create_text(256 * s, 44 * s, anchor="w", text="TEMPS RESTANT", fill=self.GRIS, font=f(9))
        t, coul, petit = self._texte_temps()
        tf, coulf = self._texte_temps_fuel()
        for y, nom, v, cl in ((65, "COURSE", t, coul), (89, "FUEL", tf, coulf)):
            c.create_text(256 * s, y * s, anchor="w", text=nom, fill=self.GRIS, font=f(8))
            c.create_text((W - 14) * s, y * s, anchor="e", text=v, fill=cl, font=f(13 if len(v) > 6 else 16))
        self._barre_niveau(14, 106, W - 14, 118)
        marque = c.create_line(0, 0, 0, 0)
        self._nb_boutons = len(self.boutons)
        c.create_line(10 * s, 104 * s, self.W - 10 * s, 104 * s, fill=self.TRAIT)
        # ligne 2 : consommation et course
        lignes = [("Conso dernier tour", f"{fmt(self.modele.derniere_conso, 2)} L"),
                  (f"Conso {self.modele.source_conso()}" if d.get("conso") else "Conso moyenne",
                   f"{fmt(d.get('conso'), 2)} L" if d.get("conso") else "mesure en cours")]
        genre = {"tours": "aux tours", "temps": "au temps", "essai": "essai", "damier": "terminée"}.get(d.get("genre"), "")
        dist = d.get("distance")
        lignes.append(("Course", f"{fmt(dist)} tours · {genre}" if dist is not None else "--"))
        for k, (a, b) in enumerate(lignes):
            y = 120 + k * 19
            c.create_text(14 * s, y * s, anchor="w", text=a, fill=self.GRIS, font=f(10, False))
            c.create_text((W - 14) * s, y * s, anchor="e", text=b, fill=self.TEXTE, font=f(11))
        c.create_line(10 * s, 176 * s, self.W - 10 * s, 176 * s, fill=self.TRAIT)
        # ligne 3 : a ajouter + boite noire
        c.create_text(14 * s, 198 * s, anchor="w", text="À AJOUTER", fill=self.GRIS, font=f(9))
        self._boutons_correction(96, 188, 208)
        grand, coul, petit = self._texte_ajout()
        gros = 26 if grand.endswith(" L") and not grand.startswith("Plein") else 15
        c.create_text((W - 14) * s, 200 * s, anchor="e", text=grand, fill=coul, font=f(gros))
        if petit:
            c.create_text(14 * s, 214 * s, anchor="w", text=petit, fill=self.GRIS, font=f(8, False))
        txt, coul = self._texte_boite()
        c.create_text(14 * s, 232 * s, anchor="w", text=txt, fill=coul, font=f(10))
        if self.alerte_pit:
            self._bandeau_rentrer(242, 262)
        else:
            msg, fin = self.message
            av = self._avertissement()
            if time.time() < fin and not self._manque():      # le manque de carburant passe avant tout
                c.create_text(14 * s, 252 * s, anchor="w", text=msg, fill=self.CYAN, font=f(9))
            elif av:
                c.create_text(14 * s, 252 * s, anchor="w", text=av,
                              fill=self._coul_avert(av), font=f(9))
        c.create_line(10 * s, 268 * s, self.W - 10 * s, 268 * s, fill=self.TRAIT)
        # ligne 4 : reglages et AUTO
        y1, y2 = 278, 302
        c.create_text(14 * s, 290 * s, anchor="w", text="Marge", fill=self.GRIS, font=f(9))
        self._bouton(56, y1, 74, y2, "▼", lambda: self._regler_marge(-0.1))
        self._bouton(76, y1, 112, y2, fmt(self.marge), self._saisir_marge, fond="#0d1014", taille=11)
        self._bouton(114, y1, 132, y2, "▲", lambda: self._regler_marge(0.1))
        c.create_text(150 * s, 290 * s, anchor="w", text="Alerte", fill=self.GRIS, font=f(9))
        self._bouton(192, y1, 210, y2, "▼", lambda: self._regler_seuil(-1))
        self._bouton(212, y1, 240, y2, str(self.seuil), self._saisir_seuil, fond="#0d1014", taille=11)
        self._bouton(242, y1, 260, y2, "▲", lambda: self._regler_seuil(1))
        self._bouton(W - 92, y1, W - 12, y2, "AUTO" if self.auto else "MANUEL", self._basculer_auto,
                     fond="#1f7a46" if self.auto else self.JAUNE,
                     coul="#ffffff" if self.auto else "#111111", taille=10)
        # ligne 5 : bandeau PIT OPEN (version 0.9.28)
        c.create_line(10 * s, 310 * s, self.W - 10 * s, 310 * s, fill=self.TRAIT)
        self._bandeau_puits(10, 314, W - 10, 340, 14, 11)
        c.create_text(14 * s, 348 * s, anchor="w",
                      text=f"Marge en tours · alerte en tours · {self.voiture} · {self.piste}"[:62],
                      fill="#5c6670", font=f(8, False))
        self._decaler(marque, 20)

    def _lignes_rivaux(self, y, f, x1=14, x2=None, pas=18, tl=9, tt=8):
        """Deux lignes : competiteur juste devant et juste derriere au classement de la classe,
        et ou il serait a votre sortie des puits si vous rentriez maintenant."""
        c, s = self.canvas, self.echelle
        W = self.W / s
        x2 = x2 if x2 is not None else W - 14
        r = self.sortie.resultat if self.sortie else {}
        rivaux = {x["cote"]: x for x in r.get("rivaux") or []}
        if r.get("etat") not in ("vert", "orange", "rouge"):
            c.create_text(x1 * s, (y + 8) * s, anchor="w", text="Compétiteurs : en attente de la sortie des puits",
                          fill=self.GRIS, font=f(tt, False))
            return
        if not rivaux:
            c.create_text(x1 * s, (y + 8) * s, anchor="w", text="Compétiteurs : classement pas encore connu",
                          fill=self.GRIS, font=f(tt, False))
            return
        for k, (cote, fleche) in enumerate((("devant", "▲"), ("derriere", "▼"))):
            yy = (y + k * pas) * s
            x = rivaux.get(cote)
            if not x:
                txt = "vous êtes en tête de votre classe" if cote == "devant" else "personne derrière vous"
                c.create_text(x1 * s, yy, anchor="w", text=f"{fleche} {txt}", fill=self.GRIS, font=f(tt, False))
                continue
            c.create_text(x1 * s, yy, anchor="w", text=f"{fleche} P{x['position']} #{x['num']}",
                          fill=self.TEXTE, font=f(tl))
            if x["aux_puits"]:
                txt, coul = "dans la voie des puits", self.GRIS
            else:
                e = x["ecart"]
                txt = f"{'devant' if e >= 0 else 'derrière'} de {abs(e):.0f} s à votre sortie"
                coul = self.TEXTE
                if cote == "devant" and e < 0:
                    coul = "#2ecc71"      # vous ressortiriez devant lui
                elif cote == "derriere" and e > 0:
                    coul = "#ff8c1a"      # il passerait devant pendant votre arret
            if x.get("arrets"):
                txt += " · déjà arrêté"
            c.create_text(x2 * s, yy, anchor="e", text=txt, fill=coul, font=f(tt, False))

    def _dessiner_banderole(self):
        """Banderole pour le haut d'un ecran : tout le carburant, la sortie des puits
        et les competiteurs sur une seule bande horizontale."""
        c, s = self.canvas, self.echelle
        f = lambda t, gras=True: (POLICE, int(t * s), "bold" if gras else "normal")
        d = self.calc
        sep = lambda x: c.create_line(x * s, 36 * s, x * s, 118 * s, fill=self.TRAIT)
        if self.connecte:
            c.create_text(290 * s, 15 * s, anchor="w", text=f"{self.voiture} · {self.piste}"[:70],
                          fill="#5c6670" if not self.demo else "#111", font=f(8, False))
        # 1) carburant a bord, tours et temps restants, barre
        c.create_text(14 * s, 44 * s, anchor="w", text="À BORD", fill=self.GRIS, font=f(9))
        c.create_text(14 * s, 74 * s, anchor="w", text=f"{fmt(d.get('fuel'))} L", fill=self.TEXTE, font=f(24))
        c.create_text(150 * s, 44 * s, anchor="w", text="TOURS RESTANTS", fill=self.GRIS, font=f(9))
        tx, coul = self._texte_tours()
        c.create_text(150 * s, 74 * s, anchor="w", text=tx, fill=coul, font=f(24))
        c.create_text(290 * s, 44 * s, anchor="w", text="TEMPS RESTANT", fill=self.GRIS, font=f(9))
        tx, coul, petit = self._texte_temps()
        tf, coulf = self._texte_temps_fuel()
        for y, nom, v, cl in ((64, "COURSE", tx, coul), (88, "FUEL", tf, coulf)):
            c.create_text(290 * s, y * s, anchor="w", text=nom, fill=self.GRIS, font=f(8))
            c.create_text(408 * s, y * s, anchor="e", text=v, fill=cl, font=f(14 if len(v) > 6 else 17))
        self._barre_niveau(14, 104, 416, 114)
        sep(430)
        # 2) a ajouter et boite noire
        c.create_text(444 * s, 44 * s, anchor="w", text="À AJOUTER", fill=self.GRIS, font=f(9))
        self._boutons_correction(530, 34, 54)
        grand, coul, petit = self._texte_ajout()
        gros = 24 if grand.endswith(" L") and not grand.startswith("Plein") else 12
        c.create_text(606 * s, 70 * s, anchor="e", text=grand, fill=coul, font=f(gros))
        if self.alerte_pit:
            fond, cl = "#e00000", "#ffffff"
            c.create_rectangle(440 * s, 88 * s, 612 * s, 114 * s, fill=fond, outline="")
            c.create_text(526 * s, 101 * s, text="PIT-PIT-PIT-PIT-PIT", fill=cl, font=f(11))
        else:
            tx, coul = self._texte_boite()
            tx = tx.replace("Boîte noire : ", "Boîte : ").replace("mise à jour au prochain tour", "au prochain tour").replace(" (simulé)", "")
            tx = tx.replace("au prochain tour", "prochain tour")
            c.create_text(444 * s, 94 * s, anchor="w", text=tx[:30], fill=coul, font=f(8))
            av = self._avertissement()
            msg, fin = self.message
            if time.time() < fin and not self._manque():
                av = msg
            if av:
                av = av.replace(" (simulé)", "")          # version 0.9.20 : texte entier dans la case
                c.create_text(444 * s, 110 * s, anchor="w", text=av[:30],
                              fill=self._coul_avert(av), font=f(8))
        sep(620)
        # 3) reglages et AUTO
        for k, (nom, val, moins, plus, saisir) in enumerate((
                ("Marge", fmt(self.marge), lambda: self._regler_marge(-0.1), lambda: self._regler_marge(0.1),
                 self._saisir_marge),
                ("Alerte", str(self.seuil), lambda: self._regler_seuil(-1), lambda: self._regler_seuil(1),
                 self._saisir_seuil))):
            y1 = 38 + k * 26
            c.create_text(634 * s, (y1 + 11) * s, anchor="w", text=nom, fill=self.GRIS, font=f(9))
            self._bouton(680, y1, 698, y1 + 22, "▼", moins)
            self._bouton(700, y1, 734, y1 + 22, val, saisir, fond="#0d1014", taille=11)
            self._bouton(736, y1, 754, y1 + 22, "▲", plus)
        self._bouton(634, 92, 754, 114, "AUTO" if self.auto else "MANUEL", self._basculer_auto,
                     fond="#1f7a46" if self.auto else self.JAUNE,
                     coul="#ffffff" if self.auto else "#111111", taille=10)
        sep(768)
        # 4) bandeau PIT OPEN (version 0.9.28)
        grand, petit, fond, coul = self._etat_puits()
        if grand or petit:
            c.create_rectangle(778 * s, 38 * s, 1040 * s, 114 * s, fill=fond, outline="")
            if grand:
                c.create_text(909 * s, 63 * s, text=grand, fill=coul,
                              font=f(19 if len(traduire(grand, self.langue)) > 10 else 24))
            c.create_text(909 * s, (96 if grand else 76) * s, text=petit, fill=coul, font=f(11))

    def _dessiner_compact(self):
        c, s = self.canvas, self.echelle
        f = lambda t, gras=True: (POLICE, int(t * s), "bold" if gras else "normal")
        W = self.W / s
        d = self.calc
        c.create_text(12 * s, 38 * s, anchor="w", text="À BORD", fill=self.GRIS, font=f(8))
        c.create_text(12 * s, 60 * s, anchor="w", text=f"{fmt(d.get('fuel'))} L", fill=self.TEXTE, font=f(16))
        c.create_text(96 * s, 38 * s, anchor="w", text="TOURS", fill=self.GRIS, font=f(8))
        t, coul = self._texte_tours()
        c.create_text(96 * s, 60 * s, anchor="w", text=t, fill=coul, font=f(16))
        c.create_text(158 * s, 38 * s, anchor="w", text="TEMPS", fill=self.GRIS, font=f(8))
        t, coul, _ = self._texte_temps()
        tf, coulf = self._texte_temps_fuel()
        for y, nom, v, cl in ((51, "COURSE", t, coul), (64, "FUEL", tf, coulf)):
            c.create_text(158 * s, y * s, anchor="w", text=nom, fill=self.GRIS, font=f(6))
            c.create_text((W - 8) * s, y * s, anchor="e", text=v, fill=cl, font=f(8 if len(v) > 6 else 10))
        self._barre_niveau(12, 76, W - 12, 86)
        marque = c.create_line(0, 0, 0, 0)
        self._nb_boutons = len(self.boutons)
        c.create_line(8 * s, 80 * s, self.W - 8 * s, 80 * s, fill=self.TRAIT)
        c.create_text(12 * s, 96 * s, anchor="w", text="À AJOUTER", fill=self.GRIS, font=f(8))
        self._boutons_correction(80, 87, 105)
        grand, coul, petit = self._texte_ajout()
        gros = 24 if grand.endswith(" L") and not grand.startswith("Plein") else 13
        c.create_text((W - 12) * s, 124 * s, anchor="e", text=grand, fill=coul, font=f(gros))
        if self.alerte_pit:
            self._bandeau_rentrer(146, 166)
        else:
            txt, coul = self._texte_boite()
            txt = txt.replace("Boîte noire : ", "Boîte : ").replace("mise à jour au prochain tour", "au prochain tour")
            c.create_text(12 * s, 156 * s, anchor="w", text=txt.replace(" (simulé)", ""),
                          fill=coul, font=f(8))
        self._bouton(W - 82, 178, W - 10, 202, "AUTO" if self.auto else "MANUEL", self._basculer_auto,
                     fond="#1f7a46" if self.auto else self.JAUNE,
                     coul="#ffffff" if self.auto else "#111111", taille=10)
        av = self._avertissement()
        msg, fin = self.message
        if time.time() < fin and not self._manque():
            av = msg
        if av:
            av = av.replace(" (simulé)", "")          # version 0.9.20 : texte entier
            c.create_text(12 * s, 190 * s, anchor="w", text=av[:26], fill=self._coul_avert(av), font=f(7))
        self._bandeau_puits(6, 208, W - 6, 232, 10, 8)
        self._decaler(marque, 14)


# ======================================================= fenetre Pit Exit (version 0.9.20)
class FenetreTrafic:
    """Deuxieme fenetre, separee du calculateur : sortie des puits et trafic.
    Bande libre / dans le trafic, signal GO / RISQUE / ATTENTION en plein carre au stand,
    contour vert ou orange en course, competiteurs devant et derriere, case Arret.
    Elle a sa propre position, sa taille [-] [+], son menu et ses 3 affichages
    (config.json : section affichage_trafic). Les donnees viennent du calculateur (meme programme) :
    tout ce qui n'est pas propre a cette fenetre est lu dans l'overlay carburant."""
    TAILLES = {"detaille": (380, 188), "compact": (250, 136), "banderole": (800, 124)}
    NOM_LONG, NOM_COMPACT, DEMO_COMPACT = "PapaBinZ Pit Exit", "Pit Exit", "Pit Exit pour iRacing"   # 0.9.21 : la barre orange indique la démo

    # methodes de fenetre et de dessin reprises du calculateur (elles dessinent dans CETTE fenetre)
    _largeur = Overlay._largeur
    _hauteur_fy = Overlay._hauteur_fy
    _redimensionner = Overlay._redimensionner
    _regler_hauteur = Overlay._regler_hauteur
    _regler_largeur = Overlay._regler_largeur
    _hauteur = Overlay._hauteur
    _plus_large = Overlay._plus_large
    _basculer_mode = Overlay._basculer_mode
    _choisir_mode = Overlay._choisir_mode
    _opacite = Overlay._opacite
    _sur_coin = Overlay._sur_coin
    _debut_glisser = Overlay._debut_glisser
    _glisser = Overlay._glisser
    _relacher = Overlay._relacher
    _basculer_verrou = Overlay._basculer_verrou
    _garder_position = Overlay._garder_position
    _curseur = Overlay._curseur
    _molette = Overlay._molette
    _zoom = Overlay._zoom
    _taille = Overlay._taille
    _menu = Overlay._menu
    _message = Overlay._message
    _rrect = Overlay._rrect
    _bouton = Overlay._bouton
    _entete = Overlay._entete
    _dessiner = Overlay._dessiner
    _dessiner_case_arret = Overlay._dessiner_case_arret
    _lignes_rivaux = Overlay._lignes_rivaux
    _dessiner_depart = Overlay._dessiner_depart

    def __init__(self, app):
        self.app = app
        self.TAILLES = dict(FenetreTrafic.TAILLES)     # version 0.9.25 : plus haute quand la fleche ECO est montree
        self.eco_montree = False
        a = app.cfg["affichage_trafic"]
        self.echelle = float(a.get("echelle", 1.0))
        self.mode = a.get("mode", "detaille") if a.get("mode") in self.TAILLES else "detaille"
        self.alpha = a.get("opacite", 0.9)
        self.voulue = bool(a.get("visible", True))
        self.montree = True
        self.message = ("", 0.0)
        self.boutons = []
        self.fx = self.fy = 1.0
        self._nb_boutons = 0
        self._dx = self._dy = 0
        self._sur_bouton = False
        self._coin = None
        self._curseur_actuel = None
        self._alpha_actuel = None
        self.root = tk.Toplevel(app.root)
        self.root.title("PapaBinZ Pit Exit")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        try:
            self.root.attributes("-alpha", self.alpha)
        except tk.TclError:
            pass
        self.root.geometry(f"+{a.get('x', 620)}+{a.get('y', 200)}")
        self.canvas = tk.Canvas(self.root, bg=app.FOND, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        dessiner_texte = self.canvas.create_text

        def create_text_traduit(*args, **kw):
            if "text" in kw:
                kw["text"] = traduire(kw["text"], app.langue)
            return dessiner_texte(*args, **kw)
        self.canvas.create_text = create_text_traduit
        self.canvas.bind("<ButtonPress-1>", self._debut_glisser)
        self.canvas.bind("<B1-Motion>", self._glisser)
        self.canvas.bind("<ButtonRelease-1>", self._relacher)
        self.canvas.bind("<Motion>", self._curseur)
        self.canvas.bind("<Button-3>", self._menu)
        self.canvas.bind("<MouseWheel>", self._molette)
        self.canvas.bind("<Button-4>", lambda e: self._zoom(0.1))
        self.canvas.bind("<Button-5>", lambda e: self._zoom(-0.1))
        m = self.menu = tk.Menu(self.root, tearoff=0)
        affichage = tk.Menu(m, tearoff=0)
        for nom, v in (("Détaillé", "detaille"), ("Compact", "compact"),
                       ("Banderole (haut de l'écran)", "banderole")):
            affichage.add_command(label=nom, command=lambda v=v: self._choisir_mode(v))
        m.add_cascade(label="Affichage", menu=affichage)
        taille = tk.Menu(m, tearoff=0)
        for nom, v in (("Très petit (50 %)", 0.5), ("Petit (70 %)", 0.7), ("Moyen (85 %)", 0.85),
                       ("Normal (100 %)", 1.0), ("Grand (120 %)", 1.2), ("Très grand (150 %)", 1.5)):
            taille.add_command(label=nom, command=lambda v=v: self._taille(v))
        m.add_cascade(label="Taille", menu=taille)
        m.add_command(label="Plus haut", command=lambda: self._hauteur(0.05))
        m.add_command(label="Moins haut", command=lambda: self._hauteur(-0.05))
        m.add_command(label="Plus large", command=lambda: self._plus_large(0.05))
        m.add_command(label="Moins large", command=lambda: self._plus_large(-0.05))
        m.add_command(label="Plus transparent", command=lambda: self._opacite(-0.08))
        m.add_command(label="Moins transparent", command=lambda: self._opacite(0.08))
        m.add_separator()
        m.add_command(label="Effacer l'arrêt mesuré (voiture + piste)...", command=app._effacer_arret)
        regle = tk.Menu(m, tearoff=0)
        for nom, v in (("Repérer seul (conseillé)", "auto"),
                       ("Pneus après le plein (règles iRacing par défaut)", "apres"),
                       ("Pneus et plein en même temps (IMSA, NEC, DTM)", "ensemble")):
            regle.add_command(label=nom, command=lambda v=v: self._commande(app._regle_pneus, v))
        m.add_cascade(label="Pneus au prochain arrêt", menu=regle)
        m.add_command(label="Sortie des puits : votre classe / toutes les classes",
                      command=lambda: self._commande(app._basculer_classe))
        m.add_separator()
        app._menu_eco(m, commande=self._commande)
        m.add_separator()
        m.add_checkbutton(label="Position verrouillée (les fenêtres restent à leur place)",
                          variable=app.var_verrou, command=self._basculer_verrou)
        m.add_command(label="Cacher cette fenêtre (menu du Fuel pour la remontrer)",
                      command=self.basculer_visible)
        m.add_command(label=NOTICE, state="disabled")       # version 0.9.21
        m.add_command(label="Quitter (les deux fenêtres)", command=app.quitter)
        self._redimensionner()
        if not self.voulue:
            self.root.withdraw()
            self.montree = False

    def __getattr__(self, nom):
        # tout le reste (calcul, sortie des puits, couleurs, langue...) vient du calculateur
        if nom == "app":
            raise AttributeError(nom)
        return getattr(self.app, nom)

    def _aff(self):
        return self.app.cfg["affichage_trafic"]

    def _commande(self, fonction, *args):
        """Commande du menu qui appartient au calculateur : le message s'affiche ici."""
        fonction(*args)
        self.message = self.app.message

    def _sauver(self):
        a = self._aff()
        if self.montree and not self._verrouillee():
            a["x"], a["y"] = self.root.winfo_x(), self.root.winfo_y()
        a["echelle"], a["mode"], a["opacite"] = round(self.echelle, 2), self.mode, self.alpha
        a["visible"] = self.voulue
        sauver_json(F_CONFIG, self.app.cfg)

    # ---------------------------------------------------------------- visibilite
    def basculer_visible(self):
        self.voulue = not self.voulue
        self.visibilite()
        self._sauver()
        self.app._message("Pit Exit : fenêtre montrée" if self.voulue else "Pit Exit : fenêtre cachée", 3)

    def visibilite(self):
        """Montree si on la veut, si le calculateur est visible et pas cache par la touche du Stream Deck."""
        app = self.app
        doit = self.voulue and not app.visib.cache and not app.cache_manuel
        if doit and not self.montree:
            self.root.deiconify()
            self.root.overrideredirect(True)
            self.root.attributes("-topmost", True)
            self.root.lift()
            self.montree = True
        elif not doit and self.montree:
            if self.voulue:
                self._sauver()
            elif not self._verrouillee():
                a = self._aff()
                a["x"], a["y"] = self.root.winfo_x(), self.root.winfo_y()
            self.root.withdraw()
            self.montree = False

    # ---------------------------------------------------------------- dessin
    def _mettre_alpha(self, alpha):
        if self._alpha_actuel != alpha:
            self._alpha_actuel = alpha
            try:
                self.root.attributes("-alpha", alpha)
            except tk.TclError:
                pass

    ECO_EN_PLUS = {"detaille": 28, "compact": 26, "banderole": 0}

    def _ajuster_eco(self):
        """Fleche ECO montree ou cachee : la fenetre grandit ou revient a sa taille."""
        voir = self.app._eco_visible() and self.app.cfg["sortie_puits"].get("actif", True)
        if voir != self.eco_montree:
            self.eco_montree = voir
            for k, (w, h) in FenetreTrafic.TAILLES.items():
                self.TAILLES[k] = (w, h + (self.ECO_EN_PLUS[k] if voir else 0))
            self._redimensionner()
        return voir

    def _ligne_eco(self, x1, y, x2, f, compact=False):
        """Fleche en direct : ▼ vert / jaune = vous economisez, ▲ orange = plus que d'habitude."""
        c, s = self.canvas, self.echelle
        fleche, coul, l1, l2, ct, cc, court = self.app._textes_eco()
        c.create_text((x1 + 11) * s, (y + 11) * s, text=fleche, fill=coul,
                      font=(POLICE, int((17 if compact else 20) * s), "bold"))
        if compact:
            c.create_text((x1 + 26) * s, (y + 5) * s, anchor="w", text="ÉCONOMIE", fill=self.GRIS, font=f(7))
            c.create_text((x1 + 26) * s, (y + 17) * s, anchor="w", text=court, fill=coul if l2 else self.GRIS, font=f(8))
            return
        c.create_text((x1 + 28) * s, (y + 5) * s, anchor="w", text="ÉCONOMIE", fill=self.GRIS, font=f(7))
        c.create_text((x1 + 28) * s, (y + 18) * s, anchor="w", text=l1 + (f" · {l2}" if l2 else ""),
                      fill=coul if l2 else self.GRIS, font=f(9))
        if ct:
            c.create_text(x2 * s, (y + 5) * s, anchor="e", text=ct, fill=cc, font=f(8))

    def _dessiner_contenu(self):
        app = self.app
        c, s = self.canvas, self.echelle
        self._ajuster_eco()
        c.delete("all")
        self.boutons = []
        compact = self.mode == "compact"
        # au stand, service termine : plein carre GO / RISQUE / ATTENTION (1 s sur 2)
        depart = app._signal_depart_visible()
        self._mettre_alpha(1.0 if depart else self.alpha)
        if depart:
            self._dessiner_depart()
            return
        coul = app._couleur_contour()
        if coul:          # contour fixe en course : bon moment pour passer au puits ?
            c.create_rectangle(1, 1, self.W - 2, self.H - 2, outline=coul, width=max(2, int(4 * s)))
        self._entete(compact)
        if not app.connecte or not app.modele:
            c.create_text(self.W / 2, (self.H + 24 * s) / 2, text="En attente d'iRacing...",
                          fill=self.GRIS, font=(POLICE, int(11 * s), "bold"))
            return
        if not app.src.get("IsOnTrack") and not app.demo:
            c.create_text(self.W / 2, (self.H + 24 * s) / 2, text="Montez dans la voiture",
                          fill=self.GRIS, font=(POLICE, int(11 * s), "bold"))
            return
        if not app.cfg["sortie_puits"].get("actif", True):
            c.create_text(self.W / 2, (self.H + 24 * s) / 2, text="Sortie des puits désactivée",
                          fill=self.GRIS, font=(POLICE, int(10 * s), "bold"))
            return
        if compact:
            self._dessiner_compact()
        elif self.mode == "banderole":
            self._dessiner_banderole()
        else:
            self._dessiner_detaille()

    def _bande(self, x1, y1, x2, y2, f, court=False, taille=10):
        c, s = self.canvas, self.echelle
        g, dr, fond, coul = self.app._texte_sortie(court=court)
        self._rrect(x1 * s, y1 * s, x2 * s, y2 * s, 5 * s, fill=fond, outline="")
        ym = (y1 + y2) / 2
        c.create_text((x1 + 8) * s, ym * s, anchor="w", text=g[:24] if court else g, fill=coul, font=f(taille))
        if dr:
            c.create_text((x2 - 8) * s, ym * s, anchor="e", text=dr, fill=coul,
                          font=f(taille if court else 8, court))

    def _texte_bas(self, defaut):
        msg, fin = self.message
        if time.time() < fin:
            return msg, self.CYAN
        msg, fin = self.app.message
        if time.time() < fin and msg.startswith(("Pit Exit", "Sortie des puits", "Pneus", "Arrêt mesuré")):
            return msg, self.CYAN
        return defaut, "#5c6670"

    def _dessiner_detaille(self):
        c, s = self.canvas, self.echelle
        f = lambda t, gras=True: (POLICE, int(t * s), "bold" if gras else "normal")
        W = self.W / s
        self._bande(10, 38, W - 10, 62, f)
        c.create_text(14 * s, 76 * s, anchor="w", text="COMPÉTITEURS À VOTRE SORTIE DES PUITS",
                      fill=self.GRIS, font=f(8))
        self._lignes_rivaux(94, f)
        c.create_line(10 * s, 126 * s, self.W - 10 * s, 126 * s, fill=self.TRAIT)
        c.create_text(14 * s, 146 * s, anchor="w", text="Arrêt", fill=self.GRIS, font=f(9))
        self._dessiner_case_arret(56, 134, 112, 158, 120, 146, f)
        yb = 176
        if self.eco_montree:
            c.create_line(10 * s, 164 * s, self.W - 10 * s, 164 * s, fill=self.TRAIT)
            self._ligne_eco(10, 168, W - 14, f)
            yb += self.ECO_EN_PLUS["detaille"]
        txt, coul = self._texte_bas(f"{self.app.voiture} · {self.app.piste}"[:60])
        c.create_text(14 * s, yb * s, anchor="w", text=txt, fill=coul, font=f(8, False))

    def _dessiner_compact(self):
        c, s = self.canvas, self.echelle
        f = lambda t, gras=True: (POLICE, int(t * s), "bold" if gras else "normal")
        W = self.W / s
        self._bande(8, 30, W - 8, 52, f, court=True, taille=9)
        c.create_text(10 * s, 70 * s, anchor="w", text="Arrêt", fill=self.GRIS, font=f(8))
        case, taille, _info, _m = self.app._case_arret()
        fond = "#1f7a46" if case else "#e00000"
        self._rrect(46 * s, 59 * s, 104 * s, 81 * s, 5 * s, fill=fond, outline=fond)
        if case:
            c.create_text(75 * s, 70 * s, text=case, fill="#ffffff", font=f(10))
        else:
            c.create_text(112 * s, 70 * s, anchor="w", text="à mesurer au puits", fill=self.GRIS, font=f(8, False))
        r = self.app.sortie.resultat if self.app.sortie else {}
        rivaux = {x["cote"]: x for x in r.get("rivaux") or []}
        if r.get("etat") not in ("vert", "orange", "rouge"):
            c.create_text(10 * s, 96 * s, anchor="w", text="Compétiteurs : en attente",
                          fill=self.GRIS, font=f(8, False))
        else:
            for k, (cote, fleche) in enumerate((("devant", "▲"), ("derriere", "▼"))):
                yy = (94 + k * 17) * s
                x = rivaux.get(cote)
                if not x:
                    c.create_text(10 * s, yy, anchor="w", text=f"{fleche} --", fill=self.GRIS, font=f(8))
                    continue
                c.create_text(10 * s, yy, anchor="w", text=f"{fleche} P{x['position']} #{x['num']}",
                              fill=self.TEXTE, font=f(9))
                if x["aux_puits"]:
                    txt, coul = "puits", self.GRIS
                else:
                    e = x["ecart"]
                    txt = f"{'+' if e >= 0 else '−'}{abs(e):.0f} s"
                    coul = self.TEXTE
                    if cote == "devant" and e < 0:
                        coul = "#2ecc71"
                    elif cote == "derriere" and e > 0:
                        coul = "#ff8c1a"
                c.create_text((W - 10) * s, yy, anchor="e", text=txt, fill=coul, font=f(9))
        yb = 126
        if self.eco_montree:
            self._ligne_eco(4, 120, W - 8, f, compact=True)
            yb += self.ECO_EN_PLUS["compact"]
        msg, coul = self._texte_bas("")
        if msg:
            c.create_text(10 * s, yb * s, anchor="w", text=msg[:34], fill=coul, font=f(7))

    def _dessiner_banderole(self):
        c, s = self.canvas, self.echelle
        f = lambda t, gras=True: (POLICE, int(t * s), "bold" if gras else "normal")
        txt, coul = self._texte_bas(f"{self.app.voiture} · {self.app.piste}"[:70])
        if txt:
            c.create_text(290 * s, 15 * s, anchor="w", text=txt,
                          fill="#111" if self.app.demo and coul != self.CYAN else coul, font=f(8, False))
        self._bande(12, 38, 380, 62, f)
        if self.eco_montree:          # version 0.9.25 : entre la bande et la case Arret
            fleche, coul, _l1, _l2, _ct, _cc, court = self.app._textes_eco()
            c.create_text(22 * s, 77 * s, text=fleche, fill=coul, font=(POLICE, int(14 * s), "bold"))
            c.create_text(34 * s, 77 * s, anchor="w", text=court, fill=coul if _l2 else self.GRIS, font=f(9))
        c.create_text(14 * s, 103 * s, anchor="w", text="Arrêt", fill=self.GRIS, font=f(9))
        self._dessiner_case_arret(54, 92, 110, 114, 118, 103, f)
        c.create_line(392 * s, 36 * s, 392 * s, 118 * s, fill=self.TRAIT)
        c.create_text(404 * s, 44 * s, anchor="w", text="COMPÉTITEURS À VOTRE SORTIE DES PUITS",
                      fill=self.GRIS, font=f(9))
        self._lignes_rivaux(70, f, x1=404, x2=788, pas=28, tl=13, tt=11)



if __name__ == "__main__":
    demo = "--demo" in sys.argv
    if demo:
        # la demo a ses propres fichiers : elle ne melange jamais ses donnees aux vraies
        F_MEMOIRE = os.path.join(DOSSIER, "demo_consommations.json")
        F_JOURNAL = os.path.join(DOSSIER, "demo_journal_carburant.csv")
        F_PUITS = os.path.join(DOSSIER, "demo_puits.json")
    auto = "--auto" in sys.argv
    sortie_sans_console(DOSSIER)
    verrou = None
    if not demo:
        verrou = verrou_instance(47831)            # une seule copie a la fois
        if verrou is None:
            avertir_deja_ouvert("PapaBinZ Fuel Overlay")
            sys.exit(0)
    Overlay(demo=demo, auto=auto).demarrer()
