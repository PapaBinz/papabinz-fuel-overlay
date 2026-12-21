# -*- coding: utf-8 -*-
"""
Dessins de voitures vues de haut, par categorie : GT, prototype, monoplace, tourisme / stock-car.
La GT est stylisee d'apres la McLaren 720S GT3 EVO ; les autres sont des formes generiques.
Dessin original PapaBinZ : aucune image ni modele 3D d'iRacing n'est utilise.
Coordonnees "dessin" : x a droite, y vers le bas, avant en haut, centre (0, 0).
"""
import math
import re



def _bezier(p0, p1, p2, p3, n=10):
    out = []
    for i in range(1, n + 1):
        t = i / n
        u = 1 - t
        out.append((u * u * u * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t * t * t * p3[0],
                    u * u * u * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t * t * t * p3[1]))
    return out


def chemin(d):
    """Mini lecteur de chemins SVG (M, L, C, Q, Z absolus) -> liste de points."""
    jetons = re.findall(r"[MLCQZ]|-?\d+(?:\.\d+)?", d)
    pts, i, cmd = [], 0, None
    while i < len(jetons):
        j = jetons[i]
        if j in "MLCQZ":
            cmd = j
            i += 1
            if cmd == "Z":
                continue
        v = [float(x) for x in jetons[i:i + {"M": 2, "L": 2, "C": 6, "Q": 4}[cmd]]]
        if cmd in "ML":
            pts.append((v[0], v[1]))
            i += 2
        elif cmd == "C":
            pts += _bezier(pts[-1], (v[0], v[1]), (v[2], v[3]), (v[4], v[5]))
            i += 6
        elif cmd == "Q":
            p0 = pts[-1]
            c1 = (p0[0] + 2 / 3 * (v[0] - p0[0]), p0[1] + 2 / 3 * (v[1] - p0[1]))
            c2 = (v[2] + 2 / 3 * (v[0] - v[2]), v[3] + 2 / 3 * (v[1] - v[3]))
            pts += _bezier(p0, c1, c2, (v[2], v[3]))
            i += 4
    return pts


CARROSSERIE = chemin("M -30 -136 C -44 -134 -50 -118 -51 -96 L -54 -60 C -55 -40 -50 -26 -49 -10 "
                     "L -50 40 C -56 60 -57 92 -54 118 C -52 132 -40 138 -26 139 L 26 139 C 40 138 52 132 54 118 "
                     "C 57 92 56 60 50 40 L 49 -10 C 50 -26 55 -40 54 -60 L 51 -96 C 50 -118 44 -134 30 -136 Z")
SEPARATEUR = chemin("M -44 -132 Q 0 -146 44 -132 L 46 -127 Q 0 -139 -46 -127 Z")
COCKPIT = chemin("M 0 -62 C 26 -60 32 -30 31 0 C 30 30 22 52 0 58 C -22 52 -30 30 -31 0 C -32 -30 -26 -60 0 -62 Z")
VITRE = chemin("M 0 -56 C 20 -54 25 -32 24 -14 L -24 -14 C -25 -32 -20 -54 0 -56 Z")
PHARES = [chemin(f"M {s*24} -122 C {s*40} -122 {s*46} -110 {s*44} -100 C {s*36} -104 {s*28} -110 {s*24} -122 Z")
          for s in (-1, 1)]
EXTRACTEURS = [chemin(f"M {s*10} -106 L {s*26} -100 L {s*24} -82 L {s*10} -86 Z") for s in (-1, 1)]
PRISES = [chemin(f"M {s*36} 6 C {s*48} 12 {s*50} 30 {s*48} 44 L {s*38} 40 C {s*40} 28 {s*40} 16 {s*36} 6 Z")
          for s in (-1, 1)]



# ------------------------------------------------------------ prototype (GTP, LMP)
P_CARROSSERIE = chemin("M -26 -140 C -44 -140 -56 -128 -57 -108 L -58 -64 C -58 -50 -50 -40 -44 -30 L -42 30 "
                       "C -50 40 -58 52 -58 70 L -57 118 C -56 132 -46 138 -30 139 L 30 139 C 46 138 56 132 57 118 "
                       "L 58 70 C 58 52 50 40 42 30 L 44 -30 C 50 -40 58 -50 58 -64 L 57 -108 C 56 -128 44 -140 26 -140 Z")
