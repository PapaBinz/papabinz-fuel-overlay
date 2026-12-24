# -*- coding: utf-8 -*-
"""
Aspiration derriere la voiture devant (lecture seule du SDK officiel).

- Voiture devant : la plus proche devant vous sur le tour (CarIdxLapDistPct), sur la piste
  (CarIdxTrackSurface = 3), hors des puits (CarIdxOnPitRoad), voiture de securite exclue.
- Ecart en metres = difference de position sur le tour x longueur officielle de la piste.
  Ecart en secondes = metres / votre vitesse (Speed).
- Niveau : forte sous 0,35 s, faible sous 1,0 s, sinon air libre (reglable dans config.json).
  Pas d'aspiration si une voiture roule a cote de vous (CarLeftRight) : vous n'etes pas derriere.
- Gain de vitesse : l'overlay apprend votre vitesse en air libre a chaque endroit du tour
  (200 tranches), puis compare quand vous etes dans l'aspiration. Gain mesure, pas invente ;
  il faut d'abord au moins un tour en air libre.

iRacing ne donne PAS le decalage lateral exact derriere la voiture devant ni une valeur
d'aspiration : le niveau est une estimation d'apres l'ecart.
"""
import time

DEFAUT_ASPIRATION = {
    "actif": True,
    "forte_s": 0.35,
    "faible_s": 1.0,
    "vitesse_min_kmh": 100,
    "air_libre_s": 2.0,
}
TRANCHES = 200
HORS_PISTE = 0                 # irsdk_TrkLoc.off_track
SUR_PISTE = 3                  # irsdk_TrkLoc.on_track
COTE_A_COTE = (2, 3, 4, 5, 6)  # irsdk_CarLeftRight : voiture a gauche, a droite, des deux cotes...


class Aspiration:
    def __init__(self, reglages):
        self.r = reglages
        self.reinitialiser()

    def reinitialiser(self):
        self.ref = [None] * TRANCHES      # vitesse en air libre (m/s) par tranche du tour
        self.gain = None                  # km/h, lisse
        self.etat = None
        self._devant = (None, 0.0)        # 0.3.10 : derniere voiture suivie, et quand elle etait sur la piste
        self._niveau = 0
        self._lent = False

    def mesurer(self, src, longueur_km, pace=()):
        """Retourne un dict : niveau 0/1/2, ecart_s, ecart_m, idx devant, cote_a_cote, gain_kmh."""
        e = {"niveau": 0, "ecart_s": None, "ecart_m": None, "idx": None, "cote_a_cote": False,
             "gain_kmh": None, "lent": False}
        moi = src.get("PlayerCarIdx")
        pcts = src.get("CarIdxLapDistPct")
        surf = src.get("CarIdxTrackSurface")
        puits = src.get("CarIdxOnPitRoad")
        v = src.get("Speed") or 0.0
        if moi is None or not pcts or not longueur_km or moi >= len(pcts):
            self.etat = e
            return e
        mon_pct = pcts[moi]
        if mon_pct is None or mon_pct < 0:
            self.etat = e
            return e
        L = longueur_km * 1000.0
        maint = time.time()
        meilleur = None
        for i, p in enumerate(pcts):
            if i == moi or p is None or p < 0 or i in pace:
                continue
            if surf and i < len(surf) and surf[i] != SUR_PISTE:
                # roues hors piste un court instant (vibreur, chicane) : on garde la voiture deja suivie
                if not (surf[i] == HORS_PISTE and i == self._devant[0] and maint - self._devant[1] < 1.5):
                    continue
            if puits and i < len(puits) and puits[i]:
                continue
            d = (p - mon_pct) % 1.0
            if 0 < d < 0.5 and (meilleur is None or d < meilleur[0]):
                meilleur = (d, i)
        lr = src.get("CarLeftRight")
        e["cote_a_cote"] = lr in COTE_A_COTE
        if meilleur:
            e["ecart_m"] = meilleur[0] * L
            e["idx"] = meilleur[1]
            if not surf or meilleur[1] >= len(surf) or surf[meilleur[1]] == SUR_PISTE:
                self._devant = (meilleur[1], maint)
            if v > 5:
                e["ecart_s"] = e["ecart_m"] / v
        kmh = v * 3.6
        # 0.3.10 : petites marges, pour ne pas s'allumer et s'eteindre sans arret juste a la limite
        seuil = self.r.get("vitesse_min_kmh", 100)
        e["lent"] = self._lent = kmh < (seuil if not self._lent else seuil + 5)
        s = e["ecart_s"]
        if s is not None and not e["cote_a_cote"] and not e["lent"]:
            if s < self.r.get("forte_s", 0.35) * (1.15 if self._niveau == 2 else 1.0):
                e["niveau"] = 2
            elif s < self.r.get("faible_s", 1.0) * (1.10 if self._niveau else 1.0):
                e["niveau"] = 1
        self._niveau = e["niveau"]
        # apprentissage de la vitesse en air libre, puis gain mesure dans l'aspiration
        t = min(int(mon_pct * TRANCHES), TRANCHES - 1)
        if not e["lent"] and src.get("IsOnTrack") is not False:
            libre = (s is None or s > self.r.get("air_libre_s", 2.0)) and not e["cote_a_cote"]
            if libre:
                ancien = self.ref[t]
                self.ref[t] = v if ancien is None else ancien + 0.25 * (v - ancien)
            if e["niveau"] and self.ref[t] is not None:
                g = (v - self.ref[t]) * 3.6
                self.gain = g if self.gain is None else self.gain + 0.08 * (g - self.gain)
                e["gain_kmh"] = self.gain
            elif not e["niveau"]:
                self.gain = None
        self.etat = e
        return e

    def tours_appris_pct(self):
        return 100.0 * sum(1 for x in self.ref if x is not None) / TRANCHES
