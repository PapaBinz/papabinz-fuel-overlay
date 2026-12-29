# -*- coding: utf-8 -*-
"""
PapaBinZ Radio - les phrases francaises de Mike.

FR[cle] = (normale,) ou (normale, doux, moyen, fort). Le bouton CRU allume les sacres ;
« Force des sacres » choisit le niveau. Le spotter et les comptes a rebours n'ont jamais de sacre.
"""
from phrases_en import LITRES_MAX, NOMMES, sans_nom

NIVEAUX = (("doux", "Doux"), ("moyen", "Moyen"), ("fort", "Fort"))
FORCES = [k for k, _n in NIVEAUX]

FR = {
    # --- avec sacres : normale, doux, moyen, fort
    "course": ("Prépare-toi, Pilote. Reste propre.", "On y va, Pilote. Pas de maudites niaiseries.",
               "On y va, Pilote. Pas de niaiseries, ciboire.", "On y va, Pilote. Pas de niaiseries, câlice."),
    "ess_proch": ("L'essence baisse. Rentre à la fin du prochain tour.", "Maudit, l'essence baisse. Rentre à la fin du prochain tour.",
                  "Merde, l'essence baisse. Rentre à la fin du prochain tour.", "Câlice, l'essence baisse. Rentre à la fin du prochain tour."),
    "ess_ce": ("Rentre ce tour-ci pour l'essence. Manque pas l'entrée.", "Rentre ce tour-ci pour l'essence. Manque pas l'entrée, torrieu.",
               "Rentre ce tour-ci pour l'essence. Manque pas l'entrée, ciboire.", "Rentre ce tour-ci pour l'essence. Manque pas l'entrée, tabarnak."),
    "critique": ("Rentre ce tour-ci. On n'a presque plus d'essence.", "Rentre ce tour-ci. Y reste plus d'essence, torrieu.",
                 "Rentre ce tour-ci. Fuck, on n'a plus d'essence.", "Rentre ce tour-ci. On n'a plus d'essence, tabarnak."),
    "non_coche": ("Attention, l'essence n'est pas cochée.", "Maudit, Pilote, l'essence n'est pas cochée.",
                  "Merde, Pilote, l'essence n'est pas cochée.", "Câlice, Pilote, l'essence n'est pas cochée."),
    "trafic": ("Attention, trafic à la sortie.", "Maudit trafic à la sortie.", "Fuck, du trafic à la sortie.",
               "Du trafic à la sortie, câlice."),
    "pluie": ("La pluie commence.", "Bon, la maudite pluie qui commence.", "Merde, la pluie commence.",
              "La pluie commence, tabarnak."),
    "lim_oubli": ("N'oublie pas le limiteur.", "Oublie pas le maudit limiteur.", "Oublie pas le limiteur, ciboire.",
                  "Oublie pas le limiteur, câlice."),
    "lim_vite": ("Limiteur, maintenant !", "Limiteur, torrieu !", "Limiteur, fuck !", "Limiteur, tabarnak !"),
    "dr_vert": ("Vert, vert, vert !", "Vert, vert, vert ! Envoye, bout de viarge !", "Vert, vert, vert ! Go, fuck, go !",
                "Vert, vert, vert ! Envoye, tabarnak !"),
    "dr_blanc": ("Drapeau blanc. C'est le dernier tour.", "Drapeau blanc. Dernier tour, donne tout, torrieu.",
                 "Drapeau blanc. Dernier tour, donne tout, ciboire.", "Drapeau blanc. Dernier tour, donne tout, tabarnak."),
    "dr_damier": ("Drapeau à damier. Beau travail, Pilote.", "Drapeau à damier. Maudit beau travail, Pilote.",
                  "Drapeau à damier. Fuck, beau travail, Pilote.", "Drapeau à damier. Beau travail, Pilote, tabarnak."),
    "pen_noir": ("Drapeau noir, Pilote. On a une pénalité. Rentre d'ici trois tours. Lis le message : passage par les puits, "
                 "stop and go, ou temps d'attente.",
                 "Maudit, drapeau noir, Pilote. On a une pénalité. Rentre d'ici trois tours. Lis le message : passage par les "
                 "puits, stop and go, ou temps d'attente.",
                 "Fuck, drapeau noir, Pilote. On a une pénalité. Rentre d'ici trois tours. Lis le message : passage par les "
                 "puits, stop and go, ou temps d'attente.",
                 "Tabarnak, drapeau noir, Pilote. On a une pénalité. Rentre d'ici trois tours. Lis le message : passage par "
                 "les puits, stop and go, ou temps d'attente."),
    "pen_rappel": ("Le drapeau noir est encore sorti. Rentre ce tour-ci.", "Le maudit drapeau noir est encore sorti. Rentre ce tour-ci.",
                   "Le drapeau noir est encore sorti. Rentre, ciboire.", "Le drapeau noir est encore sorti. Rentre aux puits, câlice."),
    "pen_lever": ("Pénalité, ralentis. Lève quand c'est sûr, jusqu'à ce que ça s'efface.",
                  "Maudit, une pénalité. Lève quand c'est sûr, jusqu'à ce que ça s'efface.",
                  "Merde, une pénalité. Lève quand c'est sûr, jusqu'à ce que ça s'efface.",
                  "Câlice, une pénalité. Lève quand c'est sûr, jusqu'à ce que ça s'efface."),
    "pen_fini": ("Pénalité effacée. On repart, Pilote.", "Pénalité effacée. Plus de maudites niaiseries, Pilote.",
                 "Pénalité effacée. Fini la merde, Pilote.", "Pénalité effacée. Plus jamais ça, tabarnak."),
    "pen_rep": ("Drapeau à rond orange, Pilote. Réparations aux puits d'ici trois tours.",
                "Torrieu, drapeau à rond orange, Pilote. Réparations aux puits d'ici trois tours.",
                "Merde, drapeau à rond orange, Pilote. Réparations aux puits d'ici trois tours.",
                "Tabarnak, drapeau à rond orange, Pilote. Réparations aux puits d'ici trois tours."),
    "ry_best": ("C'est ton meilleur tour, Pilote. Superbe.", "Ton meilleur tour, Pilote. Maudit que c'est beau.",
                "Ton meilleur tour, Pilote. Fuck, c'est beau.", "Ton meilleur tour, Pilote. C'est beau en tabarnak."),
    "ry_lent1": ("Allez, Pilote. On perd du temps.", "Envoye, Pilote. On perd du temps, bout de viarge.",
                 "Envoye, Pilote. On perd du temps, ciboire.", "Envoye, Pilote. Ma grand-mère roule plus vite, câlice."),
    "ry_lent2": ("Ce tour était trop lent. Concentre-toi.", "Maudit tour lent, ça. Concentre-toi.",
                 "C'était un tour de merde, Pilote. Réveille-toi.", "C'était quoi ce tour-là, ostie ? Réveille-toi."),
    "po_gagne": ("Beau dépassement, Pilote.", "Maudit beau dépassement, Pilote.", "Fuck, beau dépassement, Pilote.",
                 "Beau dépassement en tabarnak, Pilote."),
    "po_perd": ("On a perdu une place.", "Maudit, on a perdu une place.", "Fuck, on a perdu une place.", "Câlice, on a perdu une place."),
    "hp_lim": ("Limites de piste. Reste sur la piste.", "Limites de piste. Reste sur la maudite piste.",
               "Limites de piste. Reste sur la piste, ciboire.", "Limites de piste. Reste sur la piste, câlice."),
    "hp_off": ("On est hors piste. Reviens prudemment.", "Torrieu, on est dehors. Reviens prudemment.",
               "Fuck, on est dehors. Reviens prudemment.", "Tabarnak, on est dehors. Reviens prudemment."),
    "ra_1": ("Voyons, Pilote. On est en train de tout donner.", "Bout de viarge, Pilote. On est en train de tout donner.",
             "Ciboire, Pilote. On est en train de tout donner.", "Ostie, Pilote. On est en train de tout donner."),
    "ra_2": ("Assez d'erreurs. On respire et on se concentre.", "Assez de maudites erreurs. On se concentre.",
             "Assez de merde. On respire et on se concentre.", "Assez d'erreurs, câlice. On se concentre."),
    "ra_3": ("J'ai vu des paniers d'épicerie prendre de meilleures lignes.",
             "J'ai vu des maudits paniers d'épicerie prendre de meilleures lignes.",
             "Fuck, j'ai vu des paniers d'épicerie prendre de meilleures lignes.",
             "J'ai vu des paniers d'épicerie prendre de meilleures lignes, ostie."),
    "ra_5": ("Réveille-toi, Pilote. On est en course.", "Réveille-toi, Pilote. On est en course, torrieu.",
             "Réveille-toi, Pilote. On est en course, fuck.", "Envoye, Pilote, réveille-toi. On est en course, câlice."),
    # --- toujours polies
    "seance": ("Okay, Pilote. Reste calme et concentré.",),
    "ouvert": ("Les puits sont ouverts. Un seul arrêt nous mène jusqu'à la fin.",),
    "tot": ("Les puits sont fermés. Trop tôt pour finir avec un seul arrêt.",),
    "ferme": ("Puits fermés par la direction de course. Reste en piste.",),
    "litres": ("On met de l'essence.",), "libre": ("Sortie des puits libre dans ta classe.",),
    "choc_autre": ("On a pris un autre coup.",), "aspiration": ("Bonne aspiration, reste proche.",),
    "essai": ("Ici Mike, Pilote. Essai radio.",), "voix": ("Voilà ma voix.",),
    "lim_mis": ("Limiteur en marche.",), "lim_reste": ("Enlève le limiteur.",),
    "n10": ("Dix secondes.",), "n5": ("Cinq.",), "n4": ("Quatre.",), "n3": ("Trois.",), "n2": ("Deux.",), "n1": ("Un.",),
    "boite": ("Boîte !",), "partez": ("Go, go, go !",),
    "sp_g": ("Voiture à gauche.",), "sp_d": ("Voiture à droite.",), "sp_la": ("Toujours là.",),
    "sp_libre_g": ("Libre à gauche.",), "sp_libre_d": ("Libre à droite.",), "sp_libre": ("Libre partout.",),
    "sp_trois": ("Trois de front, tu es au milieu.",), "sp_2g": ("Deux voitures à gauche.",), "sp_2d": ("Deux voitures à droite.",),
    "dr_bleu": ("Drapeau bleu. Voiture plus rapide derrière.",), "dr_jaune": ("Drapeau jaune. Attention.",),
    "dr_neutre": ("Neutralisation. Ralentis et garde ta position.",), "dr_relance": ("Départ au prochain tour. Prépare-toi.",),
    "dr_rouge": ("Drapeau rouge. Ralentis.",), "dr_debris": ("Débris en piste. Attention.",),
    "pen_puits": ("Passage par les puits : ne t'arrête pas. Stop and go ou temps d'attente : reste dans la boîte jusqu'à ce que "
                  "ça s'efface. Aucun service.",),
    "pen_leve": ("C'est effacé. Pousse.",), "pen_dq": ("On est disqualifiés, Pilote. Dégage la trajectoire.",),
    "acc_piste": ("Voiture hors piste devant.",), "acc_arret": ("Accident devant ! Attention.",), "acc_lent": ("Voiture lente devant.",),
    "tr_4": ("Encore quatre tours.",), "tr_3": ("Encore trois tours.",), "tr_2": ("Encore deux tours. Le prochain est le dernier.",),
    "ta_4": ("Encore environ quatre tours.",), "ta_3": ("Encore environ trois tours.",), "ta_2": ("Encore environ deux tours.",),
    "tr_1": ("C'est le dernier tour. Fais-le compter.",),
    "tq_5": ("Il reste cinq minutes.",), "tq_2": ("Il reste deux minutes.",), "tq_1": ("Il reste une minute.",),
    "ec_av": ("Écart devant,",), "ec_ar": ("Écart derrière,",),
    "ec_av_r": ("On le rattrape. Écart devant,",), "ec_ar_r": ("Il nous rattrape. Écart derrière,",),
    "ri_av": ("La voiture devant entre aux puits.",), "ri_ar": ("La voiture derrière entre aux puits.",),
    "ri_s_av": ("Il sort des puits, devant nous.",), "ri_s_ar": ("Il sort des puits, derrière nous.",),
    "ry_bon1": ("Bon rythme, Pilote. Continue.",), "ry_bon2": ("C'est régulier. Continue comme ça.",),
    "ps_sortie": ("Si on arrête, on sort environ",), "ps_entree": ("On devrait sortir environ",), "po_ici": ("On est maintenant",),
    "te_dernier": ("Ton tour,",),
    "tmp_ph": ("La piste se réchauffe,",), "tmp_pb": ("La piste se refroidit,",),
    "tmp_ah": ("L'air se réchauffe,",), "tmp_ab": ("L'air se refroidit,",),
    "fo_debut": ("Tour de formation. Garde ta position et chauffe les pneus.",), "fo_fin": ("Prépare-toi, Pilote. Drapeau vert bientôt.",),
    "cl_rap": ("Classe plus rapide derrière.",), "cl_lent": ("Classe plus lente devant.",),
    "sa_1": ("Doux, c'est vite, Pilote. Mollo sur le volant.",), "sa_2": ("Entre lentement, sors vite. À chaque virage.",),
    "sa_3": ("Regarde loin, pas le pare-chocs devant toi.",), "sa_4": ("Un tour propre vaut mieux qu'un tour héroïque.",),
    "sa_5": ("Freine en ligne droite. Les pneus vont te remercier.",), "sa_6": ("Patience. L'occasion de dépasser va venir.",),
    "sa_7": ("Pour finir premier, il faut d'abord finir.",), "sa_8": ("Respire, Pilote. Relâche tes mains.",),
    "sa_9": ("Ménage tes pneus maintenant, sers-t'en à la fin.",), "sa_10": ("Garde une petite marge. Pas besoin de miracle.",),
    "ra_4": ("Qu'est-ce qui se passe ? On se calme.",),
}
for _n, _t in ((2, "deux"), (3, "trois"), (4, "quatre"), (5, "cinq")):
    FR[f"essence_{_n}"] = (f"Essence pour environ {_t} tours.",)
