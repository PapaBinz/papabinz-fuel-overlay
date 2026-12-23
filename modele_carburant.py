# -*- coding: utf-8 -*-
"""
Calculs du PapaBinZ Fuel Overlay (version 0.1, fin de course au leader en 0.9.19).
Aucun acces a iRacing ici : ce module recoit des nombres et rend des nombres,
ce qui permet de le tester sans le simulateur.

Termes :
  conso        litres consommes par tour (moyenne des 5 derniers tours propres)
  distance     tours qu'il reste a parcourir jusqu'au drapeau a damier,
               en comptant la portion du tour en cours (ex. 17,4)
  marge        tours de securite choisis par le pilote (ex. 1,0)
"""
import math
from collections import deque
from datetime import date

FIN_ILLIMITEE = 32767          # valeur d'iRacing pour "pas de limite de tours"


# ======================================================= mesure de la conso
class ModeleCarburant:
    def __init__(self, cfg, memoire=None):
        c = cfg["calcul"]
        self.nb_tours = int(c.get("tours_moyenne", 5))
        self.prudent = bool(c.get("mode_prudent", False))
        self.plan_prudent = bool(c.get("conso_prudente", True))      # version 0.9.28
        self.ecart_lent = float(c.get("ecart_tour_lent_pct", 10)) / 100.0
        self.conso_tours = deque(maxlen=self.nb_tours)
        self.temps_tours = deque(maxlen=self.nb_tours)
        # attention : un dict vide est "faux" en Python ; "memoire or {}" perdait le lien
        self.memoire = memoire if memoire is not None else {}
        self.derniere_conso = None
        self.dernier_temps = None
        # suivi du tour en cours
        self.fuel_debut = None
        self.tour_invalide = True          # le 1er tour apres le lancement ne compte pas
        self.raison = "premier tour"

    # --- evenements pendant le tour
    def marquer_invalide(self, raison):
        if not self.tour_invalide:
            self.tour_invalide = True
            self.raison = raison

    def ravitaillement(self, fuel):
        """Le carburant a augmente (arret au puits) : on repart de cette valeur."""
        self.fuel_debut = fuel
        self.marquer_invalide("ravitaillement")

    # --- passage de la ligne
    def fermer_tour(self, fuel):
        """A l'instant precis du passage de la ligne : fige l'etat du tour qui se termine
        et commence le suivant. Le temps du tour arrive un peu plus tard (valider_tour)."""
        etat = (self.fuel_debut, self.tour_invalide, self.raison, fuel)
        self.fuel_debut = fuel
        self.tour_invalide = False
        self.raison = ""
        return etat

    def ligne_franchie(self, fuel, temps_tour):
        """Passage de la ligne et temps du tour connus en meme temps."""
        return self.valider_tour(self.fermer_tour(fuel), temps_tour)

    def valider_tour(self, etat, temps_tour):
        """Retourne (conso du tour ou None, propre, raison)."""
        fuel_debut, invalide, raison, fuel = etat
        conso = None
        if fuel_debut is not None:
            conso = fuel_debut - fuel
        propre = not invalide
        if conso is not None and conso <= 0.05:
            propre, raison = False, "consommation nulle"
        if propre and temps_tour and temps_tour > 0:
            moy = self.temps_moyen()
            if moy and temps_tour > moy * (1 + self.ecart_lent):
                propre, raison = False, "tour lent"
        if conso is not None and conso > 0.05:
            self.derniere_conso = conso
        if temps_tour and temps_tour > 0:
            self.dernier_temps = temps_tour
        if propre:
            self.conso_tours.append(conso)
            if temps_tour and temps_tour > 0:
                self.temps_tours.append(temps_tour)
            self._memoriser(conso, temps_tour)
            raison = ""
        return conso, propre, raison

    def _memoriser(self, conso, temps_tour):
        m = self.memoire
        n = min(int(m.get("tours", 0)), 19)     # moyenne mobile sur ~20 tours
        m["conso"] = (m.get("conso", conso) * n + conso) / (n + 1)
        if temps_tour and temps_tour > 0:
            m["temps_tour"] = (m.get("temps_tour", temps_tour) * n + temps_tour) / (n + 1)
        m["tours"] = int(m.get("tours", 0)) + 1
        m["maj"] = date.today().isoformat()

    # --- lectures
    def conso_moyenne(self):
        if self.conso_tours:
            moy = sum(self.conso_tours) / len(self.conso_tours)
            if self.prudent and self.derniere_conso:
                moy = max(moy, self.derniere_conso)
            return moy
        return self.memoire.get("conso")

    def conso_plan(self):
        """Version 0.9.28 : conso utilisee pour la quantite a mettre. La plus forte entre la moyenne
        et le dernier tour propre (un tour avec sortie de piste ou puits ne compte pas)."""
        moy = self.conso_moyenne()
        if moy and self.plan_prudent and self.conso_tours:
            return max(moy, self.conso_tours[-1])
        return moy

    def source_conso(self):
        if self.conso_tours:
            return f"moyenne ({len(self.conso_tours)})"
        if self.memoire.get("conso"):
            return "mémoire"
        return "mesure en cours"

    def temps_moyen(self):
        if self.temps_tours:
            return sum(self.temps_tours) / len(self.temps_tours)
        return self.memoire.get("temps_tour")


