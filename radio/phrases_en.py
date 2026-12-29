# -*- coding: utf-8 -*-
"""
PapaBinZ Radio - les phrases anglaises enregistrees (dossier sons).

Chaque situation a une version normale et, parfois, une version crue : les deux
passent en alternance, sauf si le bouton CRU est eteint (normale seulement).
Le nom du fichier est sons/<cle>.wav ou sons/<cle>_cru.wav.
"""
import os
import random
import re
import tempfile
import wave

DOSSIER_SONS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sons")

PHRASES = {
    "course": ("Get ready, Pilote. Keep your nose clean.", "Here we go, Pilote. Don't fuck this up."),
    "seance": ("Okay, Pilote. Stay calm, focus.", "Let's get this right, Pilote. No fuck-ups."),
    # 0.8.3 : avant l'alerte de Fuel
    "ess_proch": ("Fuel's getting low. Box next lap.", "Fuel's getting fucking low. Box next lap."),
    "ess_ce": ("Box this lap for fuel. Don't miss the entry.", "Box this lap for fuel. Don't fucking miss it."),
    "critique": ("Box this lap. We're running on fumes, mate.", "Box this lap. Fuel's fucking critical."),
    "ouvert": ("Pit is open. One stop gets us to the end.", "Pit is open. One stop gets us to the fucking end."),
    "tot": ("Pit is closed. Too early to finish on one stop.", "Pit is closed. Too fucking early to finish on one stop."),
    "ferme": ("Pit is closed by race control. Stay out.", None),
    "litres": ("We're putting fuel in.", None),
    "non_coche": ("Heads up, we're not putting fuel in.", "Shit, Pilote, we're not putting fuel in."),
    "libre": ("Pit exit's clear in your class.", None),
    "trafic": ("Expect traffic on exit.", "Expect fucking traffic on exit."),
    "choc_autre": ("We took another hit.", "Shit, another hit."),
    "pluie": ("We're starting to see some rain.", "It's starting to piss down out here."),
    "aspiration": ("Good tow, stay close.", "Good tow. Stick with the bastard."),
    "essai": ("Mike here, Pilote. Radio check.", None),
    "voix": ("This is my voice.", None),
    # 0.4 : le limiteur, les comptes a rebours et le depart
    "lim_oubli": ("Don't forget the pit limiter.", "Don't forget the fucking pit limiter."),
    "lim_vite": ("Pit limiter, now!", "Limiter, for fuck's sake!"),
    "lim_mis": ("Pit limiter on.", "Pit limiter on. About bloody time."),
    "lim_reste": ("Limiter off.", "Limiter off, for fuck's sake!"),
    "n10": ("Ten seconds.", None), "n5": ("Five.", None), "n4": ("Four.", None), "n3": ("Three.", None),
    "n2": ("Two.", None), "n1": ("One.", None), "boite": ("Box!", None),
    "partez": ("Go, go, go!", "Go, go, fucking go!"),
    # 0.4 : le spotter, jamais cru
    "sp_g": ("Car left.", None), "sp_d": ("Car right.", None), "sp_la": ("Still there.", None),
    "sp_libre_g": ("Clear left.", None), "sp_libre_d": ("Clear right.", None),
    "sp_trois": ("Three wide, you're in the middle.", None),
    "sp_2g": ("Two cars left.", None), "sp_2d": ("Two cars right.", None),
    "sp_libre": ("Clear all round.", None),
}
for _k, _n in ((2, "two"), (3, "three"), (4, "four"), (5, "five")):
    PHRASES[f"essence_{_k}"] = (f"You've got about {_n} laps of fuel left.", f"Shit, only about {_n} laps of fuel left.")
for _k, _n in (("avg", "Front left"), ("avd", "Front right"), ("arg", "Rear left"), ("ard", "Rear right"),
               ("av", "Front end"), ("ar", "Rear end"), ("g", "Left side"), ("d", "Right side")):
    PHRASES[f"choc_{_k}"] = (f"{_n} took a hit.", f"Shit, {_n.lower()} took a hit.")


