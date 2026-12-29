# -*- coding: utf-8 -*-
"""
PapaBinZ Radio 0.6 - Mike, chef de course : drapeaux, penalites, incidents devant, fin de course,
ecarts, arrets des adversaires et rythme. Aucun son ici : seulement les regles.

Entree : valeurs du SDK officiel d'iRacing (lecture seulement), lues dix fois par seconde.
Une valeur absente = aucune phrase.

iRacing publie le drapeau noir, mais PAS le genre de penalite ni sa duree : ce texte existe
seulement a l'ecran. Mike dit donc quoi faire pour chaque genre et ne devine jamais lequel.
"""
import math
from bisect import bisect_left
from collections import deque
from statistics import median

from course_plus import Plus
from compteur_x import CompteurX
from incident_devant import DEFAUT_INCIDENT, DetecteurIncident
from regles import Phrase

DAMIER, BLANC, VERT, JAUNE, ROUGE, BLEU, DEBRIS = 1, 2, 4, 0x8 | 0x100, 0x10, 0x20, 0x40
UN_AU_VERT, NEUTRE, NOIR, DQ = 0x200, 0x4000 | 0x8000, 0x10000, 0x20000 | 0x200000
ENROULE, REPARER = 0x80000, 0x100000
COURSE_EN_COURS, FINIE = 4, 5
TEMPS_ILLIMITE = 172800
NIV_INCIDENT = 1.5                        # juste apres le spotter et les puits
SURF_ENTREE = 2


def cle_secondes(e):
    """3.24 -> ('s_32', '3,2 secondes') ; au-dela de 5 s, a la seconde pres."""
    d = int(round(e * 10)) if e < 4.95 else int(round(e)) * 10
    d = min(max(d, 1), 300)
    t = f"{d // 10}" if d % 10 == 0 else f"{d // 10},{d % 10}"
    return f"s_{d}", f"{t} seconde{'s' if d >= 20 else ''}"


def tours_a_faire(prog, mon_temps, leader_prog, leader_temps, total=None, temps=None):
    """Tours qu'il me reste a commencer, en passant la ligne (celui qui commence compris).

    Le damier tombe quand le leader finit la distance, ou passe la ligne apres la fin du chrono ;
    chacun finit a son passage suivant. Retourne (tours, certain) ou (None, False)."""
    if not mon_temps or mon_temps <= 0:
        return None, False
    choix = []
    if total:
        retard = max(math.floor(leader_prog - prog + 1e-6), 0)
        x = (leader_prog - prog) % 1.0
        choix.append((total - int(round(prog)) - retard, retard == 0 or 0.1 < x < 0.9))
    if temps is not None:
        tl = leader_temps or mon_temps
        a = (math.floor(leader_prog + 1e-6) + 1 - leader_prog) * tl
        k = 0 if temps <= a else int(math.ceil((temps - a) / tl - 1e-9))
        damier = a + k * tl
        n = max(int(math.ceil(damier / mon_temps - 1e-9)), 1)
        meme = abs(leader_prog - prog) < 0.002
        seuil = 5.0 + 0.01 * temps
        apres = damier - temps                    # le leader passe la ligne tant de secondes apres zero
        reste = n * mon_temps - damier            # et moi, tant de secondes apres le damier
        sur = seuil < apres < tl - seuil / 2 and (meme or seuil / 2 < reste < mon_temps - seuil / 2)
        choix.append((n, sur))
    if not choix:
        return None, False
    n = min(c[0] for c in choix)
    return (n, all(c[1] for c in choix if c[0] == n)) if n >= 1 else (None, False)


def distance_finale(prog, mon_temps, leader_prog, leader_temps, total=None, temps=None):
    """0.8.2 : (au moins, au plus) tours encore a rouler jusqu'a MON arrivee, a n'importe quel point du tour."""
    choix = []
    if total:
        choix.append((max(total - prog - 1, 0.0) if leader_prog - prog > 1 else max(total - prog, 0.0), max(total - prog, 0.0)))
    if temps is not None and mon_temps and mon_temps > 0:
        tl, frac, bornes = leader_temps or mon_temps, prog % 1.0, []
        a = (math.floor(leader_prog + 1e-6) + 1 - leader_prog) * tl
        for signe in (-1, 1):                     # le leader passe la ligne juste avant, ou juste apres zero
            x = temps + signe * (5.0 + 0.01 * temps)
            damier = a + (0 if x <= a else int(math.ceil((x - a) / tl - 1e-9))) * tl
            bornes.append(max(math.ceil(frac + damier / mon_temps * (1 + 0.01 * signe) - 1e-9), 1) - frac)
        choix.append(tuple(bornes))
    return (min(c[0] for c in choix), min(c[1] for c in choix)) if choix else None