# ======================================================= distance restante
def fin_course_leader(temps_restant, moi_pct, moi_temps, leader, seuil_s=10.0):
    """Version 0.9.19 : course au temps, fin decidee par le leader.
    Dans iRacing, le damier tombe quand le LEADER passe la ligne pour la premiere fois
    apres la fin du chrono. Ensuite chaque pilote finit a son propre passage suivant.
    leader : dict(pct, temps, moi) ; moi = True si c'est nous le leader.
    Retourne dict(distance, proche, ecart_leader_s, ecart_moi_s, t_damier_s).
    proche = True si un petit changement de rythme peut ajouter un tour :
      - le leader passe la ligne a moins de seuil_s APRES la fin du chrono
        (un peu plus vite, il passe avant 0 et fait un tour de plus) ;
      - nous passons la ligne a moins de seuil_s APRES le damier du leader
        (un peu plus vite, nous passons avant lui et faisons un tour de plus).
    Le seuil grandit avec le temps restant (1 % du chrono) : plus la fin est loin,
    plus le rythme peut changer."""
    T = max(float(temps_restant or 0.0), 0.0)
    p = min(max(moi_pct or 0.0, 0.0), 0.999)
    tm = float(moi_temps)
    pl = min(max(leader.get("pct") or 0.0, 0.0), 0.999)
    tl = float(leader.get("temps") or tm)
    seuil = float(seuil_s) + 0.01 * T
    # 1) heure du damier : premier passage du leader apres la fin du chrono
    a = (1.0 - pl) * tl                          # temps avant son prochain passage
    k = 0 if T <= a else int(math.ceil((T - a) / tl - 1e-9))
    t_damier = a + k * tl
    ecart_leader = t_damier - T                  # secondes apres 0 ou il passe la ligne
    # 2) notre dernier passage : le premier a l'heure du damier ou apres
    b = (1.0 - p) * tm
    j = max(0, int(math.ceil((t_damier - b) / tm - 1e-9)))
    t_fin = b + j * tm
    ecart_moi = t_fin - t_damier
    proche = T > 0 and ecart_leader < seuil
    if not leader.get("moi") and ecart_moi < seuil:
        proche = True
    return dict(distance=j + 1.0 - p, proche=proche, ecart_leader_s=ecart_leader,
                ecart_moi_s=None if leader.get("moi") else ecart_moi, t_damier_s=t_damier)


