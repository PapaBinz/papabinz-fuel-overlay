# -*- coding: utf-8 -*-
"""
Infos de session d'iRacing (liste des voitures, longueur de piste), lues a part (0.3.10).

iRacing reecrit ce texte pendant la seance : une lecture peut alors ne rien donner un court instant.
- La lecture se fait dans un fil separe : l'affichage n'attend jamais.
- Une lecture ratee ne remplace jamais la derniere bonne lecture ; on reessaie peu apres.
Lecture seule du SDK officiel (pyirsdk). Rien n'est envoye a iRacing.
"""
import threading
import time

from compteur_x import limite


class InfosSession:
    CADENCE_S = 5.0
    REESSAI_S = 0.5

    def __init__(self):
        self.numeros, self.pace, self.info = {}, set(), {}
        self.voiture = self.piste = ""
        self.types = {}                      # Radio : {numero de session: "Race" / "Practice"...}
        self.tours_total = {}                # 0.5 : {numero de session: tours, ou None si illimites}
        self.longueur_km = None
        self.boite = self.limite_ms = self.capacite = None     # 0.4 : ma boite, vitesse des puits, reservoir
        self.temps_classe = {}               # 0.6 : {voiture: tour estime de sa classe, en secondes}
        self.vent = "?"
        self.limites_x = (None, None, None)  # 0.8.5 : exclusion, premier seuil, seuils suivants
        self.rates = 0                       # lectures ratees (pour diagnostic.txt)
        self.actif = False                   # leve par l'overlay quand iRacing repond
        self._reveil = threading.Event()

    def demarrer(self):
        threading.Thread(target=self._boucle, daemon=True).start()

    def connexion(self, ok):
        if ok and not self.actif:
            self._reveil.set()               # nouvelle connexion : lire tout de suite
        self.actif = ok

    def _boucle(self):
        import irsdk
        ir, ouvert = irsdk.IRSDK(), False
        while True:
            attente = self.REESSAI_S
            try:
                if not self.actif:
                    if ouvert:
                        ir.shutdown()
                        ouvert = False
                else:
                    if not ouvert:
                        ouvert = bool(ir.startup())
                    if ouvert:
                        a, b = self._piste(ir["WeekendInfo"]), self._voitures(ir["DriverInfo"])
                        for x in (ir["SessionInfo"] or {}).get("Sessions") or []:
                            self.types[x["SessionNum"]] = str(x.get("SessionType") or "")
                            n = str(x.get("SessionLaps") or "").split()
                            self.tours_total[x["SessionNum"]] = int(n[0]) if n and n[0].isdigit() and 0 < int(n[0]) < 32767 else None
                        if a and b:
                            attente = self.CADENCE_S
                        else:
                            self.rates += 1
            except Exception:
                self.rates += 1
            self._reveil.wait(attente)
            self._reveil.clear()

    def _piste(self, wi):
        if not wi:
            return False
        txt = str(wi["TrackLength"]).strip().lower()
        val = float(txt.split()[0].replace(",", "."))
        if "mi" in txt:
            val *= 1.609344
        if not 0.3 < val < 30:
            return False
        nom = f'{wi.get("TrackDisplayName") or ""} - {wi.get("TrackConfigName") or ""}'.strip(" -")
        self.vent = f'{wi.get("TrackWindDir", "?")} / {(wi.get("WeekendOptions") or {}).get("WindDirection", "?")}'
        try:
            t = str(wi.get("TrackPitSpeedLimit") or "").lower().split()
            x = float(t[0].replace(",", ".")) / (2.23694 if "mph" in t[1] else 3.6)
            self.limite_ms = x if 5 < x < 60 else None
        except (IndexError, ValueError):
            self.limite_ms = None
        o = wi.get("WeekendOptions") or {}
        self.limites_x = tuple(limite(o.get(k)) for k in
                               ("IncidentLimit", "IncidentWarningInitialLimit", "IncidentWarningSubsequentLimit"))
        self.longueur_km, self.piste = val, nom
        return True

    def _voitures(self, di):
        if not di or not di.get("Drivers"):
            return False
        num, pace, info, voiture, est = {}, set(), {}, "", {}
        for d in di["Drivers"]:
            i = d["CarIdx"]
            num[i] = str(d.get("CarNumber", i))
            info[i] = " ".join(str(d.get(c) or "") for c in ("CarScreenName", "CarPath", "CarClassShortName"))
            try:
                x = float(d.get("CarClassEstLapTime") or 0)
                if x > 5:
                    est[i] = x
            except (TypeError, ValueError):
                pass
            if d.get("CarIsPaceCar") or d.get("IsSpectator"):
                pace.add(i)
            if i == di.get("DriverCarIdx"):
                voiture = str(d.get("CarScreenName") or "")
        self.numeros, self.pace, self.info, self.temps_classe = num, pace, info, est
        try:
            x = float(di.get("DriverPitTrkPct"))
            self.boite = x if 0 <= x <= 1 else None
        except (TypeError, ValueError):
            self.boite = None
        try:
            pct = float(di.get("DriverCarMaxFuelPct") or 1.0)
            self.capacite = float(di["DriverCarFuelMaxLtr"]) * (pct if 0 < pct <= 1 else 1.0)
        except (KeyError, TypeError, ValueError):
            self.capacite = None
        if voiture:
            self.voiture = voiture
        return True
