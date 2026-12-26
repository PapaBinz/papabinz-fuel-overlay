# -*- coding: utf-8 -*-
"""
PapaBinZ Radio 0.8 - conseils de reglage au volant (repartition de freinage et TC), en pratique et en course.

Mike DIT le chiffre ; c'est le pilote qui tourne la molette. Aucune commande n'est envoyee a iRacing.
Un conseil seulement si le meme probleme revient au meme endroit sur 3 des 4 derniers tours.
  oversteer (contre-braquage) : mesure directe, assez fiable.
  understeer : DEDUIT (le volant tourne plus, la voiture non) ; reglage plus severe.
iRacing ne donne pas la vitesse des roues : le blocage des roues ne peut pas etre vu, donc aucun conseil d'ABS.
"""
from collections import deque

from regles import Phrase

VOITURES = ("720s gt3",)             # regles verifiees pour la McLaren seulement
PAS_FREIN, ECART_MAX = 0.5, 1.5      # points de % ; jamais plus loin que 1,5 du reglage de depart
FREIN_MIN, FREIN_MAX, TC_MIN, TC_MAX = 48.0, 60.9, 2, 7
CB_S, SOUS_S = 0.15, 0.4             # duree minimale d'un probleme (secondes)
PRES = 0.02                          # meme endroit : a 2 % de tour pres
TOURS_VUS, TOURS_AVEC, TOURS_ESSAI = 4, 3, 3
DELAI = {"pratique": 3, "course": 5} # tours entre deux messages


def problemes(pts):
    """{genre: [position]} d'un tour. pts : (pct, t, vitesse, frein, gaz, abs, volant, lacet, lateral, mauvais)."""
    out = {"entree": [], "sortie": [], "sous": []}
    cours, dernier = {}, {}

    def voir(genre, oui, p, t, dt, mini):
        if oui:
            d = cours.setdefault(genre, [p, 0.0])
            d[1] += dt
            dernier[genre] = t
        elif genre in cours and t - dernier[genre] > 0.25:
            p0, d = cours.pop(genre)
            if d >= mini:
                out[genre].append(p0)

    j = 0
    for i, x in enumerate(pts):
        p, t, v, frein, gaz, _abs, vol, lacet, lat, mauvais = x
        dt = min(max(t - pts[i - 1][1], 0.0), 0.2) if i else 0.0
        while pts[j][1] < t - 0.6:
            j += 1
        bon = not mauvais and v > 14
        cb = bon and abs(lacet) > 0.15 and abs(vol) > 0.05 and vol * lacet < 0
        voir("entree", cb and gaz < 0.1 and frein > 0.05, p, t, dt, CB_S)
        voir("sortie", cb and gaz > 0.3 and frein < 0.05, p, t, dt, CB_S)
        a, sous = pts[j], False
        if bon and frein > 0.03 and gaz < 0.1 and t - a[1] > 0.4 and not a[9] and abs(lat) > 11 and vol * lacet > 0 \
                and a[6] * vol > 0 and abs(a[6]) > 0.3 and a[2] > 14:
            plus = abs(vol) / abs(a[6]) - 1.0                              # le volant a tourne de plus
            courbe = (abs(lacet) / v) / max(abs(a[7]) / a[2], 1e-4) - 1.0    # la voiture a tourne de plus
            sous = plus > 0.25 and courbe < 0.25 * plus
        voir("sous", sous, p, t, dt, SOUS_S)
    fin = pts[-1][1] + 1.0 if pts else 0
    for g, mini in (("entree", CB_S), ("sortie", CB_S), ("sous", SOUS_S)):
        voir(g, False, 1.0, fin, 0.0, mini)
    return out


def proche(a, b):
    d = abs(a - b) % 1.0
    return min(d, 1.0 - d) <= PRES


def son_frein(x):
    n = int(round(x * 10))
    return f"bb_{n // 10}+vg_{n % 10}"


