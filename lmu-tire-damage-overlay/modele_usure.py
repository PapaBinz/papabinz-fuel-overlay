# -*- coding: utf-8 -*-
"""
PapaBinZ Tire/Damage Overlay LMU - Usure et temperature des pneus
============================================================
Version LMU : Le Mans Ultimate publie l'usure et les temperatures EN DIRECT.
Les classes ModeleUsureDirect et ModeleTemperatureDirect (en bas du fichier)
affichent donc les vraies valeurs ; le modele d'estimation d'origine (iRacing)
sert encore a detecter les blocages et le patinage des roues.

Texte d'origine (iRacing) : iRacing ne publie l'usure reelle (LFwearL/M/R, etc.) que lorsque la voiture
est immobile dans son puits. Ce module ESTIME l'usure en direct a partir des
donnees legales du SDK (forces G, vitesse, freinage, accelerateur, glissement
des roues, temperature de piste), puis se RECALIBRE a chaque arret au puits
en comparant son estimation a la vraie valeur publiee par iRacing.

Aucune lecture de memoire cachee : uniquement les variables officielles du SDK.
"""
import math

PNEUS = ["LF", "RF", "LR", "RR"]          # ordre interne
NOMS_FR = {"LF": "front left", "RF": "front right",
           "LR": "rear left", "RR": "rear right"}
G = 9.81


def lire_usure_reelle(src):
    """Retourne {pneu: % de gomme restante (moyenne L/M/R), ...} ou None."""
    res = {}
    for p in PNEUS:
        vals = []
        for bande in ("L", "M", "R"):
            v = src.get(f"{p}wear{bande}")
            if v is None:
                return None
            v = float(v)
            if v <= 1.5:          # iRacing donne une fraction 0..1
                v *= 100.0
            vals.append(v)
        res[p] = sum(vals) / 3.0
    return res


