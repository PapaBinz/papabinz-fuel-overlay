# -*- coding: utf-8 -*-
"""
Degats et perte d'appui (version 0.10) - version LMU : voir DetecteurDegatsLMU en bas.
Le texte ci-dessous decrit la version iRacing (estimations) ; LMU publie les degats en direct.

Lecture seule du SDK officiel d'iRacing. Rien n'est envoye a iRacing, aucun son.

IMPORTANT : iRacing ne publie PAS l'endroit des degats ni l'etat des ailerons.
Ce module fait donc des ESTIMATIONS a partir de la telemetrie publique :

1. Zone d'impact
   Au moment d'un choc, l'acceleration de la voiture (LatAccel, LongAccel) fait un pic.
   On retire l'acceleration d'avant le choc (virage, freinage) et la direction du pic
   donne le cote frappe : une voiture poussee vers l'avant a ete frappee a l'arriere,
   poussee vers la droite = frappee a gauche, etc. 8 zones : AV, AV G, G, AR G, AR, AR D, D, AV D.
   La force du pic donne la couleur : jaune (leger), orange (moyen), rouge (fort).

2. Etat des reparations (donnees officielles)
   EngineWarnings : 0x0080 reparation obligatoire, 0x0100 reparation optionnelle.
   SessionFlags   : 0x100000 drapeau noir a rond orange (reparation).
   Au puits : PitRepairLeft / PitOptRepairLeft (secondes), FastRepairAvailable.

3. Perte d'appui avant / arriere
   Avant la course, le module apprend la hauteur de caisse normale de chaque essieu selon
   la vitesse (l'appui ecrase la voiture en v2), le carburant et l'acceleration.
   Apres un choc, il attend ~1 s que la suspension se calme puis compare, sur ~0,6 s,
   la hauteur reelle a la hauteur normale. Si un essieu a perdu une bonne part de
   l'ecrasement du a l'appui, l'alerte rouge PERTE D'APPUI s'allume (~2 s apres le choc).
   Il faut rouler au-dessus de ~130 km/h : a basse vitesse l'appui est trop faible.
   Donnees : LFrideHeight... si la voiture les publie en direct, sinon LFshockDefl...
"""
import math
import time

ZONES = ["AV", "AV G", "G", "AR G", "AR", "AR D", "D", "AV D"]
MAND_REP = 0x0080          # irsdk_EngineWarnings : mandRepNeeded
OPT_REP = 0x0100           # irsdk_EngineWarnings : optRepNeeded
DRAPEAU_REPARATION = 0x100000   # irsdk_Flags : repair (meatball)
G = 9.81

DEFAUT_DEGATS = {
    "actif": True,
    "seuil_impact_g": 2.0,       # pic minimum (en plus de l'acceleration normale) pour un impact
    "seuil_moyen_g": 3.5,        # orange a partir de
    "seuil_fort_g": 6.0,         # rouge a partir de
    "clignoter_s": 15,           # la zone clignote N s apres le choc, puis reste allumee (0 = toujours)
    "perte_appui": True,
    "perte_appui_pct": 30,       # part de l'ecrasement aero perdue pour declencher l'alerte
    "vitesse_min_kmh": 130,
    "attente_s": 1.0,            # suspension qui se calme apres le choc
    "fenetre_s": 0.6,            # duree de la moyenne de verification
    "surveiller_apres_impact_s": 90,
    "plein_ecran_s": 3,          # tout le panneau clignote en rouge N s a la detection
}

CANAUX = {
    "appui": ("FrontDownforce", "FrontDownforce", "RearDownforce", "RearDownforce"),   # LMU (newtons)
    "hauteur": ("LFrideHeight", "RFrideHeight", "LRrideHeight", "RRrideHeight"),
    "amortisseur": ("LFshockDefl", "RFshockDefl", "LRshockDefl", "RRshockDefl"),
}


def _resoudre(A, b):
    """Systeme lineaire n x n (elimination de Gauss avec pivot)."""
    n = len(b)
    M = [list(A[i]) + [b[i]] for i in range(n)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(M[r][c]))
        if abs(M[p][c]) < 1e-15:
            return None
        M[c], M[p] = M[p], M[c]
        for r in range(n):
            if r != c:
                f = M[r][c] / M[c][c]
                for k in range(c, n + 1):
                    M[r][k] -= f * M[c][k]
    return [M[i][n] / M[i][i] for i in range(n)]


