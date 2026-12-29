# -*- coding: utf-8 -*-
"""
PapaBinZ Radio - quoi dire, et quand. Aucun son ici : seulement les regles.

Entrees (lecture seulement) :
  fuel   : chiffres publies par PapaBinZ Fuel (page tablette, sur ce PC), ou None
  pneus  : chiffres publies par PapaBinZ Tire/Damage, ou None
  sdk    : quelques valeurs du SDK officiel d'iRacing
Une valeur absente = aucune phrase. La radio ne devine jamais.
"""
import re

SUJETS = [("essence", "Essence (tours restants, dernier tour)"),
          ("puits", "Puits (ouverts ou fermés, litres demandés, sortie)"),
          ("spotter", "Spotter (voitures à côté)"),
          ("limiteur", "Limiteur des puits"),
          ("compte_boite", "Compte à rebours jusqu'à la boîte"),
          ("compte_service", "Compte à rebours du service et départ"),
          ("drapeaux", "Drapeaux"),
          ("penalites", "Pénalités et réparations obligatoires"),
          ("incident", "Accident ou sortie de piste devant"),
          ("fin", "Derniers tours et temps restant"),
          ("ecarts", "Écarts avec les adversaires"),
          ("rivaux", "Arrêts des adversaires"),
          ("coach", "Coach de pilotage (pratique seulement)"),
          ("reglages", "Réglages au volant (pratique et course)"),
          ("rythme", "Rythme (encourager, gronder)"),
          ("position", "Votre position et les dépassements"),
          ("sortie_pos", "Position estimée à la sortie des puits"),
          ("temps", "Vos temps au tour"),
          ("temperature", "Température de la piste et de l'air"),
          ("formation", "Tour de formation"),
          ("x", "Vos X (incidents) et ce qu'il en reste"),
          ("sorties", "Vos sorties de piste (approximatif)"),
          ("classes", "Autre classe plus rapide ou plus lente"),
          ("perles", "Perles de sagesse et râleries"),
          ("degats", "Chaque choc (éteint au départ)"),
          ("pluie", "Pluie"),
          ("aspiration", "Aspiration")]
SON_ZONE = {"à l'avant gauche": "avg", "à l'avant droit": "avd", "à l'arrière gauche": "arg",
            "à l'arrière droit": "ard", "à l'avant": "av", "à l'arrière": "ar", "à gauche": "g", "à droite": "d"}
MOTS = ["zéro", "un", "deux", "trois", "quatre", "cinq", "six", "sept", "huit", "neuf", "dix"]
FUEL_COCHE = 0x10
# le bandeau de Fuel, dans ses trois langues -> ce que Mike dit ; et depuis combien de secondes il est affiche
ETAT_PUITS = {"PIT OPEN": "ouvert", "PIT CLOSED": "ferme", "TROP TÔT": "tot", "TOO EARLY": "tot", "TROPPO PRESTO": "tot"}
ATTENTE_PUITS = {"ouvert": 3.0, "ferme": 1.0, "tot": 15.0}
NOIR = {"#1f7a46": "vert", "#ff8c1a": "orange", "#e00000": "rouge"}
ZONES = [(r"AVANT G|FRONT L|ANT\w* S", "à l'avant gauche"), (r"AVANT D|FRONT R|ANT\w* D", "à l'avant droit"),
         (r"ARRI[ÈE]RE G|REAR L|POST\w* S", "à l'arrière gauche"),
         (r"ARRI[ÈE]RE D|REAR R|POST\w* D", "à l'arrière droit"),
         (r"AVANT|FRONT|ANT", "à l'avant"), (r"ARRI[ÈE]RE|REAR|POST", "à l'arrière"),
         (r"GAUCHE|LEFT|\bSX", "à gauche"), (r"DROIT|RIGHT|\bDX", "à droite")]


def nombre(t):
    m = re.search(r"-?\d+(?:[.,]\d+)?", str(t or ""))
    return float(m.group(0).replace(",", ".")) if m else None


def zone_choc(texte):
    """« CHOC AVANT DROIT (fort) 45 % +1 » -> (zone parlee, signature du choc) ; la mention de reparation est ignoree."""
    t = str(texte or "").split("·")[0].strip().upper()
    if not re.search(r"CHOC|\bHIT\b|COLPO", t):
        return None, None
    avant = t.split("(")[0]
    for motif, dit in ZONES:
        if re.search(motif, avant):
            return dit, t
    return "", t


