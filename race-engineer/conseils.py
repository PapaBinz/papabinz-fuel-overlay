# -*- coding: utf-8 -*-
"""
PapaBinZ Race Engineer 0.2 - des mesures au compte rendu
========================================================
- compare le relais avec le precedent (memoire) : ce qui a change au garage ou au volant, et si ca a aide ;
- choisit UN seul changement de reglage (regles dans regles/<voiture>.json, modifiables) ;
- ecrit la partie pilotage a part (« Where you lose time ») ;
- range tout en onglets : ENGINEER, TIRES, DRIVING (meme texte dans le fichier comptes_rendus/).
"""
import json
import os
import re
import statistics as st

from analyse_relais import T, fmt_temps, aplatir, est_mesure, ECART_PILOTAGE_S
from memoire_pilote import maintenant

DOSSIER = os.path.dirname(os.path.abspath(__file__))

# noms du garage : morceaux du SDK -> mots de l'ecran
NOMS = {"TiresAero": "TIRES/AERO", "Chassis": "CHASSIS", "Dampers": "DAMPERS", "Drivetrain": "DRIVETRAIN",
        "InCarAdjustments": "In-Car Adjustments", "InCarDials": "In-Car Dials", "LeftFront": "Left Front",
        "RightFront": "Right Front", "LeftRear": "Left Rear", "RightRear": "Right Rear",
        "ArbBlades": "ARB blades", "AbsSetting": "ABS setting", "TcSetting": "TC setting",
        "AeroBalanceCalc": "Aero Balance Calc", "OMI": "O M I", "IMO": "I M O"}


def nom_garage(chemin):
    morceaux = chemin.split(" > ")
    out = []
    for i, m in enumerate(morceaux):
        if m in NOMS:
            out.append(NOMS[m])
            continue
        mots = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", m).split()
        if i == len(morceaux) - 1 and mots:
            out.append(" ".join([mots[0]] + [w if w.isupper() and len(w) > 1 else w.lower() for w in mots[1:]]))
        elif i == 0:
            out.append(m.upper())
        else:
            out.append(" ".join(mots))
    return " > ".join(out)


def valeur_num(texte):
    m = re.match(r"\s*(-?\d+(?:\.\d+)?)(.*)$", str(texte or ""))
    if not m:
        return None, "", 0
    num = m.group(1)
    dec = len(num.split(".")[1]) if "." in num else 0
    return float(num), m.group(2), dec


def charger_regles(voiture):
    nom = re.sub(r"[^a-z0-9]+", "_", (voiture or "").lower()).strip("_")
    for f in (os.path.join(DOSSIER, "regles", nom + ".json"), os.path.join(DOSSIER, "regles", "defaut.json")):
        try:
            with open(f, "r", encoding="utf-8") as fh:
                return json.load(fh)
        except (OSError, ValueError):
            continue
    return {"actions": []}


def trouver_chemin(plat, motifs):
    """Premier reglage du setup dont le chemin correspond a un des motifs (dans l'ordre des motifs)."""
    for motif in motifs:
        rx = re.compile(motif, re.I)
        for chemin in plat:
            if not est_mesure(chemin) and rx.search(chemin):
                return chemin
    return None


# ------------------------------------------------------------------ comparaison entre relais
DIALS = (("bb", "Brake bias (dial)", "dcBrakeBias"), ("abs", "ABS (dial)", "dcABS"),
         ("tc", "Traction control (dial)", "dcTractionControl"))


def resume_relais(res):
    """Ce qu'on garde en memoire pour un relais (petit)."""
    plat = {k: v for k, v in aplatir(res.get("setup") or {}).items() if not est_mesure(k)}
    sym = {k: sum(x[1] for x in v) for k, v in (res.get("symptomes") or {}).items()}
    virages_moy, virages_best = {}, {}
    for v in res.get("virages", []):
        ts = [m["t"] for m in v["propres"].values()]
        if ts:
            virages_moy[v["virage"]["nom"]] = round(st.mean(ts), 3)
            virages_best[v["virage"]["nom"]] = round(min(ts), 3)
    return {"date": maintenant(), "dossier": os.path.basename(res["dossier"]), "n": res["relais"],
            "propres": res["propres"], "meilleur": res.get("meilleur"), "mediane": res.get("mediane"),
            "moyenne": res.get("moyenne"), "carburant": res.get("carburant_moyen"),
            "dials": {k: v["debut"] for k, v in (res.get("dials") or {}).items()},
            "dials_changes": [k for k, v in (res.get("dials") or {}).items() if v["change"]],
            "setup": plat, "symptomes": sym, "virages_moy": virages_moy, "virages_meilleurs": virages_best,
            "incidents": len(res.get("incidents_tours") or []), "conseil": None}