P_SEPARATEUR = chemin("M -50 -134 Q 0 -150 50 -134 L 52 -129 Q 0 -143 -52 -129 Z")
P_COCKPIT = chemin("M 0 -58 C 18 -56 22 -30 22 -6 C 22 18 16 34 0 38 C -16 34 -22 18 -22 -6 C -22 -30 -18 -56 0 -58 Z")
P_VITRE = chemin("M 0 -52 C 14 -50 17 -34 17 -20 L -17 -20 C -17 -34 -14 -50 0 -52 Z")
P_DETAILS = ([chemin(f"M {s*40} -104 L {s*54} -100 L {s*54} -76 L {s*42} -80 Z") for s in (-1, 1)]
             + [chemin(f"M {s*30} -134 L {s*50} -126 L {s*50} -120 L {s*32} -128 Z") for s in (-1, 1)]
             + [chemin(f"M {s*42} 34 C {s*50} 42 {s*54} 54 {s*54} 64 L {s*46} 62 C {s*46} 52 {s*44} 42 {s*42} 34 Z")
                for s in (-1, 1)])

# ------------------------------------------------------------ monoplace (formule, IndyCar)
F_CARROSSERIE = chemin("M 0 -132 C -6 -132 -8 -126 -8 -118 L -10 -64 C -12 -50 -16 -40 -18 -30 L -30 -24 "
                       "C -36 -20 -36 -6 -36 10 L -34 60 C -32 78 -22 92 -16 104 L -14 124 L 14 124 L 16 104 "
                       "C 22 92 32 78 34 60 L 36 10 C 36 -6 36 -20 30 -24 L 18 -30 C 16 -40 12 -50 10 -64 "
                       "L 8 -118 C 8 -126 6 -132 0 -132 Z")
F_AILERON_AV = chemin("M -60 -142 L 60 -142 L 60 -128 L 44 -124 L -44 -124 L -60 -128 Z")
F_COCKPIT = chemin("M 0 -42 C 10 -42 13 -30 13 -16 C 13 0 8 6 0 6 C -8 6 -13 0 -13 -16 C -13 -30 -10 -42 0 -42 Z")
F_PRISES = [chemin(f"M {s*20} -24 L {s*34} -20 L {s*34} -12 L {s*20} -16 Z") for s in (-1, 1)]

# ------------------------------------------------------------ tourisme / stock-car
T_CARROSSERIE = chemin("M -34 -134 C -46 -133 -51 -124 -51 -108 L -52 -40 L -51 100 C -51 124 -46 134 -34 135 "
                       "L 34 135 C 46 134 51 124 51 100 L 52 -40 L 51 -108 C 51 -124 46 -133 34 -134 Z")
T_PARE_BRISE = chemin("M -42 -44 L 42 -44 L 38 -20 L -38 -20 Z")
T_TOIT = chemin("M -38 -20 L 38 -20 L 38 50 L -38 50 Z")
T_LUNETTE = chemin("M -38 50 L 38 50 L 42 72 L -42 72 Z")
T_PHARES = [chemin(f"M {s*30} -130 L {s*48} -122 L {s*48} -114 L {s*32} -122 Z") for s in (-1, 1)]

# demi-largeur, demi-longueur et "carre" de la forme simplifiee utilisee pour le trait du cote frappe
CONTOURS = {"gt": (50.0, 128.0, 4.0), "proto": (55.0, 132.0, 4.0),
            "formule": (54.0, 130.0, 3.0), "tourisme": (49.0, 128.0, 6.0)}
CATEGORIES = ("gt", "proto", "formule", "tourisme")


def categorie(*textes):
    """Categorie de silhouette d'apres le nom de la voiture, son dossier (CarPath) et sa classe,
    lus dans DriverInfo du SDK officiel. Inconnu -> GT."""
    t = " ".join(str(x) for x in textes if x).lower()
    if not t.strip():
        return None
    c = t.replace(" ", "").replace("-", "").replace("_", "")
    def a(*mots):
        return any(m in c for m in mots)
    if a("gtp", "lmp", "lmdh", "p217", "hpdarx", "arx06", "porsche963", "cadillacv", "vseries", "mhybrid",
         "radical", "ligier", "jsp320", "rileymk", "nissangtp", "prototype", "dpi"):
        return "proto"
    if a("formula", "formule", "dallaraf3", "dallarair", "ir18", "ir01", "ir04", "ir05", "indy", "superformula",
         "sf23", "sf19", "skipbarber", "rt2000", "vee", "ff1600", "usf2000", "usf17", "promazda", "pm18",
         "mp430", "mp4", "w12", "w13", "williamsfw", "lotus49", "lotus79", "sprintcar", "midget", "silvercrown",
         "openwheel", "f1", "f3", "f4", "fr2", "fr3", "fr20", "f2000", "rayff"):
        return "formule"
    if a("nascar", "stockcar", "xfinity", "truck", "silverado", "tundra", "arca", "nextgen", "latemodel",
         "streetstock", "legends", "supercar", "modified", "mx5", "miata", "gr86", "toyota86", "tcr"):
        return "tourisme"
    if a("gt3", "gt4", "gte", "gtd", "gtlm", "gt1", "gt2", "cup", "lms", "evo", "gtr", "huracan", "720s",
         "296", "911", "992", "amg", "m4"):
        return "gt"
    if a("mx5", "mx52016", "miata", "gr86", "toyota86", "tcr", "touring", "civic", "elantra", "rs3", "camaro",
         "mustang", "solstice", "jetta", "mini", "subaru", "kia", "golf", "sti", "sedan", "v8"):
        return "tourisme"
    return "gt"


