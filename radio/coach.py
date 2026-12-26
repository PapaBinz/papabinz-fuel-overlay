# -*- coding: utf-8 -*-
"""
PapaBinZ Radio 0.8.3 - Mike, coach de pilotage : EN PRATIQUE SEULEMENT.

Lecture seulement (SDK officiel d'iRacing). Il compare vos derniers tours propres a VOTRE meilleur passage
de chaque virage pendant la seance. Il vise deux conseils par tour, dans deux virages differents, dits avant le
virage, et seulement si la meme cause revient ; rien a corriger = il se tait. Une valeur absente = aucune phrase. Methode de mesure reprise de PapaBinZ Race Engineer.
"""
from bisect import bisect_left, bisect_right
from collections import deque
from threading import RLock
from statistics import median

from regles import Phrase
from volant import VOITURES, Volant

PAS = 0.0025                       # la piste en 400 cases
CREUX_KMH, LAT_RAPIDE = 12.0, 15.0
MIN_TOURS = 3                      # tours propres avant le premier conseil
PERTE_MIN = 0.05                   # secondes : en dessous, variation normale
PAR_TOUR = 2                       # conseils vises a chaque tour
DE_SUITE = 2                       # le meme virage : deux tours de suite au plus, puis un tour de pause
PERTE_DITE = 0.08                  # en dessous, le conseil est dit sans chiffre (« un dixieme » serait faux)
JAUNES = 0x8 | 0x100 | 0x4000 | 0x8000 | 0x10 | 0x10000 | 0x80000 | 0x100000
DIXIEMES = [None, "un dixième"] + [n + " dixièmes" for n in "deux trois quatre cinq six sept huit neuf".split()]
CONSEILS = ("tard", "tot", "fort", "vite", "gaz", "levee", "glisse", "abs")
TEXTES = {"tard": "Freine un peu plus tard.", "tot": "Freine un peu plus tôt.", "fort": "Freine plus fort, moins longtemps.",
          "vite": "Lâche le frein plus tôt.", "gaz": "Remets les gaz plus tôt.", "levee": "Remets les gaz une seule fois.",
          "glisse": "L'arrière glisse. Gaz plus doux.", "abs": "Trop d'ABS. Moins de frein."}


def est_pratique(genre):
    g = str(genre or "").lower()
    return "practice" in g or "testing" in g


class Tour:
    """pts : (pct, t, vitesse, frein, gaz, abs, volant, lacet, lateral), pct toujours croissant."""

    def __init__(self, pts):
        self.pts, self.P = pts, [p[0] for p in pts]
        self.temps = None

    def complet(self):
        return len(self.P) > 200 and self.P[0] < 0.01 and self.P[-1] > 0.99 \
            and max(b - a for a, b in zip(self.P, self.P[1:])) < 0.01

    def temps_a(self, p):
        i = bisect_left(self.P, p)
        if i <= 0 or i >= len(self.P):              # bout de tour : on prolonge a la vitesse du moment
            a, b = (0, 1) if i <= 0 else (-2, -1)
        else:
            a, b = i - 1, i
        (p0, t0), (p1, t1) = self.pts[a][:2], self.pts[b][:2]
        return t0 + (t1 - t0) * (p - p0) / ((p1 - p0) or 1e-9)

    def tranche(self, a, b):
        return self.pts[bisect_left(self.P, a):bisect_right(self.P, b)]

    def profil(self, f):
        out, j = [], 0
        for k in range(int(round(1 / PAS))):
            while j < len(self.P) - 1 and self.P[j + 1] < k * PAS:
                j += 1
            out.append(f(self.pts[j]))
        return out


def lisser(v, k):
    n = len(v)
    return [sum(v[(i + j) % n] for j in range(-k, k + 1)) / (2 * k + 1) for i in range(n)]