def differences(avant, apres):
    out = []
    for k in sorted(set(avant["setup"]) | set(apres["setup"])):
        a, b = avant["setup"].get(k), apres["setup"].get(k)
        if a != b and a is not None and b is not None:
            out.append((k, a, b))
    for k, nom, _ in DIALS:
        a, b = avant["dials"].get(k), apres["dials"].get(k)
        if a is not None and b is not None and abs(a - b) > 1e-6:
            # la meme molette que le reglage du garage : on ne la compte qu'une fois
            if not any(("BrakePressureBias" in c and k == "bb") or ("Traction" in c and k == "tc")
                       or ("Abs" in c and k == "abs") for c, _, _ in out):
                out.append((nom, f"{a:g}", f"{b:g}"))
    return out


def juger(avant, apres, mini):
    """Verdict du changement entre deux relais, sur la mediane des tours propres."""
    if not avant.get("mediane") or not apres.get("mediane"):
        return "unknown", None
    if avant["propres"] < mini or apres["propres"] < mini:
        return "unknown", apres["mediane"] - avant["mediane"]
    d = apres["mediane"] - avant["mediane"]
    sym_av = sum(avant["symptomes"].values())
    sym_ap = sum(apres["symptomes"].values())
    if d <= -0.10:
        return "helped", d
    if d >= 0.10 and not (sym_ap < sym_av * 0.5 and d < 0.25):
        return "worse", d
    if sym_av and sym_ap <= sym_av * 0.5:
        return "helped_balance", d
    return "confirm", d


VERDICTS = {"helped": ("KEEP IT.", "À GARDER."), "helped_balance": ("Car better balanced, same pace: keep it.",
                                                                  "Voiture plus stable, même rythme : à garder."),
            "worse": ("Slower: put it back.", "Plus lent : remettez l'ancienne valeur."),
            "confirm": ("Less than 0.1 s: to confirm with another run.", "Moins de 0,1 s : à confirmer avec un autre relais."),
            "unknown": ("Not enough clean laps to judge.", "Pas assez de tours propres pour juger.")}


# ------------------------------------------------------------------ choix du changement
def proposer(res, memoire, regles, fixe, langue):
    """Retourne (conseil, autres) ; conseil = dict ou None."""
    plat = aplatir(res.get("setup") or {})
    sym = res.get("symptomes") or {}
    n_lances = res.get("n_lances") or 1
    candidats = []
    # 0) le dernier changement a rendu la voiture plus lente : on le defait d'abord
    if memoire and memoire.changements():
        ch = memoire.changements()[-1]
        if ch.get("verdict") == "worse" and not ch.get("defait") and ch.get("relais_apres") == res["relais"]:
            candidats.append({"id": "revert", "chemin": ch["chemin"], "avant": ch["apres"], "apres": ch["avant"],
                              "conf": "High", "dial": ch.get("dial"),
                              "why": T(langue, f"Last change made the car {ch['delta']:+.2f} s slower per lap.",
                                       f"Le dernier changement a rendu la voiture {ch['delta']:+.2f} s plus lente au tour."),
                              "prio": 0})
    for a in regles.get("actions", []):
        s = a.get("symptome")
        if s == "speed":
            if sym or res.get("incidents_tours"):
                continue
            details = []
            force = 0.4
        elif s == "camber_high" or s == "camber_low":
            details = coins_carrossage(res, s, a)
            if not details:
                continue
            force = 0.3
        else:
            if s not in sym:
                continue
            liste = sym[s]
            if a.get("genres") and not any(x[3] in a["genres"] for x in liste):
                continue
            details = liste
            force = max(x[1] for x in liste) / n_lances + 0.5 * sum(x[2] for x in liste)
        if any(g in sym for g in a.get("sauf", [])):
            continue
        if fixe and not a.get("permis_fixe"):
            continue
        verdicts = memoire.verdicts_action(a["id"]) if memoire else []
        if "worse" in verdicts or verdicts.count("confirm") >= 2:
            continue
        if memoire and any(v in ("helped", "helped_balance")
                           for x in a.get("oppose", []) for v in memoire.verdicts_action(x)):
            continue
        cand = construire(a, plat, res, details, force, langue)
        if cand:
            candidats.append(cand)
    candidats.sort(key=lambda c: (c["prio"], -c.get("force", 0)))
    if not candidats:
        return None, []
    return candidats[0], candidats[1:4]


