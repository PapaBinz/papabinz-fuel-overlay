# -*- coding: utf-8 -*-
"""
Voiture a cote de vous (0.3.9), en lecture seule du SDK officiel d'iRacing.

- Le COTE vient du spotter d'iRacing (CarLeftRight) : c'est la seule source pour gauche / droite.
- L'avance ou le retard de l'autre voiture est ESTIME avec la position sur le tour (CarIdxLapDistPct).
- iRacing ne donne pas la distance de cote : elle n'est ni calculee, ni affichee.
- Quand on ne peut pas savoir quelle voiture est de quel cote : dessinee a egalite, sans numero.
"""

# irsdk_CarLeftRight -> nombre de voitures (a gauche, a droite)
SIGNAL = {2: (1, 0), 3: (0, 1), 4: (1, 1), 5: (2, 0), 6: (0, 2)}
PORTEE_M = 7.0         # au-dela, ce n'est pas la voiture signalee a cote
MAINTIEN_M = 4.2       # encore a votre hauteur (un peu moins qu'une longueur de voiture)
MAINTIEN_S = 2.0       # duree maximale du maintien si le signal retombe a "libre"


class VoitureCote:
    def __init__(self):
        self.reinitialiser()

    def reinitialiser(self):
        self.etat = {}          # {"g": {"n": 1, "idx": 5 ou None, "m": -1.2}, "d": {...}} ; m > 0 = devant vous
        self._idx = {"g": None, "d": None}
        self._t_signal = None

    @staticmethod
    def _proches(src, longueur_km, pace):
        """{idx: metres devant (+) ou derriere (-)} des voitures a portee."""
        moi, pcts = src.get("PlayerCarIdx"), src.get("CarIdxLapDistPct")
        surf, puits = src.get("CarIdxTrackSurface"), src.get("CarIdxOnPitRoad")
        if moi is None or not pcts or not longueur_km or not 0 <= moi < len(pcts):
            return {}
        if pcts[moi] is None or pcts[moi] < 0:
            return {}
        mes_puits = bool(puits[moi]) if puits and moi < len(puits) else False
        out = {}
        for i, p in enumerate(pcts):
            if i == moi or i in pace or p is None or p < 0:
                continue
            if surf and i < len(surf) and surf[i] == -1:           # pas dans le monde
                continue
            if puits and i < len(puits) and bool(puits[i]) != mes_puits:
                continue
            m = ((p - pcts[moi] + 0.5) % 1.0 - 0.5) * longueur_km * 1000.0
            if abs(m) <= PORTEE_M:
                out[i] = m
        return out

    def mesurer(self, src, longueur_km, pace, maint):
        if src.get("IsOnTrack") is False:
            self.reinitialiser()
            return self.etat
        proches = self._proches(src, longueur_km, pace or ())
        ng, nd = SIGNAL.get(src.get("CarLeftRight"), (0, 0))
        if ng or nd:
            self._t_signal = maint
            nb = {"g": ng, "d": nd}
            for c in "gd":                                   # oublie une voiture partie de ce cote
                if not nb[c] or self._idx[c] not in proches:
                    self._idx[c] = None
            for c, autre in (("g", "d"), ("d", "g")):
                if nb[c] and self._idx[c] is None:
                    libres = [i for i in proches if i != self._idx[autre]]
                    # une seule voiture possible, et pas de doute avec l'autre cote
                    if len(libres) == 1 and (not nb[autre] or self._idx[autre] is not None):
                        self._idx[c] = libres[0]
            self.etat = {c: {"n": nb[c], "idx": self._idx[c],
                             "m": proches.get(self._idx[c], 0.0)} for c in "gd" if nb[c]}
            return self.etat
        # signal "libre" : on garde la voiture un court moment si elle est encore a votre hauteur
        garde = {}
        if self._t_signal is not None and 0 <= maint - self._t_signal < MAINTIEN_S:
            for c, e in self.etat.items():
                m = proches.get(e["idx"])
                if m is not None and abs(m) < MAINTIEN_M:
                    garde[c] = dict(e, m=m)
        self.etat = garde
        if not garde:
            self._idx = {"g": None, "d": None}
        return self.etat
