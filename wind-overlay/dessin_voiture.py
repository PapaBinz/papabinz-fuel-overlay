# -*- coding: utf-8 -*-
"""
Dessin de la voiture vue de haut (GT3 stylisee, inspiree de la McLaren 720S GT3 EVO).
Dessin original PapaBinZ : aucune image ni modele 3D d'iRacing n'est utilise.
Coordonnees "dessin" : x a droite, y vers le bas, avant en haut, centre (0, 0).
"""
import math
import re

A, B, N = 50.0, 128.0, 4.0     # forme simplifiee (superellipse) pour le contour du cote frappe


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


def contour_cote_frappe(wx, wy, ecart=11.0, seuil=0.4):
    """Morceaux du contour qui recoivent l'air (normale opposee au deplacement de l'air)."""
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


def dessiner(canvas, tr, k, carrosserie="#c86a17", bord="#ff9a3c", numero="7"):
    """tr(x, y) -> (X, Y) ecran ; k = echelle. Dessine la voiture sur le canvas tkinter."""
    plat = lambda pts: [v for p in pts for v in tr(*p)]
    sombre = "#1b1f25"
    canvas.create_oval(*tr(-62, -134), *tr(62, 146), fill="#05070a", outline="")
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
    cx, cy = tr(0, 84)
    r = 15 * k
    canvas.create_oval(cx - r, cy - r, cx + r, cy + r, fill="#f2f2f2", outline="")
    canvas.create_text(cx, cy, text=str(numero)[:3], fill="#111",
                       font=("Segoe UI", max(6, int((17 if len(str(numero)) < 3 else 12) * k)), "bold"))
    canvas.create_rectangle(*tr(-60, 112), *tr(60, 126), fill="#15191e", outline="#59626e")
    canvas.create_rectangle(*tr(-62, 106), *tr(-57, 132), fill="#59626e", outline="")
    canvas.create_rectangle(*tr(57, 106), *tr(62, 132), fill="#59626e", outline="")