def action_de(chemin, avant, apres, regles):
    """Reconnait un changement fait par vous-meme (sans conseil) pour apprendre son effet aussi."""
    a, _, _ = valeur_num(avant)
    b, _, _ = valeur_num(apres)
    if a is None or b is None or a == b:
        return None
    for r in regles.get("actions", []):
        motifs = [m for m in r.get("chemins", []) if "{coin}" not in m] + ([r["nom_dial"]] if r.get("nom_dial") else [])
        if not any(re.search(m, chemin, re.I) or m == chemin for m in motifs):
            continue
        sens = r.get("pas")
        if sens is None:
            continue
        if (b - a) * sens > 0:
            return r["id"]
    return None


def coins_carrossage(res, s, a):
    out = []
    for coin, e in (res.get("camber_ecarts") or {}).items():
        if (s == "camber_high" and e > a.get("seuil", 12)) or (s == "camber_low" and e < a.get("seuil", 3)):
            if coin in a.get("coins", [coin]):
                out.append((coin, e))
    return out


def construire(a, plat, res, details, force, langue):
    chemin = trouver_chemin(plat, a.get("chemins", []))
    if a.get("par_coin") and details:
        coin = max(details, key=lambda x: abs(x[1]))[0]
        chemin = trouver_chemin(plat, [m.replace("{coin}", coin) for m in a.get("chemins", [])])
    avant = plat.get(chemin) if chemin else None
    dial = a.get("cle_dial")
    dials = res.get("dials") or {}
    if avant is None and dial and dial in dials:
        avant = f"{dials[a['cle_dial']]['debut']:g}"
        chemin = a.get("nom_dial")
    if avant is None and not a.get("texte_seul"):
        return None
    num, suffixe, dec = valeur_num(avant)
    pas = a.get("pas")
    apres = None
    if num is not None and pas is not None:
        nv = num + pas
        lim = a.get("bornes")
        if lim and not (lim[0] <= nv <= lim[1]):
            return None
        apres = f"{nv:.{max(dec, len(str(pas).split('.')[1]) if '.' in str(pas) else 0)}f}{suffixe}"
    texte_clic = T(langue, a.get("clic_en", ""), a.get("clic_fr", ""))
    ou = ", ".join(sorted({x[0] for x in details if isinstance(x[0], str) and x[0].startswith("Turn")}))
    why = T(langue, a.get("why_en", ""), a.get("why_fr", "")).format(ou=ou or "-", n=max([x[1] for x in details if isinstance(x[1], int)] or [0]),
                                                                       laps=res.get("n_lances") or 0)
    conf = "Low"
    if a["symptome"] not in ("speed", "camber_high", "camber_low"):
        part = max(x[1] for x in details) / max(1, res.get("n_lances") or 1)
        fort = sum(x[2] for x in details)
        conf = "High" if part >= 0.75 or fort >= 2 else ("Medium" if part >= 0.5 or fort else "Low")
    return {"id": a["id"], "chemin": chemin, "avant": avant, "apres": apres or texte_clic, "clic": texte_clic,
            "conf": conf, "why": why, "prio": a.get("prio", 5), "force": force, "dial": dial,
            "dial_note": T(langue, a.get("dial_en", ""), a.get("dial_fr", ""))}


