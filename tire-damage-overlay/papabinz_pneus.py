# -*- coding: utf-8 -*-
"""
PapaBinZ Tire/Damage Overlay - Usure et temperature des pneus estimees en temps reel (iRacing)
=================================================================================
Unofficial tool, not affiliated with iRacing.com Motorsport Simulations, LLC. iRacing is a trademark
of iRacing.com Motorsport Simulations, LLC; the name is only used to say which simulator the tool works with.
Version 0.21 (the right-click menu and small windows stay in front of all the overlays)
Version 0.20 (update notice: GitHub, once a day, right-click menu, can be turned off)
Version 0.19 (damage colour follows the impact force, impact index % on the hit zone, graded downforce loss)
Version 0.18 (alerts flash 10 s only, then stay in steady colour)
Version 0.17 (lock position: right-click menu, Lock position; on by default)
Version 0.16 (French display and voice: right-click menu, Language / Lingua / Langue)
Version 0.15 (tablet web page: right-click menu, Tablet; read only)
Version 0.14 (Italian display and voice: right-click menu, Language / Lingua)
Version 0.13 (top bar: "for iRacing", non-affiliation notice in the right-click menu)
Version 0.12 (top bar: full name "PapaBinZ Tire/Damage iRacing", so it is not mixed up with the LMU version)
Version 0.11 (damage: flashes 15 s at most, then a steady warning until repaired)
Version 0.10 (estimated impact zone and front / rear downforce loss warning)
Lancement :   python papabinz_pneus.py          (avec iRacing)
              python papabinz_pneus.py --demo   (simulation, sans iRacing)
              pythonw papabinz_pneus.py --auto  (demarrage de Windows : cache sans iRacing)

Clic gauche + glisser : deplacer      Clic droit : menu
Molette : agrandir / reduire
"""
import csv
import json
import math
import os
import queue
import random
import struct
import wave
import sys
import threading
import time
import tkinter as tk
from datetime import datetime

from incident_devant import DetecteurIncident, DEFAUT_INCIDENT
from langue_pneus import traduire, traduire_voix
from serveur_web import ServeurWeb
from maj import VerifMaj
from premier_plan import garder_devant, menu_ouvert
from degats import DetecteurDegats, DEFAUT_DEGATS, ZONES
from lancement_auto import Visibilite, verrou_instance, avertir_deja_ouvert, sortie_sans_console
from modele_usure import (ModeleUsure, ModeleTemperature, PNEUS, NOMS_FR,
                          lire_usure_reelle, lire_temperature_reelle,
                          lire_bandes_temperature)

DOSSIER = os.path.dirname(os.path.abspath(__file__))
VERSION = "0.21"                       # version 0.20 : sert a l'avis de mise a jour
F_CONFIG = os.path.join(DOSSIER, "config.json")
F_CALIB = os.path.join(DOSSIER, "calibrations.json")
F_JOURNAL = os.path.join(DOSSIER, "journal_calibration.csv")
F_JOURNAL_TEMP = os.path.join(DOSSIER, "journal_temperature.csv")
D_SONS = os.path.join(DOSSIER, "sons_generes")
F_DIAG = os.path.join(DOSSIER, "diagnostic.txt")
F_APPUI = os.path.join(DOSSIER, "appui_appris.json")     # version 0.10 : hauteurs de caisse normales
WINDOWS = sys.platform.startswith("win")
POLICE = "Segoe UI" if WINDOWS else "helvetica"
CAUTION = 0x4000 | 0x8000  # irsdk_Flags : drapeau jaune de toute la piste (voiture de securite)