for _k, _t in (("avg", "à l'avant gauche"), ("avd", "à l'avant droit"), ("arg", "à l'arrière gauche"), ("ard", "à l'arrière droit"),
               ("av", "à l'avant"), ("ar", "à l'arrière"), ("g", "à gauche"), ("d", "à droite")):
    FR[f"choc_{_k}"] = (f"On a pris un coup {_t}.",)

_U = ("zéro un deux trois quatre cinq six sept huit neuf dix onze douze treize quatorze quinze seize dix-sept "
      "dix-huit dix-neuf").split()
_D = "- - vingt trente quarante cinquante soixante".split()


def en_lettres(n, f=False):
    """Nombre en francais ; f : feminin (une minute vingt et une)."""
    if n >= 100:
        return "cent" + (" " + en_lettres(n - 100, f) if n > 100 else "")
    if n >= 80:
        return "quatre-vingts" if n == 80 else "quatre-vingt-" + en_lettres(n - 80, f)
    if n >= 70:
        return "soixante et onze" if n == 71 else "soixante-" + _U[n - 60]
    if n < 20:
        return "une" if n == 1 and f else _U[n]
    d, u = divmod(n, 10)
    return _D[d] + ("" if not u else (" et une" if f else " et un") if u == 1 else "-" + _U[u])