class ModeleUsure:
    def __init__(self, cfg, calib=None):
        self.cfg = cfg
        m = cfg["modele"]
        self.taux_defaut = m["taux_usure_par_tour_defaut"]    # % par tour
        self.transfert_lat = m["transfert_lateral"]
        self.transfert_long = m["transfert_longitudinal"]
        self.inverser_lat = m.get("inverser_lateral", False)
        self.mult_blocage = m["multiplicateur_blocage"]
        self.mult_patinage = m["multiplicateur_patinage"]
        self.temp_ref = m["temperature_piste_reference"]
        self.sens_temp = m["sensibilite_temperature"]
        self.seuil_blocage = cfg["alertes"]["seuil_blocage_ratio"]
        self.seuil_patinage = cfg["alertes"]["seuil_patinage_ratio"]

        calib = calib or {}
        self.k = calib.get("k")               # liste de 4 coefficients ou None
        self.nb_arrets_calib = calib.get("arrets", 0)
        self.k_auto = None                    # coefficient provisoire (1er tour)
        self.stress_propre = {p: 0.0 for p in PNEUS}   # effort des tours propres
        self.nb_tours_propres = 0

        self.depart = {p: 100.0 for p in PNEUS}   # % au debut du relais
        self.cumul = {p: 0.0 for p in PNEUS}      # stress cumule du relais
        self.cumul_tour = {p: 0.0 for p in PNEUS}
        self.tours_relais = 0
        self.blocage = {p: False for p in PNEUS}
        self.patinage = {p: False for p in PNEUS}
        self.dernier_stress = {p: 0.0 for p in PNEUS}   # utilise par le modele thermique

    # ------------------------------------------------------------------ relais
    def nouveau_relais(self, depart_reel):
        if depart_reel:
            self.depart = dict(depart_reel)
        self.cumul = {p: 0.0 for p in PNEUS}
        self.cumul_tour = {p: 0.0 for p in PNEUS}
        self.tours_relais = 0

    # ------------------------------------------------------------- integration
    def integrer(self, src, dt):
        """Ajoute le stress subi pendant dt secondes. Appele ~30 fois/s."""
        v = src.get("Speed") or 0.0
        self.dernier_stress = {p: 0.0 for p in PNEUS}
        if dt <= 0 or dt > 0.5 or v < 3.0:
            self.blocage = {p: False for p in PNEUS}
            self.patinage = {p: False for p in PNEUS}
            return
        lat = (src.get("LatAccel") or 0.0) / G
        lon = (src.get("LongAccel") or 0.0) / G
        if self.inverser_lat:
            lat = -lat
        frein = src.get("Brake") or 0.0
        gaz = src.get("Throttle") or 0.0

        # --- repartition des charges (transfert de masse) -------------------
        # Convention iRacing : LatAccel > 0 = acceleration vers la gauche
        # (virage a gauche) -> les pneus DROITS sont a l'exterieur.
        charge = {p: 1.0 for p in PNEUS}
        tl = self.transfert_lat * abs(lat)
        ext_droite = lat > 0
        for p in PNEUS:
            droite = p[0] == "R"
            charge[p] += tl if droite == ext_droite else -tl
        if lon < 0:     # freinage : charge vers l'avant
            tf = self.transfert_long * -lon
            for p in ("LF", "RF"):
                charge[p] += tf
            for p in ("LR", "RR"):
                charge[p] -= tf
        else:           # acceleration : charge vers l'arriere
            tf = self.transfert_long * lon * 0.7
            for p in ("LR", "RR"):
                charge[p] += tf
            for p in ("LF", "RF"):
                charge[p] -= tf

        # --- effort de chaque pneu -----------------------------------------
        a_tot = math.hypot(lat, lon)
        temp = src.get("TrackTempCrew") or src.get("TrackTemp") or self.temp_ref
        f_temp = 1.0 + self.sens_temp * (temp - self.temp_ref)
        f_temp = min(max(f_temp, 0.6), 1.6)

        for p in PNEUS:
            effort = max(charge[p], 0.1) * a_tot
            # motricite (propulsion) : les arrieres travaillent plus a l'acceleration
            if p[1] == "R" and lon > 0:
                effort += 0.3 * lon
            stress = effort * effort * v * dt * f_temp

            # --- glissement reel des roues (si iRacing publie la vitesse des roues)
            vr = src.get(f"{p}speed")
            bl = pa = False
            if vr is not None and v > 10:
                ratio = abs(vr) / v
                if frein > 0.25 and ratio < self.seuil_blocage:
                    bl = True
                    stress *= self.mult_blocage
                elif gaz > 0.4 and p[1] == "R" and ratio > self.seuil_patinage:
                    pa = True
                    stress *= self.mult_patinage
            self.blocage[p] = bl
            self.patinage[p] = pa

            self.cumul[p] += stress
            self.cumul_tour[p] += stress
            self.dernier_stress[p] = stress

    def fin_de_tour(self, tour_propre=True):
        """A appeler a chaque tour complete. Calcule un coefficient provisoire
        apres le premier tour propre si aucune calibration n'existe."""
        self.tours_relais += 1
        moy = sum(self.cumul_tour.values()) / 4.0
        if tour_propre and moy > 0 and self.k is None and self.k_auto is None:
            self.k_auto = self.taux_defaut / moy
        if tour_propre and moy > 0:
            for p in PNEUS:
                self.stress_propre[p] += self.cumul_tour[p]
            self.nb_tours_propres += 1
        self.cumul_tour = {p: 0.0 for p in PNEUS}

    # -------------------------------------------------------------- estimation
    def coefficients(self, src=None):
        if self.k:
            return self.k
        if self.k_auto:
            return [self.k_auto] * 4
        # Avant le premier tour : estimation provisoire selon la distance parcourue
        moy = sum(self.cumul_tour.values()) / 4.0
        frac = (src.get("LapDistPct") if src else None) or 0.0
        if moy > 0 and frac > 0.25:
            return [self.taux_defaut / (moy / frac)] * 4
        return [0.0] * 4

    def taux_par_tour(self):
        """% perdu par tour propre, pour chaque pneu (None avant 1 tour propre)."""
        if not self.nb_tours_propres or not (self.k or self.k_auto):
            return None
        k = self.coefficients()
        return {p: k[i] * self.stress_propre[p] / self.nb_tours_propres
                for i, p in enumerate(PNEUS)}

    def tours_restants(self, seuil, src=None):
        """Nombre de tours avant d'atteindre le seuil (ex. rouge) ou None."""
        taux = self.taux_par_tour()
        if not taux:
            return None
        est = self.estimation(src)
        return {p: (max(0.0, (est[p] - seuil) / taux[p]) if taux[p] > 1e-6 else None)
                for p in PNEUS}

    def estimation(self, src=None):
        k = self.coefficients(src)
        return {p: max(0.0, self.depart[p] - k[i] * self.cumul[p])
                for i, p in enumerate(PNEUS)}

    # ------------------------------------------------------------- calibration
    def calibrer(self, mesure):
        """mesure = usure reelle lue au puits. Ajuste les coefficients.
        Retourne un dict de diagnostic (estime vs reel) ou None."""
        estime = self.estimation()
        nouveaux = []
        ok = False
        for i, p in enumerate(PNEUS):
            perte = self.depart[p] - mesure[p]
            s = self.cumul[p]
            if s > 0 and perte > 0.2:
                nouveaux.append(perte / s)
                ok = True
            else:
                nouveaux.append(None)
        if not ok:
            return None
        ancien = self.k or [self.k_auto or 0.0] * 4
        poids = 0.5 if self.k else 1.0      # moyenne mobile apres le 1er arret
        k = []
        for i in range(4):
            if nouveaux[i] is None:
                k.append(ancien[i] if ancien[i] else
                         sum(x for x in nouveaux if x) / len([x for x in nouveaux if x]))
            elif ancien[i]:
                k.append(poids * nouveaux[i] + (1 - poids) * ancien[i])
            else:
                k.append(nouveaux[i])
        self.k = k
        self.nb_arrets_calib += 1
        return {"estime": estime, "reel": mesure, "tours": self.tours_relais}

    def etat_calibration(self):
        if self.k:
            return f"Calibrated ({self.nb_arrets_calib} stop{'s' if self.nb_arrets_calib > 1 else ''})"
        if self.k_auto:
            return "Provisional (1 lap)"
        return "Not calibrated"

    def export_calib(self):
        return {"k": self.k, "arrets": self.nb_arrets_calib}


