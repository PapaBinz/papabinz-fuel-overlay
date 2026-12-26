# -*- coding: utf-8 -*-
"""
PapaBinZ Radio 0.4 - Mike, spotter et chef de puits. Aucun son ici : seulement les regles.

Ces regles sont lues toutes les 50 ms, a part du reste, parce qu'elles pressent.
Entree : quelques valeurs du SDK officiel d'iRacing (lecture seulement).
Une valeur absente = aucune phrase.
"""
import json

from regles import Phrase

NIV_PUITS, NIV_SPOTTER = 2, 3             # 0 = normal, 1 = urgent (regles.py)
COTES = {2: (1, 0), 3: (0, 1), 4: (1, 1), 5: (2, 0), 6: (0, 2)}     # CarLeftRight : (gauche, droite)
SURF_PISTE, SURF_ENTREE = 3, 2            # PlayerTrackSurface


def rapide(cle, sujet, texte, m, niveau, vie):
    p = Phrase(cle, sujet, texte, m, urgent=True, attend_droite=False, vie=vie)
    p.niveau = niveau
    return p


class Spotter:
    """Reglages repris de CrewChief : libre apres 150 ms, « still there » aux 3 s, 10 m/s minimum."""
    LIBRE_S, RAPPEL_S, VITESSE_MIN = 0.15, 3.0, 10.0

    def __init__(self):
        self.remettre()

    def remettre(self):
        self.dit = (0, 0)                 # ce que Mike a annonce
        self.t_moins = None               # depuis quand il y a moins de voitures qu'annonce
        self.t_parle = 0.0
        self.suite = None                 # un cote s'est libere pendant qu'une voiture arrivait de l'autre

    @property
    def a_cote(self):
        return self.dit != (0, 0)

    def etape(self, m, s, parle=False):
        clr = s.get("cotes")
        if not s.get("en_piste") or s.get("voie") or clr is None or clr == 0 \
                or (s.get("vitesse") or 0) < self.VITESSE_MIN:
            self.remettre()
            return []
        n, d = COTES.get(clr, (0, 0)), self.dit
        P = lambda cle, t, vie=1.0: self._dire(m, cle, t, vie)
        if n == d:
            self.t_moins = None
            if self.suite and not parle:
                cle, t = self.suite
                self.suite = None
                return P(cle, t)
            if self.a_cote and m - self.t_parle >= self.RAPPEL_S:
                return P("sp_la", "Toujours là.")
            return []
        if n[0] <= d[0] and n[1] <= d[1]:                 # moins de voitures : attendre 150 ms
            self.t_moins = m if self.t_moins is None else self.t_moins
            if m - self.t_moins < self.LIBRE_S - 0.001:
                return []
            self.dit, self.t_moins, self.suite = n, None, None
            if n == (0, 0):
                if d[0] and d[1]:
                    return P("sp_libre", "Libre partout.")
                return P("sp_libre_g", "Libre à gauche.") if d[0] else P("sp_libre_d", "Libre à droite.")
            if d[0] and not n[0]:
                return P("sp_libre_g", "Libre à gauche.")
            if d[1] and not n[1]:
                return P("sp_libre_d", "Libre à droite.")
            return []                                     # deux voitures -> une : encore occupe, rien a dire
        self.dit, self.t_moins, self.suite = n, None, None                 # une voiture arrive : tout de suite
        if n == (1, 1):
            return P("sp_trois", "Trois de front, tu es au milieu.")
        if n[0]:
            if d[1]:
                self.suite = ("sp_libre_d", "Libre à droite.")
            return P("sp_2g", "Deux voitures à gauche.") if n[0] == 2 else P("sp_g", "Voiture à gauche.")
        if d[0]:
            self.suite = ("sp_libre_g", "Libre à gauche.")
        return P("sp_2d", "Deux voitures à droite.") if n[1] == 2 else P("sp_d", "Voiture à droite.")

    def _dire(self, m, cle, texte, vie):
        self.t_parle = m
        return [rapide(cle, "spotter", texte, m, NIV_SPOTTER, vie)]


CHIFFRES = {10: "Dix secondes.", 5: "Cinq.", 4: "Quatre.", 3: "Trois.", 2: "Deux.", 1: "Un."}


