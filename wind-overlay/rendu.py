# -*- coding: utf-8 -*-
"""
Dessin lisse (anticrenelage) de PapaBinZ Wind & Draft.

Tkinter ne lisse pas les bords sous Windows : les lignes en biais et les courbes ont de petites
marches. Ici, les formes sont dessinees avec Pillow dans une image 2 fois plus grande, puis
reduites : les bords deviennent lisses. Le texte reste dessine par Windows (net, ClearType),
par-dessus l'image.

Si Pillow n'est pas installe, tout est dessine comme avant par Tkinter (aucune erreur).
Uniquement de l'affichage : rien n'est lu ni envoye a iRacing ici.
"""
import math
import tkinter.font as tkfont

try:
    from PIL import Image, ImageDraw, ImageTk  # noqa
    PILLOW = True
except Exception:          # Pillow absent ou incomplet : on garde le dessin Tkinter
    PILLOW = False


def _plat(args):
    """Accepte create_xxx(x1, y1, x2, y2...) ou create_xxx([x1, y1, ...]) -> [(x, y), ...]."""
    if len(args) == 1 and isinstance(args[0], list) and args[0] and not isinstance(args[0][0], (list, tuple)):
        f = args[0]                                   # cas le plus courant : une liste de nombres
        return list(zip(f[0::2], f[1::2]))
    if len(args) == 1 and isinstance(args[0], (list, tuple)) and args[0] and isinstance(args[0][0], tuple) \
            and len(args[0][0]) == 2:
        return list(args[0])                          # liste de points (x, y)
    if len(args) >= 4 and not isinstance(args[0], (list, tuple)) and not isinstance(args[-1], (list, tuple)):
        return list(zip(args[0::2], args[1::2]))      # x1, y1, x2, y2... directement
    vals = []
    for a in args:
        if isinstance(a, (list, tuple)):
            vals.extend(_plat(a) if a and isinstance(a[0], (list, tuple)) else a)
        else:
            vals.append(a)
    flat = []
    for v in vals:
        if isinstance(v, (list, tuple)):
            flat.extend(v)
        else:
            flat.append(v)
    return [(float(flat[i]), float(flat[i + 1])) for i in range(0, len(flat) - 1, 2)]


