# -*- coding: utf-8 -*-
"""
PapaBinZ Radio 0.6 - Mike, chef de course (suite) : position et depassements, position estimee a la sortie
des puits, temperatures, tour de formation, sorties de piste, temps au tour, autres classes, perles de sagesse.

Lecture seulement, comme course.py. Une valeur absente = aucune phrase.
"""
import json
import random
from collections import deque
from statistics import median

COURSE_EN_COURS, FINIE, FORMATION = 4, 5, 3
NEUTRE, NOIR, ROUGE, PRET = 0x4000 | 0x8000, 0x10000, 0x10, 0x20000000
POS_MAX, DEG_MAX = 40, 60
PERLES = 10
RALES = {"perte": (1, 5), "hors": (2, 3, 4)}       # quelle rale pour quel ennui


def cle_temps(t):
    """102.34 -> ('lt_1_42+dx_3', '1 minute 42,3') ou None si Mike n'a pas ce chiffre."""
    d = int(round(t * 10))
    mn, s = divmod(d // 10, 60)
    if mn > 2 or (mn == 0 and s < 20):
        return None
    return f"lt_{mn}_{s}+dx_{d % 10}", (f"{mn} minute{'s' if mn > 1 else ''} " if mn else "") + f"{s},{d % 10}"


class Reperes:
    """Entree et sortie de la voie des puits, reperees quand une voiture y passe, et gardees par piste."""

    def __init__(self, chemin=None):
        self.chemin, self.m, self.vus = chemin, {}, {}
        try:
            with open(chemin, encoding="utf-8") as f:
                lu = json.load(f)
            self.m = lu if isinstance(lu, dict) else {}
        except (OSError, ValueError, TypeError):
            pass

    def noter(self, piste, quoi, pct):
        v = self.vus.setdefault((piste, quoi), deque(maxlen=9))
        v.append(pct)
        a = v[0]                                  # la ligne peut etre au milieu : mediane autour du premier
        x = (a + median((p - a + 0.5) % 1.0 - 0.5 for p in v)) % 1.0
        d = self.m.setdefault(piste, {})
        vieux, d[quoi] = d.get(quoi), round(x, 4)
        if vieux is None or abs(vieux - x) > 0.001:
            try:
                with open(self.chemin, "w", encoding="utf-8") as f:
                    json.dump(self.m, f, indent=1)
            except (OSError, TypeError):
                pass

    def lire(self, piste):
        d = self.m.get(piste) or {}
        try:
            e, x = float(d["entree"]), float(d["sortie"])
        except (KeyError, TypeError, ValueError):
            return None
        return (e, x) if 0.003 < (x - e) % 1.0 < 0.4 else None


class Plus:
    STABLE_S, POS_MIN_S, POS_PUITS_S = 4.0, 12.0, 90.0

    def __init__(self, course, reperes=None, hasard=None):
        self.c, self.reperes, self.h = course, reperes or Reperes(), hasard or random.Random()
        self.temp, self.temp_ses = {}, None
        self.reste = []                           # perles pas encore dites : aucune ne revient avant les autres
        self.remettre()

    def remettre(self):
        self.devant = self.cand = None            # voitures de ma classe devant moi (confirme, en observation)
        self.t_cand = 0.0
        self.t_pos = -1e9
        self.fantomes = {}
        self.t_aux_puits, self.t_ennui = {}, {}
        self.t_sorti = None
        self.avant = {}
        self.estime = (-1e9, None)
        self.vu_classe, self.t_classe = {}, {"cl_rap": -1e9, "cl_lent": -1e9}
        self.t_hors = self.inc_hors = None
        self.t_retour = None
        self.long_dit = False
        self.t_lim = self.t_off = -1e9
        self.tour_hors = False
        self.tours_dit = 0
        self.relance = False
        self.ennuis = deque(maxlen=6)
        self.prochaine = None
        self.t_rale = -1e9

    def _actif(self, sujet):
        return not self.c.r.get("silence") and self.c.r["sujets"].get(sujet, True)

    # ------------------------------------------------------------ boucle
    def etape(self, t, f, etat, course, voie, fini):
        c, s = self.c, self.c.s
        self._reperer()
        self._temperature()
        if course:
            self._formation(f, etat)
        self._sorties(voie, fini)
        lc = c._v("CarIdxLapCompleted", s.get("PlayerCarIdx"))
        lance = course and etat == COURSE_EN_COURS and (lc or 0) >= 1 and not f & (NEUTRE | ROUGE)
        self._memoriser(voie)
        if lance:
            self._position(voie)
            if not f & NOIR:
                self._sortie_puits(voie)
            if not voie:
                self._classes()
                self._perles(t)
        else:
            self.cand = None

    # ------------------------------------------------------------ position
    def _memoriser(self, voie):
        c, s, m = self.c, self.c.s, self.c.m
        moi = s.get("PlayerCarIdx")
        cl = c._v("CarIdxClass", moi)
        for i, x in c.prog.items():
            if i == moi or c._v("CarIdxClass", i) != cl:
                continue
            self.fantomes[i] = x                  # garde sa derniere place si elle quitte la piste
            if c._v("CarIdxOnPitRoad", i):
                self.t_aux_puits[i] = m
            if c._v("CarIdxTrackSurface", i) == 0:
                self.t_ennui[i] = m
        if voie:
            self.t_sorti = m

    def _position(self, voie):
        c, m = self.c, self.c.m
        x = c.prog.get(c.s.get("PlayerCarIdx"))
        if x is None or voie:
            self.cand = None
            return
        A = frozenset(i for i, p in self.fantomes.items() if p > x)
        if A != self.cand:
            self.cand, self.t_cand = A, m
            return
        if m - self.t_cand < self.STABLE_S or A == self.devant:
            return
        if m - self.t_pos < self.POS_MIN_S:
            return
        vieux, rang = self.devant, len(A) + 1
        puits = self.t_sorti is not None and m - self.t_sorti < 30
        if vieux is None:
            self.devant = A
            self._dire_pos("po_ici", "", rang)
            return
        self.devant = A
        if len(vieux) + 1 == rang and not puits:
            return
        vrai = lambda i: i in c.prog and m - self.t_aux_puits.get(i, -1e9) > 20 and m - self.t_ennui.get(i, -1e9) > 15
        if puits:
            self._dire_pos("po_ici", "", rang)
        elif len(A) < len(vieux) and any(vrai(i) for i in vieux - A):
            self._dire_pos("po_gagne", "Beau dépassement. ", rang)
        elif len(A) == len(vieux) + 1:
            self.ennuis.append((m, "perte"))
            self._dire_pos("po_perd", "On a perdu une place. ", rang)
        elif len(A) > len(vieux):
            self.ennuis.append((m, "perte"))
            self._dire_pos("po_ici", "", rang)
        elif rang == 1 or m - self.t_pos > self.POS_PUITS_S:      # arrets et abandons des autres : pas a chaque fois
            self._dire_pos("po_ici", "", rang)

    def _dire_pos(self, son, avant, rang):
        if rang > POS_MAX:
            return
        self.t_pos = self.c.m
        self.c._dire("position", "position", f"{avant}Position : P{rang}.", vie=9, droite=True, son=f"{son}+pos_{rang}")
        self.c.diag(f"Position P{rang} ({son})")

    # ------------------------------------------------------------ position estimee a la sortie des puits
    def _reperer(self):
        c, s = self.c, self.c.s
        pits, piste = s.get("CarIdxOnPitRoad"), s.get("piste")
        if not pits or not piste:
            return
        vu = {}
        for i in c.prog:
            p, q = c._v("CarIdxLapDistPct", i), bool(c._v("CarIdxOnPitRoad", i))
            vu[i] = (p, q)
            if i in self.avant:
                p0, q0 = self.avant[i]
                if q != q0 and 0 < (p - p0) % 1.0 < 0.01:       # elle roule : pas un remorquage
                    self.reperes.noter(piste, "entree" if q else "sortie", p)
        self.avant = vu

    def estimer(self):
        """Ma position a la sortie si j'arrete au prochain passage, ou None."""
        c, s = self.c, self.c.s
        moi, arret, r = s.get("PlayerCarIdx"), s.get("arret_s"), self.reperes.lire(s.get("piste"))
        L = median(c.tours) if c.tours else s.get("LapBestLapTime")
        x, p = c.prog.get(moi), c.pct
        if not arret or not 8 < arret < 300 or not r or not L or L <= 0 or x is None or p is None:
            return None
        e, so = r
        avant = 0.0 if s.get("OnPitRoad") else (e - p) % 1.0
        t = avant * L + arret
        mien, rang = x + avant + (so - e) % 1.0, 1
        for i, px in self.fantomes.items():
            if i in c.prog:
                Li = next((v for v in (c._v("CarIdxLastLapTime", i), c._v("CarIdxBestLapTime", i))
                           if v and 0.8 * L < v < 1.3 * L), L)
                px += max(t - (arret / 2 if c._v("CarIdxOnPitRoad", i) else 0), 0) / Li
            rang += px > mien
        return rang

    def _sortie_puits(self, voie):
        c, s, m = self.c, self.c.s, self.c.m
        etat = s.get("etat_puits")
        ouvert = c._tient("sp_ouvert", etat == "ouvert" and not voie and not s.get("assez"), 6.0)
        alerte = c._tient("sp_alerte", bool(s.get("alerte_pit")) and not voie and not s.get("assez"), 3.0)
        entre = voie and c.voie_avant is False
        if not (ouvert or alerte or entre):
            return
        rang = self.estimer()
        quand, dit = self.estime
        if rang is None or rang > POS_MAX or m - quand < 60 and rang == dit:
            return
        self.estime = (m, rang)
        c._dire("sortie_pos", "sortie_pos", f"Sortie des puits estimée : environ P{rang}.", vie=8 if entre else 15,
                son=f"{'ps_entree' if entre else 'ps_sortie'}+pos_{rang}")
        c.diag(f"Sortie des puits estimee : P{rang}, arret {s.get('arret_s')} s")

    # ------------------------------------------------------------ temperatures
    def _temperature(self):
        c, s, m = self.c, self.c.s, self.c.m
        if self.temp_ses != c.session:
            self.temp, self.temp_ses = {}, c.session
        piste = s.get("TrackTempCrew")
        for k, v, nom in (("p", piste if piste is not None else s.get("TrackTemp"), "Piste"), ("a", s.get("AirTemp"), "Air")):
            if v is None or not -30 < v < 90:
                continue
            ref, quand = self.temp.setdefault(k, (v, m))
            if not c._tient("temp_" + k, abs(v - ref) > float(c.r.get("temp_deg", 2)) and m - quand > float(c.r.get("temp_min_s", 120)), 10):
                continue
            self.temp[k] = (v, m)
            d = int(round(v))
            if 1 <= d <= DEG_MAX:
                h = v > ref
                c._dire("temp_" + k, "temperature", f"{nom} plus {'chaude' if h else 'froide'} : {d} degrés." if k == "p"
                        else f"Air plus {'chaud' if h else 'froid'} : {d} degrés.", vie=40, droite=True,
                        son=f"tmp_{k}{'h' if h else 'b'}+deg_{d}")

    # ------------------------------------------------------------ tour de formation
    def _formation(self, f, etat):
        c, s = self.c, self.c.s
        roule = etat == FORMATION and (s.get("Speed") or 0) > 8
        if c._tient("formation", roule, 3.0):
            c._dire("fo_debut", "formation", "Tour de formation. Garde ta position et chauffe les pneus.", vie=10)
        self.relance = etat == FORMATION and (self.relance or bool(f & 0x200))
        if c._tient("fo_fin", roule and bool(f & PRET or self.relance and (c.pct or 0) > 0.88), 0.3) \
                and c._il_y_a("fo_debut") > 15:
            c._dire("fo_fin", "formation", "Prépare-toi. Drapeau vert bientôt.", vie=5)

    # ------------------------------------------------------------ mes sorties de piste (approximatif)
    def _sorties(self, voie, fini):
        c, s, m = self.c, self.c.s, self.c.m
        n = s.get("PlayerCarMyIncidentCount")
        dehors = s.get("PlayerTrackSurface") == 0 and not voie and not fini
        if dehors:
            if self.t_hors is None:
                rebond = self.t_retour is not None and m - self.t_retour < 1.0      # deux roues au bord : la meme sortie
                self.t_hors = m
                if not rebond:
                    self.inc_hors, self.long_dit = n, False
            self.t_retour = None
            self.tour_hors = True
            if not self.long_dit and m - self.t_hors >= 2.0:
                self.long_dit = True
                self.ennuis.append((m, "hors"))
                if m - self.t_off > 30 and not (self._actif("x") and m - c.x.t < 5):    # le X vient de le dire
                    self.t_off = m
                    c._dire("hp_off", "sorties", "On est hors piste. Reviens prudemment.", vie=3)
            return
        if self.t_hors is not None:
            self.t_hors, self.t_retour = None, m
        if self.t_retour is None:
            return
        if voie or fini or m - self.t_retour > 3:
            self.t_retour = None
        elif not self.long_dit and n is not None and self.inc_hors is not None and n > self.inc_hors:
            self.t_retour = None                  # iRacing a compte la sortie : ce n'etait pas un simple vibreur
            self.ennuis.append((m, "hors"))
            if m - self.t_lim > 60 and not self._actif("x"):      # 0.8.5 : le X est deja annonce
                self.t_lim = m
                c._dire("hp_lim", "sorties", "Limites de piste. Reste sur la piste.", vie=6, droite=True)

    # ------------------------------------------------------------ temps au tour
    def tour(self, t, course, meilleur):
        """Appele apres un tour propre. Retourne (son, texte) a coller au « meilleur tour », ou None."""
        c, k = self.c, cle_temps(t)
        if k is None or not self._actif("temps"):
            return None
        if meilleur:
            self.tours_dit = c.nb_tours
            return k
        pas = 1 if c.s.get("qualif") else int(c.r.get("temps_tours", 4)) if course else 2
        if c.nb_tours - self.tours_dit >= pas:
            self.tours_dit = c.nb_tours
            c._dire("temps", "temps", f"Dernier tour : {k[1]}.", vie=20, droite=True, son="te_dernier+" + k[0])
        return None

    # ------------------------------------------------------------ autres classes
    def _classes(self):
        c, s, m = self.c, self.c.s, self.c.m
        moi, est = s.get("PlayerCarIdx"), s.get("temps_classe") or {}
        mien, p, cl = est.get(moi), c.pct, c._v("CarIdxClass", moi)
        if not mien or p is None:
            return
        seuil = float(c.r.get("autre_classe_s", 10))
        for i in c.prog:
            e = est.get(i)
            if i == moi or not e or c._v("CarIdxClass", i) == cl or abs(e / mien - 1) < 0.015:
                continue
            q = c._v("CarIdxLapDistPct", i)
            rapide = e < mien
            g = ((p - q) % 1.0) * e if rapide else ((q - p) % 1.0) * mien
            if g > 1.5 * seuil:
                self.vu_classe.pop(i, None)
                continue
            if not 1.0 < g <= seuil or c._v("CarIdxOnPitRoad", i) or c._v("CarIdxTrackSurface", i) != 3:
                continue
            if i in self.vu_classe:
                continue
            self.vu_classe[i] = m
            cle = "cl_rap" if rapide else "cl_lent"
            if m - self.t_classe[cle] < 40:       # un peloton : une seule annonce
                continue
            self.t_classe[cle] = m
            c._dire(cle, "classes", "Classe plus rapide derrière." if rapide else "Classe plus lente devant.", vie=4)
            c.diag(f"Autre classe : voiture {i}, {g:.0f} s {'derriere' if rapide else 'devant'}")

    # ------------------------------------------------------------ perles de sagesse et rales
    def _perles(self, t):
        c, m = self.c, self.c.m
        pas = float(c.r.get("perles_min", 6)) * 60
        if self.prochaine is None:
            self.prochaine = m + pas * self.h.uniform(0.6, 1.2)
        while self.ennuis and m - self.ennuis[0][0] > 300:
            self.ennuis.popleft()
        rale = len(self.ennuis) >= 3 and m - self.t_rale > 600 and m - self.ennuis[-1][0] > 15
        if not rale and m < self.prochaine:
            return
        if not c.s.get("droite") or m - max(c.dits.values(), default=-1e9) < 20 or c.n_dit is not None \
                or (c.s.get("SessionTimeRemain") or 1e9) < 300 or (c.s.get("Speed") or 0) < 20:
            return
        moi = c.s.get("PlayerCarIdx")
        for cote, i in (("av", c.voisin["av"][0]), ("ar", c.voisin["ar"][0])):
            e = None if i is None else c._ecart(i, moi, t) if cote == "av" else c._ecart(moi, i, t)
            if e is not None and e < 1.5:         # en bataille : silence
                return
        self.prochaine = m + pas * self.h.uniform(0.8, 1.4)
        if rale:
            quoi = [q for _m, q in self.ennuis]
            k = self.h.choice(RALES[max(("perte", "hors"), key=quoi.count)])
            self.t_rale = m
            self.ennuis.clear()
            cle, txt = f"ra_{k}", "Mike râle un peu."
        else:
            if not self.reste:
                self.reste = self.h.sample(range(1, PERLES + 1), PERLES)
            cle, txt = f"sa_{self.reste.pop()}", "Un conseil de Mike."
        c._dire(cle, "perles", txt, vie=6, droite=True, niveau=-1)