class Pneus:
    """Temps des pneus, appris a chaque arret (jamais invente). Deux facons : apres le plein, ou en meme temps."""

    def __init__(self, chemin=None):
        self.chemin, self.m = chemin, {}
        try:
            with open(chemin, encoding="utf-8") as f:
                lu = json.load(f)
            self.m = lu if isinstance(lu, dict) else {}
        except (OSError, ValueError, TypeError):
            pass

    def total(self, cle, plein):
        """Duree prevue du service, ou None si ce changement de pneus n'a jamais ete mesure."""
        e = self.m.get(cle)
        try:
            return max(plein, e["seul"]) if e["regle"] == "ensemble" else plein + e["apres"]
        except (KeyError, TypeError):
            return None

    def apprendre(self, cle, plein, total):
        if not 2 < total < 120:
            return
        e, apres = self.m.get(cle) or {}, max(total - plein, 0.0)
        regle = e.get("regle", "apres")
        try:                                              # quelle facon aurait le mieux prevu cet arret ?
            ea, es = abs(plein + e["apres"] - total), abs(max(plein, e["seul"]) - total)
            if abs(ea - es) > 1.5:
                regle = "apres" if ea < es else "ensemble"
        except (KeyError, TypeError):
            pass
        seul = total if apres > 1.0 or not e.get("seul") else e["seul"]
        self.m[cle] = {"apres": round(apres, 1), "seul": round(seul, 1), "regle": regle}
        try:
            with open(self.chemin, "w", encoding="utf-8") as f:
                json.dump(self.m, f, indent=1)
        except (OSError, TypeError):
            pass