class Essieu:
    """Ecrasement normal d'un essieu : c = a + b*carburant + k*v2 + p*accel_long + r*|accel_lat|
    (moindres carres avec oubli lent, pour suivre l'usure et le carburant)."""
    N = 5
    OUBLI = 0.9998

    def __init__(self, data=None):
        data = data or {}
        self.A = data.get("A") or [[0.0] * self.N for _ in range(self.N)]
        self.y = data.get("y") or [0.0] * self.N
        self.n = data.get("n", 0.0)
        self.coef = None
        self._a_jour = False

    @staticmethod
    def x(fuel, v, lon, lat):
        # mises a l'echelle pour garder un systeme bien conditionne
        return [1.0, fuel / 100.0, (v / 80.0) ** 2, lon, abs(lat)]

    def ajouter(self, c, fuel, v, lon, lat):
        x = self.x(fuel, v, lon, lat)
        for i in range(self.N):
            self.y[i] = self.y[i] * self.OUBLI + x[i] * c
            for j in range(self.N):
                self.A[i][j] = self.A[i][j] * self.OUBLI + x[i] * x[j]
        self.n = self.n * self.OUBLI + 1.0
        self._a_jour = False

    def coefficients(self):
        if not self._a_jour:
            lam = 1e-4 * max(self.n, 1.0)
            A = [[self.A[i][j] + (lam if i == j else 0.0) for j in range(self.N)] for i in range(self.N)]
            self.coef = _resoudre(A, self.y)
            self._a_jour = True
        return self.coef

    def prevu(self, fuel, v, lon, lat):
        co = self.coefficients()
        if not co:
            return None, None
        x = self.x(fuel, v, lon, lat)
        aero = co[2] * x[2]
        return sum(co[i] * x[i] for i in range(self.N)), aero

    def export(self):
        return {"A": self.A, "y": self.y, "n": round(self.n, 1)}