def charger_json(chemin, defaut):
    try:
        with open(chemin, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return defaut


def sauver_json(chemin, data):
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


# ============================================================ sources de donnees
class SourceIRacing:
    """Lit le SDK officiel d'iRacing via pyirsdk (memoire partagee publique)."""

    def __init__(self):
        import irsdk  # pip install pyirsdk
        self.ir = irsdk.IRSDK()
        self.ok = False

    def actualiser(self):
        if self.ok and not (self.ir.is_initialized and self.ir.is_connected):
            self.ir.shutdown()
            self.ok = False
        if not self.ok:
            # nouvel essai de connexion au plus une fois par seconde
            if time.time() - getattr(self, "_dernier_essai", 0) < 1.0:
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
            return "Unknown car", "Unknown track"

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

    def longueur_piste_km(self):
        """Longueur officielle de la piste (WeekendInfo.TrackLength, ex. '7.00 km')."""
        try:
            txt = str(self.ir["WeekendInfo"]["TrackLength"]).strip().lower()
            val = float(txt.split()[0].replace(",", "."))
            if "mi" in txt:
                val *= 1.609344
            return val if 0.3 < val < 30 else None
        except Exception:
            return None


class SourceDemo:
    """Simulation (acceleree x8) d'une McLaren 720S GT3 EVO a Spa, avec arret
    au puits tous les 6 tours. Comme dans iRacing, l'usure 'reelle' n'est
    publiee QUE lorsque la voiture est dans son puits."""
    # (duree s, G lateral, G longitudinal, vitesse m/s) approximatifs pour Spa
    TOUR = [(6, 0, -1.6, 35), (3, 1.6, 0, 30), (4, 0, 0.6, 60), (5, -2.0, 0, 70),
            (16, 0, 0.3, 82), (3, 0, -1.8, 55), (4, -1.7, 0, 42), (3, 1.5, 0.3, 45),
            (8, 0, 0.5, 70), (5, 1.9, 0, 58), (6, 0, 0.4, 68), (3, 0, -1.5, 45),
            (5, -1.8, 0, 40), (6, 0, 0.5, 60), (7, 2.1, 0, 62), (10, 0, 0.4, 78),
            (4, -1.9, 0, 65), (8, 0, 0.5, 80), (3, 0, -1.9, 45), (4, 1.6, 0, 33),
            (3, -1.5, 0.4, 30), (6, 0, 0.6, 55)]
    VRAI_TAUX = {"LF": 9.0, "RF": 12.5, "LR": 7.5, "RR": 8.5}   # % par tour (exagere)

    def __init__(self):
        self.t0 = time.time()
        self.duree_tour = sum(s[0] for s in self.TOUR)
        self.vrai = {p: 100.0 for p in PNEUS}
        self.publie = dict(self.vrai)
        self.v = {}
        self.dernier = time.time()
        self.tour = 0
        self.temps_tour = 0.0
        self.puits_jusqua = 0.0
        self.session = 0.0
        self.temp_pub = {p: 31.0 for p in PNEUS}
        # version 0.9 : 8 autres voitures (position sur le tour, duree du tour) pour l'alerte incident
        self.ia = [[(0.07 * (i + 1)) % 1.0, self.duree_tour * random.uniform(0.97, 1.04)] for i in range(8)]
        self.incident_idx = None
        self.incident_fin = None
        self.incident_fait = False
        # version 0.10 : choc a l'arriere gauche au 3e tour, aileron arriere abime
        self.choc_fait = False
        self.choc_reel = None          # fin du pic d'acceleration (temps reel)
        self.k_ar = 4.2e-6             # ecrasement aero de l'arriere (m par (m/s)2)
        self.incidents = 0
        self.ew = 0
        self.rep_opt = 0.0

    # temperatures 'reelles' publiees au puits dans la demo (AV D trop chaud)
    VRAI_TEMP = {"LF": 89.0, "RF": 108.0, "LR": 84.0, "RR": 87.0}

    def actualiser(self):
        maint = time.time()
        dt = (maint - self.dernier) * 8.0
        self.dernier = maint
        self.session += dt
        en_puits = self.session < self.puits_jusqua
        moi = self.temps_tour / self.duree_tour
        if not self.incident_fait and self.tour == 1 and 0.2 < moi < 0.3:
            # version 0.9 : une voiture s'arrete hors piste a 35 % du tour devant (environ 6 s en demo)
            self.incident_idx, self.incident_fin, self.incident_fait = 3, self.session + 60.0, True
            self.ia[3][0] = (moi + 0.35) % 1.0
        if not self.choc_fait and self.tour == 2 and moi > 0.18 and not en_puits:
            self.choc_fait, self.choc_reel = True, maint + 0.15
            self.k_ar *= 0.45            # aileron arriere abime : 55 % de l'appui arriere perdu
            self.incidents += 4
            self.ew = 0x0100             # iRacing : reparation optionnelle
            self.rep_opt = 22.0
        if self.incident_fin is not None and self.session > self.incident_fin:
            self.incident_idx = self.incident_fin = None
        for i, v in enumerate(self.ia):
            if i != self.incident_idx:
                v[0] = (v[0] + dt / v[1]) % 1.0
        if en_puits:
            reste = self.puits_jusqua - self.session
            # 1re publication : pneus uses ; puis pneus neufs apres le changement
            self.publie = dict(self.vrai) if reste > 12 else {p: 100.0 for p in PNEUS}
            if reste > 12:
                self.temp_pub = {p: self.VRAI_TEMP[p] + random.uniform(-2, 2) for p in PNEUS}
            else:
                self.vrai = {p: 100.0 for p in PNEUS}
                self.temp_pub = {p: 31.0 for p in PNEUS}
            self.v = dict(Speed=0, LatAccel=0, LongAccel=0, Brake=0, Throttle=0,
                          PlayerCarInPitStall=True, OnPitRoad=True, LapDistPct=0.0)
            if self.ew:                  # reparation au puits : le compteur descend puis tout est repare
                self.rep_opt = max(0.0, self.rep_opt - dt)
                if self.rep_opt == 0.0:
                    self.ew, self.k_ar = 0, 4.2e-6
        else:
            self.temps_tour += dt
            if self.temps_tour >= self.duree_tour:
                self.temps_tour -= self.duree_tour
                self.tour += 1
                if self.tour % 6 == 0:
                    self.puits_jusqua = self.session + 25
            t = self.temps_tour
            for duree, lat, lon, vit in self.TOUR:
                if t < duree:
                    break
                t -= duree
            bruit = random.uniform(0.9, 1.1)
            frein = 0.9 if lon < -1 else 0.0
            gaz = 0.8 if lon >= 0 else 0.0
            self.v = dict(Speed=vit * bruit, LatAccel=lat * 9.81 * bruit,
                          LongAccel=lon * 9.81 * bruit, Brake=frein, Throttle=gaz,
                          PlayerCarInPitStall=False, OnPitRoad=False,
                          LapDistPct=self.temps_tour / self.duree_tour)
            for p in PNEUS:
                self.vrai[p] -= self.VRAI_TAUX[p] * dt / self.duree_tour
                vr = vit * bruit
                if frein and p[1] == "F" and random.random() < 0.01:
                    vr *= 0.5   # petit blocage occasionnel
                self.v[f"{p}speed"] = vr
        # version 0.10 : en demo (acceleree x8) on adoucit les changements de G pour imiter une vraie voiture
        if not en_puits:
            k_f = min(1.0, (maint - getattr(self, "_t_filtre", maint)) / 0.25) if hasattr(self, "_t_filtre") else 1.0
            self.f_lon = getattr(self, "f_lon", 0.0) + k_f * (self.v["LongAccel"] - getattr(self, "f_lon", 0.0))
            self.f_lat = getattr(self, "f_lat", 0.0) + k_f * (self.v["LatAccel"] - getattr(self, "f_lat", 0.0))
            self.v["LongAccel"], self.v["LatAccel"] = self.f_lon, self.f_lat
        self._t_filtre = maint
        # version 0.10 : pic du choc (poussee vers l'avant et vers la droite = frappe a l'arriere gauche)
        if self.choc_reel is not None and maint < self.choc_reel:
            self.v["LongAccel"] = (self.v.get("LongAccel") or 0.0) + 4.2 * 9.81
            self.v["LatAccel"] = (self.v.get("LatAccel") or 0.0) - 2.6 * 9.81
        # hauteurs de caisse (m) : l'appui ecrase la voiture en v2, l'acceleration la fait cabrer
        vv = self.v.get("Speed") or 0.0
        g_lon = (self.v.get("LongAccel") or 0.0) / 9.81 if not (self.choc_reel and maint < self.choc_reel) else 0.3
        av = 0.060 - 3.7e-6 * vv * vv + 0.002 * g_lon
        ar = 0.070 - self.k_ar * vv * vv - 0.002 * g_lon
        bruit_h = lambda: random.uniform(-0.0006, 0.0006)
        self.v.update(LFrideHeight=av + bruit_h(), RFrideHeight=av + bruit_h(),
                      LRrideHeight=ar + bruit_h(), RRrideHeight=ar + bruit_h(),
                      FuelLevel=80.0 - 2.4 * (self.temps_tour / self.duree_tour),
                      EngineWarnings=self.ew, PlayerCarMyIncidentCount=self.incidents,
                      PitRepairLeft=0.0, PitOptRepairLeft=self.rep_opt if en_puits else 0.0,
                      FastRepairAvailable=1, FastRepairUsed=0)
        self.v.update(LapCompleted=self.tour, SessionTime=self.session,
                      TrackTempCrew=31.0, IsOnTrack=True, PlayerCarIdx=0, SessionState=4, SessionFlags=0,
                      CarIdxLapDistPct=[self.v.get("LapDistPct", 0.0)] + [v[0] for v in self.ia],
                      CarIdxTrackSurface=[1 if en_puits else 3] + [0 if i == self.incident_idx else 3
                                                                    for i in range(len(self.ia))],
                      CarIdxOnPitRoad=[en_puits] + [False] * len(self.ia))
        for p in PNEUS:
            for b in "LMR":
                self.v[f"{p}wear{b}"] = self.publie[p] / 100.0
                # carrossage : le cote interieur chauffe un peu plus
                interieur = "R" if p[0] == "L" else "L"
                ecart = {interieur: 4.0, "M": 1.0}.get(b, -5.0)
                self.v[f"{p}tempC{b}"] = self.temp_pub[p] + ecart
        return True

    def get(self, nom):
        return self.v.get(nom)

    def voiture_piste(self):
        return "McLaren 720S GT3 EVO", "Spa - Classic Pits (DEMO)"

    def longueur_piste_km(self):
        return 7.004

    def numeros(self):
        return {i: str(n) for i, n in enumerate([7, 23, 12, 44, 3, 88, 16, 5, 31])}

    def pace_cars(self):
        return set()


# ===================================================================== sons
# Chaque motif : liste de (frequence Hz, duree ms, pause ms apres), onde.
# Les sons sont generes en fichiers WAV au demarrage : contrairement au simple
# "Beep" de Windows, on peut ainsi regler le volume de chaque alerte et
# utiliser une onde carree, beaucoup plus percante, pour le rouge.
MOTIFS = {
    "jaune":          ([(700, 120, 0)], "sinus"),
    "orange":         ([(900, 150, 80), (900, 150, 0)], "sinus"),
    "rouge":          ([(1400, 170, 60), (1400, 170, 60), (1400, 170, 220),
                        (1400, 170, 60), (1400, 170, 60), (1400, 170, 0)], "carree"),
    "blocage":        ([(520, 60, 0)], "sinus"),
    "patinage":       ([(380, 60, 0)], "sinus"),
    "surchauffe":     ([(1000, 90, 40), (1600, 90, 40), (1000, 90, 40), (1600, 90, 0)], "carree"),
    "froid":          ([(330, 200, 80), (330, 200, 0)], "sinus"),
    "temperature_ok": ([(660, 90, 30), (990, 140, 0)], "sinus"),
}


def generer_wav(chemin, notes, onde, volume):
    taux = 44100
    amp = 32767 * max(0.0, min(volume, 1.0)) * 0.97
    trames = bytearray()
    for freq, ms, pause in notes:
        n = int(taux * ms / 1000)
        fondu = int(taux * 0.004)
        for k in range(n):
            phase = math.sin(2 * math.pi * freq * k / taux)
            x = (1.0 if phase >= 0 else -1.0) if onde == "carree" else phase
            env = min(1.0, k / fondu, (n - k) / fondu) if fondu else 1.0
            trames += struct.pack("<h", int(amp * x * env))
        trames += b"\x00\x00" * int(taux * pause / 1000)
    with wave.open(chemin, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(taux)
        w.writeframes(bytes(trames))


class Sons(threading.Thread):
    def __init__(self, cfg):
        super().__init__(daemon=True)
        self.cfg = cfg
        self.q = queue.Queue()
        self.muet = bool(cfg["sons"].get("muet", False))
        self.langue = cfg["affichage"].get("langue", "en")      # version 0.14 : en / it
        self.voix_it = False                                     # une voix italienne est-elle installee ?
        self.fichiers = {}
        os.makedirs(D_SONS, exist_ok=True)
        vols = cfg["sons"]["volumes"]
        for nom, (notes, onde) in MOTIFS.items():
            chemin = os.path.join(D_SONS, f"{nom}.wav")
            try:
                generer_wav(chemin, notes, onde, vols.get(nom, 0.6))
                self.fichiers[nom] = chemin
            except OSError as e:
                print("Son non genere :", nom, e)
        perso = cfg["sons"].get("fichier_son_rouge_personnalise") or ""
        if perso:
            chemin = perso if os.path.isabs(perso) else os.path.join(DOSSIER, perso)
            if os.path.exists(chemin):
                self.fichiers["rouge"] = chemin
        self.start()

    def bip(self, nom):
        if not self.muet and self.cfg["sons"]["bips_actifs"]:
            self.q.put(("bip", nom))

    def dire(self, texte):
        if not self.muet and self.cfg["sons"]["voix_active"]:
            self.q.put(("voix", texte))

    @staticmethod
    def _choisir_voix(moteur, langue):
        """Voix italienne ou francaise si demandee et installee, sinon anglaise.
        Retourne True si la voix est dans la langue demandee (version 0.16 : francais)."""
        voix = moteur.getProperty("voices")
        cles = {"it": ("it_", "it-", "italian", "italiano", "elsa", "cosimo"),
                "fr": ("fr_", "fr-", "french", "français", "francais", "hortense", "julie", "paul",
                       "caroline", "sylvie", "claude")}.get(langue)
        if cles:
            for v in voix:
                nom = (v.name + " " + v.id + " " + str(v.languages)).lower()
                if any(k in nom for k in cles):
                    moteur.setProperty("voice", v.id)
                    return True
        for v in voix:
            nom = (v.name + " " + v.id + " " + str(v.languages)).lower()
            if "en_" in nom or "en-" in nom or "english" in nom or "zira" in nom or "david" in nom:
                moteur.setProperty("voice", v.id)
                break
        return False

    def run(self):
        moteur = None
        if self.cfg["sons"]["voix_active"]:
            try:
                import pyttsx3
                moteur = pyttsx3.init()
                self.voix_it = self._choisir_voix(moteur, self.langue)
                moteur.setProperty("rate", self.cfg["sons"]["vitesse_voix"])
                moteur.setProperty("volume", self.cfg["sons"]["volume_voix"])
            except Exception as e:
                print("Voix indisponible :", e)
                moteur = None
        langue_moteur = self.langue
        while True:
            genre, val = self.q.get()
            try:
                if moteur and self.langue != langue_moteur:      # langue changee dans le menu
                    langue_moteur = self.langue
                    self.voix_it = self._choisir_voix(moteur, langue_moteur)
                if genre == "bip":
                    chemin = self.fichiers.get(val)
                    if WINDOWS and chemin:
                        import winsound
                        winsound.PlaySound(chemin, winsound.SND_FILENAME)
                    else:
                        print(f"[BIP {val}]")
                elif genre == "voix":
                    if self.voix_it and self.langue in ("it", "fr"):
                        val = traduire_voix(val, self.langue)
                    if moteur:
                        moteur.say(val)
                        moteur.runAndWait()
                    else:
                        print("[VOIX]", val)
            except Exception as e:
                print("Erreur son :", e)


# ================================================================ application
class Overlay:
    COULEURS = ["#2ecc71", "#f1c40f", "#ff8c1a", "#ff3b3b"]   # vert jaune orange rouge
    FOND = "#0d1014"
    PANNEAU = "#161b22"
    TRAIT = "#2a313b"
    TEXTE = "#e9edf1"
    GRIS = "#8b949e"
    NIVEAUX = ["vert", "jaune", "orange", "rouge"]
    ABREV = {"LF": "FL", "RF": "FR", "LR": "RL", "RR": "RR"}

    def __init__(self, demo=False, auto=False):
        # version 0.21 : le zip contient config_defaut.json ; config.json (vos reglages) est cree au premier
        # lancement, donc une mise a jour ne le remplace jamais
        self.cfg = charger_json(F_CONFIG, None)
        if self.cfg is None and not os.path.exists(F_CONFIG):
            self.cfg = charger_json(os.path.join(DOSSIER, "config_defaut.json"), None)
            if self.cfg is not None:
                sauver_json(F_CONFIG, self.cfg)
        if self.cfg is None:
            raise SystemExit("config.json is missing or invalid.")
        # version 0.20 : avis de mise a jour (etiquettes tire-v0.x du depot GitHub)
        self.maj = VerifMaj(VERSION, r"^tire-v(\d+(?:\.\d+)+)$", self.cfg.setdefault("mise_a_jour", {}))
        self.calibs = charger_json(F_CALIB, {})
        self.demo = demo
        if demo:
            self.src = SourceDemo()
        else:
            try:
                self.src = SourceIRacing()
            except ImportError:
                raise SystemExit("pyirsdk is missing: run installer.bat")
        self.sons = Sons(self.cfg)
        # version 0.9 : alerte INCIDENT DEVANT (valeurs par defaut si la section manque)
        inc = dict(DEFAUT_INCIDENT)
        inc.update(self.cfg.get("incident_devant") or {})
        self.cfg["incident_devant"] = inc
        self.incident = DetecteurIncident(inc, facteur_demo=8.0 if demo else 1.0)
        self._incident_idx = None
        self._alpha_actuel = None
        # version 0.10 : zone d'impact estimee et perte d'appui (valeurs par defaut si la section manque)
        dg = dict(DEFAUT_DEGATS)
        dg.update(self.cfg.get("degats") or {})
        self.cfg["degats"] = dg
        self.appui_appris = charger_json(F_APPUI, {})
        self.degats = DetecteurDegats(dg, None, journal=self._diag)

        self.cle = None
        self.modele = None
        self.voiture = self.piste = ""
        self.dans_puits = False
        self.lectures_puits = []
        self.lecture_avant_puits = None
        self.derniere_lecture = None
        self.dernier_tour = None
        self.pit_pendant_tour = False
        self.tour_entier = False
        self.dernier_temps = None
        self.niveau = {p: 0 for p in PNEUS}
        self.dernier_rappel = {p: 0.0 for p in PNEUS}
        self.dernier_glisse = {p: 0.0 for p in PNEUS}
        self.flash_glisse = {p: ("", 0.0) for p in PNEUS}
        self.message = ("", 0.0)
        self.clignote = False
        self._clign_t = {}                 # version 0.18 : debut du clignotement de chaque alerte
        # temperature
        self.temp = None
        self.etat_temp = {p: 1 for p in PNEUS}        # 0 froid, 1 correct, 2 surchauffe
        self.rappel_chaud = {p: 0.0 for p in PNEUS}
        self.debut_chaud = {p: None for p in PNEUS}
        self.attente_chauffe = False                   # annoncer "pneus en temperature"
        self.sur_pitroad = False
        self.temp_avant_puits = None
        self.derniere_temp = None
        self.lecture_temp_puits = None
        # ecarts gauche/milieu/droite par rapport a la moyenne, lus au dernier arret
        self.ecarts_bandes = None

        self._construire_fenetre()
        self.visib = Visibilite(self.root, auto and not demo)
        # version 0.15 : page web pour tablette (lecture seulement)
        w = self.cfg.setdefault("web", {"actif": True, "port": 8766})
        self.web = ServeurWeb("pneus", w.get("port", 8766))
        self._t_web = 0.0
        if w.get("actif"):
            if self.web.demarrer():
                self._message("Tablet: " + self.web.adresse(), 20)
            else:
                self._diag(f"Tablet: port {self.web.port} in use ({self.web.erreur})")

    # ----------------------------------------------------------------- fenetre
    def _construire_fenetre(self):
        a = self.cfg["affichage"]
        self.echelle = a["echelle"]
        self.mode = a.get("mode", "detaille")
        self.alpha = a.get("opacite", 0.9)
        self.langue = a.get("langue", "en") if a.get("langue") in ("en", "it", "fr") else "en"
        self.root = tk.Tk()
        self.root.title("PapaBinZ Tire/Damage Overlay")
        self.var_verrou = tk.BooleanVar(self.root, value=bool(a.get("verrou", True)))   # version 0.17
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        try:
            self.root.attributes("-alpha", a["opacite"])
        except tk.TclError:
            pass
        self.root.geometry(f"+{a['x']}+{a['y']}")
        self.canvas = tk.Canvas(self.root, bg=self.FOND, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        # version 0.14 : chaque texte est traduit juste avant d'etre dessine (les calculs ne changent pas)
        dessiner_texte = self.canvas.create_text

        def create_text_traduit(*args, **kw):
            if "text" in kw:
                kw["text"] = traduire(kw["text"], self.langue)
            return dessiner_texte(*args, **kw)
        self.canvas.create_text = create_text_traduit
        self.canvas.bind("<ButtonPress-1>", self._debut_glisser)
        self.canvas.bind("<B1-Motion>", self._glisser)
        self.canvas.bind("<ButtonRelease-1>",
                         lambda e: None if getattr(self, "_sur_bouton", False) else self._sauver_position())
        self.canvas.bind("<Button-3>", self._menu)
        self.canvas.bind("<MouseWheel>", self._molette)
        self.canvas.bind("<Button-4>", lambda e: self._zoom(0.1))
        self.canvas.bind("<Button-5>", lambda e: self._zoom(-0.1))
        self.menu = tk.Menu(self.root, tearoff=0)
        self.menu.add_command(label="Compact / detailed view", command=self._basculer_mode)
        langue = tk.Menu(self.menu, tearoff=0)
        langue.add_command(label="English", command=lambda: self._choisir_langue("en"))
        langue.add_command(label="Italiano", command=lambda: self._choisir_langue("it"))
        langue.add_command(label="Français", command=lambda: self._choisir_langue("fr"))     # version 0.16
        self.menu.add_cascade(label="Language / Lingua / Langue", menu=langue)
        taille = tk.Menu(self.menu, tearoff=0)
        for nom, v in (("Very small (50 %)", 0.5), ("Small (70 %)", 0.7), ("Medium (85 %)", 0.85),
                       ("Normal (100 %)", 1.0), ("Large (120 %)", 1.2), ("Very large (150 %)", 1.5)):
            taille.add_command(label=nom, command=lambda v=v: self._taille(v))
        self.menu.add_cascade(label="Size", menu=taille)
        silh = tk.Menu(self.menu, tearoff=0)
        silh.add_command(label="Automatic (from the car)",
                         command=lambda: self._choisir_silhouette("auto"))
        for cle, nom in self.CATEGORIES.items():
            silh.add_command(label=nom, command=lambda cle=cle: self._choisir_silhouette(cle))
        self.menu.add_cascade(label="Car outline", menu=silh)
        self.menu.add_checkbutton(label="Lock position (stays in place when iRacing opens)",
                                  variable=self.var_verrou, command=self._basculer_verrou)   # version 0.17
        self.menu.add_command(label="More transparent", command=lambda: self._opacite(-0.08))
        self.menu.add_command(label="Less transparent", command=lambda: self._opacite(0.08))
        self.menu.add_separator()
        self.menu.add_command(label="Sound alerts: off / on", command=self._basculer_muet)
        self.menu.add_command(label="Test the sounds", command=self._tester_sons)
        self.menu.add_command(label="INCIDENT AHEAD warning: off / on",
                              command=self._basculer_incident)
        self.menu.add_command(label="Damage and downforce loss: off / on",
                              command=self._basculer_degats)
        self.menu.add_command(label="Clear the impact zones shown", command=self._effacer_degats)
        self.menu.add_command(label="Clear the calibration (car + track)",
                              command=self._effacer_calib)
        self.menu.add_separator()
        self.menu.add_command(label="Tablet (web page): on / off", command=self._basculer_web)
        self.menu.add_command(label="Tablet: show the address to type", command=self._adresse_web)
        self.menu.add_separator()
        self.var_maj = tk.BooleanVar(self.root, value=bool(self.maj.r.get("actif", True)))   # version 0.20
        self.menu.add_checkbutton(label="Check for updates (GitHub, once a day)",
                                  variable=self.var_maj, command=self._basculer_maj)
        self.menu.add_command(label="Update: open the releases page", command=self.maj.ouvrir_page)
        self._menu_maj = self.menu.index("end")
        self.menu.add_separator()
        self.menu.add_command(label="Unofficial tool, not affiliated with iRacing (iRacing is a trademark of iRacing.com Motorsport Simulations, LLC)", state="disabled")   # version 0.13
        self.menu.add_command(label="Quit", command=self.quitter)
        self._redimensionner()

    TAILLES = {"detaille": (400, 340), "compact": (230, 250)}

    def _redimensionner(self):
        s = self.echelle
        w, h = self.TAILLES[self.mode]
        self.W, self.H = int(w * s), int(h * s)
        self.canvas.config(width=self.W, height=self.H)
        self.root.geometry(f"{self.W}x{self.H}")

    def _basculer_mode(self):
        self.mode = "compact" if self.mode == "detaille" else "detaille"
        self._redimensionner()
        self._sauver_position()

    def _opacite(self, d):
        self.alpha = round(min(max(self.alpha + d, 0.35), 1.0), 2)
        try:
            self.root.attributes("-alpha", self.alpha)
        except tk.TclError:
            pass
        self._sauver_position()
        self._message(f"Opacity {int(self.alpha * 100)} %")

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
        if self._verrouillee():               # version 0.17 : position verrouillee
            if abs(e.x - self._dx) + abs(e.y - self._dy) > 12 and not self._averti:
                self._averti = True
                self._message("Position locked: right-click to unlock", 3)
            return
        x = self.root.winfo_x() + e.x - self._dx
        y = self.root.winfo_y() + e.y - self._dy
        self.root.geometry(f"+{x}+{y}")

    # ------------------------------------------------------------ position verrouillee (version 0.17)
    def _verrouillee(self):
        return bool(self.cfg["affichage"].get("verrou", True))

    def _basculer_verrou(self):
        a = self.cfg["affichage"]
        if not self._verrouillee():
            a["x"], a["y"] = self.root.winfo_x(), self.root.winfo_y()   # la place actuelle est gardee
            a["verrou"] = True
            texte = "Position locked"
        else:
            a["verrou"] = False
            texte = "Position unlocked: drag to move"
        self.var_verrou.set(self._verrouillee())
        sauver_json(F_CONFIG, self.cfg)
        self._message(texte, 3)

    def _garder_position(self):
        """Toutes les 2 s : si Windows ou iRacing a deplace la fenetre, elle revient a sa place
        et reste au premier plan. Seulement la fenetre de l'overlay : rien n'est envoye a iRacing."""
        try:
            if self._verrouillee() and self.root.winfo_viewable() and not menu_ouvert():     # un menu ouvert reste devant
                a = self.cfg["affichage"]
                x, y = a.get("x"), a.get("y")
                if x is not None and y is not None and (self.root.winfo_x(), self.root.winfo_y()) != (x, y):
                    self.root.geometry(f"+{x}+{y}")
                    self.root.update_idletasks()
                    self.root.lift()
                self.root.attributes("-topmost", True)
        except tk.TclError:
            pass
        self.root.after(2000, self._garder_position)

    def _sauver_position(self):
        if not self._verrouillee():
            self.cfg["affichage"]["x"] = self.root.winfo_x()
            self.cfg["affichage"]["y"] = self.root.winfo_y()
        self.cfg["affichage"]["echelle"] = round(self.echelle, 2)
        self.cfg["affichage"]["mode"] = self.mode
        self.cfg["affichage"]["opacite"] = self.alpha
        self.cfg["affichage"]["langue"] = self.langue
        sauver_json(F_CONFIG, self.cfg)

    def _choisir_langue(self, langue):
        """Version 0.14 : affichage et voix en anglais ou en italien (0.16 : francais). Le menu reste en anglais."""
        self.langue = langue
        self.sons.langue = langue
        self._sauver_position()
        self._message({"it": "Lingua: italiano", "fr": "Langue : français"}.get(langue, "Language: English"), 3)

    def _molette(self, e):
        self._zoom(0.1 if e.delta > 0 else -0.1)

    def _zoom(self, d):
        self.echelle = round(min(max(self.echelle + d, 0.4), 3.0), 2)
        self._redimensionner()
        self._sauver_position()
        self._message(f"Size {int(round(self.echelle * 100))} %", 2)

    def _taille(self, valeur):
        self._zoom(valeur - self.echelle)

    def _menu(self, e):
        self.menu.tk_popup(e.x_root, e.y_root)

    def _basculer_muet(self):
        self.sons.muet = not self.sons.muet
        self.cfg["sons"]["muet"] = self.sons.muet        # memorise au prochain lancement
        sauver_json(F_CONFIG, self.cfg)
        self._message("Sound alerts off" if self.sons.muet else "Sound alerts on")

    def _basculer_incident(self):
        inc = self.cfg["incident_devant"]
        inc["actif"] = not inc.get("actif", True)
        sauver_json(F_CONFIG, self.cfg)
        self._message("Incident warning on" if inc["actif"] else "Incident warning off")

    def _tester_sons(self):
        for n in ("jaune", "orange", "rouge", "surchauffe", "froid", "temperature_ok", "blocage"):
            self.sons.bip(n)
        self.sons.dire("Test. Front right tyre, 48 percent. Front right tyre overheating.")

    def _sauver_appui(self):
        if self.cle and self.degats.canal:
            self.appui_appris[self.cle] = self.degats.export()
            sauver_json(F_APPUI, self.appui_appris)

    def _basculer_degats(self):
        dg = self.cfg["degats"]
        dg["actif"] = not dg.get("actif", True)
        sauver_json(F_CONFIG, self.cfg)
        if not dg["actif"]:
            self.degats.reinitialiser()
        self._message("Damage and downforce loss on" if dg["actif"] else "Damage and downforce loss off")

    def _effacer_degats(self):
        self.degats.reinitialiser()
        self._message("Impact zones cleared")

    def _effacer_calib(self):
        if self.cle and self.cle in self.appui_appris:
            del self.appui_appris[self.cle]
            sauver_json(F_APPUI, self.appui_appris)
        self.degats.charger(None)
        if self.cle and self.cle in self.calibs:
            del self.calibs[self.cle]
            sauver_json(F_CALIB, self.calibs)
        if self.modele:
            self.modele = ModeleUsure(self.cfg, None)
            self.temp = ModeleTemperature(self.cfg, None)
            self.temp.nouveau_relais(self._t_piste())
        self._message("Calibration cleared")

    def _diag(self, texte):
        """Journal de diagnostic (mode iRacing seulement) : aide a comprendre
        ce que l'overlay a vu si quelque chose ne fonctionne pas."""
        if self.demo:
            return
        try:
            with open(F_DIAG, "a", encoding="utf-8") as f:
                f.write(f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}  {texte}\n")
        except OSError:
            pass

    @staticmethod
    def _fmt(d):
        if not d:
            return "aucune donnee"
        return "  ".join(f"{p} {d[p]:.1f}" for p in PNEUS)

    def _message(self, texte, duree=4.0):
        self.message = (texte, time.time() + duree)

    # ------------------------------------------------------------ tablette (version 0.15)
    def _basculer_web(self):
        if self.web.actif:
            self.web.arreter()
            self.cfg["web"]["actif"] = False
            self._message("Tablet: spento" if self.langue == "it" else "Tablet: off", 4)
        elif self.web.demarrer():
            self.cfg["web"]["actif"] = True
            self._adresse_web()
        else:
            self._message("Tablet: porta occupata" if self.langue == "it" else "Tablet: port in use", 6)
            self._diag(f"Tablet: port {self.web.port} in use ({self.web.erreur})")
        self._sauver_position()

    def _adresse_web(self):
        from tkinter import messagebox
        if not self.web.actif:
            messagebox.showinfo("PapaBinZ - Tablet", "The tablet page is off.\nRight-click > \"Tablet (web page): on / off\".")
            return
        adr = self.web.adresse()
        self._message("Tablet: " + adr, 10)
        messagebox.showinfo("PapaBinZ - Tablet",
                            f"On the tablet, open the web browser and type:\n\n{adr}\n\n"
                            "The tablet must be on the same Wi-Fi as this PC.\n"
                            "The first time, Windows asks to allow Python on the network: "
                            "accept for \"Private networks\".\n\n"
                            "If the Fuel overlay page is on too, port 8765 shows both overlays.")

    def _publier_web(self):
        """Chiffres deja calcules, mis en texte pour la page (lecture seulement)."""
        T = lambda t: traduire(t, self.langue)
        e = {"langue": self.langue, "demo": self.demo, "voiture": self.voiture, "piste": self.piste,
             "connecte": bool(self.modele)}
        if self.modele:
            est = self.modele.estimation(self.src)
            maint = time.time()
            rouge = self.cfg["alertes"]["seuil_rouge"]
            restants = self.modele.tours_restants(rouge, self.src) if not self.dans_puits else None
            pneus = {}
            for p in PNEUS:
                n = self.niveau[p]
                glisse, fin = self.flash_glisse[p]
                T_ = self.temp.T[p] if self._temp_visible(p) else None
                ecarts = (self.ecarts_bandes or {}).get(p) or [0.0, 0.0, 0.0]
                bandes = [self._coul_temp(None if T_ is None else T_ + ecarts[k]) for k in range(3)]
                if maint < fin and glisse:
                    l1, l2, c1 = glisse, "", "#ffffff"
                elif n == 3:
                    l1, l2, c1 = "IN THE RED", "change at the next stop", self.COULEURS[3]
                elif restants and restants.get(p) is not None:
                    l1, l2, c1 = f"~ {restants[p]:.0f} laps", "before red", self.TEXTE
                else:
                    l1, l2, c1 = "laps: --", "after 1 full lap", self.GRIS
                pneus[p] = {"nom": T(self.ABREV[p]), "pct": round(est[p]), "niv": n, "coul": self.COULEURS[n],
                            "temp": T(f"{T_:.0f} °C") if T_ is not None else "-- °C", "coul_temp": self._coul_temp(T_),
                            "bandes": bandes, "l1": T(l1), "l2": T(l2), "c1": c1,
                            "chaud": self.etat_temp[p] == 2 and T_ is not None,
                            "froid": self.etat_temp[p] == 0 and T_ is not None,
                            "clign": n == 3 and self._clign_actif(("rouge", p))}       # version 0.18
            actif = self.cfg["degats"].get("actif", True)
            perte = self._texte_perte() if actif else None
            dg = self._texte_degats()
            al = self.incident.alerte
            msg, fin = self.message
            tp = self.src.get("TrackTempCrew")
            e.update({
                "pneus": pneus, "perte": T(perte) if perte else "",
                "perte_coul": self._teinte_perte(self._pct_perte()) if perte else "",   # version 0.19
                "perte_clign": bool(perte) and time.time() - max(v["t"] for v in self.degats.perte.values())
                < self._duree_clignote(),                                              # version 0.18
                "degats": [T(dg[0]), dg[1]] if dg else None,
                "puits": bool(self.dans_puits), "relais": self.modele.tours_relais,
                "piste_c": T(f"{tp:.0f}°C") if tp is not None else "",
                "etat": T("IN THE PITS · iRacing reading" if self.dans_puits else self.modele.etat_calibration()),
                "message": T(msg) if maint < fin else "",
                "incident": ({"num": self.src.numeros().get(al["idx"], "?"), "s": round(al["secondes"])} if al else None),
            })
        self.web.publier(e)

    def quitter(self):
        self.web.arreter()
        self._sauver_position()
        self._sauver_appui()
        self.root.destroy()

    # ------------------------------------------------------------ boucle
    def demarrer(self):
        self.root.after(100, self._boucle)
        self.root.after(350, self._clignoter)
        self.root.after(2000, self._garder_position)          # version 0.17
        garder_devant(self.root)                             # version 0.21
        self.root.after(8000, self._debut_maj)                # version 0.20
        self.root.mainloop()

    # ------------------------------------------------------------ mise a jour (version 0.20)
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
            self.menu.entryconfig(self._menu_maj, label=(f"Update available: version {d[0]} (open the page)"
                                                          if d else "Update: open the releases page"))
        except tk.TclError:
            pass
        if d:
            self._message(f"New version {d[0]} available (right-click)", 8)

    def _basculer_maj(self):
        self.maj.r["actif"] = not self.maj.r.get("actif", True)
        self.var_maj.set(self.maj.r["actif"])
        sauver_json(F_CONFIG, self.cfg)
        if self.maj.r["actif"]:
            self._message("Updates: check on", 3)
            if self.maj.lancer(force=True):
                self.root.after(1000, self._suivre_maj, 30)
        else:
            self._message("Updates: check off", 3)
            self._annoncer_maj()

    DUREE_CLIGNOTE = 10.0                  # version 0.18 : clignote 10 s, puis couleur fixe

    def _clign_actif(self, cle, actif=True):
        """True pendant les 10 premieres secondes d'une alerte (pneu rouge, surchauffe).
        Apres, la couleur reste fixe. Une alerte qui revient apres 30 s sans elle clignote de nouveau."""
        if not actif:
            return False
        maint = time.time()
        t = self._clign_t.get(cle)
        if t is None or maint - t[1] > 30.0:
            t = self._clign_t[cle] = [maint, maint]
        t[1] = maint
        return maint - t[0] < self.DUREE_CLIGNOTE

    def _clignoter(self):
        self.clignote = not self.clignote
        self.root.after(350, self._clignoter)

    def _boucle(self):
        try:
            self._etape()
        except Exception as e:
            print("Erreur :", e)
        self.visib.mettre_a_jour(bool(getattr(self, "_etait_connecte", False)))
        if self.web.actif and time.time() - self._t_web > 0.25:      # version 0.15 : tablette
            self._t_web = time.time()
            try:
                self._publier_web()
            except Exception as e:
                self._diag(f"ERROR tablet {e!r}")
        if self.visib.cache:                       # iRacing pas lance : on attend sans dessiner
            self.root.after(500, self._boucle)
            return
        self._dessiner()
        self.root.after(33, self._boucle)

    def _etape(self):
        src = self.src
        connecte = src.actualiser()
        if connecte != getattr(self, "_etait_connecte", None):
            self._diag("iRacing connecte" if connecte else "En attente d'iRacing (non connecte)")
            self._etait_connecte = connecte
        if not connecte:
            self.modele = None
            return
        # ----- voiture / piste -> calibration propre a la combinaison
        if self.modele is None or self.voiture == "":
            self.voiture, self.piste = src.voiture_piste()
            self.cle = f"{self.voiture} | {self.piste}"
            self.incident.reinitialiser()
            self.degats.charger(self.appui_appris.get(self.cle))
            self.degats.reinitialiser()
            self._diag(f"Degats : {self.degats.etat_apprentissage()}")
            km_inc = src.longueur_piste_km() if hasattr(src, "longueur_piste_km") else None
            self.longueur_m = km_inc * 1000.0 if km_inc else None
            self._diag(f"Voiture : {self.voiture} | Piste : {self.piste} | "
                       f"silhouette : {self.categorie_de(self.voiture)}")
            calib = self.calibs.get(self.cle) or {}
            self.modele = ModeleUsure(self.cfg, calib)
            self.ecarts_bandes = calib.get("bandes")
            self.temp = ModeleTemperature(self.cfg, calib.get("temp"))
            km = src.longueur_piste_km() if hasattr(src, "longueur_piste_km") else None
            par_km = self.cfg["modele"].get("taux_usure_par_km_defaut", 0.114)
            if km:
                # taux de depart selon la longueur de la piste (avant toute calibration)
                self.modele.taux_defaut = round(par_km * km, 3)
            self._diag(f"Longueur de piste : {f'{km:.2f} km' if km else 'inconnue'} -> "
                       f"taux de depart {self.modele.taux_defaut:.2f} %/tour"
                       f"{' (remplace par la calibration)' if self.modele.k else ''}")
            if self.demo:
                self.modele.taux_defaut = 9.0
            depart = lire_usure_reelle(src)
            self.modele.nouveau_relais(depart)
            self.temp.nouveau_relais(self._t_piste())
            self.attente_chauffe = True
            self.dernier_tour = src.get("LapCompleted")
            # le tour en cours au lancement est incomplet : il ne doit pas servir
            # a regler l'usure provisoire (sinon l'usure baisse beaucoup trop vite)
            self.tour_entier = False
            self.dernier_temps = src.get("SessionTime")

        t = src.get("SessionTime") or 0.0
        dt = t - self.dernier_temps if self.dernier_temps is not None else 0.0
        self.dernier_temps = t

        # ----- arret au puits : lecture de l'usure reelle publiee par iRacing
        dans_puits = bool(src.get("PlayerCarInPitStall"))
        if src.get("OnPitRoad"):
            self.pit_pendant_tour = True
        if dans_puits and not self.dans_puits:
            self._diag(f"Arret dans l'emplacement (tours du relais : {self.modele.tours_relais})")
            self._diag(f"  usure figee avant l'arret : {self._fmt(self.derniere_lecture)}")
            self._diag(f"  estimation de l'overlay   : {self._fmt(self.modele.estimation(src))}")
            self._diag(f"  usure lue a l'arrivee     : {self._fmt(lire_usure_reelle(src))}")
            self.lectures_puits = []
            self.lecture_avant_puits = self.derniere_lecture
            self.temp_avant_puits = self.derniere_temp
            self.lecture_temp_puits = None
        if not dans_puits:
            # valeurs figees (anciennes) publiees en piste : servent de reference
            self.derniere_lecture = lire_usure_reelle(src)
            self.derniere_temp = lire_temperature_reelle(src)
        if dans_puits:
            r = lire_usure_reelle(src)
            if r:
                if not self.lectures_puits:
                    # 1re lecture : doit differer de la valeur figee d'avant l'arret
                    if r != self.lecture_avant_puits:
                        self.lectures_puits.append(r)
                elif r != self.lectures_puits[-1]:
                    self.lectures_puits.append(r)
                if self.lectures_puits and self.lectures_puits[-1] is r:
                    self._diag(f"  nouvelle lecture d'usure  : {self._fmt(r)}")
            tr = lire_temperature_reelle(src)
            if tr and self.lecture_temp_puits is None and tr != self.temp_avant_puits:
                self.lecture_temp_puits = tr      # 1re temperature publiee a l'arret
                bandes = lire_bandes_temperature(src)
                if bandes:
                    self.ecarts_bandes = {q: [b - tr[q] for b in bandes[q]] for q in PNEUS}
                    if self.cle in self.calibs:
                        self.calibs[self.cle]["bandes"] = self.ecarts_bandes
        if self.dans_puits and not dans_puits:
            self._sortie_puits()
        self.dans_puits = dans_puits

        if not dans_puits:
            self.modele.integrer(src, dt)
            self.temp.integrer(self.modele.dernier_stress, src.get("Speed") or 0.0,
                               dt, self._t_piste())

        # ----- sortie de la voie des puits : avertir si les pneus sont froids
        sur_pitroad = bool(src.get("OnPitRoad"))
        if self.sur_pitroad and not sur_pitroad and self.cfg["temperature"]["alerte_pneus_froids"]:
            froid = self.cfg["temperature"]["seuil_froid"]
            if any(T is not None and T < froid for T in self.temp.T.values()):
                self.sons.bip("froid")
                self.sons.dire("Cold tyres, careful")
                self.attente_chauffe = True
        self.sur_pitroad = sur_pitroad
        self._surveiller_incident(sur_pitroad or dans_puits)
        if self.cfg["degats"].get("actif", True):
            self.degats.actualiser(src, sur_pitroad)

        # ----- tour complete
        tour = src.get("LapCompleted")
        if tour is not None and self.dernier_tour is not None and tour > self.dernier_tour:
            propre = self.tour_entier and not self.pit_pendant_tour
            self.modele.fin_de_tour(tour_propre=propre)
            self.temp.fin_de_tour(self._t_piste(), tour_propre=propre)
            self._diag(f"Tour complete ({'pris en compte' if propre else 'ignore : incomplet ou passage aux puits'})")
            self.pit_pendant_tour = bool(src.get("OnPitRoad"))
            self.tour_entier = True
            self._sauver_appui()
        self.dernier_tour = tour

        self._alertes()

    def _surveiller_incident(self, sur_pitroad):
        """Version 0.9 : voiture arretee, lente ou hors piste devant, atteinte dans N secondes.
        Lecture seule du SDK officiel (memes donnees publiques que les spotters)."""
        src = self.src
        al = self.incident.actualiser(
            src.get("SessionTime"), src.get("PlayerCarIdx"), src.get("CarIdxLapDistPct"),
            src.get("CarIdxTrackSurface"), src.get("CarIdxOnPitRoad"), getattr(self, "longueur_m", None),
            ignorer=src.pace_cars(), ma_vitesse=src.get("Speed"),
            moi_dans_puits=sur_pitroad or not src.get("IsOnTrack"))
        # seulement sous drapeau vert : pas sur la grille, ni derriere la voiture de securite,
        # ni apres le damier (tout le monde ralentit, ce ne sont pas des incidents)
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

    def _plein_ecran_incident(self):
        """Tout le panneau clignote en jaune opaque, 3 fois par seconde, tant que l'alerte dure."""
        al = self.incident.alerte if self.modele else None
        jaune = bool(al) and int(time.time() * 3) % 2 == 0
        alpha = 1.0 if jaune else self.alpha
        if self._alpha_actuel != alpha:
            self._alpha_actuel = alpha
            try:
                self.root.attributes("-alpha", alpha)
            except tk.TclError:
                pass
        if not jaune:
            return False
        c = self.canvas
        c.create_rectangle(0, 0, self.W, self.H, fill="#ffd200", outline="")
        num = self.src.numeros().get(al["idx"], "?")
        sec = f"{al['secondes']:.0f} s"
        c.create_text(self.W / 2, self.H * 0.36, text="INCIDENT", fill="#000000",
                      font=(POLICE, -int(min(self.H * 0.2, self.W * 0.17)), "bold"))
        c.create_text(self.W / 2, self.H * 0.57, text="AHEAD", fill="#000000",
                      font=(POLICE, -int(min(self.H * 0.14, self.W * 0.13)), "bold"))
        c.create_text(self.W / 2, self.H * 0.78, text=f"#{num} · {sec}", fill="#000000",
                      font=(POLICE, -int(min(self.H * 0.09, self.W * 0.09)), "bold"))
        return True

    # ------------------------------------------------ version 0.10 : degats et perte d'appui
    ZONES_GEO = {   # (dx1, fy1, dx2, fy2) sur la silhouette : dx en demi-largeurs, fy de l'avant (0) a l'arriere (1)
        "AV": (-0.85, -0.03, 0.85, 0.17), "AR": (-0.85, 0.83, 0.85, 1.03),
        "G": (-1.0, 0.32, -0.58, 0.68), "D": (0.58, 0.32, 1.0, 0.68),
        "AV G": (-1.0, 0.0, -0.2, 0.3), "AV D": (0.2, 0.0, 1.0, 0.3),
        "AR G": (-1.0, 0.7, -0.2, 1.0), "AR D": (0.2, 0.7, 1.0, 1.0),
    }
    FORCES = ["", "light", "medium", "heavy"]
    ZONES_EN = {"AV": "FRONT", "AV G": "FRONT L", "G": "LEFT", "AR G": "REAR L",
                "AR": "REAR", "AR D": "REAR R", "D": "RIGHT", "AV D": "FRONT R"}

    def _duree_clignote(self):
        """Version 0.11 : les degats clignotent 15 s au maximum, puis restent allumes fixes.
        Version 0.18 : 10 s au maximum (moins derangeant en course)."""
        cl = self.cfg["degats"].get("clignoter_s", 10)
        return self.DUREE_CLIGNOTE if cl <= 0 else min(float(cl), self.DUREE_CLIGNOTE)

    def _allume_degat(self, t0):
        """True = couleur vive. Clignote les 10 premieres secondes apres t0, puis reste vive."""
        if time.time() - t0 < self._duree_clignote():
            return self.clignote
        return True

    # ------------------------------------------------ version 0.19 : couleur selon la force du choc
    CORPS = "#1c232c"                      # couleur de la silhouette

    @staticmethod
    def _melange(c1, c2, a):
        """Couleur entre c1 (a = 0) et c2 (a = 1)."""
        a = max(0.0, min(1.0, a))
        v1 = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
        v2 = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
        return "#%02x%02x%02x" % tuple(round(x + (y - x) * a) for x, y in zip(v1, v2))

    def _teinte_choc(self, pct):
        """Jaune pale (petite touche) -> jaune -> orange -> rouge (gros choc), en continu."""
        etapes = ((10, "#f3e7a0"), (30, "#f1c40f"), (60, "#ff8c1a"), (85, "#ff3b3b"))
        if pct <= etapes[0][0]:
            return etapes[0][1]
        for (p1, c1), (p2, c2) in zip(etapes, etapes[1:]):
            if pct <= p2:
                return self._melange(c1, c2, (pct - p1) / (p2 - p1))
        return etapes[-1][1]

    def _couleur_zone(self, pct):
        """Sur la silhouette : une petite touche reste discrete (presque fondue dans la voiture)."""
        return self._melange(self.CORPS, self._teinte_choc(pct), 0.35 + 0.65 * min(1.0, pct / 70.0))

    def _pct_perte(self):
        return max(v.get("pct", 30.0) for v in self.degats.perte.values())

    def _teinte_perte(self, pct):
        """Perte d'appui : orange vers 30 %, rouge vif a partir de 60 %."""
        return self._melange("#ff8c1a", "#ff3b3b", (pct - 30.0) / 30.0)

    def _fond_perte(self):
        recent = max(v["t"] for v in self.degats.perte.values())
        coul = self._teinte_perte(self._pct_perte())
        return coul if self._allume_degat(recent) else self._melange("#000000", coul, 0.4)

    def _texte_perte(self):
        p = self.degats.perte
        if not p:
            return None
        pct = f" -{self._pct_perte():.0f} %"                 # version 0.19 : part d'appui perdue
        if len(p) == 2:
            return "FRONT + REAR DOWNFORCE LOSS" + pct
        return ("FRONT DOWNFORCE LOSS" if "AV" in p else "REAR DOWNFORCE LOSS") + pct

    def _texte_degats(self):
        """(texte, couleur) de l'etat des degats, ou None."""
        d = self.degats
        if not self.cfg["degats"].get("actif", True):
            return None
        if self.dans_puits:
            info = d.infos_puits(self.src)
            if info:
                return info, self.COULEURS[2]
        rep = {2: "PIT REQUIRED", 1: "REPAIR AVAILABLE"}.get(d.reparation)
        if d.zones:
            z, info = max(d.zones.items(), key=lambda kv: (kv[1]["niv"], kv[1]["t"]))
            pct = info.get("pct", d.indice_choc(info["g"]))
            txt = f"{self.ZONES_EN[z]} HIT ({self.FORCES[info['niv']]}) {pct:.0f} %"     # version 0.19
            if len(d.zones) > 1:
                txt += f" +{len(d.zones) - 1}"
            coul = self._teinte_choc(pct)
            if rep:
                txt += f" · {rep}"
                coul = self.COULEURS[3] if d.reparation == 2 else self.COULEURS[max(2, info["niv"])]
            return txt, coul
        if rep:
            return f"DAMAGE · {rep}", self.COULEURS[3] if d.reparation == 2 else self.COULEURS[2]
        return None

    def _zones_degats(self, cx, haut, bas, demi):
        """Zones frappees sur la silhouette ; aileron / becquet en rouge si l'appui est perdu."""
        if not self.cfg["degats"].get("actif", True):
            return
        c, s = self.canvas, self.echelle
        L = bas - haut
        for z, info in self.degats.zones.items():
            if not self._allume_degat(info["t"]):
                continue
            dx1, fy1, dx2, fy2 = self.ZONES_GEO[z]
            pct = info.get("pct", self.degats.indice_choc(info["g"]))
            x1, y1 = (cx + dx1 * demi) * s, (haut + fy1 * L) * s
            x2, y2 = (cx + dx2 * demi) * s, (haut + fy2 * L) * s
            self._rrect(x1, y1, x2, y2, 6 * s, fill=self._couleur_zone(pct), outline="#0b0e12")
            # version 0.19 : indice du choc sur la zone (texte fonce sur couleur vive, clair sur couleur pale)
            ecrit = "#0b0e12" if pct >= 25 else "#ffffff"
            c.create_text((x1 + x2) / 2, (y1 + y2) / 2, text=f"{pct:.0f}", fill=ecrit,
                          font=(POLICE, -max(8, int(10 * s)), "bold"))
        for k, perte in self.degats.perte.items():
            if k == "AV":       # becquet / aileron avant
                y1, y2 = haut - 7, haut + 3
            else:               # aileron arriere
                y1, y2 = bas - 3, bas + 8
            coul = self._teinte_perte(perte.get("pct", 30.0))          # version 0.19
            c.create_rectangle((cx - 1.1 * demi) * s, y1 * s, (cx + 1.1 * demi) * s, y2 * s,
                               fill=coul if self._allume_degat(perte["t"]) else "#ffffff",
                               outline=coul,
                               width=max(1, int(s)))

    def _plein_ecran_appui(self):
        """A la detection : tout le panneau clignote en rouge quelques secondes."""
        p = self.degats.perte
        if not p or not self.cfg["degats"].get("actif", True):
            return False
        recent = max(v["t"] for v in p.values())
        if time.time() - recent > self.cfg["degats"].get("plein_ecran_s", 3):
            return False
        rouge = int(time.time() * 3) % 2 == 0
        c = self.canvas
        c.create_rectangle(0, 0, self.W, self.H, fill="#ff1f1f" if rouge else "#3a0000", outline="")
        cote = "FRONT + REAR" if len(p) == 2 else ("FRONT" if "AV" in p else "REAR")
        c.create_text(self.W / 2, self.H * 0.38, text="DOWNFORCE LOSS", fill="#ffffff",
                      font=(POLICE, -int(min(self.H * 0.14, self.W * 0.1)), "bold"))
        c.create_text(self.W / 2, self.H * 0.62, text=cote, fill="#ffffff",
                      font=(POLICE, -int(min(self.H * 0.17, self.W * 0.15)), "bold"))
        return True

    def _t_piste(self):
        t = self.src.get("TrackTempCrew") or self.src.get("TrackTemp")
        return float(t) if t is not None else 30.0

    def _sortie_puits(self):
        self._diag(f"Sortie de l'emplacement : {len(self.lectures_puits)} lecture(s) d'usure, "
                   f"temperature lue : {'oui' if self.lecture_temp_puits else 'non'}")
        if not self.lectures_puits:
            self._message("Stop without an iRacing reading", 6)
            self._diag(f"  usure lue au depart       : {self._fmt(lire_usure_reelle(self.src))}")
        # ----- temperature : comparer l'estimation a la lecture d'iRacing
        if self.lecture_temp_puits and sum(self.modele.cumul.values()) > 0:
            diag_t = self.temp.calibrer(self.lecture_temp_puits, self._t_piste())
            if diag_t:
                self._journaliser_temp(diag_t)
        m = self.modele
        lectures = self.lectures_puits
        stress = sum(m.cumul.values())
        if lectures and stress > 0:
            usee = lectures[0]
            # Une seule lecture a ~100 % = pneus neufs, pas une mesure d'usure
            if not (len(lectures) == 1 and min(usee.values()) > 99.0):
                diag = m.calibrer(usee)
                if diag:
                    self.calibs[self.cle] = dict(m.export_calib(), temp=self.temp.export_calib())
                    if self.ecarts_bandes:
                        self.calibs[self.cle]["bandes"] = self.ecarts_bandes
                    sauver_json(F_CALIB, self.calibs)
                    self._journaliser(diag)
                    ecart = max(abs(diag["estime"][p] - diag["reel"][p]) for p in PNEUS)
                    self._message(f"Recalibrated: max gap {ecart:.1f} %", 6)
                    self._diag(f"Recalibre : ecart max {ecart:.1f} %")
                else:
                    self._diag("Pas de recalibrage : usure trop faible depuis le dernier arret")
        depart = lectures[-1] if lectures else (self.lecture_avant_puits or None)
        m.nouveau_relais(depart)
        self.niveau = {p: 0 for p in PNEUS}
        neufs = bool(depart) and min(depart.values()) > 99.0
        self.temp.nouveau_relais(self._t_piste(), pneus_neufs=neufs)
        if self.cle in self.calibs:
            self.calibs[self.cle]["temp"] = self.temp.export_calib()
        elif self.temp.a:
            self.calibs[self.cle] = dict(m.export_calib(), temp=self.temp.export_calib())
        if self.cle in self.calibs and self.ecarts_bandes:
            self.calibs[self.cle]["bandes"] = self.ecarts_bandes
        sauver_json(F_CALIB, self.calibs)

    def _journaliser(self, diag):
        nouveau = not os.path.exists(F_JOURNAL)
        with open(F_JOURNAL, "a", newline="", encoding="utf-8") as f:
            w = csv.writer(f, delimiter=";")
            if nouveau:
                w.writerow(["date", "voiture", "piste", "tours"] +
                           [f"{p}_estime" for p in PNEUS] + [f"{p}_reel" for p in PNEUS])
            w.writerow([datetime.now().strftime("%Y-%m-%d %H:%M"), self.voiture, self.piste,
                        diag["tours"]] +
                       [f"{diag['estime'][p]:.1f}" for p in PNEUS] +
                       [f"{diag['reel'][p]:.1f}" for p in PNEUS])

    def _journaliser_temp(self, diag):
        nouveau = not os.path.exists(F_JOURNAL_TEMP)
        with open(F_JOURNAL_TEMP, "a", newline="", encoding="utf-8") as f:
            w = csv.writer(f, delimiter=";")
            if nouveau:
                w.writerow(["date", "voiture", "piste", "piste_C"] +
                           [f"{p}_estime_C" for p in PNEUS] + [f"{p}_reel_C" for p in PNEUS])
            w.writerow([datetime.now().strftime("%Y-%m-%d %H:%M"), self.voiture, self.piste,
                        f"{self._t_piste():.1f}"] +
                       [f"{(diag['estime'][p] or 0):.1f}" for p in PNEUS] +
                       [f"{diag['reel'][p]:.1f}" for p in PNEUS])

    # ---------------------------------------------------------------- alertes
    def _niveau_de(self, pct, actuel):
        s = self.cfg["alertes"]
        seuils = [s["seuil_jaune"], s["seuil_orange"], s["seuil_rouge"]]
        n = 0
        for i, seuil in enumerate(seuils):
            # hysteresis de 1 % pour eviter les bips en rafale
            limite = seuil + (1.0 if actuel > i else 0.0)
            if pct < limite:
                n = i + 1
        return n

    def _alertes(self):
        if not self.modele or self.dans_puits:
            return
        maint = time.time()
        est = self.modele.estimation(self.src)
        a = self.cfg["alertes"]
        for p in PNEUS:
            n = self._niveau_de(est[p], self.niveau[p])
            if n > self.niveau[p]:
                self.sons.bip(self.NIVEAUX[n])
                if n >= a["voix_a_partir_du_niveau"]:
                    self.sons.dire(f"{NOMS_FR[p]} tyre, {int(est[p])} percent")
                self.dernier_rappel[p] = maint
            elif n == 3 and maint - self.dernier_rappel[p] > a["rappel_rouge_secondes"]:
                self.sons.bip("rouge")
                self.dernier_rappel[p] = maint
            self.niveau[p] = n
            self._alerte_temperature(p, maint)
            # blocage / patinage : donnees reelles, alerte instantanee
            for genre, actif in (("blocage", self.modele.blocage[p]),
                                 ("patinage", self.modele.patinage[p])):
                if actif and a[f"alerte_{genre}"] and maint - self.dernier_glisse[p] > 1.5:
                    self.sons.bip(genre)
                    self.dernier_glisse[p] = maint
                    self.flash_glisse[p] = ({"blocage": "LOCK-UP", "patinage": "WHEELSPIN"}[genre], maint + 0.6)

    def _alerte_temperature(self, p, maint):
        t = self.cfg["temperature"]
        T = self.temp.T[p]
        if T is None or not any(self.temp.facteurs(self._t_piste())):
            return
        etat = self.etat_temp[p]
        # hysteresis de 2 degres
        # surchauffe seulement si elle dure (evite les fausses alertes en virage)
        if T > t["seuil_surchauffe"] + (-2 if etat == 2 else 0):
            if self.debut_chaud[p] is None:
                self.debut_chaud[p] = maint
            dure = maint - self.debut_chaud[p] >= t["duree_min_surchauffe_s"]
            nouvel = 2 if (dure or etat == 2) else 1
        else:
            self.debut_chaud[p] = None
            if T < t["seuil_froid"] + (2 if etat == 0 else 0):
                nouvel = 0
            else:
                nouvel = 1
        if nouvel == 2 and t["alerte_surchauffe"]:
            if etat != 2 or maint - self.rappel_chaud[p] > t["rappel_surchauffe_secondes"]:
                self.sons.bip("surchauffe")
                if etat != 2:
                    self.sons.dire(f"{NOMS_FR[p]} tyre overheating, {int(T)} degrees")
                self.rappel_chaud[p] = maint
        self.etat_temp[p] = nouvel
        if self.attente_chauffe and all(self.etat_temp[q] >= 1 for q in PNEUS) \
                and all(self.temp.T[q] is not None for q in PNEUS):
            self.attente_chauffe = False
            if t["annonce_pneus_en_temperature"]:
                self.sons.bip("temperature_ok")
                self.sons.dire("Tyres up to temperature")

    # ---------------------------------------------------------------- dessin
    def _rrect(self, x1, y1, x2, y2, r, **kw):
        """Rectangle a coins arrondis."""
        r = min(r, (x2 - x1) / 2, (y2 - y1) / 2)
        pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
               x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
        return self.canvas.create_polygon(pts, smooth=True, **kw)

    def _coul_temp(self, T):
        t = self.cfg["temperature"]
        if T is None:
            return self.GRIS
        if T < t["seuil_froid"]:
            return "#3fa9f5"          # froid
        if T < t["seuil_froid"] + 15:
            return "#5fd4e6"          # tiede
        if T < t["seuil_surchauffe"] - 5:
            return "#2ecc71"          # dans la fenetre
        if T < t["seuil_surchauffe"]:
            return "#ff8c1a"          # limite
        return "#ff3b3b"              # surchauffe

    def _temp_visible(self, p):
        return (self.temp is not None and self.temp.T[p] is not None
                and any(self.temp.facteurs(self._t_piste())))

    def _etat_pneu(self, p, est, maint):
        """Couleurs communes aux deux modes."""
        n = self.niveau[p]
        remplissage = self.COULEURS[n]
        if n == 3 and self.clignote and self._clign_actif(("rouge", p)):
            remplissage = "#5a1010"
        glisse, fin = self.flash_glisse[p]
        et = self.etat_temp[p] if self._temp_visible(p) else 1
        if maint < fin:
            bord, ep = "#ffffff", 4
        elif et == 2:
            # version 0.18 : clignote 10 s, puis bord rouge fixe
            clign = self._clign_actif(("chaud", p))
            bord, ep = ("#ffffff" if clign and not self.clignote else "#ff3b3b"), 4
        elif et == 0:
            bord, ep = "#3fa9f5", 3
        else:
            bord, ep = self.TRAIT, 2
        return n, remplissage, bord, ep, (glisse if maint < fin else "")

    def _pneu(self, p, x, y, w, h, est, maint, chiffre=False):
        """Pneu vu de dessus = jauge qui se vide du haut vers le bas."""
        c, s = self.canvas, self.echelle
        n, remp, bord, ep, glisse = self._etat_pneu(p, est, maint)
        X, Y, W, H = x * s, y * s, w * s, h * s
        self._rrect(X, Y, X + W, Y + H, 7 * s, fill="#232a33", outline="")
        niv = max(0.0, min(1.0, est[p] / 100.0))
        if niv > 0:
            haut = Y + H - H * niv
            self._rrect(X, haut, X + W, Y + H, 7 * s, fill=remp, outline="")
        # reperes 25/50/75 % (sauf en mode compact ou le chiffre est dans le pneu)
        for k in (range(1, 4) if not chiffre else ()):
            yy = Y + H * k / 4
            c.create_line(X + 3 * s, yy, X + W - 3 * s, yy, fill="#0d1014", width=max(1, int(s)))
        self._rrect(X, Y, X + W, Y + H, 7 * s, fill="", outline=bord, width=ep * s)
        if chiffre:
            f = (POLICE, int(17 * s), "bold")
            c.create_text(X + W / 2 + 1.5 * s, Y + H / 2 + 1.5 * s, text=f"{est[p]:.0f}", fill="#000", font=f)
            c.create_text(X + W / 2, Y + H / 2, text=f"{est[p]:.0f}", fill="#fff", font=f)
        return n, glisse

    # --------------------------------------------------- silhouettes par categorie
    CATEGORIES = {"gt": "GT (GT3, GT4, Porsche Cup)", "proto": "Prototype (GTP, LMP)",
                  "formule": "Single-seater (Formula, IndyCar)", "stock": "Stock car (NASCAR)"}
    MOTS_FORMULE = ("formula", "formule", "dallara", "indycar", "ir18", "ir-18", "ir-01", "ir01",
                    "skip barber", "pro mazda", "usf", "fr2.0", "f4", "f3", "f1 ", "mercedes w1",
                    "mp4", " w12 ", " w13 ", "fw31", "ff1600", "f1600", "lotus 49", "lotus 79", "vee", "super formula",
                    "tatuus", "pm-18", "pm18", "sf23", "sf 23")
    MOTS_PROTO = ("lmp", "gtp", "prototype", "dpi", "963", "v-series.r", "arx-06", "arx06", "lmdh",
                  "radical", "ligier", "p217", "p320", "p325", "oreca", "hpd", "riley", "m hybrid", "hypercar", "499p")
    MOTS_STOCK = ("nascar", "arca", "late model", "street stock", "modified", "legends",
                  "truck", "xfinity", "stock car", "cup series", "next gen")

    @classmethod
    def categorie_de(cls, nom):
        n = f" {(nom or '').lower()} "
        if any(m in n for m in cls.MOTS_STOCK):
            return "stock"
        if any(m in n for m in cls.MOTS_PROTO):
            return "proto"
        if any(m in n for m in cls.MOTS_FORMULE):
            return "formule"
        return "gt"

    def _categorie(self):
        choix = self.cfg["affichage"].get("silhouette", "auto")
        return choix if choix in self.CATEGORIES else self.categorie_de(self.voiture)

    def _choisir_silhouette(self, choix):
        self.cfg["affichage"]["silhouette"] = choix
        sauver_json(F_CONFIG, self.cfg)
        nom = "automatic" if choix == "auto" else self.CATEGORIES[choix].split(" (")[0]
        self._message(f"Outline: {nom}", 3)

    def _voiture(self, cx, haut, bas, demi):
        """Silhouette vue de dessus selon la categorie de la voiture."""
        c, s = self.canvas, self.echelle
        L = bas - haut
        P = lambda dx, fy: ((cx + dx * demi) * s, (haut + fy * L) * s)
        sym = lambda moitie: moitie + [(-dx, fy) for dx, fy in reversed(moitie)]
        corps = dict(smooth=True, fill="#1c232c", outline="#3a4350", width=max(1, int(1.5 * s)))
        detail = "#3a4350"
        sombre = "#0b0e12"

        def poly(pts, **kw):
            c.create_polygon([v for dx, fy in pts for v in P(dx, fy)], **kw)

        def barre(dx, fy1, fy2):          # aileron : rectangle centre
            x1, y1 = P(-dx, fy1)
            x2, y2 = P(dx, fy2)
            c.create_rectangle(x1, y1, x2, y2, fill=detail, outline="")

        cat = self._categorie()
        if cat == "formule":
            # bras de suspension vers les roues (passent sous les pneus)
            for fy in (0.2, 0.24, 0.76, 0.8):
                x1, y1 = P(-1.6, fy)
                x2, y2 = P(1.6, fy)
                c.create_line(x1, y1, x2, y2, fill=detail, width=max(1, int(2 * s)))
            barre(1.75, -0.03, 0.01)                         # aileron avant large
            poly(sym([(0.1, 0.0), (0.18, 0.12), (0.28, 0.3), (0.35, 0.4), (0.7, 0.5),
                      (0.72, 0.66), (0.4, 0.8), (0.28, 0.95)]), **corps)
            # baquet + halo
            self._rrect((cx - 0.22 * demi) * s, (haut + 0.33 * L) * s,
                        (cx + 0.22 * demi) * s, (haut + 0.5 * L) * s, 5 * s, fill=sombre, outline=detail)
            x1, y1 = P(-0.3, 0.3)
            x2, y2 = P(0.3, 0.4)
            c.create_arc(x1, y1, x2, y2 + (y2 - y1), start=0, extent=180, style="arc",
                         outline="#5c6670", width=max(1, int(2 * s)))
            barre(0.85, 0.95, 1.02)                          # aileron arriere
        elif cat == "proto":
            poly(sym([(0.75, 0.0), (1.05, 0.06), (1.1, 0.3), (0.82, 0.42), (0.85, 0.6),
                      (1.1, 0.7), (1.1, 0.94), (0.95, 1.0)]), **corps)
            # habitacle avance + aileron de requin jusqu'a l'arriere
            self._rrect((cx - 0.42 * demi) * s, (haut + 0.28 * L) * s,
                        (cx + 0.42 * demi) * s, (haut + 0.5 * L) * s, 9 * s, fill=sombre, outline=detail)
            x1, y1 = P(0, 0.5)
            x2, y2 = P(0, 0.98)
            c.create_line(x1, y1, x2, y2, fill="#5c6670", width=max(1, int(3 * s)))
            barre(1.15, 0.98, 1.04)
        elif cat == "stock":
            poly(sym([(0.7, 0.0), (0.95, 0.04), (1.0, 0.2), (1.0, 0.8), (0.97, 0.96), (0.8, 1.0)]),
                 **corps)
            # pare-brise, toit, lunette arriere, becquet
            poly(sym([(0.55, 0.3), (0.78, 0.38)]), fill=sombre, outline="")
            self._rrect((cx - 0.72 * demi) * s, (haut + 0.38 * L) * s,
                        (cx + 0.72 * demi) * s, (haut + 0.68 * L) * s, 6 * s, fill="#252d38", outline=detail)
            poly(sym([(0.78, 0.68), (0.6, 0.78)]), fill=sombre, outline="")
            barre(0.95, 0.97, 1.01)
            # numero sur le toit
            x1, y1 = P(-0.3, 0.45)
            x2, y2 = P(0.3, 0.61)
            c.create_oval(x1, y1, x2, y2, fill="#e9edf1", outline="")
        else:  # gt
            poly([(-0.45, 0.0), (0.45, 0.0), (0.85, 0.12), (1.0, 0.3), (0.92, 0.5),
                  (1.0, 0.72), (0.95, 0.95), (0.8, 1.0), (-0.8, 1.0), (-0.95, 0.95),
                  (-1.0, 0.72), (-0.92, 0.5), (-1.0, 0.3), (-0.85, 0.12)], **corps)
            self._rrect((cx - 0.55 * demi) * s, (haut + 0.38 * L) * s,
                        (cx + 0.55 * demi) * s, (haut + 0.62 * L) * s, 8 * s,
                        fill=sombre, outline=detail)
            c.create_rectangle((cx - 1.25 * demi) * s, (haut - 4) * s, (cx + 1.25 * demi) * s, haut * s,
                               fill=detail, outline="")
            c.create_rectangle((cx - 1.35 * demi) * s, (bas - 2) * s, (cx + 1.35 * demi) * s, (bas + 5) * s,
                               fill=detail, outline="")

    def _entete(self, compact):
        c, s = self.canvas, self.echelle
        f = lambda t: (POLICE, int(t * s), "bold")
        h = 24 if compact else 30
        fin_titre = 0
        # version 0.12 : le nom complet avec le simulateur, pour ne pas confondre avec la version LMU
        if self.demo:
            c.create_rectangle(0, 0, self.W, h * s, fill="#ff8c1a", outline="")
            if compact:
                c.create_text(10 * s, h / 2 * s, anchor="w", text="for iRacing",   # version 0.13: the orange bar shows demo mode
                              fill="#111", font=f(10))
            else:
                t = c.create_text(10 * s, h / 2 * s, anchor="w", text="DEMO · PapaBinZ Tire/Damage",
                                  fill="#111", font=f(9))
                t = c.create_text(c.bbox(t)[2] + 4 * s, h / 2 * s, anchor="w", text="for iRacing",
                                  fill="#ffffff", font=f(10))
                fin_titre = c.bbox(t)[2]
        else:
            c.create_rectangle(0, 0, self.W, h * s, fill=self.PANNEAU, outline="")
            connecte = self.modele is not None
            c.create_oval(10 * s, (h / 2 - 4.5) * s, 19 * s, (h / 2 + 4.5) * s,
                          fill="#2ecc71" if connecte else "#ff3b3b", outline="")
            x = 25 * s
            if not compact:
                t = c.create_text(x, h / 2 * s, anchor="w", text="PapaBinZ Tire/Damage",
                                  fill="#5fd4e6" if connecte else self.GRIS, font=f(9))
                x = c.bbox(t)[2] + 4 * s
            t = c.create_text(x, h / 2 * s, anchor="w", text="for iRacing",
                              fill=self.TEXTE, font=f(10))
            fin_titre = c.bbox(t)[2]
        # boutons cliquables : [ - ] [ + ] [ SON / MUET ]
        self.boutons = []
        bh = h - 8
        y1 = 4
        x = (self.W / s) - 6
        defs = [("MUTE" if self.sons.muet else "SOUND", 50, self._basculer_muet, self.sons.muet),
                ("+", 22, lambda: self._zoom(0.05), False),
                ("–", 22, lambda: self._zoom(-0.05), False)]
        for txt, bw, action, actif in defs:
            x1 = x - bw
            fond = "#ff3b3b" if actif else ("#e0761a" if self.demo else "#232a33")
            self._rrect(x1 * s, y1 * s, x * s, (y1 + bh) * s, 5 * s, fill=fond,
                        outline="#111" if self.demo else "#3a4350")
            c.create_text((x1 + bw / 2) * s, (y1 + bh / 2) * s, text=txt,
                          fill="#ffffff" if actif or not self.demo else "#111", font=f(9 if len(txt) > 1 else 12))
            self.boutons.append((x1 * s, y1 * s, x * s, (y1 + bh) * s, action))
            x = x1 - 4
        tp = self.src.get("TrackTempCrew") if self.modele else None
        if tp is not None and not compact:
            t = c.create_text((x - 6) * s, h / 2 * s, anchor="e", text=f"Track {tp:.0f}°C",
                          fill="#111" if self.demo else self.GRIS, font=f(9))
            if c.bbox(t)[0] < fin_titre + 6 * s:      # pas assez de place a cote du nom : on cache
                c.delete(t)

    def _dessiner(self):
        c, s = self.canvas, self.echelle
        c.delete("all")
        if self._plein_ecran_incident():
            return
        if self.modele and self._plein_ecran_appui():
            return
        compact = self.mode == "compact"
        self._entete(compact)
        if not self.modele:
            c.create_text(self.W / 2, self.H / 2, text="Waiting for iRacing...",
                          fill=self.GRIS, font=(POLICE, int(12 * s), "bold"))
            return
        est = self.modele.estimation(self.src)
        maint = time.time()
        if compact:
            self._dessiner_compact(est, maint)
        else:
            self._dessiner_detaille(est, maint)

    def _dessiner_compact(self, est, maint):
        c, s = self.canvas, self.echelle
        self._voiture(115, 46, 214, 34)
        self._zones_degats(115, 46, 214, 34)
        pos = {"LF": (24, 44), "RF": (162, 44), "LR": (24, 140), "RR": (162, 140)}
        for p in PNEUS:
            x, y = pos[p]
            self._pneu(p, x, y, 44, 78, est, maint, chiffre=True)
        if self.dans_puits:
            txt = "IN THE PITS"
        else:
            tp = self.src.get("TrackTempCrew")
            txt = f"Stint {self.modele.tours_relais} laps · " + (f"Track {tp:.0f}°C" if tp is not None
                                                                else self.modele.etat_calibration())
        msg, fin = self.message
        perte = self._texte_perte() if self.cfg["degats"].get("actif", True) else None
        dg = self._texte_degats()
        if perte:
            fond = self._fond_perte()
            c.create_rectangle(4 * s, 226 * s, self.W - 4 * s, 246 * s, fill=fond, outline="")
            txt, coul = perte, "#ffffff"
        elif maint < fin:
            txt, coul = msg, "#5fd4e6"
        elif dg:
            txt, coul = dg
        else:
            coul = self.GRIS
        c.create_text(self.W / 2, 236 * s, text=txt, fill=coul,
                      font=(POLICE, int(8 * s), "bold"))

    def _dessiner_detaille(self, est, maint):
        c, s = self.canvas, self.echelle
        f = lambda t, gras=True: (POLICE, int(t * s), "bold" if gras else "normal")
        self._voiture(200, 50, 262, 34)
        self._zones_degats(200, 50, 262, 34)
        tw, th = 30, 64
        pneus = {"LF": (134, 64), "RF": (236, 64), "LR": (134, 184), "RR": (236, 184)}
        rouge = self.cfg["alertes"]["seuil_rouge"]
        restants = self.modele.tours_restants(rouge, self.src) if not self.dans_puits else None
        for p in PNEUS:
            x, y = pneus[p]
            n, glisse = self._pneu(p, x, y, tw, th, est, maint)
            gauche = p[0] == "L"
            # etiquette sous le pneu
            c.create_text((x + tw / 2) * s, (y + th + 10) * s, text=self.ABREV[p],
                          fill=self.GRIS, font=f(8))
            # bloc d'infos a l'exterieur de la voiture
            bx = (x - 10) if gauche else (x + tw + 10)
            ancre = "e" if gauche else "w"
            coul = self.COULEURS[n] if n else self.TEXTE
            if n == 3 and self.clignote and self._clign_actif(("rouge", p)):
                coul = "#ffffff"
            c.create_text(bx * s, (y + 14) * s, anchor=ancre, text=f"{est[p]:.0f}%",
                          fill=coul, font=f(26))
            # temperature moyenne + 3 bandes
            T = self.temp.T[p] if self._temp_visible(p) else None
            c.create_text(bx * s, (y + 42) * s, anchor=ancre,
                          text=f"{T:.0f} °C" if T is not None else "-- °C",
                          fill=self._coul_temp(T), font=f(12))
            larg = 90
            x0 = bx - larg if gauche else bx
            ecarts = (self.ecarts_bandes or {}).get(p) or [0.0, 0.0, 0.0]
            for k in range(3):
                Tb = None if T is None else T + ecarts[k]
                xa = x0 + k * larg / 3
                c.create_rectangle((xa + 1) * s, (y + 54) * s, (xa + larg / 3 - 1) * s, (y + 62) * s,
                                   fill=self._coul_temp(Tb), outline="")
            ext_g = "EXT" if gauche else "INT"
            ext_d = "INT" if gauche else "EXT"
            c.create_text(x0 * s, (y + 70) * s, anchor="w", text=ext_g, fill="#5c6670", font=f(7, False))
            c.create_text((x0 + larg) * s, (y + 70) * s, anchor="e", text=ext_d, fill="#5c6670", font=f(7, False))
            # tours restants avant le rouge
            if glisse:
                l1, l2, c1 = glisse, "", "#ffffff"
            elif n == 3:
                l1, l2, c1 = "IN THE RED", "change at the next stop", self.COULEURS[3]
            elif restants and restants.get(p) is not None:
                l1, l2, c1 = f"~ {restants[p]:.0f} laps", "before red", self.TEXTE
            else:
                l1, l2, c1 = "laps: --", "after 1 full lap", self.GRIS
            c.create_text(bx * s, (y + 82) * s, anchor=ancre, text=l1, fill=c1, font=f(11))
            if l2:
                c.create_text(bx * s, (y + 95) * s, anchor=ancre, text=l2, fill=self.GRIS, font=f(7, False))

        # pied de page
        y1, y2 = 306, 326
        c.create_line(10 * s, 292 * s, self.W - 10 * s, 292 * s, fill=self.TRAIT)
        perte = self._texte_perte() if self.cfg["degats"].get("actif", True) else None
        dg = self._texte_degats()
        if perte:
            fond = self._fond_perte()
            c.create_rectangle(4 * s, 295 * s, self.W - 4 * s, self.H - 3, fill=fond, outline="")
            c.create_text(self.W / 2, 309 * s, text=perte, fill="#ffffff", font=f(15))
            c.create_text(self.W / 2, 328 * s, text=(dg[0] if dg else "estimated from ride height"),
                          fill="#ffffff", font=f(8, False))
            return
        etat = "IN THE PITS · iRacing reading" if self.dans_puits else self.modele.etat_calibration()
        coul_etat = self.GRIS
        if dg:
            etat, coul_etat = dg
        c.create_text(12 * s, y1 * s, anchor="w", text=etat, fill=coul_etat, font=f(9))
        if not dg:
            c.create_text(self.W - 12 * s, y1 * s, anchor="e",
                          text=f"Stint: {self.modele.tours_relais} lap{'s' if self.modele.tours_relais != 1 else ''}",
                          fill=self.GRIS, font=f(9))
        msg, fin = self.message
        if maint < fin:
            c.create_text(12 * s, y2 * s, anchor="w", text=msg, fill="#5fd4e6", font=f(9))
        else:
            info = f"{self.CATEGORIES[self._categorie()].split(' (')[0]} · {self.piste}"[:34]
            if not self.ecarts_bandes:
                info = "Tread °C bands: real after the 1st stop"
            c.create_text(12 * s, y2 * s, anchor="w", text=info, fill="#5c6670", font=f(8, False))
            if self.cfg["degats"].get("actif", True) and self.cfg["degats"].get("perte_appui", True):
                c.create_text(self.W - 12 * s, y2 * s, anchor="e", text=self.degats.etat_apprentissage(),
                              fill="#5c6670", font=f(8, False))

if __name__ == "__main__":
    demo = "--demo" in sys.argv
    if demo:
        # la demo a ses propres fichiers : elle ne melange jamais ses donnees aux vraies
        F_CALIB = os.path.join(DOSSIER, "demo_calibrations.json")
        F_JOURNAL = os.path.join(DOSSIER, "demo_journal_calibration.csv")
        F_JOURNAL_TEMP = os.path.join(DOSSIER, "demo_journal_temperature.csv")
        F_APPUI = os.path.join(DOSSIER, "demo_appui_appris.json")
    auto = "--auto" in sys.argv
    sortie_sans_console(DOSSIER)
    verrou = None
    if not demo:
        verrou = verrou_instance(47832)            # une seule copie a la fois
        if verrou is None:
            avertir_deja_ouvert("PapaBinZ Tire/Damage Overlay")
            sys.exit(0)
    Overlay(demo=demo, auto=auto).demarrer()