# 0.8.2 : les seules phrases recommencees quand le spotter les coupe
A_REPRENDRE = {"critique", "ess_proch", "ess_ce", "etat_puits", "non_coche", "litres", "dernier", "dr_vert", "dr_neutre", "dr_rouge", "pen_lever",
               "x", "pen_noir", "pen_puits", "pen_rappel", "pen_rep", "pen_dq", "rg_ent", "rg_sous", "rg_tc", "rg_ok", "rg_non"}


class Phrase:
    __slots__ = ("cle", "sujet", "texte", "urgent", "attend_droite", "expire", "ne", "son", "niveau", "reprise")

    def __init__(self, cle, sujet, texte, maint, urgent=False, attend_droite=True, vie=20.0, son=None):
        self.cle, self.sujet, self.texte, self.urgent = cle, sujet, texte, urgent
        self.attend_droite, self.ne, self.expire = attend_droite, maint, maint + vie
        self.niveau = 1 if urgent else 0
        self.reprise = False                        # deja recommencee une fois
        self.son = son or cle                       # nom de la phrase anglaise enregistree


class Regles:
    def __init__(self, reglages, prenom=""):
        self.r, self.prenom = reglages, prenom
        self.bienvenue_faite = False
        self.remettre()

    def remettre(self):
        """Nouvelle session ou sortie de la voiture."""
        self.debut = None
        self.essence_dite = False
        self.puits_dit = self.puits_vu = None
        self.t_puits = 0.0
        self.t_critique = None
        self.ess_etape, self.t_ess, self.t_ess_ce, self.ess_pct, self.ess_du = 0, None, -1e9, None, False
        self.aux_puits = None
        self.t_entree = None
        self.depart_dit = False
        self.choc = None
        self.choc_lu = False
        self.pluie = None
        self.t_pluie = self.t_sec = None
        self.t_asp = None
        self.asp_dite = -1e9

    def etape(self, maint, fuel, pneus, sdk):
        res = []
        if not sdk.get("en_piste"):
            if self.debut is not None:
                self.remettre()
            return res
        if self.debut is None:
            self.debut = maint
        if not self.bienvenue_faite and maint - self.debut > 2.0:
            self.bienvenue_faite = True
            nom = f", {self.prenom}" if self.prenom else ""
            fin = "Bonne course" if sdk.get("course") else "Bonne séance"
            res.append(Phrase("bienvenue", "", f"Radio connectée. {fin}{nom}.", maint, attend_droite=False, vie=60,
                              son="course" if sdk.get("course") else "seance"))
        voie = bool(sdk.get("voie_puits"))
        entree = self.aux_puits is False and voie and (sdk.get("vitesse") or 0) > 5
        if entree:
            self.t_entree = maint
            self.depart_dit = False
        if self.aux_puits and not voie:            # retour en piste : nouveau relais
            self.puits_dit = self.puits_vu = self.t_entree = None
        self.aux_puits = voie
        if fuel:
            self._essence(maint, fuel, sdk, voie, res)
            self._puits(maint, fuel, sdk, voie, res)
        # aux puits, Tire/Damage affiche les reparations a la place du choc : on garde le dernier choc connu
        if pneus is not None and not voie and not pneus.get("puits"):
            self._degats(maint, pneus, res)
        self._meteo(maint, sdk, res)
        self._aspiration(maint, sdk, res)
        return res

    # ------------------------------------------------------------ sujets
    def _essence(self, maint, f, sdk, voie, res):
        n = nombre((f.get("tours") or [""])[0])
        seuil = self.r.get("essence_tours", 5)
        # 0.8.2 : Fuel garde une reserve ; « assez » = de quoi finir pour vrai, calcule par Mike
        assez = bool(f.get("jusqua") or sdk.get("assez"))
        actif = sdk.get("drapeau_vert") is not False    # ni sur la grille, ni en formation, ni apres le damier
        if n is not None and n > seuil + 1.5:
            self.essence_dite = False
        elif n is not None and n <= seuil and not self.essence_dite and not assez and not voie \
                and not f.get("alerte_pit") and actif and maint - self.debut > 6:
            self.essence_dite = True
            k = int(n + 0.15)                      # jamais plus de tours que la realite
            if k >= 2:
                mot = MOTS[k] if k < len(MOTS) else str(k)
                res.append(Phrase("essence", "essence", f"Essence pour environ {mot} tours.", maint, vie=40, son=f"essence_{k}"))
        self._avertir(maint, f, sdk, n, voie or assez or not actif, res)
        if f.get("alerte_pit") and not voie and actif and maint - self.t_ess_ce >= 30:
            pas = max(float(self.r.get("critique_s", 45)), 15.0)
            if self.t_critique is None or maint - self.t_critique >= pas:
                self.t_critique = maint
                res.append(Phrase("critique", "essence", "Rentre ce tour-ci. Essence critique.", maint,
                                  urgent=True, attend_droite=False, vie=8))
        elif not f.get("alerte_pit") or not actif:
            self.t_critique = None

    def _avertir(self, maint, f, sdk, n, non, res):
        """0.8.3 : « Box next lap », puis « Box this lap » au debut du tour, avant l'alerte de Fuel.

        g = tours d'essence comptes a partir de la derniere ligne : il ne change presque pas pendant un tour.
        L'alerte de Fuel vient quand il ne reste pas 2 tours avec une consommation prudente, parfois en plein tour."""
        c = sdk.get("mike") or {}
        pct = c.get("LapDistPct")
        if n is not None and pct is not None and n + pct > 4.5 or sdk.get("voie_puits"):
            self.ess_etape, self.ess_du = 0, False
        if pct is not None:                         # nouvelle ligne apres « Box next lap » : c'est ce tour-ci
            if self.ess_etape == 1 and self.ess_pct is not None and pct < self.ess_pct - 0.5:
                self.ess_du = True
            self.ess_pct = pct
        ferme = ETAT_PUITS.get((f.get("puits") or [""])[0]) == "ferme"
        if non or n is None or pct is None or pct < 0 or ferme or c.get("qualif") or maint - self.debut < 20:
            self.t_ess = None
            return
        g = n + pct
        but = 0 if pct >= 0.80 else 2 if g < (3.0 if self.ess_du else 2.5) else 1 if g < 3.5 else 0
        if f.get("alerte_pit"):                     # l'alerte de Fuel parle deja
            self.ess_etape = 2
        if but <= self.ess_etape:
            self.t_ess = None
            return
        self.t_ess = self.t_ess or maint
        if maint - self.t_ess < 2.0:
            return
        self.ess_etape, self.t_ess = but, None
        if but == 1:
            res.append(Phrase("ess_proch", "essence", "L'essence baisse. Rentre à la fin du prochain tour.", maint, vie=40))
        else:
            self.t_ess_ce = maint
            res.append(Phrase("ess_ce", "essence", "Rentre ce tour-ci pour l'essence. Manque pas l'entrée.", maint,
                              urgent=True, attend_droite=False, vie=10))

    def _puits(self, maint, f, sdk, voie, res):
        # 0.5.2 : « Pit is open » / « Pit is closed », dit une fois a chaque changement qui dure
        vu = ETAT_PUITS.get((f.get("puits") or [""])[0])
        if voie or not (sdk.get("course") and sdk.get("drapeau_vert")):
            vu = None
        if vu in ("ouvert", "tot") and sdk.get("assez"):    # arret deja fait, ou inutile
            vu = None
        if vu != self.puits_vu:
            self.puits_vu, self.t_puits = vu, maint
        if vu and vu != self.puits_dit and maint - self.t_puits >= ATTENTE_PUITS[vu]:
            self.puits_dit = vu
            t = {"ouvert": "Puits ouverts. Un arrêt suffit pour finir.",
                 "tot": "Puits fermés. Trop tôt pour finir avec un seul arrêt.",
                 "ferme": "Puits fermés par la direction de course. Reste en piste."}[vu]
            res.append(Phrase("etat_puits", "puits", t, maint, attend_droite=vu != "ferme", vie=40, son=vu))
        # entree des puits : une seconde plus tard, le temps que Fuel ait fini d'ecrire la quantite
        if self.t_entree is not None and maint - self.t_entree >= 1.0:
            self.t_entree = None
            drap, litres = sdk.get("options_puits"), sdk.get("litres")
            if drap is not None:
                if int(drap) & FUEL_COCHE and litres and litres >= 0.5:
                    L = int(round(litres))
                    t = f"{L} litre{'s' if L > 1 else ''} demandé{'s' if L > 1 else ''}."
                    res.append(Phrase("litres", "puits", t, maint, attend_droite=False, vie=20, son=f"litres_{L}"))
                elif not f.get("jusqua"):
                    res.append(Phrase("litres", "puits", "Attention, l'essence n'est pas cochée.", maint,
                                      urgent=True, attend_droite=False, vie=8, son="non_coche"))
        # service fini : meme signal que le carre GO / RISQUE / ATTENTION de Fuel
        if voie and f.get("depart") and not self.depart_dit:
            self.depart_dit = True
            etat = NOIR.get((f.get("sortie") or ["", "", ""])[2])
            t = {"vert": "Sortie libre dans ta classe.", "orange": "Trafic à la sortie.",
                 "rouge": "Trafic à la sortie."}.get(etat)
            if t:
                res.append(Phrase("sortie", "puits", t, maint, urgent=True, attend_droite=False, vie=4,
                                  son="libre" if etat == "vert" else "trafic"))

    def _degats(self, maint, p, res):
        dit, signe = zone_choc((p.get("degats") or [""])[0])
        if self.choc_lu and signe and signe != self.choc:
            suite = lambda s: int((re.search(r"\+(\d+)", s or "") or [0, 0])[1])
            base = lambda s: re.sub(r"\s*\+\d+", "", s or "")
            if base(signe) == base(self.choc):
                dit = None if suite(signe) <= suite(self.choc) else ""      # autre zone, plus faible : pas nommee
            if dit is not None:
                res.append(Phrase("choc", "degats", f"Choc {dit}." if dit else "Autre choc.", maint, vie=15,
                                  son="choc_" + SON_ZONE.get(dit, "autre")))
        self.choc, self.choc_lu = signe, True

    def _meteo(self, maint, sdk, res):
        v = sdk.get("pluie")
        if v is None:
            return
        if self.pluie is None:                      # il pleut deja en arrivant : rien a annoncer
            self.pluie = v > 0.01
        if v > 0.01:
            self.t_sec = None
            self.t_pluie = self.t_pluie or maint
            if not self.pluie and maint - self.t_pluie >= 8:
                self.pluie = True
                res.append(Phrase("pluie", "pluie", "La pluie commence.", maint, vie=40))
        else:
            self.t_pluie = None
            self.t_sec = self.t_sec or maint
            if maint - self.t_sec >= 120:
                self.pluie = False

    def _aspiration(self, maint, sdk, res):
        if sdk.get("aspiration") != 2:
            self.t_asp = None
            return
        self.t_asp = self.t_asp or maint
        if maint - self.t_asp >= 1.0 and maint - self.asp_dite >= 60:
            self.asp_dite = maint
            res.append(Phrase("aspiration", "aspiration", "Bonne aspiration.", maint, vie=3))


