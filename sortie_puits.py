# -*- coding: utf-8 -*-
"""
Sortie des puits : ou vais-je ressortir si je rentre au prochain passage, et y aura-t-il du trafic ?

Principe (lecture seule du SDK officiel) :
  1. Le temps d'arret T est entre par le pilote : il le mesure de l'entree a la sortie de la voie des puits.
  2. L'entree et la sortie de la voie des puits (position sur le tour) sont reperees toutes seules,
     en regardant les voitures (la sienne ou les autres) entrer et sortir de la voie des puits.
  3. Je rejoins la piste a la sortie des puits a l'instant  t_sortie = temps jusqu'a l'entree + T.
  4. Pour chaque autre voiture, on calcule quand elle passera a la sortie des puits
     (sa position et son temps au tour). Celle qui passe juste apres moi est « derriere »,
     celle qui passe juste avant est « devant ».
  6. Au stand, quand le service est fini (signal de depart), t_sortie devient le temps qu'il
     reste pour rouler du stand jusqu'a la sortie : distance / vitesse limite dans les puits,
     sinon le temps mesure au dernier arret entre la fin du service et la sortie.
  7. Competiteurs : la voiture juste devant et juste derriere moi au classement de ma classe
     (CarIdxClassPosition). Ecart en course a ma sortie des puits, en secondes :
     (progression du rival a t_sortie - ma progression a la sortie) x son temps au tour,
     progression = tours completes + position sur le tour. Positif : il est devant moi.
  8. Temps d'arret prevu (version 0.7) : a chaque arret, on mesure le service au stand
     (duree immobile, litres ajoutes, pneus ou non) et le temps total entree -> sortie.
     Debit de la pompe = litres / duree du service (arrets sans pneus).
     Prevu = temps de l'arret de reference + (litres a ajouter - litres de la reference) / debit.
     La reference est le dernier arret mesure (version 0.9 : plus de chiffre entre a la main ;
     sans arret mesure, la case reste vide).
  9. Pneus (version 0.8) : le service au stand = plein + pneus (regle iRacing par defaut : pneus
     apres le plein), ou le plus long des deux (IMSA, NEC, DTM : en meme temps). Le temps d'une
     paire de pneus (deux pistolets) est mesure : service avec pneus - temps du plein prevu.
     Prevu = voie des puits (total - service de la reference) + plein prevu + pneus coches.
  5. Couleur : vert si personne a moins de 30 s derriere et 10 s devant ; rouge si une voiture
     est a moins de 12 s derriere ou 3 s devant ; orange entre les deux (tout est reglable).
"""

import time

DEFAUT = {
    "actif": True,
    "bulle_arriere_s": 30.0,     # vert : personne derriere a moins de 30 s
    "orange_arriere_s": 12.0,    # orange de 12 a 30 s derriere ; rouge sous 12 s
    "bulle_avant_s": 10.0,       # vert : personne devant a moins de 10 s
    "rouge_avant_s": 3.0,        # rouge : une voiture devant a moins de 3 s
    "classe_seulement": True,    # seulement les voitures de ma classe
    "contour_course": True,      # en course : contour vert (bon moment pour le puits) ou orange
    "signal_depart": True,       # service fini : carre GO / RISQUE / ATTENTION jusqu'a la sortie
    "regle_pneus": "auto",       # auto / apres (pneus apres le plein) / ensemble (IMSA, NEC, DTM)
}

VERT, ORANGE, ROUGE, GRIS = "vert", "orange", "rouge", "gris"
SAUT_MAX = 0.03      # une voiture qui « saute » de plus de 3 % du tour a ete remorquee : on l'ignore


PAIRE_DEFAUT_S = 10.0   # GT3 : deux pneus a la fois en 10 s (notes iRacing 2026 S4), en attendant une mesure


def nb_pneus(bits):
    """Nombre de pneus coches dans PitSvFlags (bits 0x01 a 0x08)."""
    try:
        b = int(bits or 0)
    except (TypeError, ValueError):
        return 0
    return sum(1 for k in (1, 2, 4, 8) if b & k)


def nb_pneus_ref(v):
    """Ancien format (vrai / faux) : vrai = 4 pneus."""
    if v is True:
        return 4
    if not v:
        return 0
    return int(v)


def paires_pneus(n):
    """Deux pistolets : les pneus sont changes deux a la fois."""
    return (int(n) + 1) // 2