class DetecteurDegats:
    def __init__(self, cfg, appris=None, journal=None):
        self.cfg = cfg
        self.journal = journal or (lambda t: None)
        self.charger(appris)
        self.reinitialiser()

    # ------------------------------------------------------------ etat
    def charger(self, appris):
        appris = appris or {}
        self.canal = appris.get("canal")
        self.essieux = {"AV": Essieu(appris.get("AV")), "AR": Essieu(appris.get("AR"))}
        self.vmin = appris.get("vmin")
        self.vmax = appris.get("vmax")

    def export(self):
        return {"canal": self.canal, "AV": self.essieux["AV"].export(),
                "AR": self.essieux["AR"].export(), "vmin": self.vmin, "vmax": self.vmax}

    def reinitialiser(self):
        """Voiture reparee (ou nouvelle seance) : tout s'eteint."""
        self.zones = {}             # zone -> {"niv": 1..3, "t": instant, "g": force}
        self.perte = {}             # "AV"/"AR" -> {"t": instant, "pct": perte %}
        self.dernier_impact = None  # instant du dernier choc
        self.hist = []              # (t, lon, lat) sur ~1,5 s
        self.evt = None             # choc en cours d'analyse
        self.verif = {"AV": [], "AR": []}
        self.inc_prec = None
        self.fr_prec = None
        self.rep_vue = False
        self.stall_debut = None
        self.reparation = 0         # 0 rien, 1 optionnelle, 2 obligatoire

    def pret(self):
        """Apprentissage suffisant pour verifier l'appui."""
        if not self.canal or self.vmax is None or self.vmin is None:
            return False
        if self.essieux["AV"].n < 300 or self.essieux["AR"].n < 300:
            return False
        if self.vmax < 50 or self.vmax - self.vmin < 15:
            return False
        for e in self.essieux.values():
            co = e.coefficients()
            # l'appui doit ecraser l'essieu d'au moins 3 mm en haut de la plage apprise
            if not co or co[2] * (self.vmax / 80.0) ** 2 < 0.003:
                return False
        return True

    def etat_apprentissage(self):
        if not self.canal:
            return "Downforce: no ride height data"
        if self.pret():
            return "Downforce: learned"
        n = int(min(self.essieux["AV"].n, self.essieux["AR"].n))
        return f"Downforce: learning {min(99, n * 100 // 300)} %"

    # ------------------------------------------------------------ lecture
    def _canal(self, src):
        if self.canal is None:
            for nom, vars_ in CANAUX.items():
                if all(src.get(v) is not None for v in vars_):
                    self.canal = nom
                    self.journal(f"Downforce loss: data '{ {"appui": "downforce", "hauteur": "ride height", "amortisseur": "shock"}.get(nom, nom) }' ({', '.join(vars_)})")
                    break
            else:
                if not getattr(self, "_sans_canal_note", False):
                    self._sans_canal_note = True
                    self.journal("Downforce loss: this car sends neither ride height "
                                 "nor shock deflection live (impact zone only)")
                return None
        vals = [src.get(v) for v in CANAUX[self.canal]]
        if any(v is None for v in vals):
            return None
        sgn = -1.0 if self.canal == "hauteur" else 1.0    # plus ecrase = hauteur plus basse
        return {"AV": sgn * (vals[0] + vals[1]) / 2.0, "AR": sgn * (vals[2] + vals[3]) / 2.0}

    def niveau_force(self, g):
        if g >= self.cfg["seuil_fort_g"]:
            return 3
        if g >= self.cfg["seuil_moyen_g"]:
            return 2
        return 1

    @staticmethod
    def zone_de(d_lon, d_lat):
        """Le point frappe est a l'oppose de la poussee (convention iRacing : LatAccel > 0 = gauche)."""
        ang = math.degrees(math.atan2(-d_lat, -d_lon))       # 0 = avant, 90 = gauche
        return ZONES[int(((ang + 22.5) % 360) // 45)]

    def actualiser(self, src, sur_pitroad, maint=None):
        maint = time.time() if maint is None else maint
        cfg = self.cfg
        lon = (src.get("LongAccel") or 0.0) / G
        lat = (src.get("LatAccel") or 0.0) / G
        v = src.get("Speed") or 0.0
        dans_stall = bool(src.get("PlayerCarInPitStall"))

        # ----- reparations : donnees officielles
        ew = src.get("EngineWarnings") or 0
        fl = src.get("SessionFlags") or 0
        if ew & MAND_REP or fl & DRAPEAU_REPARATION:
            self.reparation = 2
        elif ew & OPT_REP:
            self.reparation = 1
        else:
            self.reparation = 0

        # remise a zero : reparation rapide utilisee, ou voiture sortie de la piste (garage, reset)
        fr = src.get("FastRepairUsed")
        if fr is not None and self.fr_prec is not None and fr > self.fr_prec:
            self._reparee("fast repair used")
        self.fr_prec = fr
        if src.get("IsOnTrack") is False and (self.zones or self.perte):
            self._reparee("car left the track (repaired)")

        # au puits : reparation terminee ou aucune reparation demandee par iRacing
        if dans_stall:
            rep = src.get("PitRepairLeft") or 0.0
            opt = src.get("PitOptRepairLeft") or 0.0
            if self.stall_debut is None:
                self.stall_debut = maint
                self.rep_vue = False
            if rep > 0 or opt > 0:
                self.rep_vue = True
            elif (self.zones or self.perte) and (self.rep_vue or maint - self.stall_debut > 3.0):
                self._reparee("repairs finished in the pits" if self.rep_vue
                              else "iRacing asked for no repair in the pits")
        else:
            self.stall_debut = None

        # ----- detection d'impact
        self.hist.append((maint, lon, lat))
        while self.hist and maint - self.hist[0][0] > 1.5:
            self.hist.pop(0)
        base = [h for h in self.hist if 0.1 <= maint - h[0] <= 0.35]
        if base:
            b_lon = sorted(h[1] for h in base)[len(base) // 2]
            b_lat = sorted(h[2] for h in base)[len(base) // 2]
        else:
            b_lon = b_lat = 0.0
        d_lon, d_lat = lon - b_lon, lat - b_lat
        force = math.hypot(d_lon, d_lat)
        if not sur_pitroad and not dans_stall:
            calme = self.dernier_impact is None or maint - self.dernier_impact > 0.8
            if self.evt is None and calme and force >= cfg["seuil_impact_g"]:
                # un choc est un pic tres bref ; on garde l'acceleration d'avant le pic comme reference
                self.evt = {"t": maint, "g": force, "d": (d_lon, d_lat), "b": (b_lon, b_lat)}
            elif self.evt is not None:
                e_lon, e_lat = lon - self.evt["b"][0], lat - self.evt["b"][1]
                f_evt = math.hypot(e_lon, e_lat)
                if maint - self.evt["t"] <= 0.15 and f_evt > self.evt["g"]:
                    self.evt.update(g=f_evt, d=(e_lon, e_lat))
                if maint - self.evt["t"] >= 0.3:
                    # retombe = choc ; acceleration qui reste = simple changement de conduite
                    if f_evt < 0.5 * self.evt["g"]:
                        self._impact(self.evt["d"], self.evt["g"], self.evt["t"])
                    self.evt = None
            # incident iRacing (contact) avec un pic plus faible : on garde la zone du pic
            inc = src.get("PlayerCarMyIncidentCount")
            if inc is not None and self.inc_prec is not None and inc > self.inc_prec:
                if self.evt is not None:
                    inc = self.inc_prec        # le choc en cours d'analyse s'en charge : on revient plus tard
                elif self.dernier_impact is None or maint - self.dernier_impact > 1.5:
                    pic = max(self.hist, key=lambda h: math.hypot(h[1] - b_lon, h[2] - b_lat))
                    g = math.hypot(pic[1] - b_lon, pic[2] - b_lat)
                    if g >= 0.8:
                        self._impact((pic[1] - b_lon, pic[2] - b_lat), g, maint)
            self.inc_prec = inc
        else:
            self.evt = None
            self.inc_prec = src.get("PlayerCarMyIncidentCount")

        # ----- perte d'appui
        if cfg.get("perte_appui", True):
            self._appui(src, v, lon, lat, sur_pitroad or dans_stall, maint)

    def _impact(self, d, g, maint):
        z = self.zone_de(*d)
        niv = self.niveau_force(g)
        ancien = self.zones.get(z)
        if not ancien or niv >= ancien["niv"]:
            self.zones[z] = {"niv": niv, "t": maint, "g": g}
        else:
            ancien["t"] = maint
        self.dernier_impact = maint
        self.verif = {"AV": [], "AR": []}
        self.journal(f"Estimated impact: zone {z}, {g:.1f} g ({['', 'light', 'medium', 'heavy'][niv]})")

    def _reparee(self, raison):
        if self.zones or self.perte:
            self.journal(f"Damage cleared: {raison}")
        zones_ok = self.inc_prec, self.fr_prec
        self.reinitialiser()
        self.inc_prec, self.fr_prec = zones_ok

    def _appui(self, src, v, lon, lat, au_puits, maint):
        c = self._canal(src)
        if c is None or au_puits or src.get("IsOnTrack") is False:
            return
        fuel = src.get("FuelLevel") or 0.0
        cfg = self.cfg
        recent = self.dernier_impact is not None and maint - self.dernier_impact < cfg["surveiller_apres_impact_s"]
        abime = bool(self.zones) or self.reparation > 0 or bool(self.perte) or recent
        stable = abs(lat) < 1.5 and abs(lon) < 1.0 and self.evt is None
        # apprentissage : seulement voiture intacte, roulant normalement
        if not abime and stable and v > 20:
            for k in ("AV", "AR"):
                self.essieux[k].ajouter(c[k], fuel, v, lon, lat)
            self.vmin = v if self.vmin is None else min(self.vmin, v)
            self.vmax = v if self.vmax is None else max(self.vmax, v)
            return
        # verification : apres un choc (attente que la suspension se calme) ou degats signales
        if not (recent or self.reparation > 0) or not self.pret():
            return
        if recent and maint - self.dernier_impact < cfg["attente_s"]:
            return
        if v * 3.6 < cfg["vitesse_min_kmh"] or not stable or abs(lon) > 0.8:
            for k in self.verif:
                self.verif[k] = []
            return
        for k in ("AV", "AR"):
            if k in self.perte:
                continue
            prevu, aero = self.essieux[k].prevu(fuel, v, lon, lat)
            if prevu is None or aero <= 0.002:
                continue
            ecart = prevu - c[k]                  # ecrasement manquant
            fen = self.verif[k]
            fen.append((maint, ecart / aero, ecart))
            while fen and maint - fen[0][0] > cfg["fenetre_s"]:
                fen.pop(0)
            if len(fen) >= 5 and maint - fen[0][0] >= cfg["fenetre_s"] * 0.8:
                perte = sum(f[1] for f in fen) / len(fen)
                mm = sum(f[2] for f in fen) / len(fen)
                if perte * 100 >= cfg["perte_appui_pct"] and mm >= 0.003:
                    self.perte[k] = {"t": maint, "pct": perte * 100}
                    unite = f"{mm:.0f} N" if self.canal == "appui" else f"{mm * 1000:.1f} mm"
                    self.journal(f"Measured {'FRONT' if k == 'AV' else 'REAR'} DOWNFORCE LOSS: "
                                 f"{perte * 100:.0f} % ({unite}) at {v * 3.6:.0f} km/h, "
                                 f"{maint - (self.dernier_impact or maint):.1f} s after the hit")

    # ------------------------------------------------------------ affichage
    def infos_puits(self, src):
        rep = src.get("PitRepairLeft") or 0.0
        opt = src.get("PitOptRepairLeft") or 0.0
        fr = src.get("FastRepairAvailable")
        morceaux = []
        if rep > 0:
            morceaux.append(f"Repair {rep:.0f} s")
        if opt > 0:
            morceaux.append(f"optional {opt:.0f} s")
        if morceaux and fr is not None:
            morceaux.append(f"fast repairs: {fr}")
        return " · ".join(morceaux)


# ===================================================================== version LMU
class DetecteurDegatsLMU(DetecteurDegats):
    """Le Mans Ultimate publie les degats en direct dans sa memoire partagee officielle :
    - mDentSeverity : 8 zones de carrosserie (0 rien, 1 abime, 2 tres abime), dans le meme
      ordre que ZONES : AV, AV G, G, AR G, AR, AR D, D, AV D ;
    - mDetached : piece arrachee (dans LMU, seul l'aileron arriere peut se detacher) ;
    - roue arrachee, pneu crevé ;
    - mFrontDownforce / mRearDownforce : appui reel (N) de chaque essieu.
    Les zones viennent donc du jeu (plus d'estimation par les forces G). La perte d'appui
    compare l'appui reel a l'appui normal appris a la meme vitesse, voiture intacte."""

    def reinitialiser(self):
        super().reinitialiser()
        self.crevaison = []
        self.et_prec = None
        self.arrache = False

    def actualiser(self, src, sur_pitroad, maint=None):
        maint = time.time() if maint is None else maint
        cfg = self.cfg
        lon = (src.get("LongAccel") or 0.0) / G
        lat = (src.get("LatAccel") or 0.0) / G
        v = src.get("Speed") or 0.0
        dans_stall = bool(src.get("PlayerCarInPitStall"))
        dents = list(src.get("DentSeverity") or [0] * 8)[:8]
        arrache = bool(src.get("Detached"))
        roues = src.get("WheelDetached") or [False] * 4
        plats = src.get("WheelFlat") or [False] * 4
        noms = ["AV G", "AV D", "AR G", "AR D"]
        self.crevaison = [noms[i] for i, f in enumerate(plats) if f]
        self.reparation = 2 if any(roues) else 0
        prec = getattr(self, "dents_prec", None) or [0] * 8

        # ----- bosses : zones exactes publiees par LMU
        for i, z in enumerate(ZONES):
            if dents[i] > 0:
                niv = 3 if dents[i] >= 2 else 2
                if z not in self.zones or dents[i] > prec[i]:
                    self.zones[z] = {"niv": niv, "t": maint, "g": 0.0}
                    self.dernier_impact = maint
                    self.verif = {"AV": [], "AR": []}
                    self.journal(f"LMU damage: zone {z}, level {dents[i]} ({['', 'medium', 'heavy'][min(dents[i], 2)]})")
            elif z in self.zones:
                del self.zones[z]
        self.dents_prec = dents

        # ----- aileron arriere arrache
        if arrache and not self.arrache:
            self.perte["AR"] = {"t": maint, "pct": 100.0}
            self.journal("Degat LMU : aileron arriere arrache")
        self.arrache = arrache

        # ----- choc sans bosse : on surveille quand meme l'appui
        et = src.get("LastImpactET")
        mag = src.get("LastImpactMagnitude") or 0.0
        if et and self.et_prec is not None and et != self.et_prec and mag > 0:
            self.dernier_impact = maint
            self.verif = {"AV": [], "AR": []}
            self.journal(f"LMU hit: force {mag:.0f}")
        self.et_prec = et

        # ----- reparations : plus aucune bosse ni piece arrachee, a l'arret au puits
        intact = not any(dents) and not arrache and not any(roues)
        if dans_stall:
            if self.stall_debut is None:
                self.stall_debut = maint
            if intact and self.perte and maint - self.stall_debut > 3.0:
                self._reparee("voiture reparee au puits")
        else:
            self.stall_debut = None
        if intact and not dans_stall and src.get("IsOnTrack") is False and self.perte:
            self._reparee("voiture retiree de la piste (reparee)")

        if cfg.get("perte_appui", True):
            self._appui(src, v, lon, lat, sur_pitroad or dans_stall, maint)

    def _reparee(self, raison):
        dp, et = getattr(self, "dents_prec", None), self.et_prec
        super()._reparee(raison)
        self.dents_prec, self.et_prec = dp, et

    def infos_puits(self, src):
        return ""