class File:
    """Une phrase a la fois : les urgences passent devant, le reste attend une ligne droite."""
    ATTENTE_MAX = 12.0

    def __init__(self, reglages):
        self.r = reglages
        self.q = []

    def ajouter(self, phrases):
        for p in phrases:
            if p.sujet and not self.r["sujets"].get(p.sujet, True):
                continue
            if self.r.get("silence"):
                continue
            self.q = [x for x in self.q if x.cle != p.cle] + [p]

    def vider(self):
        self.q = []

    def remettre(self, p):
        """Phrase coupee par Mike : reprise au complet une seule fois, et seulement si elle est importante."""
        if p.reprise or p.cle not in A_REPRENDRE:
            return
        p.reprise = True
        if all(x.cle != p.cle for x in self.q):
            self.q.append(p)

    def suivante(self, maint, parle, niveau, droite):
        """(phrase, couper la phrase en cours) ou (None, False). niveau : importance de la phrase en cours."""
        self.q = [p for p in self.q if p.expire > maint]
        for p in sorted(self.q, key=lambda p: (-p.niveau, p.ne)):
            if parle and p.niveau <= niveau:
                continue
            if p.attend_droite and not droite and self.r.get("ligne_droite", True) and maint - p.ne < self.ATTENTE_MAX:
                continue
            self.q.remove(p)
            return p, bool(parle)
        return None, False