def lire_bandes_temperature(src):
    """{pneu: [gauche, milieu, droite]} en degres, tel que publie au puits.
    Gauche/droite = cote gauche/droit de la voiture (LF gauche = exterieur)."""
    res = {}
    for p in PNEUS:
        vals = None
        for prefixe in ("tempC", "temp"):
            v = [src.get(f"{p}{prefixe}{b}") for b in "LMR"]
            if all(x is not None for x in v):
                vals = [float(x) for x in v]
                break
        if vals is None:
            return None
        res[p] = vals
    return res


def lire_temperature_reelle(src):
    """Temperatures publiees par iRacing (carcasse, sinon surface), moyenne
    des 3 bandes. Comme l'usure, iRacing ne les rafraichit qu'au puits."""
    res = {}
    for p in PNEUS:
        vals = None
        for prefixe in ("tempC", "temp"):
            v = [src.get(f"{p}{prefixe}{b}") for b in "LMR"]
            if all(x is not None for x in v):
                vals = [float(x) for x in v]
                break
        if vals is None:
            return None
        res[p] = sum(vals) / 3.0
    return res


class ModeleTemperature:
    """Temperature ESTIMEE de chaque pneu (degres C).
    Le pneu chauffe selon l'effort qu'il subit (meme calcul que l'usure) et
    refroidit vers la temperature de la piste, plus vite a haute vitesse.
    Apres le 1er tour propre, l'echelle est reglee pour que la moyenne d'un
    tour corresponde a 'temperature_cible_moyenne'. Ensuite, chaque lecture
    au puits ajuste chaque pneu separement."""

    def __init__(self, cfg, calib=None):
        t = cfg["temperature"]
        self.cible = t["temperature_cible_moyenne"]
        self.tau = t["constante_de_temps_s"]
        calib = calib or {}
        self.a = calib.get("a")            # liste de 4 facteurs de chauffe
        self.nb_calib = calib.get("arrets", 0)
        self.a_auto = None
        self.T_brut = {p: None for p in PNEUS}   # reagit a chaque virage
        self.T = {p: None for p in PNEUS}        # lissee (~8 s) : affichage et alertes
        self.T_moy = {p: None for p in PNEUS}    # moyenne ~1 tour : calibration
        self.lissage = cfg["temperature"].get("lissage_s", 8.0)
        self._p_tour = 0.0
        self._v_tour = 0.0
        self._t_tour = 0.0

    def _refroid(self, v):
        # taux de refroidissement (1/s) ; ~ 1/tau a 60 m/s, plus lent a l'arret
        return (1.0 + 0.02 * v) / (self.tau * 2.2)

    def nouveau_relais(self, t_piste, pneus_neufs=True):
        for p in PNEUS:
            if pneus_neufs or self.T[p] is None:
                self.T_brut[p] = self.T[p] = self.T_moy[p] = t_piste

    def integrer(self, stress, v, dt, t_piste):
        if dt <= 0 or dt > 0.5:
            return
        for p in PNEUS:
            if self.T[p] is None:
                self.T_brut[p] = self.T[p] = self.T_moy[p] = t_piste
        self._p_tour += sum(stress.values()) / 4.0
        self._v_tour += v * dt
        self._t_tour += dt
        a = self.facteurs(t_piste)
        r = self._refroid(v)
        for i, p in enumerate(PNEUS):
            puissance = stress[p] / dt
            self.T_brut[p] += (a[i] * puissance - (self.T_brut[p] - t_piste) * r) * dt
            self.T[p] += (self.T_brut[p] - self.T[p]) * min(1.0, dt / self.lissage)
            self.T_moy[p] += (self.T_brut[p] - self.T_moy[p]) * min(1.0, dt / 60.0)

    def _a_depuis_tour(self, t_piste):
        if self._t_tour < 15 or self._p_tour <= 0:
            return None
        p_moy = self._p_tour / self._t_tour
        v_moy = self._v_tour / self._t_tour
        return (self.cible - t_piste) * self._refroid(v_moy) / p_moy

    def fin_de_tour(self, t_piste, tour_propre=True):
        if tour_propre and self.a is None and self.a_auto is None:
            self.a_auto = self._a_depuis_tour(t_piste)
        self._p_tour = self._v_tour = self._t_tour = 0.0

    def facteurs(self, t_piste=30.0):
        if self.a:
            return self.a
        if self.a_auto:
            return [self.a_auto] * 4
        prov = self._a_depuis_tour(t_piste)
        return [prov or 0.0] * 4

    def calibrer(self, mesure, t_piste):
        """Ajuste chaque pneu selon la temperature lue au puits."""
        base = self.facteurs(t_piste)
        if not any(base):
            return None
        estime = dict(self.T_moy)
        nouveaux = []
        for i, p in enumerate(PNEUS):
            ecart_mod = (self.T_moy[p] or t_piste) - t_piste
            ecart_reel = mesure[p] - t_piste
            if ecart_mod > 3 and ecart_reel > 0:
                ratio = min(max(ecart_reel / ecart_mod, 0.6), 1.6)
                nouv = base[i] * ratio
                nouveaux.append(0.5 * nouv + 0.5 * base[i] if self.a else nouv)
            else:
                nouveaux.append(base[i])
        self.a = nouveaux
        self.nb_calib += 1
        return {"estime": estime, "reel": mesure}

    def export_calib(self):
        return {"a": self.a, "arrets": self.nb_calib}