def carte_virages(tour):
    """[(debut, corde, fin)] : creux de vitesse, plus les virages rapides ; d'un sommet de vitesse au suivant."""
    v = lisser(tour.profil(lambda p: p[2] * 3.6), 4)
    n, creux = len(v), []
    for i in range(n):
        if v[i] == min(v[(i + j) % n] for j in range(-8, 9)) and (not creux or i - creux[-1] > 8):
            creux.append(i)
    vir = [i for k, i in enumerate(creux)
           if max(v[j % n] for j in range(creux[k - 1] - (n if k == 0 else 0), i + 1)) - v[i] >= CREUX_KMH]
    fus = []
    for i in vir:
        if fus and i - fus[-1] < 25 and max(v[fus[-1]:i + 1]) - max(v[fus[-1]], v[i]) < 8:
            if v[i] < v[fus[-1]]:
                fus[-1] = i
            continue
        fus.append(i)
    lat = lisser(tour.profil(lambda p: abs(p[8])), 4)
    for i in range(n):
        if lat[i] >= LAT_RAPIDE and lat[i] == max(lat[(i + j) % n] for j in range(-10, 11)) \
                and all(min(abs(i - a), n - abs(i - a)) > 20 for a in fus):
            fus.append(i)
    fus.sort()
    bornes = []
    for k, a in enumerate(fus):
        b = fus[(k + 1) % len(fus)] + (n if k == len(fus) - 1 else 0)
        haut = max((v[j % n], j) for j in range(a, b + 1))[1]
        bornes.append(((a + b) // 2 if haut in (a, b) else haut) % n)
    return [(round(bornes[k - 1] * PAS, 4), round(a * PAS, 4), round(bornes[k] * PAS, 4)) for k, a in enumerate(fus)]


def mesurer(tour, zone):
    """Mesures d'un virage, ou None. La zone qui traverse la ligne est lue en deux morceaux du meme tour."""
    a, _c, b = zone
    morceaux = [(a, b)] if a < b else [(0.0, b), (a, 1.0)]
    if a >= b:                                      # la corde decide quel cote de la ligne compte pour les gestes
        morceaux = [(0.0, b)] if _c < b else [(a, 1.0)]
    pts = tour.tranche(*morceaux[0])
    if len(pts) < 8:
        return None
    t = tour.temps_a(morceaux[0][1]) - tour.temps_a(morceaux[0][0])
    n = len(pts)
    dt = [min(max(pts[i + 1][1] - pts[i][1], 0.0), 0.2) for i in range(n - 1)] + [0.0]
    ia = min(range(n), key=lambda i: pts[i][2])
    ifr = next((i for i in range(ia + 1) if pts[i][3] > 0.10), None)
    p_frein = None
    if ifr is not None:
        p_frein = pts[ifr][0]
        if ifr:                                     # entre deux lectures : on interpole le 10 %
            (p0, b0), (p1, b1) = (pts[ifr - 1][0], pts[ifr - 1][3]), (pts[ifr][0], pts[ifr][3])
            p_frein = p0 + (p1 - p0) * (0.10 - b0) / ((b1 - b0) or 1e-9)
    ig = next((i for i in range(ia, n) if pts[i][4] > 0.95), None)
    levees, haut = 0, False
    for i in range(ia, n):
        if pts[i][4] > 0.9:
            haut = True
        elif haut and pts[i][4] < 0.5 and pts[i][3] < 0.1:
            levees, haut = levees + 1, False
    cb = sum(dt[i] for i in range(ia, n) if pts[i][2] > 12 and pts[i][4] > 0.3 and abs(pts[i][7]) > 0.15
             and abs(pts[i][6]) > 0.05 and pts[i][6] * pts[i][7] < 0)
    return {"t": t, "vmin": pts[ia][2] * 3.6, "p_frein": p_frein, "frein_max": max(p[3] for p in pts[:ia + 1]),
            "gaz_s": pts[ig][1] - pts[ia][1] if ig is not None else None, "levees": levees, "cb": cb,
            "abs_s": sum(d for d, p in zip(dt, pts) if p[5])}


def causes(m, best, L):
    """{conseil: force} : ce que ce passage a de moins bon que le meilleur."""
    c = {}
    if m["p_frein"] is not None and best["p_frein"] is not None:
        d = (best["p_frein"] - m["p_frein"]) * L
        if d >= 7:
            c["tard"] = d / 7
        elif d <= -7 and m["vmin"] < best["vmin"] + 1:
            c["tot"] = -d / 7
    d = (best["frein_max"] - m["frein_max"]) * 100
    if d >= 8 and best["frein_max"] > 0.4:
        c["fort"] = d / 8
    d = best["vmin"] - m["vmin"]
    if d >= 2.5 and m["p_frein"] is not None and "tot" not in c:
        c["vite"] = d / 2.5
    if m["gaz_s"] is not None and best["gaz_s"] is not None and m["gaz_s"] - best["gaz_s"] >= 0.12:
        c["gaz"] = (m["gaz_s"] - best["gaz_s"]) / 0.12
    if m["levees"] > best["levees"]:
        c["levee"] = 2.0
    if m["cb"] - best["cb"] >= 0.15:                # l'arriere glisse : jamais « les gaz plus tot » en meme temps
        c["glisse"] = (m["cb"] - best["cb"]) / 0.12
        c.pop("gaz", None)
    if m["abs_s"] - best["abs_s"] >= 0.3:           # deja a la limite : jamais « plus fort » ni « plus tard »
        c["abs"] = (m["abs_s"] - best["abs_s"]) / 0.3
        c.pop("fort", None)
        c.pop("tard", None)
    return c


class Coach:
    def __init__(self, reglages, diag=lambda t: None, duree=lambda son, texte: 0.5 + len(texte) / 13.0):
        self.r, self.diag, self.duree = reglages, diag, duree
        self.file_tours = deque()                   # ecrit par la lecture rapide, lu par la boucle principale
        self.cle = None
        self.verrou = RLock()
        self.volant = Volant(diag)
        self.molettes = {}
        self.remettre()

    def remettre(self):
        self.pts, self.sale, self.inc = [], True, None
        self.file_tours.clear()
        self.volant.remettre()
        self._oublier()

    def _oublier(self):
        """Les tours et les reperes du coach seulement."""
        self.propres, self.recents = [], deque(maxlen=3)
        self.carte, self.ref, self.mes, self.best = None, None, [], []
        self.n = 0                                  # tours finis, propres ou non
        self.choix = []                             # [(perte, virage, conseil)] possibles pour ce tour
        self.faits = 0                              # conseils deja dits dans ce tour
        self.dit = {}                               # virage -> (dernier tour, tours de suite)
        self.t_reglage = -1e9
        self.suivi = None
        self.salut = self.regulier = False
        self.mouille = None

    # ------------------------------------------------------------ lecture rapide (50 ms)
    def noter(self, s):
        """s : valeurs du SDK. Chaque lecture faite aux puits, hors piste, sous drapeau, avec une voiture a cote
        ou pendant un incident est marquee mauvaise ; un tour qui en contient une n'est pas « propre »."""
        with self.verrou:
            self._noter(s)

    def _noter(self, s):
        cle = (s.get("session"), s.get("piste"), s.get("voiture"))
        if not s.get("en_piste") or not (est_pratique(s.get("genre")) or s.get("genre") == "Race") or None in cle:
            if self.pts:
                self.pts, self.sale = [], True
                self.volant.rupture()
            return
        if cle != self.cle:
            self.cle = cle
            self.remettre()
        v = [s.get(k) for k in ("pct", "t", "vitesse", "frein", "gaz", "abs", "volant", "lacet", "lateral")]
        if any(x is None for x in v[:5]) or v[0] < 0:
            return
        v = [float(x or 0) for x in v]
        if s.get("m_frein"):                        # lecture vide (tout a 0) : ignoree
            self.molettes = {"frein": round(float(s["m_frein"]), 1), "tc": s.get("m_tc")}
        if self.pts and v[0] < self.pts[-1][0]:
            if self.pts[-1][0] > 0.95 and v[0] < 0.05:
                self.file_tours.append((self.pts, self.sale, v[1], v[0], dict(self.molettes)))
                self.pts, self.sale = [], False
            elif self.pts[-1][0] - v[0] > 0.01:     # remorquage ou marche arriere
                self.pts, self.sale = [], True
        inc = s.get("incidents")
        if inc is not None and self.inc is not None and inc > self.inc:
            self.sale = True                        # les 3 secondes avant l'incident ne comptent pas non plus
            self.pts = [p if p[1] < v[1] - 3 else p[:9] + (True,) for p in self.pts]
        self.inc = inc
        mauvais = bool(s.get("voie") or s.get("surface") not in (3, None) or int(s.get("drapeaux") or 0) & JAUNES
                       or (s.get("cotes") or 0) > 1)
        self.sale = self.sale or mauvais
        if s.get("voie"):
            self.volant.rupture()
        if not self.pts or v[0] > self.pts[-1][0]:
            self.pts.append(tuple(v) + (mauvais,))

    # ------------------------------------------------------------ boucle principale
    def etape(self, m, s):
        """s : pct, vitesse, droite, proche (une voiture tout pres), mouille, longueur_m, genre, voie, drapeaux."""
        if not s:
            return []
        with self.verrou:
            return self._etape(m, s)

    def _etape(self, m, s):
        pratique, course = est_pratique(s.get("genre")), s.get("genre") == "Race"
        if not (pratique or course):
            return []
        if s.get("mouille") != self.mouille:        # piste mouillee ou sechee : les reperes ne valent plus
            if self.mouille is not None:
                self._oublier()
                self.volant.rupture()
            self.mouille = s.get("mouille")
        L = s.get("longueur_m")
        if not L:
            return []
        while self.file_tours:
            pts, sale, t1, p1, mol = self.file_tours.popleft()
            if not self.mouille and any(x in str(self.cle[2] or "").lower() for x in VOITURES):
                self.volant.fin_tour(pts, mol)
            if pratique:
                self._fin_tour(pts, sale, t1, p1, L)
        muet = self.r.get("silence")
        libre = s.get("droite") and not s.get("proche") and (s.get("vitesse") or 0) > 15 and not s.get("voie") \
            and not int(s.get("drapeaux") or 0) & JAUNES
        coach = pratique and self.carte and not muet and self.r["sujets"].get("coach", True)
        res = self._retour(m) if coach else []
        fin = course and s.get("reste") is not None and s["reste"] <= 2.0      # trop tard pour un reglage
        if libre and not fin and not res and not self.suivi and not muet and self.r["sujets"].get("reglages", True):
            res = self.volant.parler(m, course)
            if res:
                self.t_reglage = m
        if not coach or res or not libre or m - self.t_reglage < 8:
            return res
        if not self.salut:
            self.salut = True
            return [Phrase("co_pret", "coach", "J'ai vu tes tours. Je commence à te conseiller.", m, vie=20)]
        if self.regulier is None:
            self.regulier = True
            return [Phrase("co_reg", "coach", "Très régulier. Rien à corriger.", m, vie=10)]
        if self.choix and self.faits < PAR_TOUR and not self.suivi:
            return self._avant(m, s)
        return res

    def _fin_tour(self, pts, sale, t1, p1, L):
        self.n += 1
        self.faits, self.choix = 0, []
        self._garder(pts, sale, t1, p1)
        if self.carte:                              # meme apres un tour ignore : les reperes restent bons
            self._choisir(L)

    def _garder(self, pts, sale, t1, p1):
        tr = Tour(pts)
        if sale or not tr.complet():
            self.diag(f"Coach : tour {self.n} ignore ({'pas propre' if sale else 'incomplet'})")
            return
        p0, t0 = pts[-1][0] - 1.0, pts[-1][1]
        tr.temps = t0 + (t1 - t0) * (0 - p0) / ((p1 - p0) or 1e-9) - tr.temps_a(0.0)
        if self.propres and tr.temps > min(x.temps for x in self.propres) * 1.03:
            self.diag(f"Coach : tour {self.n} ignore (lent)")
            return
        if self.ref and tr.temps < self.ref.temps * 0.97:         # les premiers tours etaient beaucoup trop lents
            self.propres, self.carte, self.mes = [], None, []
            self.recents.clear()
            self.dit, self.suivi = {}, None
        self.propres.append(tr)
        if self.carte is None:
            if len(self.propres) < MIN_TOURS:
                return
            self.ref = min(self.propres, key=lambda x: x.temps)
            self.carte = carte_virages(self.ref)
            self.mes = [[mesurer(x, z) for z in self.carte] for x in self.propres]
            for x in self.mes:
                self.recents.append(x)
            self.diag(f"Coach : {len(self.carte)} virages reperes, reference {self.ref.temps:.2f} s")
        else:
            self.mes.append([mesurer(tr, z) for z in self.carte])
            self.recents.append(self.mes[-1])
            if tr.temps < self.ref.temps:
                self.ref = tr
        self.propres = self.propres[-40:]
        self.mes = self.mes[-40:]

    def _choisir(self, L):
        cand, pire = [], 0.0
        self.best = [min((x[k] for x in self.mes if x[k]), key=lambda q: q["t"], default=None) for k in range(len(self.carte))]
        for k, best in enumerate(self.best):
            r = [x[k] for x in self.recents if x[k]]
            if not best or len(r) < 3:
                continue
            perte = median(q["t"] for q in r) - best["t"]
            pire = max(pire, perte)
            tour, suite = self.dit.get(k, (-99, 0))
            repete = self.n - tour < 2
            if perte < PERTE_MIN or repete and suite >= DE_SUITE:
                continue
            lents = [causes(q, best, L) for q in r if q["t"] - best["t"] >= PERTE_MIN / 2]
            poids = {c: sum(x.get(c, 0) for x in lents) for c in CONSEILS if sum(c in x for x in lents) >= 2}
            if poids:
                c = max(poids, key=poids.get)
                if self._temps_libre(k) >= self.duree(f"co_pv+co_{c}", f"Prochain virage. {TEXTES[c]}") + 0.8:
                    cand.append((not repete, perte, k, c))   # d'abord un virage dont il n'a pas parle au tour d'avant
        if cand:
            self.choix = [x[1:] for x in sorted(cand, reverse=True)]
            self.diag("Coach : " + " ; ".join(f"virage {k + 1}, {c}, {perte:.2f} s" for perte, k, c in self.choix))
        elif pire < 0.05 and len(self.mes) >= 6 and self.regulier is False:
            self.regulier = None                    # a dire une fois

    def _but(self, k):
        """Ou le conseil doit etre fini : votre meilleur point de freinage, sinon juste avant la corde."""
        b = self.best[k]
        return b["p_frein"] if b["p_frein"] is not None else self.carte[k][1] - 0.01

    def _ecart(self, a, b):
        """Secondes de a jusqu'a b, en passant la ligne au besoin."""
        d = self.ref.temps_a(b) - self.ref.temps_a(a)
        return d + self.ref.temps if b < a else d

    def _temps_libre(self, k):
        """Entre la corde d'avant et le freinage : trop court, le conseil ne peut pas etre dit."""
        return self._ecart(self.carte[k - 1][1], self._but(k))

    def _avant(self, m, s):
        p = s.get("pct")
        if p is None:
            return []
        # les plus grosses pertes parmi les virages encore a venir dans ce tour
        devant = [x for x in self.choix if self._but(x[1]) > p or self._but(x[1]) < self.carte[x[1] - 1][1]]
        devant = devant[:PAR_TOUR - self.faits]
        for perte, k, c in devant:
            prec = self.carte[k - 1][1]             # deja passe la corde d'avant : c'est vraiment le prochain virage
            if (p - prec) % 1.0 >= (self.carte[k][1] - prec) % 1.0:
                continue
            reste = self._ecart(p, self._but(k))
            versions = [(f"co_pv+co_{c}", f"Prochain virage. {TEXTES[c]}")]
            if perte >= PERTE_DITE:
                dix = min(max(int(round(perte * 10)), 1), 9)
                versions.insert(0, (f"co_pv+co_p{dix}+co_{c}", f"Prochain virage. Tu perds {DIXIEMES[dix]}. {TEXTES[c]}"))
            for son, txt in versions:
                d = self.duree(son, txt)
                if d + 0.8 <= reste <= d + 5.0:
                    tour, suite = self.dit.get(k, (-99, 0))
                    self.dit[k] = (self.n, suite + 1 if self.n - tour < 2 else 1)
                    self.suivi, self.faits = (k, perte, m, self.n), self.faits + 1
                    self.choix = [x for x in self.choix if x[1] != k]
                    return [Phrase("co_" + c, "coach", txt, m, vie=max(reste - d - 0.3, 0.3), son=son)]
        return []

    def _retour(self, m):
        """Juste apres le virage conseille : est-ce que c'etait mieux ?"""
        if not self.suivi:
            return []
        k, perte, t0, n = self.suivi
        a, corde, b = self.carte[k]
        if m - t0 > 60:
            self.suivi = None
            return []
        pts, sale = list(self.pts), self.sale
        if not pts or m - t0 < 3 or not b <= pts[-1][0] <= b + 0.05 or (a < b and pts[0][0] > a) or (a > b and corde > b):
            return []
        q, best = mesurer(Tour(pts), self.carte[k]), self.best[k]
        self.suivi = None
        if sale or not q or not best:
            return []
        e = q["t"] - best["t"]
        self.diag(f"Coach : virage {k + 1} apres conseil, {e:+.2f} s du meilleur (avant {perte:+.2f})")
        if e <= -0.02:
            return [Phrase("co_top", "coach", "Ton meilleur passage ici. C'est ça.", m, vie=5)]
        if e <= perte * 0.5:
            return [Phrase("co_mieux", "coach", "C'est mieux. Continue comme ça.", m, vie=5)]
        return []
