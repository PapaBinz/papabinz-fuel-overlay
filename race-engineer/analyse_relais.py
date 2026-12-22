# -*- coding: utf-8 -*-
"""
PapaBinZ Race Engineer 0.2 - analyse d'un relais (aucun reseau, aucune IA en ligne, aucun credit)
================================================================================================
Tout se calcule sur votre PC, a partir des fichiers ecrits par l'enregistreur :
  relais_NN.csv.gz, tours.csv, reglages/setup_*.json, session_info_debut.txt

1. decoupe le relais en tours, garde les tours propres ;
2. decoupe la piste en virages (carte apprise une fois par voiture et piste, puis reutilisee) ;
3. mesure chaque virage : temps, freinage, vitesse minimale, remise des gaz, ABS, contre-braquage ;
4. en tire des symptomes de reglage (survirage en sortie, en entree, ABS tres sollicite, pneus) ;
5. propose UN seul changement, en evitant ce qui n'a pas aide avant (memoire, voir memoire_pilote.py) ;
6. separe toujours la partie pilotage (« Where you lose time ») de la partie reglage.

Lecture seule : rien n'est envoye a iRacing.
"""
import bisect
import csv
import glob
import gzip
import json
import math
import os
import re
import statistics as st

COLONNES = ("SessionTime", "LapCompleted", "LapDistPct", "Speed", "SteeringWheelAngle", "Throttle", "Brake",
            "BrakeABSactive", "YawRate", "LatAccel", "VelocityX", "VelocityY", "PlayerTrackSurface", "OnPitRoad",
            "dcBrakeBias", "dcABS", "dcTractionControl")

# ------------------------------------------------------------------ seuils (regles sur vos vraies donnees)
V_MIN_ANALYSE = 15.0          # m/s : en dessous, on ne mesure pas l'equilibre (epingles au pas, puits)
CONTRE_BRAQUAGE_YAW = 0.10    # rad/s
CONTRE_BRAQUAGE_VOLANT = 0.04 # rad
CREUX_VIRAGE_KMH = 12.0       # un virage = la vitesse descend d'au moins ceci
ECART_PILOTAGE_S = 0.05       # moins que ceci par virage = variation normale
LAT_VIRAGE_RAPIDE = 15.0      # m/s2 (environ 1,5 g) : virage rapide meme sans freinage
PAS = 0.002                   # 500 points par tour pour les comparaisons


def T(langue, en, fr):
    return fr if langue == "fr" else en


def fmt_temps(t):
    if not t:
        return "--"
    return f"{int(t // 60)}:{t % 60:06.3f}"