class Volant:
    def __init__(self, diag=lambda t: None):
        self.diag = diag
        self.remettre()

    def remettre(self):
        self.tours = deque(maxlen=TOURS_VUS)
        self.n, self.n_dit = 0, -99
        self.depart = None               # premier reglage de freinage vu dans la seance
        self.avis = None                 # conseil trouve, pas encore dit
        self.essai = None                # conseil dit : on regarde si le pilote change, et si ca aide
        self.verdict = None
        self.refus, self.dits = set(), {}

    def rupture(self):
        """Arret aux puits, piste mouillee : les tours d'avant ne se comparent plus."""
        self.tours.clear()
        self.avis = self.verdict = None
        self.essai = None

    def fin_tour(self, pts, molettes):
        """molettes : {"frein": 54.2, "tc": 2} en passant la ligne."""
        self.n += 1
        if len(pts) < 200 or pts[-1][0] - pts[0][0] < 0.9:
            return
        if sum(1 for x in pts if x[9]) > 0.5 * len(pts):
            return
        pb = problemes(pts)
        self.tours.append(pb)
        frein = molettes.get("frein")
        if frein and self.depart is None:
            self.depart = frein
        if self.essai:
            self._suivre(pb, molettes)
        self.avis = None
        if not self.essai and not self.verdict:
            self._chercher(molettes)

    def _nombre(self, genre, lieu, tours):
        return sum(any(proche(lieu, p) for p in t[genre]) for t in tours)

    def _chercher(self, mol):
        if len(self.tours) < TOURS_AVEC:
            return
        cand = []
        for genre in ("entree", "sortie", "sous"):
            tour, fois = self.dits.get(genre, (-99, 0))
            if genre in self.refus or fois >= 2 or self.n - tour < 10:
                continue
            for lieu in self.tours[-1][genre]:
                nb = self._nombre(genre, lieu, self.tours)
                if nb >= TOURS_AVEC:
                    cand.append((genre != "sous", nb, genre, lieu))
        for _s, nb, genre, lieu in sorted(cand, reverse=True):
            molette = "tc" if genre == "sortie" else "frein"
            avant = mol.get(molette)
            if not avant:
                continue
            if molette == "tc":
                but = int(avant) + 1
                ok = TC_MIN <= avant and but <= TC_MAX
            else:
                but = round(avant + (PAS_FREIN if genre == "entree" else -PAS_FREIN), 1)
                ok = FREIN_MIN <= but <= FREIN_MAX and abs(but - self.depart) <= ECART_MAX + 0.01
            if ok:
                self.avis = {"genre": genre, "lieu": lieu, "molette": molette, "avant": avant, "but": but}
                self.diag(f"Volant : {genre} a {lieu * 100:.0f} % du tour, {nb} tours sur {len(self.tours)} ; {molette} {avant} -> {but}")
                return

    def _suivre(self, pb, mol):
        e, x = self.essai, mol.get(self.essai["molette"])
        if not x:
            return
        sens = (x - e["avant"]) * (e["but"] - e["avant"])
        if e["tours"] is None:
            if sens > 0:
                e["tours"] = []                      # change pendant ce tour : on compte a partir du prochain
            elif sens < 0 or self.n - e["n"] >= 3:
                self.essai = None                    # il a choisi autre chose : Mike n'insiste pas
            return
        if sens <= 0:
            self.essai = None
            return
        e["tours"].append(pb)
        if len(e["tours"]) < TOURS_ESSAI:
            return
        nb = self._nombre(e["genre"], e["lieu"], e["tours"])
        self.diag(f"Volant : apres le changement, {nb} tours sur {len(e['tours'])}")
        if nb == 0:
            self.verdict = {"ok": True, **e}
        elif nb == len(e["tours"]):
            self.verdict = {"ok": False, **e}
            self.refus.add(e["genre"])
        self.essai = None
        self.tours.clear()

    def parler(self, m, course):
        """[Phrase] si c'est le moment ; appele seulement en ligne droite, sans voiture proche."""
        if self.n - self.n_dit < DELAI["course" if course else "pratique"]:
            return []
        if self.verdict:
            v, self.verdict = self.verdict, None
            self.n_dit = self.n
            if v["ok"]:
                return [self._phrase("rg_ok", "C'est mieux avec ce réglage. Garde-le.", m)]
            son, dit = self._chiffre(v["molette"], v["avant"])
            return [self._phrase("rg_non", f"Ça n'aide pas. Reviens à {dit}.", m, son)]
        if self.avis:
            a, self.avis = self.avis, None
            self.n_dit = self.n
            self.dits[a["genre"]] = (self.n, self.dits.get(a["genre"], (0, 0))[1] + 1)
            self.essai = {**a, "n": self.n, "tours": None}
            son, dit = self._chiffre(a["molette"], a["but"])
            cle, txt = {"entree": ("rg_ent", "L'arrière glisse au freinage. Mets le frein avant à"),
                        "sous": ("rg_sous", "L'avant ne tourne pas. Mets le frein avant à"),
                        "sortie": ("rg_tc", "L'arrière glisse à la sortie. Mets le TC à")}[a["genre"]]
            return [self._phrase(cle, f"{txt} {dit}.", m, son)]
        return []

    @staticmethod
    def _chiffre(molette, x):
        if molette == "tc":
            return f"ts_{int(x)}", str(int(x))
        return son_frein(x), f"{x:.1f}".replace(".", ",")

    @staticmethod
    def _phrase(cle, txt, m, son=None):
        p = Phrase(cle, "reglages", txt, m, vie=8, son=f"{cle}+{son}" if son else cle)
        p.niveau = -1                                # tout le reste passe avant
        return p