class Puits:
    """Limiteur, compte a rebours jusqu'a la boite, compte a rebours du service, depart."""
    FIN_M = 10.0                                          # « Box » a 10 m de la boite
    REPETE_S = 5.0

    def __init__(self, pneus=None, diag=lambda t: None):
        self.pneus, self.diag = pneus or Pneus(), diag
        self.remettre()

    def remettre(self):
        self.voie = self.lim = None
        self.t_voie = self.t_piste = self.t_sorti = None
        self.oubli_dit = False
        self.t_vite = -1e9
        self.t_lim = None
        self.restes = 0
        self.d_avant = None
        self.arrive = False                               # entre par la piste, boite pas encore atteinte
        self.compte_vu = False
        self.compte = False                               # un compte a rebours est en cours
        self.svc = None
        self.actif = None

    def etape(self, m, s):
        if not s.get("en_piste"):
            self.remettre()
            return []
        res = []
        voie, v = bool(s.get("voie")), s.get("vitesse") or 0.0
        if self.voie is False and voie:
            self.t_voie, self.arrive, self.t_sorti = m, v > 5, None
            self.compte_vu = False
        elif self.voie and not voie:
            self.t_sorti = m if self.t_voie is None or m - self.t_voie > 3 else None
            self.t_piste, self.arrive, self.restes = None, False, 0
        elif self.voie is None and voie:
            self.t_voie = m - 60                          # deja aux puits en montant dans la voiture
        self.voie = voie
        if s.get("limiteur") is not None:
            self._limiteur(m, s, v, voie, res)
        self.compte = False
        self._boite(m, s, v, voie, res)
        self._service(m, s, v, res)
        return res

    # ------------------------------------------------------------ limiteur
    def _limiteur(self, m, s, v, voie, res):
        lim, surf = bool(s["limiteur"]), s.get("surface")
        P = lambda cle, t, vie: res.append(rapide(cle, "limiteur", t, m, NIV_PUITS, vie))
        if self.lim is None:
            self.lim = lim
        if lim != self.lim:                               # confirme pendant 0,1 s
            self.t_lim = m if self.t_lim is None else self.t_lim
            if m - self.t_lim >= 0.099:
                self.lim, self.t_lim = lim, None
                if lim and v > 5:
                    P("lim_mis", "Limiteur en marche.", 1.5)
        else:
            self.t_lim = None
        if surf == SURF_PISTE and not voie:
            self.t_piste = m if self.t_piste is None else self.t_piste
            if m - self.t_piste > 5:
                self.oubli_dit = False
        elif surf == SURF_ENTREE and not voie and self.t_piste is not None and m - self.t_piste > 5 \
                and not self.oubli_dit and not lim and v > 10:
            self.oubli_dit = True                         # vraie approche des puits, pas la voie de sortie
            P("lim_oubli", "N'oublie pas le limiteur.", 1.5)
        if voie and not lim and m - (self.t_voie or m) >= 0.2:
            limite = s.get("limite")
            if v > (0.6 * limite if limite else 8.0) and m - self.t_vite >= self.REPETE_S:
                self.t_vite = m
                P("lim_vite", "Limiteur, maintenant !", 1.5)
        if not voie and self.t_sorti is not None:
            if not lim or self.restes >= 3:
                self.t_sorti = None
            elif m - self.t_sorti >= 0.5 + 4.0 * self.restes:
                self.restes += 1
                P("lim_reste", "Enlève le limiteur.", 1.5)

    # ------------------------------------------------------------ arrivee a la boite
    def _boite(self, m, s, v, voie, res):
        d, avant = s.get("d_boite"), self.d_avant
        self.d_avant = d
        if not (voie and self.arrive) or d is None or avant is None or s.get("boite") or v < 2:
            if s.get("boite"):
                if self.arrive and v >= 2 and self.compte_vu:       # deja dans la case : le dire quand meme
                    res.append(rapide("boite", "compte_boite", "Boîte !", m, NIV_PUITS, 0.4))
                self.arrive = False
            return
        w = s.get("limite") or v                          # une seconde a la limite de vitesse des puits
        if not 0 <= avant - d < 30:                       # saut ou boite depassee
            return
        self.compte = d < self.FIN_M + 6.5 * w
        for k in range(6):                                # le plus petit chiffre franchi depuis la derniere lecture
            x = self.FIN_M + k * w
            if d <= x < avant:
                if k == 0:
                    self.arrive = False
                    res.append(rapide("boite", "compte_boite", "Boîte !", m, NIV_PUITS, 0.4))
                elif k >= 3 or self.compte_vu:
                    self.compte_vu = True
                    res.append(rapide(f"n{k}", "compte_boite", CHIFFRES[k], m, NIV_PUITS, 0.4))
                break

    # ------------------------------------------------------------ service
    def _service(self, m, s, v, res):
        actif, avant = bool(s.get("actif")), self.actif
        self.actif = actif
        fuel = s.get("fuel")
        if actif and avant is False and fuel is not None:
            f = int(s.get("options") or 0)
            litres = float(s.get("litres") or 0) if f & 0x10 else 0.0
            cap = s.get("capacite")
            cible = min(fuel + litres, cap) if cap else fuel + litres
            self.svc = {"t": m, "f0": fuel, "cible": cible if litres > 0 else fuel, "pneus": f & 0x0F,
                        "pts": [(m, fuel)], "t_plein": 0.0, "plus": fuel, "t_plus": m, "dits": set(),
                        "R": None, "go": False, "rep": False}
        sv = self.svc
        if not sv:
            return
        P = lambda cle, t, vie: res.append(rapide(cle, "compte_service", t, m, NIV_PUITS, vie))
        fini = s.get("statut") == 2 and sv.get("en_cours") and not (s.get("rep_opt") or 0) > 0.5
        if s.get("statut") == 1:
            sv["en_cours"] = True
        if (not actif or fini) and not sv["go"]:
            sv["go"] = True
            if v < 1.0 and s.get("boite") is not False and m - sv["t"] > 1.0:     # parti avant la fin : rien a dire
                P("partez", "Go, go, go !", 1.5)
                if sv["pneus"] and not sv["rep"]:
                    self.pneus.apprendre(self._cle(s, sv), sv["t_plein"], m - sv["t"])
            self.diag(f"Service : {m - sv['t']:.1f} s, plein {sv['t_plein']:.1f} s, pneus {sv['pneus']}, "
                      f"prevu a la fin {sv['R']}, statut {s.get('statut')}")
        if not actif:
            self.svc = None
            return
        if sv["go"] or fuel is None:
            return
        R = self._reste(m, s, sv, fuel)
        sv["R"] = None if R is None else round(R, 1)
        if R is None:
            return
        sv["long"] = sv.get("long") or R > 10.2
        self.compte = R < 6.5
        for k in (1, 2, 3, 4, 5, 10):
            if k - 0.5 < R <= k and k not in sv["dits"]:
                if (k == 10 and not sv["long"]) or (k < 3 and k + 1 not in sv["dits"]):
                    break                                 # mesure arrivee trop tard : ni « dix », ni « deux, un » tout seuls
                sv["dits"].add(k)
                P(f"n{k}", CHIFFRES[k], 0.4)
                break

    @staticmethod
    def _cle(s, sv):
        return f"{s.get('voiture') or '?'} / pneus {sv['pneus']}"

    def _reste(self, m, s, sv, fuel):
        """Secondes de service restantes, ou None tant que rien n'est mesure."""
        if fuel > sv["plus"] + 0.005:
            sv["plus"], sv["t_plus"], sv["t_plein"] = fuel, m, m - sv["t"]
            sv["pts"].append((m, fuel))
            sv["pts"] = [p for p in sv["pts"] if m - p[0] <= 3.0]
        manque = sv["cible"] - fuel
        plein = 0.0
        if manque > 0.1 and not (sv["plus"] > sv["f0"] + 0.5 and m - sv["t_plus"] > 1.5):
            (t0, l0), (t1, l1) = sv["pts"][0], sv["pts"][-1]
            if t1 - t0 < 1.0 or l1 - l0 < 0.3:
                return None                               # debit de la pompe pas encore mesure
            plein = manque * (t1 - t0) / (l1 - l0)
        R = plein
        if sv["pneus"]:
            deja = m - sv["t"]
            fin_plein = deja + plein if plein else sv["t_plein"]
            total = self.pneus.total(self._cle(s, sv), fin_plein)
            if total is None:
                return None
            R = max(total - deja, 0.0)
        rep = s.get("rep") or 0.0
        if rep > 0:
            sv["rep"] = True
            R = max(R, rep)
        return R