def distance_restante(session, lap_completed, lap_pct, temps_tour, details=None):
    """Tours qu'il reste a parcourir jusqu'au damier, portion du tour en cours comprise.
    session : dict(tours_total, temps_restant, tours_restants_ex, fictive)
    Si la course a a la fois une limite de tours et une limite de temps,
    la plus courte des deux gagne.
    Retourne (distance ou None, genre) ; genre = 'tours', 'temps', 'essai' ou ''."""
    pct = min(max(lap_pct or 0.0, 0.0), 0.999)
    fictive = session.get("fictive")
    if fictive is not None:                       # course fictive en seance d'essai
        return max(fictive - pct, 0.0), "essai"
    choix = []
    total = session.get("tours_total")
    ex = session.get("tours_restants_ex")
    if total and 0 < total < FIN_ILLIMITEE:
        choix.append((max(total - (lap_completed or 0) - pct, 0.0), "tours"))
    elif ex is not None and 0 <= ex < FIN_ILLIMITEE:
        choix.append((max(ex + 1 - pct, 0.0), "tours"))
    t = session.get("temps_restant")
    if t is not None and 0 <= t < 604800 and temps_tour and temps_tour > 0:
        leader = session.get("leader")
        if leader:
            # version 0.9.19 : le damier suit le leader, pas notre propre passage
            r = fin_course_leader(t, pct, temps_tour, leader, session.get("seuil_tour_de_plus_s", 10.0))
            dist = r["distance"]
            if r["proche"] and session.get("tour_de_plus_auto", True):
                dist += 1.0
            if details is not None:
                details.update(r, tour_ajoute=r["proche"] and session.get("tour_de_plus_auto", True))
            choix.append((max(dist, 0.0), "temps"))
        else:
            # sans leader connu : premier passage de notre ligne apres la fin du chrono
            fin = math.ceil(pct + t / temps_tour)
            choix.append((max(fin - pct, 0.0), "temps"))
    if not choix:
        return None, ""
    return min(choix)


# ======================================================= quantite a ajouter
def plan_arret(fuel, conso, distance, marge, capacite):
    """Retourne un dict avec toutes les valeurs a afficher."""
    r = dict(tours_carburant=None, a_ajouter=None, suffisant=False,
             deux_arrets=False, besoin=None)
    if conso is None or conso <= 0 or fuel is None:
        return r
    r["tours_carburant"] = fuel / conso
    if distance is None:
        return r
    besoin = (distance + marge) * conso
    r["besoin"] = besoin
    manque = besoin - fuel
    if manque <= 0:
        r["suffisant"] = True
        r["a_ajouter"] = 0
        return r
    a_ajouter = int(math.ceil(manque - 1e-6))
    if capacite and a_ajouter > capacite:
        r["deux_arrets"] = True
        a_ajouter = int(math.floor(capacite))
    r["a_ajouter"] = a_ajouter
    return r


def niveau_alerte(fuel, conso, lap_pct, seuil, suffisant):
    """0 vert, 1 orange, 2 rouge clignotant, 3 rentrer ce tour-ci."""
    if suffisant or not conso or fuel is None:
        return 0
    tours = fuel / conso
    pct = min(max(lap_pct or 0.0, 0.0), 0.999)
    # pas assez pour finir ce tour ET faire un tour complet de plus
    if fuel < conso * ((1 - pct) + 1):
        return 3
    if tours <= seuil:
        return 2
    if tours <= seuil + 1:
        return 1
    return 0


# ======================================================= envoi a la boite noire
def decision_envoi(plan, pitsv_fuel, case_cochee, ecart_min=0.5,
                   decocher_si_suffisant=True):
    """Que faut-il envoyer a la boite noire ?
    Retourne ('fuel', litres), ('clear_fuel', 0) ou None."""
    if plan.get("a_ajouter") is None:
        return None
    if plan["suffisant"]:
        if decocher_si_suffisant and case_cochee:
            return ("clear_fuel", 0)
        return None
    n = plan["a_ajouter"]
    if not case_cochee or pitsv_fuel is None or abs(pitsv_fuel - n) >= ecart_min:
        return ("fuel", n)
    return None


def fmt(x, dec=1):
    """Nombre a la francaise : 3,58"""
    if x is None:
        return "--"
    return f"{x:.{dec}f}".replace(".", ",")
