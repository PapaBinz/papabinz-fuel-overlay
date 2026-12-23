# -*- coding: utf-8 -*-
"""
PapaBinZ - Menus et petites fenetres toujours devant les overlays (commun aux overlays)
=======================================================================================
Toutes les 2 secondes, chaque overlay se remet au premier plan. Avant, il passait alors par-dessus
le menu du clic droit, meme quand ce menu appartenait a un autre overlay. Maintenant :
  1. menu_ouvert() : tant qu'un menu est ouvert a l'ecran, l'overlay attend avant de se remettre devant ;
  2. garder_devant() : le menu ou la petite fenetre (saisie, message) de CET overlay est ramene devant
     s'il est recouvert, meme par un ancien overlay qui n'a pas encore cette correction.
Seulement les fenetres de Windows (user32) : rien n'est lu dans iRacing, rien ne lui est envoye.
Ailleurs que sous Windows, ces fonctions ne font rien.
"""
import os
import sys
import time

WINDOWS = sys.platform.startswith("win")
CADENCE_MS = 120
ATTENTE_MAX = 60.0           # securite : un menu oublie ouvert ne bloque pas le premier plan pour toujours
_debut = [0.0]

if WINDOWS:
    import ctypes
    from ctypes import wintypes as w
    _u = ctypes.WinDLL("user32")             # copie privee : ne change rien aux autres modules
    _RAPPEL = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    _u.FindWindowExW.argtypes = [w.HWND, w.HWND, w.LPCWSTR, w.LPCWSTR]
    _u.FindWindowExW.restype = w.HWND
    _u.IsWindowVisible.argtypes = [w.HWND]
    _u.GetWindowThreadProcessId.argtypes = [w.HWND, ctypes.POINTER(w.DWORD)]
    _u.GetWindowLongW.argtypes = [w.HWND, ctypes.c_int]
    _u.GetWindowRect.argtypes = [w.HWND, ctypes.POINTER(w.RECT)]
    _u.SetPropW.argtypes = [w.HWND, w.LPCWSTR, w.HANDLE]
    _u.GetPropW.argtypes = [w.HWND, w.LPCWSTR]
    _u.GetPropW.restype = w.HANDLE
    _u.EnumWindows.argtypes = [_RAPPEL, w.LPARAM]
    _u.SetWindowPos.argtypes = [w.HWND, w.HWND] + [ctypes.c_int] * 4 + [w.UINT]

MENU, MESSAGE, TK = "#32768", "#32770", "TkTopLevel"
MARQUE = "PapaBinZ_devant"     # etiquette posee sur nos petites fenetres, lue par les autres overlays


def _fenetres(classe):
    """Fenetres visibles de cette classe Windows."""
    res, h = [], None
    for _ in range(200):
        h = _u.FindWindowExW(None, h, classe, None)
        if not h:
            break
        if _u.IsWindowVisible(h):
            res.append(h)
    return res


def _a_nous(h):
    pid = w.DWORD()
    _u.GetWindowThreadProcessId(h, ctypes.byref(pid))
    return pid.value == os.getpid()


def menu_ouvert():
    """True si un menu, ou une petite fenetre d'un overlay PapaBinZ, est ouvert a l'ecran."""
    if not WINDOWS:
        return False
    try:
        if not _fenetres(MENU) and not any(_u.GetPropW(h, MARQUE) for h in _fenetres(MESSAGE) + _fenetres(TK)):
            _debut[0] = 0.0
            return False
        _debut[0] = _debut[0] or time.time()
        return time.time() - _debut[0] < ATTENTE_MAX
    except Exception:
        return False


def _nos_fenetres():
    """Menus, messages et fenetres de saisie de cet overlay (jamais les panneaux, qui n'ont pas de titre)."""
    res = [h for h in _fenetres(MENU) + _fenetres(MESSAGE) if _a_nous(h)]
    return res + [h for h in _fenetres(TK)
                  if _a_nous(h) and _u.GetWindowLongW(h, -16) & 0xC00000 == 0xC00000]     # WS_CAPTION


def _rect(h):
    r = w.RECT()
    _u.GetWindowRect(h, ctypes.byref(r))
    return r


def _remettre_devant():
    nous = set(_nos_fenetres())
    if not nous:
        return False
    for h in nous:
        _u.SetPropW(h, MARQUE, 1)
    ordre = []                                           # de la plus haute a la plus basse
    _u.EnumWindows(_RAPPEL(lambda h, _l: ordre.append(h) or True), 0)
    trouvees, dessus, recouvert = [], [], False
    for h in ordre:
        if h in nous:
            a = _rect(h)
            recouvert = recouvert or any(a.left < b.right and b.left < a.right and
                                         a.top < b.bottom and b.top < a.bottom for b in dessus)
            trouvees.append(h)
            if len(trouvees) == len(nous):
                break
        elif _u.IsWindowVisible(h):
            dessus.append(_rect(h))
    if recouvert:
        for h in reversed(trouvees):                     # garde l'ordre menu / sous-menu
            _u.SetWindowPos(h, -1, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)   # devant, sans bouger ni activer
    return recouvert


def garder_devant(root):
    """A appeler une fois au demarrage de l'overlay."""
    if not WINDOWS:
        return

    def tour():
        try:
            _remettre_devant()
        except Exception:
            pass
        root.after(CADENCE_MS, tour)
    root.after(CADENCE_MS, tour)