def _liste(v):
    return list(v) if isinstance(v, (list, tuple)) else []


class SortiePuits:
    def __init__(self, memoire):
        """memoire : dict de la voiture | piste, garde dans puits.json
        { entree, sortie, source_entree, source_sortie, arret_s, mesure_s }"""
        self.m = memoire
        self.prec_pit = {}       # idx -> etait sur la voie des puits
        self.prec_pct = {}       # idx -> derniere position
        self.entree_moi = None   # SessionTime a mon entree dans la voie des puits
        self.fin_service = None  # SessionTime a la fin du service au stand (signal de depart)
        self.arrets = {}         # idx -> nombre d'entrees dans la voie des puits pendant la seance
        self.service = None      # service au stand mesure pendant ce passage aux puits
        self._debut_service = None
        self.resultat = {"etat": GRIS, "texte": "", "derriere": None, "devant": None}

    # ------------------------------------------------------------ reperage
    def _noter(self, cle, pct, source):
        """Garde la position d'entree ou de sortie. Ma voiture a priorite sur les autres."""
        if pct is None or pct < 0:
            return False
        if self.m.get("source_" + cle) == "moi" and source != "moi":
            return False
        self.m[cle] = round(float(pct), 4)
        self.m["source_" + cle] = source
        return True

    def observer(self, src, moi, temps_session):
        """A appeler souvent. Retourne un texte de diagnostic quand quelque chose est appris."""
        appris = []
        pcts = _liste(src.get("CarIdxLapDistPct"))
        pits = _liste(src.get("CarIdxOnPitRoad"))
        for i, pct in enumerate(pcts):
            if i >= len(pits) or pct is None or pct < 0:
                self.prec_pit.pop(i, None)
                self.prec_pct.pop(i, None)
                continue
            pit = bool(pits[i])
            avant, pct_avant = self.prec_pit.get(i), self.prec_pct.get(i)
            continu = pct_avant is not None and min(abs(pct - pct_avant), 1 - abs(pct - pct_avant)) < SAUT_MAX
            if avant is not None and pit != avant and continu:
                source = "moi" if i == moi else "autre"
                cle = "entree" if pit else "sortie"
                if pit:
                    self.arrets[i] = self.arrets.get(i, 0) + 1
                if self._noter(cle, pct, source):
                    appris.append(f"{cle} des puits reperee a {pct:.3f} ({source} #{i})")
                if i == moi and temps_session is not None:
                    if pit:
                        self.entree_moi = temps_session
                        self.service = None
                    elif self.entree_moi is not None:
                        duree = temps_session - self.entree_moi
                        if 5 < duree < 600:
                            self.m["mesure_s"] = round(duree, 1)
                            appris.append(f"arret mesure : {duree:.1f} s (entree -> sortie)")
                            appris += self._garder_reference(duree)
                        self.entree_moi = None
                        if self.fin_service is not None:
                            d2 = temps_session - self.fin_service
                            if 0 < d2 < 120:
                                self.m["depart_s"] = round(d2, 1)
                                appris.append(f"fin du service -> sortie : {d2:.1f} s")
                        self.fin_service = None
            self.prec_pit[i] = pit
            self.prec_pct[i] = pct
        return appris

    # ------------------------------------------------------------ service au stand
    def service_debut(self, temps_session, fuel, pneus):
        """pneus : bits des pneus coches dans la boite noire (PitSvFlags & 0x0F)."""
        self._debut_service = (temps_session, fuel, nb_pneus(pneus))

    def service_fin(self, temps_session, fuel):
        d = self._debut_service
        self._debut_service = None
        if not d or temps_session is None or fuel is None or d[0] is None or d[1] is None:
            return None
        duree, litres = temps_session - d[0], fuel - d[1]
        if 0.5 < duree < 300:
            self.service = {"service_s": round(duree, 1), "litres": round(max(litres, 0.0), 1), "pneus": d[2]}
        return self.service

    def _garder_reference(self, total):
        """Fin d'un passage aux puits : cet arret devient la reference du temps prevu."""
        sv, self.service = self.service, None
        if not sv:
            return []
        n = nb_pneus_ref(sv.get("pneus"))
        sv["pneus"] = n
        ref = dict(sv, total_s=round(total, 1), t=time.time())
        self.m["reference"] = ref
        msg = [f"arret de reference : {ref['total_s']} s, service {sv['service_s']} s, "
               f"{sv['litres']} L, {n} pneu(s)"]
        if n == 0:
            if sv["litres"] >= 2 and sv["service_s"] >= 1:
                services = (self.m.get("services") or [])[-4:] + [[sv["litres"], sv["service_s"]]]
                self.m["services"] = services
                msg.append(f"debit de la pompe : {self.debit():.2f} L/s ({len(services)} arret(s) sans pneus)")
                for l, s, k in self.m.pop("pneus_attente", None) or []:   # arrets avec pneus d'avant
                    msg += self._apprendre_pneus(l, s, k)
        else:
            msg += self._apprendre_pneus(sv["litres"], sv["service_s"], n)
        return msg

    def _apprendre_pneus(self, litres, service, n):
        """Arret avec pneus : temps d'une paire de pneus, et regle (apres le plein ou en meme temps)."""
        paires = paires_pneus(n)
        plein = self.temps_plein(litres) if self.m.get("services") else None
        if plein is None:
            # pas encore de debit mesure sans pneus : on ne peut pas separer pneus et plein
            self.m.setdefault("pneus_attente", [])
            self.m["pneus_attente"] = self.m["pneus_attente"][-4:] + [[litres, service, n]]
            return ["pneus : en attente d'un arret sans pneus pour separer le plein"]
        surplus = service - plein
        regle = self.regle_pneus()
        msg = []
        if self.cfg_regle == "auto" and plein >= 8 and surplus < 3:
            # les pneus n'ont presque rien ajoute alors que le plein etait long : faits en meme temps
            self.m["regle_pneus_vue"] = "ensemble"
            regle = "ensemble"
            msg.append("regle reperee : pneus et plein en meme temps")
        if regle == "apres":
            if surplus > 1:
                self._garder_paire(surplus / paires)
                msg.append(f"pneus : {surplus:.1f} s pour {n} pneu(s), {surplus / paires:.1f} s par paire")
        else:
            if surplus > 1.5:      # les pneus ont ete plus longs que le plein : c'est leur temps
                self._garder_paire(service / paires)
                msg.append(f"pneus (en meme temps) : {service:.1f} s pour {n} pneu(s)")
            else:
                msg.append("pneus (en meme temps) : plus courts que le plein, rien a ajouter")
        return msg

    def _garder_paire(self, s):
        if 2 <= s <= 60:
            v = (self.m.get("pneus_paires") or [])[-4:] + [round(s, 1)]
            self.m["pneus_paires"] = v

    cfg_regle = "auto"     # "auto", "apres" (regle iRacing par defaut) ou "ensemble" (IMSA, NEC, DTM)

    def regle_pneus(self):
        if self.cfg_regle in ("apres", "ensemble"):
            return self.cfg_regle
        return self.m.get("regle_pneus_vue") or "apres"

    def temps_paire(self):
        """(secondes par paire de pneus, mesure ?)"""
        v = self.m.get("pneus_paires") or []
        if v:
            return sum(v) / len(v), True
        return PAIRE_DEFAUT_S, False

    def temps_pneus(self, n):
        s, mesure = self.temps_paire()
        return paires_pneus(n) * s, mesure

    def _ajustement(self):
        """(secondes fixes, secondes par litre) du service sans pneus, ou None."""
        sv = self.m.get("services") or []
        if len(sv) >= 2:
            xs, ys = [s[0] for s in sv], [s[1] for s in sv]
            if max(xs) - min(xs) >= 5:
                mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
                vx = sum((x - mx) ** 2 for x in xs)
                pente = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / vx   # secondes par litre
                if pente > 0 and 0.3 < 1 / pente < 20:
                    return max(my - pente * mx, 0.0), pente
        if sv:
            return 0.0, sum(s[1] for s in sv) / sum(s[0] for s in sv)
        # seulement des arrets avec pneus : on retire le temps des pneus estime (approximatif)
        ref = self.m.get("reference") or {}
        n = nb_pneus_ref(ref.get("pneus"))
        if ref.get("litres", 0) >= 2 and ref.get("service_s", 0) >= 1:
            plein = ref["service_s"]
            if n and self.regle_pneus() == "apres":
                plein -= self.temps_pneus(n)[0]
            if plein >= 1:
                return 0.0, plein / ref["litres"]
        return None

    def debit(self):
        """Litres par seconde de la pompe (ou None)."""
        a = self._ajustement()
        return 1 / a[1] if a else None

    def temps_plein(self, litres):
        a = self._ajustement()
        if not a or litres is None:
            return None
        return (a[0] if litres > 0.5 else 0.0) + max(litres, 0.0) * a[1]

    def temps_service(self, litres, n):
        """Service immobile au stand : plein, puis pneus (ou les deux en meme temps)."""
        plein = self.temps_plein(litres)
        if plein is None:
            return None
        pneus = self.temps_pneus(n)[0] if n else 0.0
        return plein + pneus if self.regle_pneus() == "apres" else max(plein, pneus)

    def temps_arret(self, litres=None, pneus=None):
        """Temps d'arret prevu pour ajouter 'litres' et changer 'pneus' (nombre, 0 a 4).
        Prevu = voie des puits (entree -> sortie sans le service) + service prevu.
        Retour dict : prevu, base, litres_base, pneus_base, debit, source ('case', 'mesure' ou None),
        voie, plein, pneus_s, pneus_mesure, regle."""
        ref = self.m.get("reference")
        r = {"prevu": None, "base": None, "litres_base": None, "pneus_base": None, "debit": self.debit(),
             "source": None, "litres": litres, "pneus": pneus, "voie": None, "plein": None,
             "pneus_s": None, "pneus_mesure": self.temps_paire()[1], "regle": self.regle_pneus()}
        if not ref:          # version 0.9 : seulement un arret vraiment mesure, jamais un chiffre entre a la main
            return r
        r.update(base=ref["total_s"], source="mesure")
        if ref:
            r.update(litres_base=ref["litres"], pneus_base=nb_pneus_ref(ref.get("pneus")))
        r["prevu"] = r["base"]
        if ref and litres is not None:
            sv_ref = self.temps_service(ref["litres"], r["pneus_base"])
            if r["source"] == "mesure":
                sv_ref = ref["service_s"]          # le service vraiment mesure
            n = r["pneus_base"] if pneus is None else pneus
            sv = self.temps_service(litres, n)
            if sv_ref is not None and sv is not None:
                r["voie"] = max(r["base"] - sv_ref, 0.0)
                r["plein"] = self.temps_plein(litres)
                r["pneus_s"] = self.temps_pneus(n)[0] if n else 0.0
                r["pneus"] = n
                r["prevu"] = max(r["voie"] + sv, 5.0)
        return r

    def temps_restant_depart(self, p_moi, longueur_m=None, vitesse_ms=None):
        """Au stand, service fini : secondes pour rouler jusqu'a la sortie des puits."""
        X = self.m.get("sortie")
        if X is not None and longueur_m and vitesse_ms and vitesse_ms > 1:
            dist = ((X - p_moi) % 1.0) * longueur_m
            if dist > 0.5 * longueur_m:          # sortie deja passee ou reperage faux
                dist = 0.0
            return dist / (0.95 * vitesse_ms) + 2.0   # 2 s pour demarrer
        return self.m.get("depart_s") or 8.0

    def _rivaux(self, src, moi, p_moi, d_tours, t_sortie, temps_tour, numeros, ma_classe,
                pits, classes, derniers, meilleurs, pace_cars):
        """Le competiteur juste devant et juste derriere au classement de ma classe."""
        pos = _liste(src.get("CarIdxClassPosition"))
        tours = _liste(src.get("CarIdxLapCompleted"))
        pcts = _liste(src.get("CarIdxLapDistPct"))
        if moi >= len(pos) or moi >= len(tours) or not pos[moi] or pos[moi] <= 0 or tours[moi] is None:
            return []
        ma_pos = pos[moi]
        ma_prog = tours[moi] + p_moi + d_tours                    # ma progression a la sortie des puits
        res = []
        for cible, cote in ((ma_pos - 1, "devant"), (ma_pos + 1, "derriere")):
            if cible < 1:
                continue
            for i, pp in enumerate(pos):
                if i == moi or pp != cible or i in pace_cars:
                    continue
                if ma_classe is not None and i < len(classes) and classes[i] != ma_classe:
                    continue
                p = pcts[i] if i < len(pcts) else None
                lc = tours[i] if i < len(tours) else None
                if p is None or p < 0 or lc is None or lc < 0:
                    continue
                L = None
                for liste in (derniers, meilleurs):
                    v = liste[i] if i < len(liste) else None
                    if v and 0.8 * temps_tour < v < 1.3 * temps_tour:
                        L = v
                        break
                L = L or temps_tour
                aux_puits = bool(pits[i]) if i < len(pits) else False
                prog = lc + p + (0.0 if aux_puits else t_sortie / L)
                res.append({"cote": cote, "position": cible, "num": numeros.get(i, str(i)),
                            "ecart": (prog - ma_prog) * L, "aux_puits": aux_puits,
                            "arrets": self.arrets.get(i, 0)})
                break
        return res

    def predire(self, src, moi, temps_tour, cfg, pace_cars=(), depart=False, longueur_m=None, vitesse_ms=None,
                litres=None, pneus=None):
        r = {"etat": GRIS, "texte": "", "derriere": None, "devant": None,
             "num_derriere": None, "num_devant": None}
        c = dict(DEFAUT, **(cfg or {}))
        T = self.temps_arret(litres, pneus)["prevu"]
        E, X = self.m.get("entree"), self.m.get("sortie")
        pcts = _liste(src.get("CarIdxLapDistPct"))
        if not T:
            r["texte"] = "arrêt à mesurer au puits"
        elif E is None or X is None:
            r["texte"] = "repérage de l'entrée et de la sortie"
        elif not temps_tour or temps_tour <= 0:
            r["texte"] = "temps au tour en mesure"
        elif moi is None or moi >= len(pcts) or pcts[moi] is None or pcts[moi] < 0:
            r["texte"] = ""
        elif src.get("OnPitRoad") and not depart:
            r["texte"] = "dans la voie des puits"
        if r["texte"] or moi is None or not pcts:
            self.resultat = r
            return r
        p_moi = pcts[moi]
        if depart:
            t_sortie = self.temps_restant_depart(p_moi, longueur_m, vitesse_ms)
        else:
            t_sortie = ((E - p_moi) % 1.0) * temps_tour + T
        pits = _liste(src.get("CarIdxOnPitRoad"))
        classes = _liste(src.get("CarIdxClass"))
        derniers = _liste(src.get("CarIdxLastLapTime"))
        meilleurs = _liste(src.get("CarIdxBestLapTime"))
        numeros = src.numeros() if hasattr(src, "numeros") else {}
        ma_classe = classes[moi] if moi < len(classes) else None
        derriere = devant = None
        n_der = n_dev = None
        for i, p in enumerate(pcts):
            if i == moi or p is None or p < 0 or i in pace_cars:
                continue
            if i < len(pits) and pits[i]:
                continue                      # elle s'arrete aussi : on ne peut pas prevoir
            if c["classe_seulement"] and ma_classe is not None and i < len(classes) and classes[i] != ma_classe:
                continue
            L = None
            for liste in (derniers, meilleurs):
                v = liste[i] if i < len(liste) else None
                if v and 0.8 * temps_tour < v < 1.3 * temps_tour:
                    L = v
                    break
            L = L or temps_tour
            base = ((X - p) % 1.0) * L       # prochain passage de cette voiture a la sortie des puits
            for k in (-1, 0, 1, 2):
                t = base + k * L
                if t >= t_sortie:
                    if derriere is None or t - t_sortie < derriere:
                        derriere, n_der = t - t_sortie, numeros.get(i, str(i))
                else:
                    if devant is None or t_sortie - t < devant:
                        devant, n_dev = t_sortie - t, numeros.get(i, str(i))
        r.update(derriere=derriere, devant=devant, num_derriere=n_der, num_devant=n_dev)
        # tours que je roule jusqu'a la sortie : jusqu'a l'entree puis la voie des puits
        d_tours = ((X - p_moi) % 1.0) if depart else ((E - p_moi) % 1.0) + ((X - E) % 1.0)
        r["rivaux"] = self._rivaux(src, moi, p_moi, d_tours, t_sortie, temps_tour, numeros, ma_classe,
                                   pits, classes, derniers, meilleurs, pace_cars)
        d = derriere if derriere is not None else 1e9
        a = devant if devant is not None else 1e9
        if d < c["orange_arriere_s"] or a < c["rouge_avant_s"]:
            r["etat"] = ROUGE
        elif d < c["bulle_arriere_s"] or a < c["bulle_avant_s"]:
            r["etat"] = ORANGE
        else:
            r["etat"] = VERT
        r["depart"] = depart
        r["texte"] = {VERT: "LIBRE", ORANGE: "TRAFIC PROCHE", ROUGE: "DANS LE TRAFIC"}[r["etat"]]
        self.resultat = r
        return r