def _spline_fermee(pts, pas=8):
    """Meme lissage que Tkinter (smooth=True) : B-spline quadratique sur les points."""
    n = len(pts)
    if n < 3:
        return pts
    out = []
    for i in range(n):
        p0, p1, p2 = pts[i - 1], pts[i], pts[(i + 1) % n]
        a = ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2)
        b = ((p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2)
        for k in range(pas):
            t = k / pas
            u = 1 - t
            out.append((u * u * a[0] + 2 * u * t * p1[0] + t * t * b[0],
                        u * u * a[1] + 2 * u * t * p1[1] + t * t * b[1]))
    return out


def _tirets(pts, motif):
    """Coupe une ligne en tirets (motif Tkinter : longueur trait, longueur vide, ...)."""
    if not motif:
        return [pts]
    motif = [max(0.5, float(m)) for m in motif]
    morceaux, actuel = [], [pts[0]]
    i, reste, trait = 0, motif[0], True
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        l = math.hypot(x2 - x1, y2 - y1)
        pos = 0.0
        while l - pos > reste:
            pos += reste
            p = (x1 + (x2 - x1) * pos / l, y1 + (y2 - y1) * pos / l)
            if trait:
                actuel.append(p)
                morceaux.append(actuel)
            actuel = [p]
            trait = not trait
            i = (i + 1) % len(motif)
            reste = motif[i]
        reste -= l - pos
        if trait:
            actuel.append((x2, y2))
        else:
            actuel = [(x2, y2)]
    if trait and len(actuel) > 1:
        morceaux.append(actuel)
    return morceaux


class Toile:
    """Remplace le canvas Tkinter pour le dessin. Memes noms de fonctions (create_line, ...)."""

    def __init__(self, canvas, sur_echantillon=2, lisse=True):
        self.c = canvas
        self.ss = sur_echantillon
        self.lisse = lisse and PILLOW
        self._img = self._draw = None
        self._photo = None
        self._item = None
        self._taille = None
        self._polices = {}

    # tout ce qui n'est pas du dessin (bind, config, pack...) va au vrai canvas
    def __getattr__(self, nom):
        return getattr(self.c, nom)

    # --------------------------------------------------------------- image
    def debut(self, w, h, fond):
        self.c.delete("txt")
        if not self.lisse:
            self.c.delete("all")
            self._item = None
            self.c.create_rectangle(0, 0, w, h, fill=fond, outline="")
            return
        self._w, self._h = int(w), int(h)
        self._img = Image.new("RGB", (self._w * self.ss, self._h * self.ss), fond)
        self._draw = ImageDraw.Draw(self._img)

    def fin(self):
        if not self.lisse:
            return
        petite = self._img.reduce(self.ss) if hasattr(self._img, "reduce") else \
            self._img.resize((self._w, self._h), Image.LANCZOS)
        if self._photo is None or self._taille != petite.size or self._item is None:
            self.c.delete("all")
            self._photo = ImageTk.PhotoImage(petite)
            self._item = self.c.create_image(0, 0, anchor="nw", image=self._photo)
            self._taille = petite.size
        else:
            self._photo.paste(petite)
        self.c.tag_lower(self._item)

    def delete(self, *items):
        if "all" in items:
            self.c.delete("txt")
            if not self.lisse:
                self.c.delete("all")
            return
        self.c.delete(*items)

    def tag_raise(self, *a):
        try:
            if all(x is not None for x in a):
                self.c.tag_raise(*a)
        except Exception:
            pass

    # --------------------------------------------------------------- texte (Windows, net)
    def _police(self, font):
        """Taille en points prevue pour 96 ppp -> taille en pixels (negative pour Tkinter) :
        le texte garde la meme place par rapport aux formes, quelle que soit la mise a l'echelle.
        Chaque police est creee une seule fois puis reutilisee (beaucoup plus rapide)."""
        if not (isinstance(font, tuple) and len(font) >= 2 and isinstance(font[1], (int, float))):
            return font
        cle = tuple(font)
        f = self._polices.get(cle)
        if f is None:
            taille = -max(6, int(round(font[1] * 4 / 3))) if font[1] > 0 else int(font[1])
            style = " ".join(str(x) for x in font[2:]).lower()
            try:
                f = tkfont.Font(root=self.c, family=font[0], size=taille,
                                weight="bold" if "bold" in style else "normal",
                                slant="italic" if "italic" in style else "roman")
            except Exception:
                f = (font[0], taille) + tuple(font[2:])
            self._polices[cle] = f
        return f

    def create_text(self, *a, **kw):
        if "font" in kw:
            kw["font"] = self._police(kw["font"])
        kw["tags"] = "txt"
        return self.c.create_text(*a, **kw)

    # --------------------------------------------------------------- formes
    def _s(self, pts):
        s = self.ss
        return [(x * s, y * s) for x, y in pts]

    def _w_(self, w):
        return max(1, int(round(float(w) * self.ss)))

    @staticmethod
    def _coul(c):
        return c if c else None

    def create_rectangle(self, *a, fill="", outline="black", width=1, **kw):
        if not self.lisse:
            return self.c.create_rectangle(*a, fill=fill, outline=outline, width=width, **kw)
        (x1, y1), (x2, y2) = self._s(_plat(a))
        x1, x2 = min(x1, x2), max(x1, x2)
        y1, y2 = min(y1, y2), max(y1, y2)
        o = self._coul(outline)
        self._draw.rectangle((x1, y1, x2, y2), fill=self._coul(fill), outline=o,
                             width=self._w_(width) if o else 0)

    def create_oval(self, *a, fill="", outline="black", width=1, **kw):
        if not self.lisse:
            return self.c.create_oval(*a, fill=fill, outline=outline, width=width, **kw)
        (x1, y1), (x2, y2) = self._s(_plat(a))
        x1, x2 = min(x1, x2), max(x1, x2)
        y1, y2 = min(y1, y2), max(y1, y2)
        o = self._coul(outline)
        self._draw.ellipse((x1, y1, x2, y2), fill=self._coul(fill), outline=o, width=self._w_(width) if o else 0)

    def create_polygon(self, *a, fill="black", outline="", width=1, smooth=False, **kw):
        if not self.lisse:
            return self.c.create_polygon(*a, fill=fill, outline=outline, width=width, smooth=smooth, **kw)
        pts = _plat(a)
        if smooth:
            pts = _spline_fermee(pts)
        pts = self._s(pts)
        if len(pts) < 3:
            return
        if self._coul(fill):
            self._draw.polygon(pts, fill=fill)
        if self._coul(outline):
            lw = self._w_(width)
            self._draw.line(pts + [pts[0], pts[1]], fill=outline, width=lw, joint="curve" if lw > 2 else None)

    def create_line(self, *a, fill="black", width=1, dash=None, arrow=None, arrowshape=(8, 10, 3),
                    capstyle="butt", joinstyle="round", **kw):
        if not self.lisse:
            opts = dict(fill=fill, width=width, capstyle=capstyle, joinstyle=joinstyle, **kw)
            if dash:
                opts["dash"] = dash
            if arrow:
                opts.update(arrow=arrow, arrowshape=arrowshape)
            return self.c.create_line(*a, **opts)
        pts = _plat(a)
        if len(pts) < 2:
            return
        lw = self._w_(width)
        if arrow == "last":
            d1, d2, d3 = (float(v) for v in arrowshape)
            (xa, ya), (xb, yb) = pts[-2], pts[-1]
            l = math.hypot(xb - xa, yb - ya) or 1.0
            ux, uy = (xb - xa) / l, (yb - ya) / l
            nx, ny = -uy, ux
            tri = [(xb, yb), (xb - ux * d2 + nx * d3, yb - uy * d2 + ny * d3), (xb - ux * d1, yb - uy * d1),
                   (xb - ux * d2 - nx * d3, yb - uy * d2 - ny * d3)]
            pts = pts[:-1] + [(xb - ux * d1, yb - uy * d1)]
            self._draw.polygon(self._s(tri), fill=fill)
        for m in _tirets(pts, dash):
            m = self._s(m)
            if len(m) >= 2:
                self._draw.line(m, fill=fill, width=lw, joint="curve" if (joinstyle == "round" and lw > 2) else None)
                if capstyle == "round" and lw > 2:
                    r = lw / 2
                    for x, y in (m[0], m[-1]):
                        self._draw.ellipse((x - r, y - r, x + r, y + r), fill=fill)

    def coller_image(self, x, y, image, cle):
        """0.3.7 : colle une image RGBA (Pillow) dont le coin haut gauche est en (x, y), en pixels d'ecran.
        Dessin lisse : collee dans l'image sur-echantillonnee. Dessin de base : image Tkinter gardee
        en memoire (cle) pour ne pas la recreer a chaque image."""
        if not PILLOW or image is None:
            return
        if self.lisse:
            s = self.ss
            grande = getattr(self, "_cache_ss", {}).get(cle)
            if grande is None:
                grande = image.resize((image.width * s, image.height * s), Image.LANCZOS)
                self._cache_ss = getattr(self, "_cache_ss", {})
                self._cache_ss[cle] = grande
            self._img.paste(grande, (int(x * s), int(y * s)), grande)
            return
        photos = self.__dict__.setdefault("_photos", {})
        ph = photos.get(cle)
        if ph is None:
            ph = photos[cle] = ImageTk.PhotoImage(image)
        return self.c.create_image(int(x), int(y), anchor="nw", image=ph)

    def create_arc(self, *a, start=0, extent=90, style="pieslice", outline="black", width=1, fill="", **kw):
        if not self.lisse:
            return self.c.create_arc(*a, start=start, extent=extent, style=style, outline=outline,
                                     width=width, fill=fill, **kw)
        (x1, y1), (x2, y2) = self._s(_plat(a))
        box = (min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2))
        # Tkinter : degres dans le sens inverse des aiguilles ; Pillow : sens des aiguilles
        self._draw.arc(box, start=-(start + extent), end=-start, fill=outline, width=self._w_(width))


def rendre_net_sous_windows():
    """Dit a Windows que l'overlay gere lui-meme la mise a l'echelle (125 %, 150 %...) :
    sans cela, Windows agrandit l'image comme une photo et tout devient flou.
    Retourne True si c'est accepte. Ne touche qu'a notre propre fenetre."""
    try:
        import ctypes
        try:
            r = ctypes.windll.shcore.SetProcessDpiAwareness(2)              # par ecran (Windows 8.1+)
            return r in (0, -2147024891)             # 0 = accepte ; E_ACCESSDENIED = deja regle
        except Exception:
            return bool(ctypes.windll.user32.SetProcessDPIAware())          # Windows plus ancien
    except Exception:
        return False