# ===================================================================== version LMU
class ModeleUsureDirect(ModeleUsure):
    """LMU publie la gomme restante de chaque pneu en direct : pas besoin d'estimer.
    Ce modele mesure ce que chaque pneu perd par tour propre (moyenne des 5 derniers)
    pour annoncer les tours restants avant le rouge. Le taux est garde en memoire
    pour la combinaison voiture | piste, et sert des le 1er tour du relais suivant."""

    def __init__(self, cfg, calib=None):
        super().__init__(cfg, calib)
        calib = calib or {}
        self.taux_memo = calib.get("taux")          # {pneu: % par tour} du dernier relais
        self.k = None                               # pas de coefficient d'estimation
        self.live = None
        self._debut_tour = None
        self.pertes = []

    def nouveau_relais(self, depart_reel):
        super().nouveau_relais(depart_reel)
        if self.pertes:
            self.taux_memo = self._moyenne()
        self.pertes = []
        self._debut_tour = None

    def integrer(self, src, dt):
        super().integrer(src, dt)                   # blocage / patinage
        r = lire_usure_reelle(src)
        if r:
            self.live = r
            if self._debut_tour is None:
                self._debut_tour = dict(r)

    def fin_de_tour(self, tour_propre=True):
        self.tours_relais += 1
        if tour_propre and self.live and self._debut_tour:
            perte = {p: self._debut_tour[p] - self.live[p] for p in PNEUS}
            # un changement de pneus ou une valeur bizarre ne compte pas
            if all(-0.05 <= x < 25 for x in perte.values()) and max(perte.values()) > 0:
                self.pertes = (self.pertes + [perte])[-5:]
        self._debut_tour = dict(self.live) if self.live else None
        self.cumul_tour = {p: 0.0 for p in PNEUS}

    def _moyenne(self):
        return {p: sum(x[p] for x in self.pertes) / len(self.pertes) for p in PNEUS}

    def taux_par_tour(self):
        if self.pertes:
            return self._moyenne()
        return dict(self.taux_memo) if self.taux_memo else None

    def estimation(self, src=None):
        if src is not None:
            r = lire_usure_reelle(src)
            if r:
                self.live = r
        return dict(self.live) if self.live else {p: 100.0 for p in PNEUS}

    def calibrer(self, mesure):
        return None

    def etat_calibration(self):
        n = len(self.pertes)
        if n:
            return f"Live · {n} lap{'s' if n > 1 else ''} measured"
        if self.taux_memo:
            return "Live · saved wear rate"
        return "Live LMU wear"

    def export_calib(self):
        return {"taux": self.taux_par_tour() or self.taux_memo}


