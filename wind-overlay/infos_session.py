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


class InfosSession:
    CADENCE_S = 5.0
    REESSAI_S = 0.5

    def __init__(self):
        self.numeros, self.pace, self.info = {}, set(), {}
        self.voiture = self.piste = ""
        self.longueur_km = None
        self.vent = "?"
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
        self.longueur_km, self.piste = val, nom
        return True

    def _voitures(self, di):
        if not di or not di.get("Drivers"):
            return False
        num, pace, info, voiture = {}, set(), {}, ""
        for d in di["Drivers"]:
            i = d["CarIdx"]
            num[i] = str(d.get("CarNumber", i))
            info[i] = " ".join(str(d.get(c) or "") for c in ("CarScreenName", "CarPath", "CarClassShortName"))
            if d.get("CarIsPaceCar") or d.get("IsSpectator"):
                pace.add(i)
            if i == di.get("DriverCarIdx"):
                voiture = str(d.get("CarScreenName") or "")
        self.numeros, self.pace, self.info = num, pace, info
        if voiture:
            self.voiture = voiture
        return True