def contour_cote_frappe(wx, wy, ecart=11.0, seuil=0.4, silhouette="gt"):
    """Morceaux du contour qui recoivent l'air (normale opposee au deplacement de l'air)."""
    A, B, N = CONTOURS.get(silhouette, CONTOURS["gt"])
    morceaux, seg = [], []
    for i in range(0, 721):
        t = math.radians(i / 2)
        c, s = math.cos(t), math.sin(t)
        x = A * math.copysign(abs(c) ** (2 / N), c)
        y = B * math.copysign(abs(s) ** (2 / N), s)
        gx = N * abs(x / A) ** (N - 1) * math.copysign(1, x) / A
        gy = N * abs(y / B) ** (N - 1) * math.copysign(1, y) / B
        l = math.hypot(gx, gy) or 1
        nx, ny = gx / l, gy / l
        if -(nx * wx + ny * wy) > seuil:
            seg.append((x + nx * ecart, y + ny * ecart))
        else:
            if len(seg) > 2:
                morceaux.append(seg)
            seg = []
    if len(seg) > 2:
        if morceaux and math.dist(seg[-1], morceaux[0][0]) < 3:
            morceaux[0] = seg + morceaux[0]
        else:
            morceaux.append(seg)
    return morceaux


# ------------------------------------------------------------------ ombre et reflets (0.3)
# Lumiere imaginaire venant d'en haut a gauche : l'ombre tombe en bas a droite,
# les reflets clairs sont sur le cote gauche, le cote droit est un peu plus sombre.
# Ce n'est que du dessin : aucun effet sur les calculs du vent ou de l'aspiration.

def _melange(c1, c2, t):
    """Couleur entre c1 et c2 (t = 0 -> c1, t = 1 -> c2), format #rrggbb."""
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(int(round(x + (y - x) * t)) for x, y in zip(a, b))


OMBRE = ()   # 0.3.6 : plus d'ombre portee (avant : 3 couches decalees en bas a droite)


def _ombre(canvas, tr, corps):
    """Ombre portee douce : trois couches decalees, de la plus large (claire) a la plus serree (sombre).
    0.3.6 : retiree (OMBRE vide). Decalee en bas a droite, elle n'etait pas symetrique autour des
    pare-chocs et cachait une partie du faisceau d'aspiration."""
    for dx, dy, g, coul in OMBRE:
        canvas.create_polygon([v for (x, y) in corps for v in tr(x * g + dx, y * g + dy)], fill=coul, outline="")


def _miroir(pts):
    return [(-x, y) for (x, y) in pts]


# reflets par silhouette : (bandes de carrosserie, reflets de vitre)
REFLETS = {
    "gt": ([chemin("M -40 -112 C -44 -96 -45 -70 -45 -46 L -40 -46 C -40 -70 -39 -96 -35 -114 Z"),
            chemin("M -40 60 C -42 74 -42 88 -40 100 L -36 100 C -37 88 -37 74 -36 60 Z")],
           [chemin("M -12 -50 L -4 -53 L -14 -18 L -21 -18 Z")]),
    "proto": ([chemin("M -34 -126 C -36 -110 -37 -88 -36 -64 L -31 -64 C -31 -88 -30 -110 -28 -128 Z")],
              [chemin("M -9 -47 L -3 -49 L -10 -23 L -15 -23 Z")]),
    "formule": ([chemin("M -6 -116 L -4 -116 L -7 -68 L -9 -68 Z"),
                 chemin("M -31 -6 L -27 -8 L -27 50 L -31 54 Z")],
                []),
    "tourisme": ([chemin("M -40 -118 L -34 -120 L -36 -50 L -42 -50 Z"),
                  chemin("M -34 -16 L -28 -16 L -28 46 L -34 46 Z")],
                 [chemin("M -26 -40 L -16 -42 L -26 -23 L -34 -23 Z")]),
}