def joindre(chemins):
    """Colle des phrases enregistrees en un seul son, garde dans le dossier temporaire."""
    d = os.path.join(tempfile.gettempdir(), "papabinz_radio",
                     "ecarts_" + os.path.basename(os.path.dirname(chemins[0])))
    p = os.path.join(d, "+".join(os.path.basename(c)[:-4] for c in chemins) + ".wav")
    if os.path.exists(p) and os.path.getmtime(p) >= max(os.path.getmtime(c) for c in chemins):
        return p
    os.makedirs(d, exist_ok=True)
    with wave.open(p + ".tmp", "wb") as w:
        for c in chemins:
            with wave.open(c) as r:
                if c == chemins[0]:
                    w.setparams(r.getparams())
                w.writeframes(r.readframes(r.getnframes()))
    os.replace(p + ".tmp", p)
    return p


LITRES_MAX = 120
_U = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
      "sixteen seventeen eighteen nineteen").split()
_D = "- - twenty thirty forty fifty sixty seventy eighty ninety".split()


def en_lettres(n):
    if n < 20:
        return _U[n]
    if n < 100:
        return _D[n // 10] + ("-" + _U[n % 10] if n % 10 else "")
    return "one hundred" + (" and " + en_lettres(n - 100) if n > 100 else "")


for _n in range(1, LITRES_MAX + 1):
    PHRASES[f"litres_{_n}"] = (f"We're putting {en_lettres(_n)} litre{'s' if _n > 1 else ''} in.", None)

# 0.5 : drapeaux, penalites, incidents, fin de course, ecarts, adversaires et rythme
PHRASES['dr_vert'] = ('Green, green, green!', 'Green, green, green! Go get the bastards.')
PHRASES['dr_bleu'] = ('Blue flag. Faster car behind.', None)
PHRASES['dr_jaune'] = ('Yellow flag. Be careful.', "Yellow flag. Some idiot's in trouble.")
PHRASES['dr_neutre'] = ('Full course yellow. Slow down, hold your position.', None)
PHRASES['dr_relance'] = ('One to green. Get ready.', None)
PHRASES['dr_rouge'] = ('Red flag. Slow down.', None)
PHRASES['dr_debris'] = ('Debris on track. Watch out.', None)
PHRASES['dr_blanc'] = ('White flag. Last lap.', 'White flag. Last fucking lap.')
PHRASES['dr_damier'] = ("That's the checkered flag. Good job, Pilote.", 'Checkered flag. Fucking good job, Pilote.')
PHRASES['pen_noir'] = ('Black flag, Pilote. We have a penalty. Pit within three laps. Read the message: drive-through, stop and go, or hold time.', 'Shit, black flag, Pilote. We have a penalty. Pit within three laps. Read the message: drive-through, stop and go, or hold time.')
PHRASES['pen_rappel'] = ("Black flag's still out. Box this lap.", "Black flag's still out. Get in the fucking pits.")
PHRASES['pen_puits'] = ("For a drive-through, don't stop. For a stop and go, or a hold, stay in the box until it clears. No service.", None)
PHRASES['pen_fini'] = ('Penalty cleared. Head down, Pilote.', 'Penalty cleared. No more of that shit, Pilote.')
PHRASES['pen_lever'] = ("Slow down penalty. Lift when it's safe, until it clears.", "Slow down penalty, for fuck's sake. Lift when it's safe, until it clears.")
PHRASES['pen_leve'] = ('Slow down cleared. Push.', None)
PHRASES['pen_rep'] = ('Meatball flag, Pilote. Box for repairs within three laps.', 'Shit, meatball flag, Pilote. Box for repairs within three laps.')
PHRASES['pen_dq'] = ("We've been disqualified, Pilote. Pull off the racing line.", "We're fucking disqualified, Pilote. Pull off the racing line.")
PHRASES['acc_piste'] = ('Car off track ahead.', None)
PHRASES['acc_arret'] = ('Accident ahead! Be careful.', "Accident ahead! Some idiot's parked it.")
PHRASES['acc_lent'] = ('Slow car ahead.', None)
PHRASES['tr_4'] = ('Four laps to go.', None)
PHRASES['tr_3'] = ('Three laps to go.', None)
PHRASES['tr_2'] = ('Two laps to go. The next one is the last.', None)
PHRASES['ta_4'] = ('About four laps to go.', None)
PHRASES['ta_3'] = ('About three laps to go.', None)
PHRASES['ta_2'] = ('About two laps to go.', None)
PHRASES['tr_1'] = ('This is the last lap. Make it count.', 'This is the last lap. Give it fucking everything.')
PHRASES['tq_5'] = ('Five minutes left.', None)
PHRASES['tq_2'] = ('Two minutes left.', None)
PHRASES['tq_1'] = ('One minute left.', None)
PHRASES['ec_av'] = ('Gap ahead,', None)
PHRASES['ec_ar'] = ('Gap behind,', None)
PHRASES['ec_av_r'] = ("We're catching him. Gap ahead,", "We're catching the bastard. Gap ahead,")
PHRASES['ec_ar_r'] = ("He's catching us. Gap behind,", "The bastard's catching us. Gap behind,")
PHRASES['ri_av'] = ('The car ahead is pitting.', None)
PHRASES['ri_ar'] = ('The car behind is pitting.', None)
PHRASES['ri_s_av'] = ("He's out of the pits, ahead of us.", None)
PHRASES['ri_s_ar'] = ("He's out of the pits, behind us.", None)
PHRASES['ry_best'] = ("That's your best lap, Pilote. Brilliant.", "That's your best lap, Pilote. Fucking brilliant.")
PHRASES['ry_bon1'] = ('Good pace, Pilote. Keep it up.', 'Bloody good pace, Pilote. Keep it up.')
PHRASES['ry_bon2'] = ('Nice and consistent. Keep going.', 'Consistent as hell. Keep going.')
PHRASES['ry_lent1'] = ("Come on, Pilote. We're losing time.", "Come on, Pilote. My grandmother's faster, for fuck's sake.")
PHRASES['ry_lent2'] = ('That lap was too slow. Focus.', 'That lap was shit, Pilote. Wake up.')


def _secondes(d):
    if d == 10:
        return "one second."
    return (en_lettres(d // 10) if d % 10 == 0 else f"{en_lettres(d // 10)} point {_U[d % 10]}") + " seconds."


for _d in list(range(1, 51)) + list(range(60, 301, 10)):      # dixiemes jusqu'a 5 s, puis secondes entieres
    PHRASES[f"s_{_d}"] = (_secondes(_d), None)

# 0.6 : position, sortie des puits, temperatures, formation, sorties de piste, temps, classes, perles et rales
PHRASES['po_gagne'] = ('Nice pass, Pilote.', 'Fucking nice pass, Pilote.')
PHRASES['po_perd'] = ('We lost a place.', 'Shit, we lost a place.')
PHRASES['ps_sortie'] = ("If we box, we'll come out around", None)
PHRASES['ps_entree'] = ('We should come out around', None)
PHRASES['po_ici'] = ("We're now", None)
PHRASES['te_dernier'] = ('Last lap,', None)
PHRASES['tmp_ph'] = ("Track temperature's up,", None)
PHRASES['tmp_pb'] = ("Track temperature's down,", None)
PHRASES['tmp_ah'] = ("Air temperature's up,", None)
PHRASES['tmp_ab'] = ("Air temperature's down,", None)
PHRASES['fo_debut'] = ('Formation lap. Hold position and warm the tyres.', None)
PHRASES['fo_fin'] = ('Get ready, Pilote. Green flag soon.', None)
PHRASES['hp_lim'] = ('Track limits. Keep it on the road.', 'Track limits. Keep it on the fucking road.')
PHRASES['hp_off'] = ("We're off track. Rejoin safely.", "Fuck, we're off. Rejoin safely.")
PHRASES['cl_rap'] = ('Faster class coming up behind.', None)
PHRASES['cl_lent'] = ('Slower class traffic ahead.', None)
PHRASES['sa_1'] = ('Smooth is fast, Pilote. Easy on the wheel.', None)
PHRASES['sa_2'] = ('Slow in, fast out. Every time.', None)
PHRASES['sa_3'] = ('Look ahead, not at the bumper in front.', "Look ahead, not at that guy's arse.")
PHRASES['sa_4'] = ('A clean lap beats a heroic one.', 'A clean lap beats a heroic fuck-up.')
PHRASES['sa_5'] = ('Brake in a straight line. The tyres will thank you.', None)
PHRASES['sa_6'] = ('Patience. The pass will come to you.', 'Patience. The bastard will make a mistake.')
PHRASES['sa_7'] = ('To finish first, first you have to finish.', 'To finish first, first you have to fucking finish.')
PHRASES['sa_8'] = ('Breathe, Pilote. Relax your hands.', None)
PHRASES['sa_9'] = ('Save the tyres now, use them at the end.', None)
PHRASES['sa_10'] = ('Leave a little margin. No need for miracles.', None)
PHRASES['ra_1'] = ("Come on, Pilote. We're giving it all away.", "For fuck's sake, Pilote. We're giving it all away.")
PHRASES['ra_2'] = ("That's enough mistakes. Reset and focus.", "That's enough fuck-ups. Reset and focus.")
PHRASES['ra_3'] = ("I've seen shopping carts with better lines.", "I've seen shopping carts with better fucking lines.")
PHRASES['ra_4'] = ("What's going on out there? Settle down.", 'What the hell is going on out there? Settle down.')
PHRASES['ra_5'] = ("Wake up, Pilote. We're in a race here.", "Wake the fuck up, Pilote. We're in a race here.")
for _n in range(1, 41):
    PHRASES[f"pos_{_n}"] = (f"P {en_lettres(_n)}.", None)
for _n in range(1, 61):
    PHRASES[f"deg_{_n}"] = (f"{en_lettres(_n)} degree{'s' if _n > 1 else ''}.", None)
for _m, _mot in ((0, ""), (1, "one "), (2, "two ")):
    for _n in range(0 if _m else 20, 60):
        _t = en_lettres(_n) if _n > 9 else "oh " + _U[_n] if _n else "minute" + "s" * (_m > 1)
        PHRASES[f"lt_{_m}_{_n}"] = (_mot + _t, None)
for _n in range(10):
    PHRASES[f"dx_{_n}"] = (f"point {_U[_n]}.", None)


# --- 0.8 : coach (pratique) et reglages au volant (pratique et course). Jamais de version crue, jamais le nom.
for _k, _t in {
        "co_pv": "Next corner.", "co_tard": "Brake a little later.", "co_tot": "Brake a little earlier.",
        "co_fort": "Brake harder, not as long.", "co_vite": "Get off the brake sooner.", "co_gaz": "Get on the throttle sooner.",
        "co_levee": "One clean throttle, no lift.", "co_glisse": "The rear is sliding. Easy on the throttle.",
        "co_abs": "Too much ABS. Less brake.", "co_pret": "I've seen your laps. I'll start coaching you.",
        "co_mieux": "That's better. Keep doing that.", "co_top": "Your best through there. That's it.",
        "co_reg": "Very consistent. Nothing to fix.", "rg_ent": "The rear is loose on the brakes. Set brake bias to",
        "rg_sous": "The front isn't turning. Set brake bias to", "rg_tc": "The rear is loose on exit. Set TC to",
        "rg_ok": "That's better. Keep that setting.", "rg_non": "That didn't help. Go back to"}.items():
    PHRASES[_k] = (_t, None)
for _n in range(1, 10):
    PHRASES[f"co_p{_n}"] = (f"You're losing {'a tenth' if _n == 1 else _U[_n] + ' tenths'}.", None)
for _n in range(48, 61):
    PHRASES[f"bb_{_n}"] = (str(_n), None)
for _n in range(10):
    PHRASES[f"vg_{_n}"] = (f".{_n}.", None)
for _n in range(2, 8):
    PHRASES[f"ts_{_n}"] = (f"{_n}.", None)


# --- 0.8.5 : vos X (points d'incident) et ce qu'il en reste. Jamais de version crue, jamais le nom.
for _n, _t in ((1, "One X."), (2, "Two X."), (3, "Three X."), (4, "Four X.")):
    PHRASES[f"x_{_n}"] = (_t, None)
for _n in range(1, 41):
    PHRASES[f"xr_{_n}"] = (f"{en_lettres(_n)} left.".capitalize(), None)
    PHRASES[f"xt_{_n}"] = (f"Total {en_lettres(_n)}.", None)
for _n in range(1, 4):
    PHRASES[f"xa_{_n}"] = (f"Careful, {en_lettres(_n)} X left.", None)
PHRASES["x_pen"] = ("Before the penalty.", None)


# 0.7 : « Pilote » au plus une fois par tour. Seules ces situations disent le nom ; elles ont aussi
# une version enregistree sans le nom (<cle>_sp.wav), jouee si le nom a deja ete dit pendant ce tour.
NOMMES = ("essai", "course", "seance", "dr_damier", "ry_best", "ra_5", "sa_8")


def sans_nom(t):
    return re.sub(r", Pilote(?=[,.!])", "", t)


for _k, _v in PHRASES.items():
    if _k not in NOMMES:
        PHRASES[_k] = tuple(_t and sans_nom(_t) for _t in _v)


def famille(cle):
    """Les chocs (et les tours d'essence) partagent une seule alternance."""
    return cle.split("_")[0] if cle.startswith(("choc_", "essence_")) else cle


def version(cle, cru, langue="en", force="moyen", nom=True):
    """(texte, chemin du son) d'une phrase simple ; cru : version crue, si elle existe."""
    if langue == "en":
        t, d, fin = PHRASES[cle][1 if cru else 0], DOSSIER_SONS, "_cru" if cru else ""
    else:
        from phrases_fr import FR, FORCES
        force = force if force in FORCES else "moyen"
        t, d, fin = FR[cle][1 + FORCES.index(force) if cru else 0], DOSSIER_SONS + "_fr", "_" + force if cru else ""
    # version publique : aucun prenom enregistre, donc toujours la phrase sans le nom
    if sans_nom(t) != t and (not nom or not os.path.exists(os.path.join(d, cle + fin + ".wav"))):
        t, fin = sans_nom(t), fin + "_sp"
    return t, os.path.join(d, cle + fin + ".wav")


def a_version_crue(cle, langue="en"):
    if langue == "en":
        return bool(PHRASES[cle][1])
    from phrases_fr import FR
    return len(FR[cle]) > 1


class Alternance:
    """Normale, crue, normale... La toute premiere est tiree au hasard."""

    def __init__(self):
        self.crue = {}

    def choisir(self, cle, crus, langue="en", force="moyen", nom=True):
        """(texte, chemin du son) ou (None, None) si la phrase n'est pas enregistree."""
        if cle and cle.startswith("litres_") and cle not in PHRASES:
            cle = "litres"                         # plus de 120 litres : phrase sans quantite
        if cle and "+" in cle:                     # « Gap ahead, » + « three point two seconds. »
            paires = [self.choisir(c, crus, langue, force, nom) for c in cle.split("+")]
            if any(c is None for _t, c in paires):
                return None, None
            txt = ""
            for t, _c in paires:
                txt += (" " if txt and t[0] not in ",." else "") + (t[0].upper() + t[1:] if txt.endswith(".") else t)
            return txt, joindre([c for _t, c in paires])
        if cle not in PHRASES:
            return None, None
        f = famille(cle)
        en_cru = False
        if crus and a_version_crue(cle, langue):
            en_cru = self.crue.get(f, random.random() < 0.5)
            self.crue[f] = not en_cru
        return version(cle, en_cru, langue, force, nom)