# ------------------------------------------------------------------ compte rendu
def rapport(res, memoire, regles, fixe, langue, voiture, piste, apprendre=True, note_pilote=""):
    """Construit le compte rendu (onglets) et met a jour la memoire. Retourne un dict."""
    mini = res.get("mini", 3)
    onglets = {"ENGINEER": [], "TIRES": [], "DRIVING": []}
    E, P, D = onglets["ENGINEER"], onglets["TIRES"], onglets["DRIVING"]
    rec = resume_relais(res)
    dernier = memoire.dernier_relais() if memoire else None
    meme_session = dernier is not None and dernier.get("dossier") == rec["dossier"] and dernier.get("n") == rec["n"] - 1
    E.append((f"RACE ENGINEER – Run {res['relais']} – {voiture} – {piste}", "titre"))
    if res.get("meilleur"):
        ligne = (f"{res['tours']} laps, {res['propres']} clean · best {fmt_temps(res['meilleur'])} · "
                 f"median {fmt_temps(res['mediane'])}")
        if dernier and dernier.get("mediane"):
            ligne += f" ({res['mediane'] - dernier['mediane']:+.2f} s vs " + (
                "previous run)" if meme_session else f"last time, {dernier['date'][:10]})")
        E.append((ligne, "normal"))
    else:
        E.append((T(langue, f"{res['tours']} laps, no clean lap.", f"{res['tours']} tours, aucun tour propre."), "normal"))
    mb = memoire.meilleur_tour() if memoire else None
    if mb and res.get("meilleur"):
        if res["meilleur"] < mb["t"]:
            E.append((T(langue, f"New personal best here: {fmt_temps(res['meilleur'])} (was {fmt_temps(mb['t'])})",
                        f"Nouveau record personnel ici : {fmt_temps(res['meilleur'])} (avant {fmt_temps(mb['t'])})"), "vert"))
        else:
            E.append((T(langue, f"Your best here: {fmt_temps(mb['t'])} ({mb['date'][:10]})",
                        f"Votre record ici : {fmt_temps(mb['t'])} ({mb['date'][:10]})"), "gris"))
    if note_pilote:
        E.append((note_pilote, "jaune"))
    # ----- dernier changement
    verdict_txt = None
    if dernier:
        diffs = differences(dernier, rec)
        if diffs:
            v, d = juger(dernier, rec, mini)
            titre = "LAST CHANGE" if meme_session else T(langue, "CHANGED SINCE LAST TIME", "CHANGÉ DEPUIS LA DERNIÈRE FOIS")
            E.append(("", "normal"))
            E.append((f"{titre} (run {dernier['n']} → {rec['n']}):", "sous"))
            for k, a, b in diffs[:4]:
                E.append((f"  {nom_garage(k)} : {a} → {b}", "jaune"))
            if len(diffs) > 4:
                E.append((T(langue, f"  … and {len(diffs) - 4} more", f"  … et {len(diffs) - 4} de plus"), "gris"))
            if len(diffs) > 1:
                E.append((T(langue, "  Several changes at once: their effects can't be separated.",
                            "  Plusieurs changements d'un coup : leurs effets ne peuvent pas être séparés."), "gris"))
            res_txt = VERDICTS[v][1 if langue == "fr" else 0]
            d_txt = f"median {d:+.2f} s" if d is not None else ""
            verdict_txt = f"  Result: {d_txt}. {res_txt}".replace(": .", ":")
            if dernier.get("carburant") and rec.get("carburant") and abs(dernier["carburant"] - rec["carburant"]) > 8:
                verdict_txt += T(langue, " (fuel load differs: compare with care)", " (carburant différent : comparer avec prudence)")
            E.append((verdict_txt, "vert" if v.startswith("helped") else ("rouge" if v == "worse" else "normal")))
            if memoire and apprendre:
                conseil_prec = dernier.get("conseil") or {}
                for k, a, b in diffs:
                    action = conseil_prec.get("id") if conseil_prec.get("chemin") == k else action_de(k, a, b, regles)
                    memoire.noter_changement({"date": maintenant(), "chemin": k, "avant": a, "apres": b,
                                              "verdict": v, "delta": round(d, 3) if d is not None else None,
                                              "relais_avant": dernier["n"], "relais_apres": rec["n"],
                                              "dossier": rec["dossier"], "action": action, "seul": len(diffs) == 1,
                                              "dial": conseil_prec.get("dial") if action else None})
    # ----- prochain changement
    conseil, autres = proposer(res, memoire, regles, fixe, langue)
    E.append(("", "normal"))
    E.append(("NEXT CHANGE (one change, then run again)", "sous"))
    if res["propres"] < mini:
        E.append((T(langue, f"Only {res['propres']} clean laps (need {mini}): no setup advice this time.",
                    f"Seulement {res['propres']} tours propres (il en faut {mini}) : pas de conseil de réglage cette fois."), "gris"))
        conseil = None
    elif conseil:
        E.append((f"{nom_garage(conseil['chemin'])} : {conseil['avant']} → {conseil['apres']}   [{conseil['conf']}]", "change"))
        if conseil.get("clic") and conseil["apres"] != conseil["clic"]:
            E.append((f"  ({conseil['clic']})", "gris"))
        E.append(("  Why: " + conseil["why"] if langue != "fr" else "  Pourquoi : " + conseil["why"], "normal"))
        if conseil.get("dial_note"):
            E.append(("  " + conseil["dial_note"], "gris"))
        rec["conseil"] = {k: conseil.get(k) for k in ("id", "chemin", "avant", "apres", "dial")}
    else:
        E.append((T(langue, "No clear setup problem measured. Keep this setup and work on driving (DRIVING tab).",
                    "Aucun problème de réglage net. Gardez ce réglage et travaillez le pilotage (onglet DRIVING)."), "vert"))
    if autres and conseil:
        E.append((T(langue, "Other ideas (one at a time, later): ", "Autres pistes (une à la fois, plus tard) : ")
                  + " · ".join(nom_garage(c["chemin"]).split(" > ")[-1] for c in autres), "gris"))
    if fixe:
        E.append((T(langue, "Fixed setup: only in-car dials are proposed.",
                    "Réglage fixe : seules les molettes du volant sont proposées."), "gris"))
    # ----- pneus
    pneus_lignes(res, P, langue)
    # ----- pilotage
    pilotage_lignes(res, memoire, D, langue)
    # ----- apprendre
    if memoire and apprendre:
        if res.get("carte_nouvelle") and res.get("carte"):
            memoire.fixer_carte(res["carte"])
        memoire.ajouter_relais(rec)
        memoire.sauver()
    return {"onglets": onglets, "conseil": conseil, "relais": res["relais"], "resume": rec}