def _reflets(canvas, tr, carrosserie, silhouette):
    bandes, vitres = REFLETS.get(silhouette, REFLETS["gt"])
    clair, sombre = _melange(carrosserie, "#ffffff", 0.38), _melange(carrosserie, "#000000", 0.28)
    plat = lambda pts: [v for p in pts for v in tr(*p)]
    for b in bandes:
        canvas.create_polygon(plat(b), fill=clair, outline="")              # reflet a gauche
        canvas.create_polygon(plat(_miroir(b)), fill=sombre, outline="")    # ombre de forme a droite
    for v in vitres:
        canvas.create_polygon(plat(v), fill="#5b7a96", outline="")          # reflet du ciel sur la vitre


def _gt(canvas, tr, k, carrosserie, bord, numero):
    plat = lambda pts: [v for p in pts for v in tr(*p)]
    sombre = SOMBRE
    _ombre(canvas, tr, CARROSSERIE)
    for x in (-47, 47):
        for y in (-78, 84):
            canvas.create_rectangle(*tr(x - 11, y - 24), *tr(x + 11, y + 24), fill="#0a0c0f", outline="#2a313b")
    canvas.create_polygon(plat(CARROSSERIE), fill=carrosserie, outline=bord, width=max(1, int(1.5 * k * 2)))
    canvas.create_polygon(plat(SEPARATEUR), fill=sombre, outline="")
    for p in PHARES + EXTRACTEURS + PRISES:
        canvas.create_polygon(plat(p), fill=sombre, outline="")
    canvas.create_polygon(plat(COCKPIT), fill="#11151a", outline="#3a4350")
    canvas.create_polygon(plat(VITRE), fill="#2b3a4a", outline="")
    for s in (-1, 1):
        x0 = 53 if s > 0 else -63
        canvas.create_rectangle(*tr(x0, -48), *tr(x0 + 10, -41), fill=carrosserie, outline=bord)
    _reflets(canvas, tr, carrosserie, "gt")
    _numero(canvas, tr, k, 0, 84, 15, numero)
    canvas.create_rectangle(*tr(-60, 112), *tr(60, 126), fill="#15191e", outline="#59626e")
    canvas.create_rectangle(*tr(-62, 106), *tr(-57, 132), fill="#59626e", outline="")
    canvas.create_rectangle(*tr(57, 106), *tr(62, 132), fill="#59626e", outline="")


SOMBRE = "#1b1f25"


def _numero(canvas, tr, k, x, y, r0, numero):
    cx, cy = tr(x, y)
    r = r0 * k
    canvas.create_oval(cx - r, cy - r, cx + r, cy + r, fill="#f2f2f2", outline="")
    taille = (17 if len(str(numero)) < 3 else 12) * r0 / 15
    canvas.create_text(cx, cy, text=str(numero)[:3], fill="#111",
                       font=("Segoe UI", max(6, int(taille * k)), "bold"))


def _rect(canvas, tr, x1, y1, x2, y2, **kw):
    canvas.create_rectangle(*tr(x1, y1), *tr(x2, y2), **kw)


def _proto(canvas, tr, k, carrosserie, bord, numero):
    plat = lambda pts: [v for p in pts for v in tr(*p)]
    _ombre(canvas, tr, P_CARROSSERIE)
    for x in (-48, 48):
        for y in (-86, 90):
            _rect(canvas, tr, x - 11, y - 24, x + 11, y + 24, fill="#0a0c0f", outline="#2a313b")
    canvas.create_polygon(plat(P_CARROSSERIE), fill=carrosserie, outline=bord, width=max(1, int(1.5 * k * 2)))
    canvas.create_polygon(plat(P_SEPARATEUR), fill=SOMBRE, outline="")
    for p in P_DETAILS:
        canvas.create_polygon(plat(p), fill=SOMBRE, outline="")
    canvas.create_polygon(plat(P_COCKPIT), fill="#11151a", outline="#3a4350")
    canvas.create_polygon(plat(P_VITRE), fill="#2b3a4a", outline="")
    for s in (-1, 1):
        x0 = 57 if s > 0 else -67
        _rect(canvas, tr, x0, -40, x0 + 10, -33, fill=carrosserie, outline=bord)
    _rect(canvas, tr, -2.5, 90, 2.5, 118, fill=SOMBRE, outline="")          # aileron de requin
    _reflets(canvas, tr, carrosserie, "proto")
    _numero(canvas, tr, k, 0, 64, 13, numero)
    _rect(canvas, tr, -62, 118, 62, 131, fill="#15191e", outline="#59626e")
    _rect(canvas, tr, -64, 110, -59, 136, fill="#59626e", outline="")
    _rect(canvas, tr, 59, 110, 64, 136, fill="#59626e", outline="")


