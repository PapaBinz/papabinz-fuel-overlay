# -*- coding: utf-8 -*-
"""
Alerte « incident devant » (version 0.9.8).

Lecture seule du SDK officiel d'iRacing : position de chaque voiture sur le tour
(CarIdxLapDistPct), surface sous la voiture (CarIdxTrackSurface) et voie des puits
(CarIdxOnPitRoad). Rien n'est envoye a iRacing, aucun son.

Une voiture est « en incident » quand, hors de la voie des puits :
  - elle est hors piste (CarIdxTrackSurface = 0), ou
  - elle roule a moins de `vitesse_lente_pct` % de la vitesse normale a cet endroit
    (vitesse normale = celle de la voiture du pilote a ce point du tour, apprise en roulant ;
    avant d'avoir appris l'endroit : moins de 45 km/h).
La condition doit durer `confirmation_s` pour eviter les fausses alertes.
L'alerte s'allume quand le pilote atteindra cette voiture dans `secondes` ou moins,
et s'eteint des qu'il l'a depassee ou qu'elle est repartie normalement.
"""

HORS_PISTE = 0          # irsdk_TrkLoc : OffTrack
HORS_JEU = -1           # irsdk_TrkLoc : NotInWorld (voiture sortie de la seance)
CASES = 200             # profil de vitesse : 200 cases par tour
LENT_ABSOLU = 12.5      # m/s (45 km/h) tant que le profil n'est pas appris a cet endroit

DEFAUT_INCIDENT = {
    "actif": True,
    "secondes": 5.0,
    "vitesse_lente_pct": 40,
    "hors_piste": True,
    "confirmation_s": 0.5,
}


def _liste(v):
    try:
        return list(v)
    except TypeError:
        return []


class DetecteurIncident:
    def __init__(self, cfg, facteur_demo=1.0):
        self.cfg = cfg
        self.facteur = facteur_demo        # demo acceleree : l'alerte dure 5 vraies secondes
        self.reinitialiser()

    def reinitialiser(self):
        self.profil = [0.0] * CASES        # vitesse normale (m/s) a chaque point du tour
        self.dernier = {}                  # idx -> (temps, pct)
        self.vitesse = {}                  # idx -> vitesse lissee (m/s)
        self.suspect = {}                  # idx -> temps du debut de la condition
        self.ma_pos = None
        self.ma_vitesse = 0.0
        self.alerte = None                 # dict : idx, secondes, metres, raison

    # ------------------------------------------------------------------
    def _vitesse(self, idx, t, pct, longueur):
        prec = self.dernier.get(idx)
        self.dernier[idx] = (t, pct)
        if prec is None or t <= prec[0]:
            return self.vitesse.get(idx)
        dt = t - prec[0]
        if dt > 2.0:                        # trou dans les donnees : on repart de zero
            self.vitesse.pop(idx, None)
            return None
        d = (pct - prec[1]) % 1.0
        if d > 0.5:                         # recul (remise en piste, demi-tour) : vitesse nulle
            d = 0.0
        v = d * longueur / dt
        if v > 120.0:                       # saut de position (remorquage, remise en piste) : on repart de zero
            self.vitesse.pop(idx, None)
            return None
        ancien = self.vitesse.get(idx)
        a = min(1.0, dt / 0.4)              # lissage sur environ 0,4 s
        v = v if ancien is None else ancien + a * (v - ancien)
        self.vitesse[idx] = v
        return v

    def actualiser(self, t, joueur, pcts, surfaces, puits, longueur, ignorer=(),
                   ma_vitesse=None, moi_dans_puits=False):
        """t : SessionTime (s). Retourne self.alerte (None si rien devant)."""
        c = self.cfg
        if not c.get("actif", True) or t is None or not longueur or joueur is None:
            self.alerte = None
            return None
        pcts, surfaces, puits = _liste(pcts), _liste(surfaces), _liste(puits)
        if joueur >= len(pcts) or pcts[joueur] is None or pcts[joueur] < 0:
            self.alerte = None
            return None
        moi = pcts[joueur]
        v_moi = self._vitesse(joueur, t, moi, longueur)
        if ma_vitesse is not None:
            v_moi = ma_vitesse
        self.ma_vitesse = v_moi or 0.0
        # apprendre la vitesse normale a cet endroit (seulement en piste, hors des puits)
        surf_moi = surfaces[joueur] if joueur < len(surfaces) else 3
        if v_moi and v_moi > 5 and not moi_dans_puits and surf_moi == 3:
            k = int(moi * CASES) % CASES
            p = self.profil[k]
            self.profil[k] = v_moi if p == 0 else max(p * 0.995, 0.8 * p + 0.2 * v_moi)
        if moi_dans_puits:
            self.alerte = None
            return None

        pct_lent = float(c.get("vitesse_lente_pct", 40)) / 100.0
        conf = float(c.get("confirmation_s", 0.5))
        limite = float(c.get("secondes", 5.0)) * self.facteur
        meilleur = None
        for idx, pct in enumerate(pcts):
            if idx == joueur or idx in ignorer or pct is None or pct < 0:
                self.suspect.pop(idx, None)
                continue
            surf = surfaces[idx] if idx < len(surfaces) else 3
            v = self._vitesse(idx, t, pct, longueur)
            if surf == HORS_JEU or (idx < len(puits) and puits[idx]):
                self.suspect.pop(idx, None)
                continue
            normale = self.profil[int(pct * CASES) % CASES]
            seuil = normale * pct_lent if normale > 0 else LENT_ABSOLU
            raison = None
            if c.get("hors_piste", True) and surf == HORS_PISTE:
                raison = "hors piste"
            elif v is not None and v < seuil:
                raison = "lente" if v > 2 else "arretee"
            if raison is None:
                self.suspect.pop(idx, None)
                continue
            debut = self.suspect.setdefault(idx, t)
            if t - debut < conf:
                continue
            ecart = (pct - moi) % 1.0
            if ecart > 0.5:                  # derriere moi
                continue
            metres = ecart * longueur
            sec = metres / max(self.ma_vitesse - (v or 0.0), 3.0)
            if sec <= limite and (meilleur is None or sec < meilleur["secondes"]):
                meilleur = {"idx": idx, "secondes": sec / self.facteur, "metres": metres, "raison": raison}
        self.alerte = meilleur
        return meilleur