def pneus_lignes(res, P, langue):
    p = res.get("pneus")
    P.append(("TIRES/AERO (measured in pit stall)", "titre"))
    if not p:
        P.append((T(langue, "No tire data: iRacing only updates tires when you stop in your pit stall.",
                    "Pas de données de pneus : iRacing les met à jour seulement à l'arrêt dans votre stand."), "gris"))
        return
    libs = {"depart": T(langue, "Cold pressure", "Pression froide"), "chaud": T(langue, "Hot pressure", "Pression chaude"),
            "texte_temps": T(langue, "Temps O-M-I", "Temp. E-M-I"), "usure": T(langue, "Tread left", "Gomme restante")}
    for gauche, droite in (("LeftFront", "RightFront"), ("LeftRear", "RightRear")):
        g, d = p.get(gauche) or {}, p.get(droite) or {}
        P.append(("", "normal"))
        tg = T(langue, "Left Front", "Avant gauche") if gauche == "LeftFront" else T(langue, "Left Rear", "Arrière gauche")
        td = T(langue, "Right Front", "Avant droit") if gauche == "LeftFront" else T(langue, "Right Rear", "Arrière droit")
        P.append((f"{'':<17}{tg:<20}{td:<20}", "sous"))
        for cle in ("depart", "chaud", "texte_temps", "usure"):
            a, b = g.get(cle) or "-", d.get(cle) or "-"
            if cle == "texte_temps":
                # iRacing donne les temperatures cote gauche en O-M-I et cote droit en I-M-O : on remet tout en O-M-I
                if d.get("ordre", "IMO") == "IMO" and b != "-":
                    b = ", ".join(reversed([x.strip() for x in b.split(",")]))
            P.append((f"{libs[cle]:<17}{a:<20}{b:<20}", "normal"))
    P.append(("", "normal"))
    ec = res.get("camber_ecarts") or {}
    txt = " · ".join(f"{k.replace('Left', 'L').replace('Right', 'R').replace('Front', 'F').replace('Rear', 'R')} {v:+.0f}°C"
                     for k, v in ec.items())
    P.append((T(langue, "Inside minus outside: ", "Intérieur moins extérieur : ") + txt, "normal"))
    P.append((T(langue, "Usual target: inside 3 to 12 °C hotter than outside (camber).",
                "Cible habituelle : intérieur 3 à 12 °C plus chaud que l'extérieur (carrossage)."), "gris"))