class ModeleTemperatureDirect(ModeleTemperature):
    """Temperatures reelles de LMU (couche interne du pneu, moyenne des 3 bandes),
    lissees sur quelques secondes pour ne pas sauter a chaque virage."""

    def __init__(self, cfg, src):
        super().__init__(cfg, None)
        self.src = src
        self.lissage = cfg["temperature"].get("lissage_direct_s", 3.0)

    def nouveau_relais(self, t_piste, pneus_neufs=True):
        pass                                        # rien a remettre a zero : on lit le vrai

    def integrer(self, stress, v, dt, t_piste):
        r = lire_temperature_reelle(self.src)
        if not r or dt <= 0:
            return
        k = min(1.0, min(dt, 2.0) / max(self.lissage, 0.1))
        for p in PNEUS:
            if self.T[p] is None:
                self.T[p] = self.T_moy[p] = r[p]
            self.T_brut[p] = r[p]
            self.T[p] += (r[p] - self.T[p]) * k
            self.T_moy[p] += (r[p] - self.T_moy[p]) * min(1.0, dt / 60.0)

    def fin_de_tour(self, t_piste, tour_propre=True):
        pass

    def facteurs(self, t_piste=30.0):
        return [1.0] * 4                            # toujours affichable

    def calibrer(self, mesure, t_piste):
        return None

    def export_calib(self):
        return {}
