# -*- coding: utf-8 -*-
"""
Lignes d'air autour de la voiture (dessin seulement).

Calcul simple d'ecoulement autour d'une ellipse (transformation de Joukowski) :
les lignes contournent la voiture comme dans une soufflerie. C'est une image
pour comprendre d'ou vient le vent, pas une vraie simulation aerodynamique.

Coordonnees "dessin" : x vers la droite, y vers le BAS, avant de la voiture en haut,
voiture d'environ 100 x 280 unites centree sur (0, 0).
Angle relatif du vent : 0 = vent de face, +90 = vent venant de la droite,
-90 = vent venant de la gauche, 180 = vent arriere.
"""
import math

EA, EB = 150.0, 64.0          # demi-axes de l'ellipse (un peu plus grande que la voiture)
C2 = (EA * EA - EB * EB) / 4.0
R = (EA + EB) / 2.0
LIMITE_X, LIMITE_Y = 360.0, 330.0
_cache = {}


def _zeta(z):
    r = (z * z - 4 * C2) ** 0.5
    z1, z2 = (z + r) / 2, (z - r) / 2
    return z1 if abs(z1) >= abs(z2) else z2


def direction_air(angle_deg):
    """Vecteur de deplacement de l'air (dessin) pour un vent qui vient de angle_deg."""
    a = math.radians(angle_deg)
    return -math.sin(a), math.cos(a)


def lignes(angle_deg, espacement=18.0, pas=4.0):
    """Liste de lignes [(x, y), ...] ; resultat garde en memoire par tranche de 5 degres."""
    cle = int(round(angle_deg / 5.0)) * 5 % 360
    if cle in _cache:
        return _cache[cle]
    wx, wy = direction_air(cle)
    px, py = -wy, wx
    al = math.atan2(wx, -wy)
    ea = complex(math.cos(al), math.sin(al))

    def vitesse(x, y):
        zt = _zeta(complex(-y, x))
        if abs(zt) < R * 1.001:
            return None
        w = (ea.conjugate() - R * R * ea / (zt * zt)) / (1 - C2 / (zt * zt))
        v = w.conjugate()
        return v.imag, -v.real

    res = []
    n = int(LIMITE_X / espacement) + 1
    for k in range(-n, n + 1):
        d = k * espacement
        x, y = -420 * wx + d * px, -420 * wy + d * py
        pts = []
        for _ in range(500):
            if abs(x) <= LIMITE_X and abs(y) <= LIMITE_Y:
                pts.append((x, y))
            elif pts:
                break
            v = vitesse(x, y)
            if v is None:
                break
            l = math.hypot(*v) or 1.0
            x += pas * v[0] / l
            y += pas * v[1] / l
        if len(pts) > 4:
            res.append((d, pts[::2]))
    _cache[cle] = res
    return res
