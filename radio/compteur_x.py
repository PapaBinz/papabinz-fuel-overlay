# -*- coding: utf-8 -*-
"""
PapaBinZ Radio 0.8.5 - vos X (points d'incident), dits des que le compteur d'iRacing monte, et ce qu'il reste.

Lecture seulement, SDK officiel :
  PlayerCarMyIncidentCount, PlayerCarTeamIncidentCount                     le compteur
  WeekendOptions : IncidentLimit                                          exclusion de la course
                   IncidentWarningInitialLimit, IncidentWarningSubsequentLimit   passage aux puits a chaque seuil
Limite absente ou illimitee : Mike dit le total. Il ne devine jamais une limite.
"""
MAX = 40                # plus grand chiffre enregistre
FUSION_S = 3.0          # 2X puis 4X : iRacing ne garde que le plus grave, Mike corrige son chiffre
PEU = 3
FINIE = 6               # SessionState : retour au calme
NIV_X = 1.4             # apres le spotter, les puits et l'accident devant ; avant tout le reste
MOTS = {1: "Un X.", 2: "Deux X.", 3: "Trois X.", 4: "Quatre X."}


def limite(v):
    """« 17x », 17 -> 17 ; « unlimited », 0, absent -> None."""
    chiffres = "".join(c for c in str(v if v is not None else "").split(".")[0] if c.isdigit())
    n = int(chiffres) if chiffres else 0
    return n if 0 < n < 1000 else None


def reste(n, exclusion, seuil, suivant):
    """(X qu'il reste, avant une penalite plutot que l'exclusion), ou (None, False) sans limite."""
    choix = []
    if exclusion:
        choix.append((exclusion - n, False))
    if seuil:
        if n < seuil:
            choix.append((seuil - n, True))
        elif suivant:
            choix.append((suivant - (n - seuil) % suivant, True))
    return min(choix) if choix else (None, False)


class CompteurX:
    def __init__(self, course):
        self.c = course
        self.remettre()

    def remettre(self):
        self.n = None
        self.t = -1e9            # dernier X
        self.groupe = 0

    def etape(self, course, etat):
        c, s, m = self.c, self.c.s, self.c.m
        n = s.get("PlayerCarMyIncidentCount")
        if n is None:
            return
        avant, self.n = self.n, n
        if avant is None or n <= avant:
            return
        plus = n - avant
        suite = m - self.t < FUSION_S and self.groupe + plus <= 4
        self.groupe = self.groupe + plus if suite else plus
        self.t = m
        lim = s.get("limites_x") or (None, None, None)
        c.diag(f"X : +{plus}, total {n}, limites {lim}")
        if (etat or 0) >= FINIE or c.dq:
            return
        texte, son = MOTS.get(self.groupe), f"x_{self.groupe}" if self.groupe in MOTS else None
        fin = None
        if course:
            compte = max(n, s.get("PlayerCarTeamIncidentCount") or 0)     # course en equipe : la limite est pour l'equipe
            r, penalite = reste(compte, *lim)
            if r is None:
                fin = (f"Total {n}.", f"xt_{n}") if n <= MAX else None
            elif r <= 0:                                                  # c'est fait : « Disqualifies » suit tout de suite
                fin = None
            elif r <= PEU:
                texte = son = None
                fin = (f"Attention, il reste {r} X.", f"xa_{r}")
            elif r <= MAX:
                fin = (f"Il en reste {r}.", f"xr_{r}")
            if fin and r and penalite:
                fin = (fin[0][:-1] + " avant la p\u00e9nalit\u00e9.", fin[1] + "+x_pen")
        textes = [t for t in (texte, fin and fin[0]) if t]
        if textes:
            c._dire("x", "x", " ".join(textes), urgent=True, vie=5.0,
                    son="+".join(k for k in (son, fin and fin[1]) if k), niveau=NIV_X + (0.05 if suite else 0.0))