def nombre(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


# ------------------------------------------------------------------ lecture des fichiers
def lire_relais(chemin):
    with gzip.open(chemin, "rt", encoding="utf-8", newline="") as f:
        r = csv.reader(f, delimiter=";")
        entete = next(r)
        idx = {k: i for i, k in enumerate(entete)}
        lignes = []
        for row in r:
            d = {}
            for k in COLONNES:
                i = idx.get(k)
                d[k] = nombre(row[i]) if i is not None and i < len(row) and row[i] != "" else None
            if d["SessionTime"] is None or d["LapDistPct"] is None:
                continue
            lignes.append(d)
    return lignes


def lire_tours(chemin, relais):
    tours = []
    if not os.path.exists(chemin):
        return tours
    with open(chemin, "r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f, delimiter=";"):
            try:
                if int(row["relais"]) != relais:
                    continue
                tours.append({"numero": int(row["tour"]) if row["tour"] not in ("", "None") else None,
                              "temps": nombre(row["temps_s"]) or 0.0,
                              "propre": row["propre"] == "1",
                              "raison": row.get("raison", ""),
                              "vmax": nombre(row.get("vitesse_max_kmh")),
                              "carburant": nombre(row.get("carburant_L")),
                              "bb": nombre(row.get("repartition")), "abs": nombre(row.get("abs")),
                              "tc": nombre(row.get("tc1"))})
            except (KeyError, ValueError):
                continue
    return tours


def lire_session(dossier):
    """Longueur de piste et identite du pilote, dans la copie des informations de seance."""
    info = {"longueur_m": None, "user_id": None, "nom": None}
    chemin = os.path.join(dossier, "session_info_debut.txt")
    try:
        with open(chemin, "r", encoding="utf-8", errors="replace") as f:
            texte = f.read(400000)
    except OSError:
        return info
    m = re.search(r"TrackLength\W+([\d.]+)\s*km", texte)
    if m:
        info["longueur_m"] = float(m.group(1)) * 1000.0
    m = re.search(r"DriverUserID\W+(\d+)", texte)
    if m:
        info["user_id"] = m.group(1)
        # nom du pilote : premiere entree Drivers avec ce UserID
        m2 = re.search(r"UserName:\s*([^\n\r]+)[\s\S]{0,400}?UserID:\s*" + info["user_id"] + r"\b", texte)
        if m2:
            info["nom"] = m2.group(1).strip()
    return info


def charger_setups(dossier):
    out = []
    for chemin in sorted(glob.glob(os.path.join(dossier, "reglages", "setup_*.json"))):
        try:
            with open(chemin, "r", encoding="utf-8") as f:
                d = json.load(f)
            out.append(d)
        except (OSError, ValueError):
            continue
    return out


def aplatir(d, prefixe=""):
    plat = {}
    if isinstance(d, dict):
        for k, v in d.items():
            if k == "UpdateCount":
                continue
            plat.update(aplatir(v, f"{prefixe} > {k}" if prefixe else str(k)))
    elif isinstance(d, list):
        for i, v in enumerate(d):
            plat.update(aplatir(v, f"{prefixe}[{i}]"))
    else:
        plat[prefixe] = "" if d is None else str(d)
    return plat


MESURES = ("Last", "Tread", "AtSpeed", "Downforce", "ToDrag", "CornerWeight")


def est_mesure(chemin):
    return any(m in chemin.split(" > ")[-1] for m in MESURES)


def setup_du_relais(setups, n):
    """Reglage utilise pendant le relais n : la derniere photo prise avant son depart."""
    avant = [s for s in setups if (s.get("relais") or 0) < n]
    if avant:
        return avant[-1].get("CarSetup") or {}
    pendant = [s for s in setups if s.get("relais") == n]
    return (pendant[0].get("CarSetup") or {}) if pendant else {}


def pneus_apres(setups, n):
    """Mesures des pneus prises au stand apres le relais n (photo « stand +10 s » de preference)."""
    cands = [s for s in setups if s.get("relais") == n and "stand" in str(s.get("motif", ""))]
    if not cands:
        return None
    return lire_pneus(cands[-1].get("CarSetup") or {})


def lire_pneus(setup):
    ta = setup.get("TiresAero") or {}
    out = {}
    for coin in ("LeftFront", "RightFront", "LeftRear", "RightRear"):
        c = ta.get(coin) or {}
        temps = c.get("LastTempsOMI") or c.get("LastTempsIMO")
        if not temps:
            continue
        valeurs = [nombre(re.sub(r"[^\d.\-]", "", x)) for x in str(temps).split(",")]
        if len(valeurs) != 3 or None in valeurs:
            continue
        # garage : OMI pour les pneus gauches, IMO pour les droits
        if "LastTempsIMO" in c:
            interieur, milieu, exterieur = valeurs
        else:
            exterieur, milieu, interieur = valeurs
        out[coin] = {"texte_temps": str(temps), "ordre": "IMO" if "LastTempsIMO" in c else "OMI",
                     "interieur": interieur, "milieu": milieu, "exterieur": exterieur,
                     "chaud": c.get("LastHotPressure"), "depart": c.get("StartingPressure"),
                     "usure": c.get("TreadRemaining")}
    if not out:
        return None
    # pneus pas encore mis a jour par iRacing (35 C partout) : pas de mesure
    if all(abs(v["milieu"] - v["exterieur"]) < 0.5 and abs(v["milieu"] - v["interieur"]) < 0.5 and v["milieu"] < 45
           for v in out.values()):
        return None
    return out


# ------------------------------------------------------------------ tours
class Tour:
    """Un tour : listes triees par position sur la piste, pour interpoler."""

    def __init__(self, numero, lignes):
        self.numero = numero
        pts = []
        dernier = -1.0
        for d in lignes:
            p = d["LapDistPct"]
            if p is None or p <= dernier or p > 1.0:
                continue
            dernier = p
            pts.append(d)
        self.lignes = pts
        self.P = [d["LapDistPct"] for d in pts]
        self.T = None

    def chronometrer(self, longueur_m, temps_tour=None):
        """Temps cumule a chaque point. Les fichiers 0.1.x notent SessionTime au 1/10 s seulement :
        on integre plutot distance / vitesse (tres precis entre deux points), puis on recale le total
        sur le temps officiel du tour d'iRacing."""
        P, L = self.P, self.lignes
        T = [0.0]
        for i in range(1, len(P)):
            v = max(((L[i]["Speed"] or 0) + (L[i - 1]["Speed"] or 0)) / 2.0, 1.0)
            T.append(T[-1] + (P[i] - P[i - 1]) * longueur_m / v)
        # bouts avant le premier point et apres le dernier (au plus quelques centiemes)
        v0 = max(L[0]["Speed"] or 1.0, 1.0)
        v1 = max(L[-1]["Speed"] or 1.0, 1.0)
        debut = P[0] * longueur_m / v0
        fin = (1.0 - P[-1]) * longueur_m / v1
        total = debut + T[-1] + fin
        k = (temps_tour / total) if temps_tour and total > 0 else 1.0
        self.T = [(debut + t) * k for t in T]
        self.k = k
        for i, d in enumerate(L):
            d["t"] = self.T[i]

    def valide(self):
        return len(self.P) > 200 and self.P[0] < 0.03 and self.P[-1] > 0.97

    def temps_a(self, p):
        P, L = self.P, self.lignes
        i = bisect.bisect_left(P, p)
        T = self.T
        if i <= 0:
            return T[0]
        if i >= len(P):
            return T[-1]
        p0, p1 = P[i - 1], P[i]
        t0, t1 = T[i - 1], T[i]
        return t0 + (t1 - t0) * (p - p0) / (p1 - p0 or 1e-9)

    def tranche(self, a, b):
        i, j = bisect.bisect_left(self.P, a), bisect.bisect_right(self.P, b)
        return self.lignes[i:j]

    def profil(self, f):
        """f(ligne) tous les PAS de tour."""
        out = []
        P, L = self.P, self.lignes
        j = 0
        n = int(round(1.0 / PAS))
        for k in range(n):
            p = k * PAS
            while j < len(P) - 1 and P[j + 1] < p:
                j += 1
            out.append(f(L[j]))
        return out

    def profil_vitesse(self):
        return self.profil(lambda d: (d["Speed"] or 0.0) * 3.6)


def decouper_tours(lignes, tours_csv):
    par_lc = {}
    for d in lignes:
        lc = d["LapCompleted"]
        if lc is None:
            continue
        par_lc.setdefault(int(lc), []).append(d)
    infos = {t["numero"]: t for t in tours_csv if t["numero"] is not None}
    tours = []
    for lc, pts in sorted(par_lc.items()):
        numero = lc + 1                     # l'enregistreur numerote le tour en cours = LapCompleted + 1
        tr = Tour(numero, pts)
        tr.info = infos.get(numero, {"temps": 0.0, "propre": False, "raison": "inconnu"})
        tr.complet = tr.valide()
        tours.append(tr)
    return tours


# ------------------------------------------------------------------ carte des virages
def lisser(v, k=5):
    n = len(v)
    out = []
    for i in range(n):
        a = [v[(i + j) % n] for j in range(-k, k + 1)]
        out.append(sum(a) / len(a))
    return out


def carte_virages(tour_ref):
    """Repere les virages sur le meilleur tour propre : creux de vitesse d'au moins CREUX_VIRAGE_KMH.
    Chaque virage va du sommet de vitesse avant (fin de la ligne droite) au sommet suivant."""
    v = lisser(tour_ref.profil_vitesse(), 4)
    n = len(v)
    creux = []
    for i in range(n):
        fen = [v[(i + j) % n] for j in range(-8, 9)]
        if v[i] == min(fen) and (not creux or i - creux[-1] > 8):
            creux.append(i)

    def sommet_avant(i, borne):
        m, im = -1, i
        j = i
        while j > borne:
            j -= 1
            if v[j % n] > m:
                m, im = v[j % n], j
        return im, m

    virages = []
    for k, i in enumerate(creux):
        precedent = creux[k - 1] - n if k == 0 else creux[k - 1]
        _, vmax_avant = sommet_avant(i, precedent)
        if vmax_avant - v[i] >= CREUX_VIRAGE_KMH:
            virages.append(i)
    # fusionner deux creux trop proches sans vraie remontee (chicane : un seul virage)
    fusion = []
    for i in virages:
        if fusion and i - fusion[-1] < 25 and max(v[fusion[-1]:i + 1]) - max(v[fusion[-1]], v[i]) < 8:
            if v[i] < v[fusion[-1]]:
                fusion[-1] = i
            continue
        fusion.append(i)
    virages = fusion
    # virages rapides sans vraie baisse de vitesse (enchainements) : forte force laterale soutenue
    lat = lisser(tour_ref.profil(lambda d: abs(d["LatAccel"] if d.get("LatAccel") is not None
                                                else (d["YawRate"] or 0) * (d["Speed"] or 0))), 4)
    for i in range(n):
        fen = [lat[(i + j) % n] for j in range(-10, 11)]
        if lat[i] >= LAT_VIRAGE_RAPIDE and lat[i] == max(fen):
            if all(min(abs(i - a), n - abs(i - a)) > 20 for a in virages):
                virages.append(i)
    virages.sort()
    if not virages:
        return []
    # limites : sommet de vitesse entre deux virages
    bornes = []
    for k in range(len(virages)):
        a = virages[k]
        b = virages[(k + 1) % len(virages)] + (n if k == len(virages) - 1 else 0)
        seg = [(v[j % n], j) for j in range(a, b + 1)]
        haut = max(seg)
        # si la vitesse monte tout du long (enchainement), on coupe au milieu
        if haut[1] in (a, b):
            bornes.append(((a + b) // 2) % n)
        else:
            bornes.append(haut[1] % n)
    carte = []
    for k, apex in enumerate(virages):
        debut = bornes[k - 1]
        fin = bornes[k]
        vmin = v[apex]
        genre = "slow" if vmin < 110 else ("medium" if vmin < 170 else "fast")
        carte.append({"nom": f"Turn {k + 1}", "debut": round(debut * PAS, 4), "apex": round(apex * PAS, 4),
                      "fin": round(fin * PAS, 4), "vmin_ref": round(vmin, 1), "genre": genre})
    return carte


def zones(carte):
    """Liste (nom, a, b) qui couvre tout le tour ; la zone qui traverse la ligne est coupee en deux."""
    out = []
    for c in carte:
        a, b = c["debut"], c["fin"]
        if a < b:
            out.append((c, [(a, b)]))
        else:
            out.append((c, [(a, 1.0), (0.0, b)]))
    return out


# ------------------------------------------------------------------ mesures par virage
def contre_braquage(d):
    sw, yr = d["SteeringWheelAngle"], d["YawRate"]
    if sw is None or yr is None or (d["Speed"] or 0) < V_MIN_ANALYSE:
        return False
    return abs(yr) > CONTRE_BRAQUAGE_YAW and abs(sw) > CONTRE_BRAQUAGE_VOLANT and sw * yr < 0


def indice_rotation(d):
    """Volant x vitesse / rotation : plus grand = la voiture tourne moins que le volant le demande."""
    sw, yr, v = d["SteeringWheelAngle"], d["YawRate"], d["Speed"] or 0.0
    if sw is None or yr is None or v < V_MIN_ANALYSE or abs(yr) < 0.15 or sw * yr <= 0:
        return None
    return abs(sw) * v / abs(yr)


def mesurer_virage(tour, virage, morceaux):
    pts = []
    for a, b in morceaux:
        pts += tour.tranche(a, b)
    if len(pts) < 5:
        return None
    t = 0.0
    for a, b in morceaux:
        t += tour.temps_a(b) - tour.temps_a(a)
    dt = lambda i: max(0.0, min(0.2, pts[i + 1]["t"] - pts[i]["t"])) if i + 1 < len(pts) else 0.0
    # apex = vitesse minimale dans la zone
    i_apex = min(range(len(pts)), key=lambda i: pts[i]["Speed"] or 999)
    vmin = (pts[i_apex]["Speed"] or 0) * 3.6
    # freinage avant l'apex
    i_frein, frein_max = None, 0.0
    for i in range(i_apex + 1):
        b = pts[i]["Brake"] or 0.0
        if b > 0.10 and i_frein is None:
            i_frein = i
        frein_max = max(frein_max, b)
    freinage_s = sum(dt(i) for i in range(i_apex + 1) if (pts[i]["Brake"] or 0) > 0.10)
    abs_s = sum(dt(i) for i in range(len(pts)) if pts[i]["BrakeABSactive"])
    # remise des gaz : premier plein gaz apres l'apex
    i_gaz = None
    for i in range(i_apex, len(pts)):
        if (pts[i]["Throttle"] or 0) > 0.95:
            i_gaz = i
            break
    gaz_s = (pts[i_gaz]["t"] - pts[i_apex]["t"]) if i_gaz is not None else None
    # hesitations : gaz relache apres avoir ete franc, entre l'apex et la fin
    levees, haut = 0, False
    for i in range(i_apex, len(pts)):
        g = pts[i]["Throttle"] or 0
        if g > 0.9:
            haut = True
        elif haut and g < 0.5 and (pts[i]["Brake"] or 0) < 0.1:
            levees += 1
            haut = False
    cb_entree = sum(dt(i) for i in range(i_apex + 1) if contre_braquage(pts[i]))
    cb_sortie = sum(dt(i) for i in range(i_apex, len(pts)) if contre_braquage(pts[i]) and (pts[i]["Throttle"] or 0) > 0.3)
    rot_e = [x for x in (indice_rotation(pts[i]) for i in range(i_frein or 0, i_apex + 1)) if x]
    rot_s = [x for x in (indice_rotation(pts[i]) for i in range(i_apex, i_gaz or len(pts))) if x]
    hors = any(p["PlayerTrackSurface"] == 0 for p in pts)
    return {"t": t, "vmin": vmin, "p_apex": pts[i_apex]["LapDistPct"],
            "p_frein": pts[i_frein]["LapDistPct"] if i_frein is not None else None,
            "frein_max": frein_max, "freinage_s": freinage_s, "abs_s": abs_s, "gaz_s": gaz_s, "levees": levees,
            "cb_entree": cb_entree, "cb_sortie": cb_sortie, "hors_piste": hors,
            "rot_entree": st.median(rot_e) if rot_e else None, "rot_sortie": st.median(rot_s) if rot_s else None}


# ------------------------------------------------------------------ analyse complete d'un relais
def analyser(dossier, n, memoire=None, langue="en", cfg=None, longueur_m=None):
    """Analyse le relais n du dossier. memoire = objet MemoirePilote (ou None : pas d'apprentissage)."""
    cfg = cfg or {}
    mini = int(cfg.get("tours_propres_min", 3))
    chemin = os.path.join(dossier, f"relais_{n:02d}.csv.gz")
    lignes = lire_relais(chemin)
    tours_csv = lire_tours(os.path.join(dossier, "tours.csv"), n)
    session = lire_session(dossier)
    L = longueur_m or session["longueur_m"] or 5000.0
    setups = charger_setups(dossier)
    setup = setup_du_relais(setups, n)
    pneus = pneus_apres(setups, n)
    tours = decouper_tours(lignes, tours_csv)
    for tr in tours:
        if tr.complet:
            tr.chronometrer(L, tr.info.get("temps") or None)
    propres = [t for t in tours if t.complet and t.info.get("propre") and t.info.get("temps")]
    # tours qui comptent pour les symptomes de survirage : tous les tours lances, meme avec un tete-a-queue
    lances = [t for t in tours if t.complet and "sortie" not in t.info.get("raison", "")
              and "puits" not in t.info.get("raison", "")]
    res = {"relais": n, "dossier": dossier, "longueur_m": L, "tours": len(tours_csv), "propres": len(propres),
           "temps": [t.info["temps"] for t in propres], "setup": setup, "pneus": pneus, "virages": [],
           "symptomes": {}, "langue": langue, "mini": mini,
           "dials": dials_du_relais(tours_csv), "incidents_tours": [t.numero for t in tours
                                                                     if "incident" in t.info.get("raison", "")
                                                                     or "hors piste" in t.info.get("raison", "")]}
    if propres:
        res["meilleur"] = min(res["temps"])
        res["moyenne"] = st.mean(res["temps"])
        res["mediane"] = st.median(res["temps"])
        res["carburant_moyen"] = st.mean([t.info["carburant"] for t in propres if t.info.get("carburant") is not None] or [0])
    # carte des virages : celle de la memoire si elle existe, sinon apprise sur le meilleur tour
    carte = memoire.carte() if memoire else None
    if not carte and propres:
        ref = min(propres, key=lambda t: t.info["temps"])
        carte = carte_virages(ref)
        res["carte_nouvelle"] = True
    res["carte"] = carte or []
    if not carte:
        return res
    zs = zones(carte)
    for virage, morceaux in zs:
        par_tour = {}
        for tr in lances:
            m = mesurer_virage(tr, virage, morceaux)
            if m:
                par_tour[tr.numero] = m
        propres_m = {k: v for k, v in par_tour.items() if any(k == t.numero for t in propres)}
        res["virages"].append({"virage": virage, "tous": par_tour, "propres": propres_m})
    diagnostiquer(res)
    return res


def dials_du_relais(tours_csv):
    out = {}
    for k in ("bb", "abs", "tc"):
        vals = [t[k] for t in tours_csv if t.get(k) is not None]
        if vals:
            out[k] = {"debut": vals[0], "fin": vals[-1], "change": len(set(vals)) > 1}
    return out


def diagnostiquer(res):
    """Symptomes de reglage, comptes sur les tours. Un symptome compte s'il revient sur au moins la moitie des tours."""
    sym = {}
    n_lances = max(1, max((len(v["tous"]) for v in res["virages"]), default=1))
    n_propres = max(1, res["propres"])
    for v in res["virages"]:
        nom = v["virage"]["nom"]
        tous = v["tous"].values()
        propres = list(v["propres"].values())
        # survirage en sortie : contre-braquage avec les gaz (tous les tours lances, tete-a-queue compris)
        nb = sum(1 for m in tous if m["cb_sortie"] >= 0.12)
        fort = sum(1 for m in tous if m["cb_sortie"] >= 0.4)
        if nb and (nb >= max(2, n_lances / 2) or fort):
            sym.setdefault("exit_oversteer", []).append((nom, nb, fort, v["virage"]["genre"]))
        nb = sum(1 for m in tous if m["cb_entree"] >= 0.12)
        fort = sum(1 for m in tous if m["cb_entree"] >= 0.4)
        if nb and (nb >= max(2, n_lances / 2) or fort):
            sym.setdefault("entry_oversteer", []).append((nom, nb, fort, v["virage"]["genre"]))
        # ABS : plus de 60 % du freinage avec l'ABS actif, freinage appuye, la moitie des tours propres
        lourds = [m for m in propres if m["frein_max"] > 0.5 and m["freinage_s"] > 0.6]
        nb = sum(1 for m in lourds if m["abs_s"] / max(m["freinage_s"], 1e-3) > 0.6)
        if lourds and nb >= max(2, n_propres / 2):
            sym.setdefault("abs_overuse", []).append((nom, nb, 0, v["virage"]["genre"]))
    res["symptomes"] = sym
    res["n_lances"] = n_lances
    # pneus : ecart interieur - exterieur (carrossage)
    p = res.get("pneus") or {}
    camber = {}
    for coin, d in p.items():
        camber[coin] = d["interieur"] - d["exterieur"]
    res["camber_ecarts"] = camber