class Course:
    LIGNE_MIN_S = 10.0

    def __init__(self, reglages, diag=lambda t: None, reperes=None):
        self.r, self.diag = reglages, diag
        self.plus = Plus(self, reperes)
        self.x = CompteurX(self)                  # 0.8.5
        self.det = DetecteurIncident(dict(DEFAUT_INCIDENT, secondes=float(reglages.get("incident_s", 10))))
        self.session = None
        self.remettre()

    def remettre(self):
        """Nouvelle session ou sortie de la voiture."""
        self.plus.remettre()
        self.x.remettre()
        self.debut = None
        self.f = None                             # drapeaux de la lecture precedente
        self.depuis, self.dits = {}, {}           # nom -> debut de l'etat, derniere annonce
        self.noir = self.leve = self.rep = self.dq = False
        self.t_noir_fin = self.t_leve_fin = None
        self.lignes_noir = 0
        self.t_vert = -1e9
        self.etat = None
        self.neutre = False
        self.inc = {}
        self.t_inc = -1e9
        self.det.reinitialiser()
        self.pct = None
        self.t_ligne = -1e9
        self.temps_avant = None
        self.damier_dit = False
        self.n_dit = None
        self.blanc_attendu = None
        self.hist, self.prog, self.decal = {}, {}, {}
        self.voisin = {"av": (None, 0.0), "ar": (None, 0.0)}
        self.ecart_dit = {"av": (-1e9, None, None, 0), "ar": (-1e9, None, None, 0)}
        self.t_du = {}
        self.suivis = {}
        self.voie_avant = None
        self.tours = deque(maxlen=6)
        self.meilleur = None
        self.sale = True                          # le tour en cours ne compte pas pour le rythme
        self.attend_temps = self.dernier_temps = None
        self.nb_tours = 0
        self.rythme_dit = -99
        self.alterne = 0

    # ------------------------------------------------------------ boucle
    def etape(self, m, s):
        """m : horloge ; s : dict des valeurs du SDK, ou None hors de la voiture."""
        if not s:
            if self.debut is not None:
                self.remettre()
            return []
        if s.get("SessionNum") != self.session:
            self.remettre()
            self.session = s.get("SessionNum")
        if self.debut is None:
            self.debut = m
        res = []
        self.res, self.m, self.s = res, m, s
        course = s["genre"] == "Race"
        voie = bool(s.get("OnPitRoad"))
        etat = s.get("SessionState")
        f = int(s.get("SessionFlags") or 0) & 0xFFFFFFFF
        fini = (etat or 0) >= FINIE
        t = s.get("SessionTime") or m
        if f != self.f:
            self.diag(f"Drapeaux 0x{f:08x}, etat {etat}, tour {self.nb_tours}")
        ligne = self._ligne()
        self._suivre(t)
        self._drapeaux(f, etat, course, voie, fini)
        self._penalites(f, voie, fini, ligne)
        self._incident(t, f, etat, voie)
        self.x.etape(course, etat)
        if ligne:
            self._passage(f, course, fini)
        self._fin(f, course, fini)
        if course and etat == COURSE_EN_COURS and self.nb_tours >= 1 and not f & NEUTRE:
            self._ecarts(t, voie)
        elif course and f & NEUTRE:
            self.voisin = {"av": (None, m), "ar": (None, m)}
        if course:
            self._rivaux(t, fini)
        self._rythme(f, course, fini, voie, ligne)
        self.plus.etape(t, f, etat, course, voie, fini)
        self.f, self.etat, self.voie_avant = f, etat, voie
        return res

    def _dire(self, cle, sujet, texte, urgent=False, vie=8.0, droite=False, son=None, niveau=None):
        p = Phrase(cle, sujet, texte, self.m, urgent=urgent, attend_droite=droite, vie=vie, son=son)
        if niveau is not None:
            p.niveau = niveau
        self.res.append(p)
        self.dits[cle] = self.m

    def _il_y_a(self, cle):
        return self.m - self.dits.get(cle, -1e9)

    def _tient(self, nom, vrai, duree):
        """Vrai une seule fois, quand l'etat dure depuis `duree` secondes."""
        if not vrai:
            self.depuis.pop(nom, None)
            return False
        d = self.depuis.setdefault(nom, self.m)
        if d is not None and self.m - d >= duree:
            self.depuis[nom] = None
            return True
        return False

    # ------------------------------------------------------------ ligne de depart
    def _ligne(self):
        p, avant = self.s.get("LapDistPct"), self.pct
        if p is None or p < 0:
            return False
        self.pct = p
        if avant is not None and avant > 0.9 and p < 0.1 and self.m - self.t_ligne > self.LIGNE_MIN_S:
            self.t_ligne = self.m
            return True
        return False

    # ------------------------------------------------------------ drapeaux
    def _drapeaux(self, f, etat, course, voie, fini):
        D = lambda *a, **k: self._dire(a[0], "drapeaux", a[1], **k)
        if course and self.etat in (1, 2, 3) and etat == COURSE_EN_COURS:
            self.t_vert = self.m
            D("dr_vert", "Vert, vert, vert !", urgent=True, vie=3)
        neutre = bool(f & NEUTRE)
        if self._tient("neutre", neutre and not fini, 0.3):
            self.neutre = True
            D("dr_neutre", "Neutralisation. Ralentis et garde ta position.", urgent=True)
        if not neutre and self.neutre:
            self.neutre = False
            if etat == COURSE_EN_COURS and not f & ROUGE:
                self.t_vert = self.m
                D("dr_vert", "Vert, vert, vert !", urgent=True, vie=3)
        if course and self._tient("un_vert", f & UN_AU_VERT and not fini, 0.3):
            if etat != 3 or not self.r["sujets"].get("formation", True):    # sinon le tour de formation le dit deja
                D("dr_relance", "Départ au prochain tour.")
        if self._tient("rouge", f & ROUGE, 0.3):
            D("dr_rouge", "Drapeau rouge. Ralentis.", urgent=True)
        if fini or voie or neutre:
            return
        if self._tient("bleu", f & BLEU, 0.5) and self._il_y_a("dr_bleu") > 30:
            D("dr_bleu", "Drapeau bleu. Voiture plus rapide derrière.", vie=5)
        if self._tient("jaune", f & JAUNE, 0.3) and self._il_y_a("dr_jaune") > 20 and self.m - self.t_inc > 8:
            D("dr_jaune", "Drapeau jaune. Attention.", urgent=True, vie=4)
        if self._tient("debris", f & DEBRIS, 0.5) and self._il_y_a("dr_debris") > 300:
            D("dr_debris", "Débris en piste. Attention.", vie=5)

    # ------------------------------------------------------------ penalites
    def _penalites(self, f, voie, fini, ligne):
        P = lambda cle, t, **k: self._dire(cle, "penalites", t, urgent=True, **k)
        if self._tient("dq", f & DQ, 0.3) and not self.dq:
            self.dq = True
            P("pen_dq", "Disqualifiés. Dégage la trajectoire.")
        if self.dq:
            return
        leve, noir = bool(f & ENROULE), bool(f & NOIR and not f & ENROULE)
        # ralentir : drapeau noir enroule
        if self._tient("leve", leve and not fini, 0.3) and not self.leve:
            self.leve = True
            P("pen_lever", "Ralentis dès que c'est sûr, jusqu'à ce que ça s'efface.", vie=4)
        if self.leve and self._tient("leve_fin", not leve, 0.5):
            self.leve = False
            if not noir and not fini:
                P("pen_leve", "C'est effacé. Pousse.", vie=4)
        # penalite a purger : drapeau noir
        if self._tient("noir", noir, 0.3) and not self.noir:
            self.noir, self.lignes_noir = True, 0
            if voie:
                P("pen_puits", self.TXT_PUITS, vie=6)
            else:
                P("pen_noir", "Drapeau noir. Pénalité à purger d'ici trois tours. Lis le message : "
                              "passage par les puits, stop and go, ou temps d'attente.", vie=15)
        elif self.noir and self._tient("noir_fin", not noir, 0.3):
            self.noir = False
            P("pen_fini", "Pénalité effacée. On repart.", vie=6)
        self._tient("noir_fin", self.noir and not noir, 9e9)
        if self._tient("rep", f & REPARER and not voie, 0.3) and not self.rep:
            self.rep = True                       # une seule fois : pas de rappel
            P("pen_rep", "Drapeau noir à rond orange. Réparations aux puits d'ici trois tours.", vie=12)
        elif self._tient("rep_fin", self.rep and not f & REPARER, 3.0):
            self.rep = False
        entree = self.s.get("PlayerTrackSurface") == SURF_ENTREE or voie
        if self.noir and entree and self._il_y_a("pen_puits") > 60 and self._il_y_a("pen_noir") > 8 \
                and (self.s.get("Speed") or 0) > 8:
            P("pen_puits", self.TXT_PUITS, vie=8)
        if ligne and not fini and not voie:
            if self.noir:
                self.lignes_noir += 1
                if self.lignes_noir <= 3 and self._il_y_a("pen_noir") > 20:
                    P("pen_rappel", "Drapeau noir encore sorti. Rentre ce tour-ci.")

    TXT_PUITS = ("Passage par les puits : ne t'arrête pas. Stop and go ou temps d'attente : reste dans la boîte "
                 "jusqu'à ce que ça s'efface. Aucun service.")

    # ------------------------------------------------------------ incident devant
    def _incident(self, t, f, etat, voie):
        s = self.s
        if not s.get("longueur_m"):
            return
        a = self.det.actualiser(t, s.get("PlayerCarIdx"), s.get("CarIdxLapDistPct"), s.get("CarIdxTrackSurface"),
                                s.get("CarIdxOnPitRoad"), s["longueur_m"], ignorer=s.get("pace") or (),
                                ma_vitesse=s.get("Speed"), moi_dans_puits=voie)
        if not a or etat != COURSE_EN_COURS or f & NEUTRE or self.m - self.t_vert < 15 \
                or (s.get("Speed") or 0) < 15:
            return
        i = a["idx"]
        recent = self.m - self.inc.get(i, -1e9) < 20
        self.inc[i] = self.m
        if recent or self.m - self.t_inc < 6:
            return
        self.t_inc = self.m
        v = self.det.vitesse.get(i)
        arret = a["raison"] == "arretee" or (v is not None and v < 4)
        cle, txt = ("acc_arret", "Accident devant ! Attention.") if arret else \
                   ("acc_piste", "Voiture hors piste devant.") if a["raison"] == "hors piste" else \
                   ("acc_lent", "Voiture lente devant.")
        self._dire(cle, "incident", txt, urgent=True, vie=2.5, niveau=NIV_INCIDENT)
        self.diag(f"Incident devant : voiture {i}, {a['raison']}, {a['metres']:.0f} m, {a['secondes']:.1f} s")

    # ------------------------------------------------------------ fin de course
    def _passage(self, f, course, fini):
        self.nb_tours += 1
        if fini:
            if not self.damier_dit:
                self.damier_dit = True
                self._dire("dr_damier", "drapeaux", "Drapeau à damier. Beau travail, Pilote.", vie=15)
            return
        if not (course or self.s.get("qualif")):
            return
        if f & BLANC:
            self._dernier(True)
            return
        n, sur = self._tours(course)
        if n is None or n > 4 or n == self.n_dit:
            return
        if n == 1:
            if sur:
                self.blanc_attendu = self.m       # le drapeau blanc suit peut-etre dans la seconde
            return
        self.n_dit = n
        mot = {2: "deux", 3: "trois", 4: "quatre"}[n]
        fin = ". Le prochain est le dernier" if n == 2 and sur else ""
        self._dire(f"tr_{n}", "fin", f"{'Encore' if sur else 'Encore environ'} {mot} tours{fin}.", vie=10,
                   son=f"tr_{n}" if sur else f"ta_{n}")

    def _dernier(self, blanc):
        self.blanc_attendu = None
        if self.n_dit == 1:
            return
        self.n_dit = 1
        self._dire("dernier", "fin", "Drapeau blanc. Dernier tour." if blanc else "C'est le dernier tour.", vie=10,
                   son="dr_blanc" if blanc else "tr_1")

    def reste(self):
        """(au moins, au plus) tours jusqu'a mon arrivee en course, ou None. Suit la derniere lecture."""
        s = getattr(self, "s", None)
        if not s or self.debut is None or s.get("genre") != "Race" or s.get("SessionState") != COURSE_EN_COURS:
            return None
        if self.n_dit == 1 and self.pct is not None:      # dernier tour, certain
            return (1.0 - self.pct, 1.0 - self.pct)
        x = self._donnees(True, False)
        return distance_finale(*x) if x else None

    def assez(self, tours_essence, deja=False):
        """Vrai si l'essence suffit pour finir, avec 0,3 tour et 3 % de reserve. Doute = faux.
        deja : c'etait vrai a la lecture d'avant ; il faut alors manquer pour vrai pour changer d'avis."""
        r = self.reste() if tours_essence is not None else None
        return bool(r and tours_essence >= (r[1] + 0.05 if deja else r[1] * 1.03 + 0.3))

    def _tours(self, course):
        x = self._donnees(course, True)
        return tours_a_faire(*x) if x else (None, False)

    def _donnees(self, course, ligne):
        s = self.s
        moi, lcs, pcts = s.get("PlayerCarIdx"), s.get("CarIdxLapCompleted"), s.get("CarIdxLapDistPct")
        if moi is None or moi not in self.prog:
            return None
        prog = float(round(self.prog[moi])) if ligne else self.prog[moi]
        tm = median(self.tours) if self.tours else s.get("LapBestLapTime") if (s.get("LapBestLapTime") or 0) > 0 \
            else s.get("LapLastLapTime")
        reste, total = s.get("SessionTimeRemain"), s.get("tours_total")
        if reste is not None and not 0 <= reste < TEMPS_ILLIMITE:
            reste = None
        lp, lt = prog, None
        if course:
            i = max((k for k in self.prog if k not in (s.get("pace") or ()) and pcts[k] is not None and pcts[k] >= 0),
                    key=self.prog.get, default=moi)
            if i != moi and self.prog[i] > prog + 0.002:
                lp = self.prog[i]
                b, d = (self._v("CarIdxBestLapTime", i) or 0), (self._v("CarIdxLastLapTime", i) or 0)
                lt = d if d > 0 and (b <= 0 or d <= b * 1.1) else b * 1.01 if b > 0 else None
        return prog, tm, lp, lt, total, reste

    def _fin(self, f, course, fini):
        if self.blanc_attendu is not None and not fini:
            if f & BLANC:
                self._dernier(True)
            elif self.m - self.blanc_attendu > 1.5:
                self._dernier(False)
        t, avant = self.s.get("SessionTimeRemain"), self.temps_avant
        self.temps_avant = t
        if t is None or avant is None or fini or not 0 < t < TEMPS_ILLIMITE or self.s.get("tours_total") and course:
            return
        if self.s.get("SessionState") != COURSE_EN_COURS or not (course or self.s.get("qualif")):
            return
        for mn, mot in ((5, "cinq minutes"), (2, "deux minutes"), (1, "une minute")):
            if t <= mn * 60 < avant and avant - t < 5:
                self._dire(f"tq_{mn}", "fin", f"Il reste {mot}.", vie=8, droite=True)

    # ------------------------------------------------------------ positions en continu
    def _v(self, nom, i):
        x = self.s.get(nom)
        return x[i] if x and i < len(x) else None

    def _suivre(self, t):
        """Progression de chaque voiture (tours + portion), sans saut au passage de la ligne, et 45 s d'historique."""
        pcts, lcs = self.s.get("CarIdxLapDistPct"), self.s.get("CarIdxLapCompleted")
        if not pcts or not lcs:
            return
        for i, p in enumerate(pcts):
            n = self._v("CarIdxLapCompleted", i)
            if p is None or p < 0 or n is None or i in (self.s.get("pace") or ()):
                self.prog.pop(i, None)
                self.hist.pop(i, None)
                continue
            vrai = max(n, -1) + p
            avant = self.prog.get(i)
            if avant is None:
                x = vrai
            else:
                d = (p - avant) % 1.0
                d = d - 1 if d > 0.5 else d
                x = avant + d
                if abs(d) > 0.03:                 # remorquage, trou de lecture : l'historique ne vaut plus rien
                    self.hist.pop(i, None)
                if abs(x - vrai) > 0.5:
                    if self.m - self.decal.setdefault(i, self.m) > 2.0:
                        x = vrai
                        self.hist.pop(i, None)
                        self.decal.pop(i, None)
                else:
                    self.decal.pop(i, None)
            self.prog[i] = x
            h = self.hist.setdefault(i, deque())
            if h and t < h[-1][0]:
                h.clear()
            if not h or x > h[-1][1]:             # toujours croissant : on cherche dedans
                h.append((t, x))
            while h and t - h[0][0] > 45:
                h.popleft()

    def _ecart(self, devant, derriere, t):
        """Vrai ecart : depuis combien de temps la voiture de devant est passee ici. None au-dela de l'historique."""
        h, x = self.hist.get(devant), self.prog.get(derriere)
        if not h or x is None or not h[0][1] <= x <= h[-1][1]:
            return None
        h = list(h)
        k = bisect_left(h, x, key=lambda a: a[1])
        if k == 0:
            return t - h[0][0]
        (t0, x0), (t1, x1) = h[k - 1], h[k]
        return t - (t0 + (t1 - t0) * (x - x0) / (x1 - x0))

    # ------------------------------------------------------------ ecarts
    def _ecarts(self, t, voie):
        s, m = self.s, self.m
        moi = s.get("PlayerCarIdx")
        if moi not in self.prog or voie:
            self.voisin = {"av": (None, m), "ar": (None, m)}
            return
        cl, x = self._v("CarIdxClass", moi), self.prog[moi]
        cand = [(self.prog[i] - x, i) for i in self.prog
                if i != moi and self._v("CarIdxClass", i) == cl and not self._v("CarIdxOnPitRoad", i)
                and (self._v("CarIdxTrackSurface", i) or 0) >= 0]
        av = min((c for c in cand if 0 < c[0] < 1), default=(None, None))[1]
        ar = max((c for c in cand if -1 < c[0] <= 0), default=(None, None))[1]
        for cote, i in (("av", av), ("ar", ar)):
            if self.voisin[cote][0] != i:
                self.voisin[cote] = (i, m)
        pas, court = float(self.r.get("ecart_s", 60)), self.r.get("ecart_calme_s", 12)
        for cote, moment in (("av", 0.25), ("ar", 0.65)):
            i, depuis = self.voisin[cote]
            quand, qui, dernier, tour = self.ecart_dit[cote]
            p = self.pct or 0
            if moment <= p < moment + 0.3 and tour != self.nb_tours and m - quand >= pas:
                self.t_du.setdefault(cote, m)
            elif not moment <= p < moment + 0.3:
                self.t_du.pop(cote, None)
            if cote not in self.t_du or i is None or m - depuis < 5:
                continue
            if not s.get("droite") and m - self.t_du[cote] < court:
                continue
            e = self._ecart(i, moi, t) if cote == "av" else self._ecart(moi, i, t)
            if e is None or not 0.25 < e < 30:       # plus pres : il le voit deja
                continue
            self.t_du.pop(cote)
            meme = qui == i and dernier is not None
            if meme and abs(e - dernier) < (0.3 if e < 5 else 1) and self.nb_tours - tour < 3:
                continue                          # rien de neuf : pas a chaque tour
            self.ecart_dit[cote] = (m, i, e, self.nb_tours)
            pres = meme and dernier - e >= 0.3 and e < 10
            son, txt = cle_secondes(e)
            avant = ("On le rattrape. " if cote == "av" else "Il nous rattrape. ") if pres else ""
            self._dire("ecart_" + cote, "ecarts", f"{avant}{'Devant' if cote == 'av' else 'Derrière'} : {txt}.", vie=5,
                       son=f"ec_{cote}{'_r' if pres else ''}+{son}")

    # ------------------------------------------------------------ arrets des adversaires
    def _rivaux(self, t, fini):
        s, m, moi = self.s, self.m, self.s.get("PlayerCarIdx")
        for cote in ("av", "ar"):
            i, depuis = self.voisin[cote]
            if i is None or i in self.suivis or m - depuis < 10:
                continue
            e = self._ecart(i, moi, t) if cote == "av" else self._ecart(moi, i, t)
            if e is not None and e < 30:
                for k in [k for k, v in self.suivis.items() if v["cote"] == cote and v["entre"] is None]:
                    del self.suivis[k]            # nouvel adversaire de ce cote
                self.suivis[i] = {"cote": cote, "entre": None, "sorti": None, "vu": m}
        for i, v in list(self.suivis.items()):
            if i not in self.prog or (self._v("CarIdxTrackSurface", i) or 0) < 0 or fini:
                if fini or m - v["vu"] > 5:
                    del self.suivis[i]            # rentre au garage
                continue
            v["vu"] = m
            voie = bool(self._v("CarIdxOnPitRoad", i))
            if v["entre"] is None:
                if voie:
                    v["entre"] = m
                    d = self.prog[i] - self.prog.get(moi, 0)
                    c = "av" if d > 0 else "ar"
                    self._dire("ri_" + c, "rivaux", f"La voiture {'devant' if c == 'av' else 'derrière'} entre aux puits.",
                               vie=12)
                    self.diag(f"Adversaire {i} aux puits")
                elif i not in (self.voisin["av"][0], self.voisin["ar"][0]) and m - self.t_voisin(i) > 60:
                    del self.suivis[i]
                continue
            if voie:
                v["sorti"] = None
                continue
            v["sorti"] = v["sorti"] or m
            if m - v["sorti"] < 1.0:
                continue
            del self.suivis[i]
            d = self.prog[i] - self.prog.get(moi, 0)
            if m - v["entre"] < 4 or abs(d) >= 1:
                continue
            c = "av" if d > 0 else "ar"
            e = self._ecart(i, moi, t) if c == "av" else self._ecart(moi, i, t)
            son, txt = f"ri_s_{c}", f"Il sort des puits, {'devant' if c == 'av' else 'derrière'} nous."
            if e is not None and 0 < e < 30 and not self.voie_avant:
                k, tt = cle_secondes(e)
                son, txt = f"{son}+ec_{c}+{k}", f"{txt[:-1]}, à {tt}."
                self.ecart_dit[c] = (m, i, e, self.nb_tours)
            self._dire("ri_sort", "rivaux", txt, vie=8, son=son)
            self.diag(f"Adversaire {i} sorti des puits, ecart {e}")

    def t_voisin(self, i):
        return self.suivis[i].setdefault("perdu", self.m)

    # ------------------------------------------------------------ rythme
    def _rythme(self, f, course, fini, voie, ligne):
        s, m = self.s, self.m
        if self.attend_temps is not None:
            t0, vieux, propre = self.attend_temps
            t = s.get("LapLastLapTime")
            if t is not None and t > 0 and t != vieux:
                self.attend_temps = None
                self._tour(t, propre, course, fini)
            elif m - t0 > 3:
                self.attend_temps = None
        if ligne:
            self.attend_temps = (m, self.dernier_temps, not self.sale)   # deja change au passage, parfois
            self.sale = False
        self.dernier_temps = s.get("LapLastLapTime")
        if voie or f & (NEUTRE | ENROULE | NOIR | REPARER | ROUGE) or (s.get("Precipitation") or 0) > 0.01 \
                or s.get("WeatherDeclaredWet"):
            self.sale = True

    def _tour(self, t, propre, course, fini):
        hors, self.plus.tour_hors = self.plus.tour_hors, False
        if not propre or fini:
            return
        ref, mb, n = (median(self.tours) if len(self.tours) >= 3 else None), self.meilleur, len(self.tours)
        if mb is None or t < mb:
            self.meilleur = t
        if mb is None or t <= mb * 1.08:
            self.tours.append(t)
        elif t > mb * 1.08:
            return                                # tete-a-queue, trafic : ce n'est pas le rythme
        libre = self.nb_tours - self.rythme_dit
        best = mb is not None and n >= 2 and t < mb - 0.02
        temps = self.plus.tour(t, course, best and self.r["sujets"].get("rythme", True))
        R = lambda cle, txt, son=None: (self._dire(cle, "rythme", txt, vie=25, droite=True, son=son),
                              setattr(self, "rythme_dit", self.nb_tours), setattr(self, "alterne", self.alterne + 1))
        if best:
            R("ry_best", "C'est ton meilleur tour, Pilote. Superbe." + (f" {temps[1]}." if temps else ""),
              "ry_best+" + temps[0] if temps else None)
        elif not course or ref is None:
            return
        elif t > ref * (1 + float(self.r.get("lent_pct", 1.5)) / 100):
            if libre >= 3 and not s_eco(self.s) and not hors:
                k = 1 + self.alterne % 2
                R(f"ry_lent{k}", "Allez. On perd du temps." if k == 1 else "Ce tour était trop lent. Concentre-toi.")
        elif libre >= 4:
            d = list(self.tours)[-3:]
            if max(d) - min(d) <= 0.004 * t:
                R("ry_bon2", "C'est régulier. Continue.")
            elif t <= max(ref * 0.998, mb * 1.004):
                R("ry_bon1", "Bon rythme. Continue.")


def s_eco(s):
    """Fleche d'economie de Fuel affichee : le pilote ralentit expres."""
    return bool(s.get("eco"))