def _formule(canvas, tr, k, carrosserie, bord, numero):
    plat = lambda pts: [v for p in pts for v in tr(*p)]
    _ombre(canvas, tr, F_CARROSSERIE)
    larg = max(1, int(1.2 * k * 2))
    for s in (-1, 1):                                                      # bras de suspension
        for (x1, y1, x2, y2) in ((9, -94, 38, -88), (9, -78, 38, -84), (30, 70, 37, 78), (26, 96, 37, 90)):
            canvas.create_line(*tr(s * x1, y1), *tr(s * x2, y2), fill="#59626e", width=larg)
    canvas.create_polygon(plat(F_CARROSSERIE), fill=carrosserie, outline=bord, width=max(1, int(1.5 * k * 2)))
    for s in (-1, 1):                                                      # roues apparentes
        _rect(canvas, tr, s * 48 - 11, -108, s * 48 + 11, -64, fill="#0a0c0f", outline="#3a4350")
        _rect(canvas, tr, s * 50 - 14, 58, s * 50 + 14, 110, fill="#0a0c0f", outline="#3a4350")
    canvas.create_polygon(plat(F_AILERON_AV), fill="#15191e", outline="#59626e")
    for p in F_PRISES:
        canvas.create_polygon(plat(p), fill=SOMBRE, outline="")
    canvas.create_polygon(plat(F_COCKPIT), fill="#11151a", outline="#3a4350")
    cx, cy = tr(0, -16)
    r = 7 * k
    canvas.create_oval(cx - r, cy - r, cx + r, cy + r, fill="#2b3a4a", outline="")   # casque
    canvas.create_oval(cx - r * 0.6, cy - r * 0.7, cx - r * 0.05, cy - r * 0.2, fill="#5b7a96", outline="")
    canvas.create_line(*tr(0, -48), *tr(0, -30), fill="#59626e", width=max(1, int(2 * k * 2)))  # halo
    for s in (-1, 1):
        _rect(canvas, tr, s * 24 - 4, -36, s * 24 + 4, -30, fill=carrosserie, outline=bord)
    _reflets(canvas, tr, carrosserie, "formule")
    _numero(canvas, tr, k, 0, 40, 12, numero)
    _rect(canvas, tr, -42, 120, 42, 134, fill="#15191e", outline="#59626e")
    _rect(canvas, tr, -44, 114, -39, 138, fill="#59626e", outline="")
    _rect(canvas, tr, 39, 114, 44, 138, fill="#59626e", outline="")


def _tourisme(canvas, tr, k, carrosserie, bord, numero):
    plat = lambda pts: [v for p in pts for v in tr(*p)]
    _ombre(canvas, tr, T_CARROSSERIE)
    for x in (-46, 46):
        for y in (-84, 86):
            _rect(canvas, tr, x - 10, y - 22, x + 10, y + 22, fill="#0a0c0f", outline="#2a313b")
    canvas.create_polygon(plat(T_CARROSSERIE), fill=carrosserie, outline=bord, width=max(1, int(1.5 * k * 2)))
    _rect(canvas, tr, -20, -134, 20, -128, fill=SOMBRE, outline="")       # calandre
    for p in T_PHARES:
        canvas.create_polygon(plat(p), fill=SOMBRE, outline="")
    canvas.create_polygon(plat(T_PARE_BRISE), fill="#2b3a4a", outline="")
    canvas.create_polygon(plat(T_TOIT), fill=carrosserie, outline="#3a4350")
    canvas.create_polygon(plat(T_LUNETTE), fill="#2b3a4a", outline="")
    for s in (-1, 1):
        x0 = 51 if s > 0 else -59
        _rect(canvas, tr, x0, -46, x0 + 8, -39, fill=carrosserie, outline=bord)
        _rect(canvas, tr, s * 42 - 6, 128, s * 42 + 6, 132, fill="#a3262a", outline="")   # feux arriere
    _reflets(canvas, tr, carrosserie, "tourisme")
    _numero(canvas, tr, k, 0, 15, 15, numero)
    _rect(canvas, tr, -46, 116, 46, 123, fill="#15191e", outline="#59626e")


DESSINS = {"gt": _gt, "proto": _proto, "formule": _formule, "tourisme": _tourisme}


def dessiner(canvas, tr, k, carrosserie="#c86a17", bord="#ff9a3c", numero="7", silhouette="gt"):
    """tr(x, y) -> (X, Y) ecran ; k = echelle. Dessine la voiture sur le canvas tkinter."""
    DESSINS.get(silhouette, _gt)(canvas, tr, k, carrosserie, bord, numero)
