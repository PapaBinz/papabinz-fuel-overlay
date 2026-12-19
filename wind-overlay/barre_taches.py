# -*- coding: utf-8 -*-
"""
Icone PapaBinZ Wind & Draft et bouton dans la barre des taches de Windows.
L'overlay est une fenetre sans bordure (overrideredirect) : Windows ne lui donne
normalement pas de bouton dans la barre des taches. On ajoute le style
WS_EX_APPWINDOW pour qu'il y apparaisse, avec notre icone.
Rien ici ne touche a iRacing : c'est seulement la fenetre de l'overlay.
"""
import os
import sys
import tkinter as tk

DOSSIER = os.path.dirname(os.path.abspath(__file__))
ICO = os.path.join(DOSSIER, "icone_vent.ico")
PNG = os.path.join(DOSSIER, "icone_vent.png")
APP_ID = "PapaBinZ.WindOverlay"
WINDOWS = sys.platform.startswith("win")


def preparer_processus():
    """A appeler avant tk.Tk() : la barre des taches montre notre icone, pas celle de Python."""
    if WINDOWS:
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
        except Exception:
            pass


def poser_icone(root):
    try:
        if WINDOWS and os.path.exists(ICO):
            root.iconbitmap(default=ICO)
        elif os.path.exists(PNG):
            root._icone = tk.PhotoImage(file=PNG)
            root.iconphoto(True, root._icone)
    except Exception:
        pass


def montrer_dans_barre(root):
    """Donne un bouton dans la barre des taches a la fenetre sans bordure."""
    if not WINDOWS:
        return
    try:
        import ctypes
        u = ctypes.windll.user32
        root.update_idletasks()
        hwnd = u.GetParent(root.winfo_id()) or root.winfo_id()
        GWL_EXSTYLE, WS_EX_TOOLWINDOW, WS_EX_APPWINDOW = -20, 0x80, 0x40000
        style = u.GetWindowLongW(hwnd, GWL_EXSTYLE)
        nouveau = (style & ~WS_EX_TOOLWINDOW) | WS_EX_APPWINDOW
        if nouveau != style:
            u.SetWindowLongW(hwnd, GWL_EXSTYLE, nouveau)
            # Windows ne relit le style qu'au prochain affichage de la fenetre
            root.withdraw()
            root.after(10, root.deiconify)
    except Exception:
        pass
