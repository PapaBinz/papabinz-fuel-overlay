# -*- coding: utf-8 -*-
"""PapaBinZ Suite - les textes du cadre, en francais et en anglais."""
import json
import os
import sys

DOSSIER = os.path.dirname(os.path.abspath(__file__))
F_CADRE = os.path.join(DOSSIER, "cadre.json")

T = {
    "aide": ("Un clic : ouvrir ou fermer", "One click: open or close"),
    "mes": ("Mes overlays", "My overlays"),
    "mes2": ("ouvrir mes choix", "open my choices"),
    "tout_fermer": ("TOUT FERMER", "CLOSE ALL"),
    "encore": ("CLIQUEZ ENCORE", "CLICK AGAIN"),
    "on": ("ON", "ON"),
    "off": ("OFF", "OFF"),
    "cache": ("EN ATTENTE", "WAITING"),
    "ouverture": ("OUVERTURE…", "OPENING…"),
    "fermeture": ("FERMETURE…", "CLOSING…"),
    "absent": ("ABSENT", "MISSING"),
    "fermer_q": ("FERMER ?", "CLOSE?"),
    "piste_un": ("En piste : cliquez encore pour fermer", "On track: click again to close"),
    "piste_tout": ("En piste : cliquez encore pour fermer", "On track: click again to close"),
    "aucun_choix": ("Cliquez vos overlays : je les retiens", "Click your overlays: I will remember"),
    "deja": ("Vos overlays sont déjà ouverts", "Your overlays are already open"),
    "rien": ("Aucun overlay ouvert", "No overlay is open"),
    "manque": ("{} : dossier absent", "{}: folder missing"),
    "ailleurs": ("{} : clic droit dessus, Quitter", "{}: right-click it, then Quit"),
    "pas_ouvert": ("{} ne s'est pas ouvert", "{} did not open"),
    "pas_ferme": ("{} n'est pas encore fermé", "{} is not closed yet"),
    "erreur": ("Erreur : voir erreurs.txt", "Error: see erreurs.txt"),
    "non_enregistre": ("Réglage non enregistré", "Setting not saved"),
    "m_ouvrir": ("Ouvrir {}", "Open {}"),
    "m_fermer": ("Fermer {}", "Close {}"),
    "m_dossier": ("Dossier de {}", "{} folder"),
    "m_maj": ("{} {} → {} : ouvrir la page", "{} {} → {}: open the page"),
    "m_verif": ("Vérifier les mises à jour (GitHub, 1 fois par jour)", "Check for updates (GitHub, once a day)"),
    "maj_une": ("MISE À JOUR DISPONIBLE", "UPDATE AVAILABLE"),
    "maj_plus": ("{} MISES À JOUR", "{} UPDATES"),
    "maj_cherche": ("Vérification des mises à jour…", "Checking for updates…"),
    "maj_ok": ("Tout est à jour", "Everything is up to date"),
    "maj_rate": ("Vérification impossible, essai plus tard", "Could not check, will try later"),
    "maj_non": ("Rappel des mises à jour arrêté", "Update reminder turned off"),
    "m_tout": ("Ouvrir les 5 overlays", "Open all 5 overlays"),
    "m_tout_fermer": ("Fermer tous les overlays", "Close all overlays"),
    "m_iracing": ("Tout fermer quand je quitte iRacing", "Close everything when I quit iRacing"),
    "m_verrou": ("Verrouiller la position du cadre", "Lock the position of the frame"),
    "m_taille": ("Grandeur", "Size"),
    "Petit": ("Petit", "Small"),
    "Moyen": ("Moyen", "Medium"),
    "Grand": ("Grand", "Large"),
    "m_quitter": ("Fermer le cadre", "Close the frame"),
    # ouvrir.py
    "o_absent": ("Je ne trouve pas {0}.\n\nDécompressez de nouveau le zip de PapaBinZ Suite par-dessus ce dossier.",
                 "{0} was not found.\n\nUnzip PapaBinZ Suite again over this folder."),
    "o_module": ("Il manque un fichier ({1}).\n\nDécompressez de nouveau le zip complet de PapaBinZ Suite.",
                 "A file is missing ({1}).\n\nUnzip the complete PapaBinZ Suite again."),
    "o_arret": ("{0} s'est arrêté :\n{1}\n\nLe détail est dans :\n{2}", "{0} stopped:\n{1}\n\nDetails are in:\n{2}"),
    # installer.py
    "i_titre": ("Installation de PapaBinZ Suite", "Installing PapaBinZ Suite"),
    "i_modules": ("1. Fichiers de la Suite", "1. Suite files"),
    "i_presents": ("tout est là", "all present"),
    "i_echec": ("Il manque : {}\n   Refaites Extraire tout sur le zip complet, puis recommencez.",
                "Missing: {}\n   Extract the complete zip again, then try again."),
    "i_cadre": ("le cadre PapaBinZ Suite", "the PapaBinZ Suite frame"),
    "i_fermez": ("   Encore ouvert : {}.\n   Fermez-le (clic droit) pour que vos derniers réglages soient enregistrés.",
                 "   Still open: {}.\n   Close it (right-click) so your latest settings are saved."),
    "i_entree": ("Ensuite, appuyez sur Entrée ici... ", "Then press Enter here... "),
    "i_repris": ("Cadre : position et choix repris de {}", "Frame: position and choices taken from {}"),
    "i_reglages": ("2. Vos réglages actuels", "2. Your current settings"),
    "i_cherche": ("Je cherche vos anciens overlays sur ce PC (moins d'une minute)...",
                  "Looking for your earlier overlays on this PC (less than a minute)..."),
    "i_copie": ("{} : {} fichier(s) copié(s) de {}", "{}: {} file(s) copied from {}"),
    "i_garde": ("{} : réglages déjà là, rien de changé", "{}: settings already here, nothing changed"),
    "i_neuf": ("{} : aucun ancien réglage, départ à neuf", "{}: no earlier settings, fresh start"),
    "i_intact": ("Vos anciens dossiers restent intacts.", "Your earlier folders are left untouched."),
    "i_auto": ("3. Ouverture automatique avec Windows", "3. Automatic start with Windows"),
    "i_auto_non": ("aucune : c'est vous qui ouvrez", "none: you decide what opens"),
    "i_auto_oui": ("arrêtée pour {}. Raccourcis rangés dans programme\\demarrages_ranges, pas supprimés",
                   "stopped for {}. Shortcuts moved to programme\\demarrages_ranges, not deleted"),
    "i_icone": ("4. Icône PapaBinZ Suite sur le Bureau", "4. PapaBinZ Suite icon on the desktop"),
    "i_fin": ("Terminé. Le cadre s'ouvre. La prochaine fois, double-cliquez l'icône PapaBinZ Suite du Bureau.",
              "Done. The frame is opening. Next time, double-click the PapaBinZ Suite icon on the desktop."),
    "i_place": ("Laissez ce dossier à la même place :", "Keep this folder in the same place:"),
    "i_rate": ("Une étape a échoué : lisez la ligne [ERREUR] plus haut. Le cadre s'ouvre aussi avec ouvrir.bat.", "One step failed: read the [ERREUR] line above. You can also open the frame with ouvrir.bat."),
}


def lire_reglages():
    try:
        with open(F_CADRE, encoding="utf-8") as f:
            r = json.load(f)
        return r if isinstance(r, dict) else {}
    except (OSError, ValueError):
        return {}


def langue():
    """Choix du cadre ; sinon la langue de Windows : francais ou anglais."""
    l = lire_reglages().get("langue")
    if l in ("fr", "en"):
        return l
    if sys.platform.startswith("win"):
        try:
            import ctypes
            return "fr" if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x0C else "en"
        except Exception:
            return "en"
    return "fr" if os.environ.get("LANG", "").startswith("fr") else "en"


def t(cle, lang, *a):
    s = T[cle][0 if lang == "fr" else 1]
    return s.format(*a) if a else s
