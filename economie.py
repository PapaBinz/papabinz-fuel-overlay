"""PapaBinZ Fuel Overlay - fleche d'economie de carburant en direct (version 0.9.25).

Pendant le tour, on compare ce que vous avez brule depuis la ligne a ce que vous brulez
d'habitude au meme endroit de la piste (courbe apprise sur vos tours propres).
  ▼ vert   : vous economisez, et assez pour la cible de fin de course (ou pas de cible)
  ▼ jaune  : vous economisez, mais pas encore assez pour la cible
  =  blanc : comme d'habitude (jaune si la cible demande d'economiser)
  ▲ orange : vous brulez plus que d'habitude

Cible de fin de course : carburant a bord / (tours restants + marge), en L par tour.
Tout vient de la telemetrie publique du SDK (FuelLevel, LapDistPct) : lecture seulement,
rien n'est envoye a iRacing et rien ne touche au volant ni aux pedales.
"""

CASES = 50                  # la piste coupee en 50 morceaux
SEUIL_L = 0.03              # moins que ca d'ecart = « comme d'habitude »
DEBUT_PCT = 0.08            # en debut de tour, trop peu de piste pour juger


class Economie:
    def __init__(self, cfg, memoire=None):
        e = cfg.setdefault("economie", {})
        e.setdefault("mode", "manuel")          # "manuel" : touche / menu ; "auto" : seul en fin de course
        e.setdefault("actif", False)
        self.cfg = e
        self.memoire = memoire if memoire is not None else {}
        self.points = {}                         # case -> litres brules depuis la ligne
        self.fuel_debut = None
        self.valide = False
        self.conso_ref = None                    # conso « d'habitude » figee quand la fleche s'allume

    # --------------------------------------------------------------- reglages
    @property
    def mode(self):
        return self.cfg.get("mode") if self.cfg.get("mode") in ("manuel", "auto") else "manuel"

    def basculer(self):
        self.cfg["actif"] = not self.cfg.get("actif")
        return self.cfg["actif"]

    def changer_mode(self, mode):
        self.cfg["mode"] = mode

    def changer_memoire(self, memoire):
        self.memoire = memoire if memoire is not None else {}
        self.points, self.fuel_debut, self.valide, self.conso_ref = {}, None, False, None

    # --------------------------------------------------------------- suivi du tour
    def nouveau_tour(self, fuel, propre_precedent=None, conso_precedente=None):
        """A la ligne : apprendre le tour qui finit s'il etait propre, puis repartir."""
        if propre_precedent and conso_precedente and conso_precedente > 0.05 and len(self.points) >= CASES * 0.8:
            self._apprendre(conso_precedente)
        self.points = {}
        self.fuel_debut = fuel
        self.valide = True

    def invalider(self):
        """Puits, drapeau jaune, ravitaillement : ce tour ne sert ni a juger ni a apprendre."""
        self.valide = False

    def suivre(self, fuel, pct):
        if self.fuel_debut is None or fuel is None:
            self.fuel_debut = fuel
            return
        k = int(min(max(pct, 0.0), 0.999) * CASES)
        self.points.setdefault(k, self.fuel_debut - fuel)

    def _apprendre(self, conso):
        """Fraction du tour brulee a chaque case, moyenne mobile sur 5 tours propres."""
        frac = []
        dernier = 0.0
        for k in range(CASES):
            v = self.points.get(k)
            v = dernier if v is None else max(v / conso, dernier)
            frac.append(min(v, 1.0))
            dernier = frac[-1]
        ancienne = self.memoire.get("courbe_eco")
        n = min(int(self.memoire.get("tours_eco", 0)), 4)
        if ancienne and len(ancienne) == CASES:
            frac = [(a * n + b) / (n + 1) for a, b in zip(ancienne, frac)]
        self.memoire["courbe_eco"] = [round(x, 4) for x in frac]
        self.memoire["tours_eco"] = int(self.memoire.get("tours_eco", 0)) + 1

    def _attendu(self, pct, conso):
        """Litres brules d'habitude entre la ligne et pct (sans courbe : en ligne droite)."""
        courbe = self.memoire.get("courbe_eco")
        if not courbe or len(courbe) != CASES:
            return conso * pct
        x = min(max(pct, 0.0), 0.999) * CASES
        k = int(x)
        a = courbe[k - 1] if k > 0 else 0.0
        b = courbe[k]
        return conso * (a + (b - a) * (x - k))

    # --------------------------------------------------------------- lecture
    def cible(self, calc, marge):
        """Litres par tour pour finir sans autre arret, ou None (pas de distance connue)."""
        fuel, dist = calc.get("fuel"), calc.get("distance")
        if fuel is None or dist is None or calc.get("genre") in ("essai", "damier") or dist <= 0.05:
            return None
        return fuel / (dist + (marge or 0.0))

    def visible(self, calc, marge):
        if self.cfg.get("actif"):
            return True
        if self.mode != "auto":
            return False
        # automatique : seulement quand economiser peut eviter le dernier arret (12 % ou moins)
        conso, cible = calc.get("conso"), self.cible(calc, marge)
        if not conso or cible is None or calc.get("suffisant"):
            return False
        return conso * 0.88 <= cible < conso

    def reference(self, conso, visible):
        """Pendant l'economie, vos tours economes entrent dans la moyenne : la reference
        « d'habitude » est donc figee au moment ou la fleche s'allume."""
        if not visible:
            self.conso_ref = None
        elif self.conso_ref is None and conso:
            self.conso_ref = conso
        return self.conso_ref or conso

    def etat(self, fuel, pct, calc, marge, visible=True):
        """dict : fleche, couleur, ecart (L), projection du tour (L), cible (L/tour), texte d'aide."""
        conso = self.reference(calc.get("conso"), visible)
        cible = self.cible(calc, marge)
        r = {"fleche": "–", "coul": "#8b949e", "ecart": None, "tour": None, "cible": cible,
             "besoin": None, "courbe": bool(self.memoire.get("courbe_eco")), "suffisant": bool(calc.get("suffisant"))}
        if cible is not None and conso:
            r["besoin"] = conso - cible            # > 0 : litres par tour a economiser
            if r["besoin"] > conso * 0.12 and not r["suffisant"]:
                r["hors"] = True                   # plus de 12 % : economiser ne suffira pas, un arret reste
                r["besoin"] = None
        if not conso or not self.valide or self.fuel_debut is None or fuel is None or pct < DEBUT_PCT:
            return r
        ecart = (self.fuel_debut - fuel) - self._attendu(pct, conso)
        tour = conso + ecart                     # ce tour-ci, si la fin du tour est comme d'habitude
        r["ecart"], r["tour"] = ecart, tour
        if ecart <= -SEUIL_L:
            assez = r["suffisant"] or r["besoin"] is None or r["besoin"] <= 0 or tour <= cible
            r["fleche"], r["coul"] = "▼", ("#2ecc71" if assez else "#f1c40f")
        elif ecart >= SEUIL_L:
            r["fleche"], r["coul"] = "▲", "#ff8c1a"
        else:
            ok = r["suffisant"] or r["besoin"] is None or r["besoin"] <= 0
            r["fleche"], r["coul"] = "=", ("#e9edf1" if ok else "#f1c40f")
        return r