for _n in range(1, LITRES_MAX + 1):
    FR[f"litres_{_n}"] = (f"On met {en_lettres(_n)} litre{'s' if _n > 1 else ''}.",)
for _d in list(range(1, 51)) + list(range(60, 301, 10)):
    _t = en_lettres(_d // 10, _d % 10 == 0) + (f" virgule {_U[_d % 10]}" if _d % 10 else "")
    FR[f"s_{_d}"] = (f"{_t} seconde{'s' if _d >= 20 else ''}.",)
for _n in range(1, 41):
    FR[f"pos_{_n}"] = (f"P {en_lettres(_n)}.",)
for _n in range(1, 61):
    FR[f"deg_{_n}"] = (f"{en_lettres(_n)} degré{'s' if _n > 1 else ''}.",)
for _m, _mot in ((0, ""), (1, "une minute"), (2, "deux minutes")):
    for _n in range(0 if _m else 20, 60):
        FR[f"lt_{_m}_{_n}"] = (" ".join(x for x in (_mot, en_lettres(_n, True) if _n else "", "" if _m else "secondes") if x),)
for _n in range(10):
    FR[f"dx_{_n}"] = ("pile." if _n == 0 else "et un dixième." if _n == 1 else f"et {_U[_n]} dixièmes.",)

# --- 0.8 : coach (pratique) et reglages au volant (pratique et course). Jamais de sacre, jamais le nom.
FR.update({
    "co_pv": ("Prochain virage.",), "co_tard": ("Freine un peu plus tard.",), "co_tot": ("Freine un peu plus tôt.",),
    "co_fort": ("Freine plus fort, moins longtemps.",), "co_vite": ("Lâche le frein plus tôt.",),
    "co_gaz": ("Remets les gaz plus tôt.",), "co_levee": ("Remets les gaz une seule fois.",),
    "co_glisse": ("L'arrière glisse. Gaz plus doux.",), "co_abs": ("Trop d'ABS. Moins de frein.",),
    "co_pret": ("J'ai vu tes tours. Je commence à te conseiller.",), "co_mieux": ("C'est mieux. Continue comme ça.",),
    "co_top": ("Ton meilleur passage ici. C'est ça.",), "co_reg": ("Très régulier. Rien à corriger.",),
    "rg_ent": ("L'arrière glisse au freinage. Mets le frein avant à",), "rg_sous": ("L'avant ne tourne pas. Mets le frein avant à",),
    "rg_tc": ("L'arrière glisse à la sortie. Mets le TC à",), "rg_ok": ("C'est mieux avec ce réglage. Garde-le.",),
    "rg_non": ("Ça n'aide pas. Reviens à",)})
for _n in range(1, 10):
    FR[f"co_p{_n}"] = (f"Tu perds {_U[_n]} dixième{'s' if _n > 1 else ''}.",)
for _n in range(48, 61):
    FR[f"bb_{_n}"] = (str(_n),)
for _n in range(10):
    FR[f"vg_{_n}"] = (f",{_n}.",)
for _n in range(2, 8):
    FR[f"ts_{_n}"] = (f"{_n}.",)

# --- 0.8.5 : vos X et ce qu'il en reste. Jamais de sacre, jamais le nom.
for _n, _t in ((1, "Un"), (2, "Deux"), (3, "Trois"), (4, "Quatre")):
    FR[f"x_{_n}"] = (f"{_t} X.",)
for _n in range(1, 41):
    FR[f"xr_{_n}"] = (f"Il en reste {en_lettres(_n)}.",)
    FR[f"xt_{_n}"] = (f"Total {en_lettres(_n)}.",)
for _n in range(1, 4):
    FR[f"xa_{_n}"] = (f"Attention, il reste {en_lettres(_n)} X.",)
FR["x_pen"] = ("Avant la pénalité.",)

for _k, _v in FR.items():                            # « Pilote » : seulement dans quelques situations
    if _k not in NOMMES:
        FR[_k] = tuple(sans_nom(_t) for _t in _v)