def pilotage_lignes(res, memoire, D, langue):
    L = res.get("longueur_m") or 5000.0
    D.append(("WHERE YOU LOSE TIME (driving – separate from setup)", "titre"))
    pertes = []
    for v in res.get("virages", []):
        pr = v["propres"]
        if len(pr) < 2:
            continue
        best_n = min(pr, key=lambda k: pr[k]["t"])
        best = pr[best_n]
        ecarts = [m["t"] - best["t"] for m in pr.values()]
        n_lents = sum(1 for e in ecarts if e > ECART_PILOTAGE_S)
        moy = st.mean(ecarts)
        pertes.append((moy, n_lents, v, best_n, best))
    if not pertes:
        D.append((T(langue, "Need at least 2 clean laps to compare corners.",
                    "Il faut au moins 2 tours propres pour comparer les virages."), "gris"))
        return
    D.append((T(langue, f"Reference: your best pass of each corner in this run ({res['propres']} clean laps)",
                f"Référence : votre meilleur passage de chaque virage dans ce relais ({res['propres']} tours propres)"), "gris"))
    pertes.sort(key=lambda x: -x[0])
    focus = next((p for p in pertes if p[0] >= ECART_PILOTAGE_S and p[1] >= max(1, len(p[2]["propres"]) / 2)), None)
    if focus:
        moy, n_lents, v, best_n, best = focus
        nom = v["virage"]["nom"]
        D.append(("", "normal"))
        D.append((f"Focus: {nom} ({v['virage']['genre']}, {v['virage']['vmin_ref']:.0f} km/h)   "
                  f"−{moy:.2f} s average ({n_lents} of {len(v['propres'])} laps)", "change"))
        autres = [m for k, m in v["propres"].items() if k != best_n]
        conseils = []
        if best["p_frein"] is not None:
            pf = [m["p_frein"] for m in autres if m["p_frein"] is not None]
            if pf:
                dm = (best["p_frein"] - st.mean(pf)) * L
                if dm >= 5:
                    conseils.append((dm / 5, T(langue, f"Braking {dm:.0f} m earlier than your best", f"Freinage {dm:.0f} m plus tôt que votre meilleur"),
                                     T(langue, "brake later", "freinez plus tard")))
                elif dm <= -5:
                    conseils.append((-dm / 5, T(langue, f"Braking {-dm:.0f} m later than your best (overshoot?)", f"Freinage {-dm:.0f} m plus tard que votre meilleur (trop tard ?)"),
                                     T(langue, "brake a bit earlier, carry speed to the apex", "freinez un peu plus tôt et gardez la vitesse jusqu'à la corde")))
        dfm = (best["frein_max"] - st.mean(m["frein_max"] for m in autres)) * 100
        if dfm >= 8:
            conseils.append((dfm / 8, T(langue, f"Peak brake {best['frein_max'] * 100 - dfm:.0f} % vs {best['frein_max'] * 100:.0f} %",
                                        f"Freinage max {best['frein_max'] * 100 - dfm:.0f} % contre {best['frein_max'] * 100:.0f} %"),
                             T(langue, "brake harder and shorter", "freinez plus fort et plus court")))
        dv = st.mean(m["vmin"] for m in autres) - best["vmin"]
        if dv <= -2:
            conseils.append((-dv / 2, T(langue, f"Apex speed {dv:.0f} km/h", f"Vitesse à la corde {dv:.0f} km/h"),
                             T(langue, "release the brake earlier and carry more speed to the apex",
                               "relâchez le frein plus tôt et gardez plus de vitesse à la corde")))
        g = [m["gaz_s"] for m in autres if m["gaz_s"] is not None]
        if g and best["gaz_s"] is not None and st.mean(g) - best["gaz_s"] >= 0.10:
            dg = st.mean(g) - best["gaz_s"]
            conseils.append((dg / 0.1, T(langue, f"Full throttle {dg:.2f} s later", f"Plein gaz {dg:.2f} s plus tard"),
                             T(langue, "get back to full throttle sooner", "revenez plus tôt à plein gaz")))
        lev = st.mean(m["levees"] for m in autres) - best["levees"]
        if lev >= 0.5:
            conseils.append((lev * 2, T(langue, f"Throttle lifted {lev:.1f} time(s) more on exit", f"Gaz relâché {lev:.1f} fois de plus en sortie"),
                             T(langue, "one smooth throttle application", "une seule remise des gaz, progressive")))
        cb = st.mean(m["cb_sortie"] for m in autres) - best["cb_sortie"]
        if cb >= 0.1:
            conseils.append((cb * 10, T(langue, f"Counter-steer on exit {cb:.1f} s more – rear slides",
                                        f"Contre-braquage en sortie {cb:.1f} s de plus – l'arrière glisse"),
                             T(langue, "straighten the wheel before full throttle", "redressez le volant avant le plein gaz")))
        ab = st.mean(m["abs_s"] for m in autres) - best["abs_s"]
        if ab >= 0.3:
            conseils.append((ab * 3, T(langue, f"ABS active {ab:.1f} s more – braking over the limit",
                                       f"ABS actif {ab:.1f} s de plus – freinage au-delà de la limite"),
                             T(langue, "a little less brake pressure", "un peu moins de pression sur le frein")))
        conseils.sort(key=lambda c: -c[0])
        if conseils:
            D.append(("  " + " · ".join(c[1] for c in conseils[:3]), "normal"))
            D.append(("  " + T(langue, "Try: ", "Essayez : ") + conseils[0][2] + ".", "jaune"))
        else:
            D.append((T(langue, "  The time goes everywhere a little in this corner: same line, smoother inputs.",
                        "  Le temps se perd un peu partout dans ce virage : même trajectoire, gestes plus doux."), "normal"))
    else:
        D.append(("", "normal"))
        D.append((T(langue, "Very consistent: no corner costs more than 0.05 s on average.",
                    "Très régulier : aucun virage ne coûte plus de 0,05 s en moyenne."), "vert"))
    reste = [p for p in pertes if p is not focus and p[0] >= ECART_PILOTAGE_S][:2]
    if reste:
        D.append(("Also: " + " · ".join(f"{p[2]['virage']['nom']} −{p[0]:.2f} s" for p in reste), "gris"))
    # meilleur theorique (somme des meilleurs virages)
    best_total = sum(min(m["t"] for m in v["propres"].values()) for v in res.get("virages", []) if v["propres"])
    if res.get("meilleur") and best_total:
        D.append((T(langue, f"Theoretical best (best corners combined): {fmt_temps(best_total)}  "
                            f"(−{res['meilleur'] - best_total:.2f} s vs your best lap)",
                    f"Meilleur théorique (meilleurs virages ensemble) : {fmt_temps(best_total)}  "
                    f"(−{res['meilleur'] - best_total:.2f} s sur votre meilleur tour)"), "normal"))
    # ce que l'ingenieur a appris de vous ici
    if memoire:
        hist = [r for r in memoire.relais() if r.get("virages_moy") and r.get("virages_meilleurs")]
        if len(hist) >= 2:
            cumul = {}
            for r in hist[-8:]:
                for nom, moy in r["virages_moy"].items():
                    best = r["virages_meilleurs"].get(nom)
                    if best is not None:
                        cumul.setdefault(nom, []).append(moy - best)
            if cumul:
                nom, vals = max(cumul.items(), key=lambda kv: st.mean(kv[1]))
                D.append(("", "normal"))
                D.append((T(langue, f"Learned about you here ({len(hist[-8:])} runs): your usual weak spot is {nom} "
                                    f"(−{st.mean(vals):.2f} s per lap on average).",
                            f"Appris sur vous ici ({len(hist[-8:])} relais) : votre point faible habituel est {nom} "
                            f"(−{st.mean(vals):.2f} s par tour en moyenne)."), "cyan"))
        recs = memoire.records()
        if recs and res.get("virages"):
            gains = []
            for v in res["virages"]:
                nom = v["virage"]["nom"]
                if v["propres"] and nom in recs:
                    b = min(m["t"] for m in v["propres"].values())
                    gains.append((b - recs[nom]["t"], nom))
            gains = [g for g in gains if g[0] > ECART_PILOTAGE_S]
            if gains:
                gains.sort(reverse=True)
                D.append((T(langue, "Slower than your best ever: ", "Plus lent que votre record : ")
                          + " · ".join(f"{n} +{g:.2f} s" for g, n in gains[:3]), "gris"))


def texte_rapport(rap):
    lignes = []
    for nom in ("ENGINEER", "TIRES", "DRIVING"):
        lignes.append("")
        lignes.append(f"===== {nom} =====")
        for t, style in rap["onglets"][nom]:
            lignes.append(("  >>> " + t) if style == "change" else t)
    return "\n".join(lignes).strip() + "\n"
