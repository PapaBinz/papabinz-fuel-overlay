"""PapaBinZ Fuel Overlay - touches du Stream Deck (version 0.9.17).

Le Stream Deck envoie une touche du clavier (action de base « Système > Raccourci clavier »).
On utilise F13 a F24, Maj + F13 a F24 et Alt + F13 a F24 : ces touches existent dans Windows mais sur
presque aucun clavier, donc iRacing et les autres programmes ne s'en servent pas.

L'overlay demande a Windows (fonction officielle RegisterHotKey) de le prevenir quand une
de ces touches est pressee, meme si iRacing est au premier plan. iRacing garde le clavier,
rien n'est lu dans sa memoire et rien ne touche au volant ni aux pedales.

Les touches se changent dans config.json, section "stream_deck" > "touches".
Hors Windows (demo sur un autre ordinateur), le module ne fait rien.
"""
import queue
import sys
import threading

# action -> touche, et le texte de la touche (image du Stream Deck)
ACTIONS = [
    # nom interne        touche par defaut   texte court (2 lignes)     description
    ("moins_1",          "F13",          "-1 L",            "Retirer 1 L au prochain arrêt"),
    ("plus_1",           "F14",          "+1 L",            "Ajouter 1 L au prochain arrêt"),
    ("moins_5",          "F15",          "-5 L",            "Retirer 5 L"),
    ("plus_5",           "F16",          "+5 L",            "Ajouter 5 L"),
    ("moins_10",         "F17",          "-10 L",           "Retirer 10 L"),
    ("plus_10",          "F18",          "+10 L",           "Ajouter 10 L"),
    ("zero",             "F19",          "0 L\nDÉCOCHER",   "0 L : Begin Fueling décoché"),
    ("calcul",           "F20",          "CALCUL\nOVERLAY", "Course : retour au calcul de l'overlay"),
    ("plein",            "F21",          "PLEIN",           "Plein du réservoir au prochain arrêt"),
    ("saisie",           "F22",          "TAPER\nLITRES",   "Ouvrir la saisie au clavier"),
    ("auto",             "F23",          "AUTO\nMANUEL",    "Basculer AUTO / MANUEL"),
    ("affichage",        "F24",          "AFFICHAGE",       "Détaillé, Compact, Banderole"),
    # version 0.9.17 : profil « PapaBinZ Puits » (page 2 de la photo du pilote)
    ("moins_25",         "Maj+F13",      "-25 L",           "Retirer 25 L"),
    ("plus_25",          "Maj+F14",      "+25 L",           "Ajouter 25 L"),
    ("moins_50",         "Maj+F15",      "-50 L",           "Retirer 50 L"),
    ("plus_50",          "Maj+F16",      "+50 L",           "Ajouter 50 L"),
    ("pompe",            "Maj+F17",      "POMPE",           "Begin Fueling : cocher / décocher"),
    ("tear_off",         "Maj+F18",      "TEAR-OFF",        "Tear-off du pare-brise : oui / non"),
    ("reparation",       "Maj+F19",      "RÉPARATION",      "Réparation rapide : oui / non"),
    ("pluie",            "Maj+F20",      "PLUIE",           "Pneus pluie au prochain arrêt"),
    ("sec",              "Maj+F21",      "SEC",             "Pneus secs au prochain arrêt"),
    ("annuler_options",  "Maj+F22",      "ESC",             "Annuler pneus, tear-off et réparation (pas le carburant)"),
    ("pneus_4",          "Maj+F23",      "4 PNEUS",         "Changer les 4 pneus"),
    ("pneus_basculer",   "Maj+F24",      "TOGGLE",          "Pneus : tous / aucun"),
    ("pneu_avg",         "Alt+F13",      "AVG",             "Pneu avant gauche : oui / non"),
    ("pneu_avd",         "Alt+F14",      "AVD",             "Pneu avant droit : oui / non"),
    ("pneu_arg",         "Alt+F15",      "ARG",             "Pneu arrière gauche : oui / non"),
    ("pneu_ard",         "Alt+F16",      "ARD",             "Pneu arrière droit : oui / non"),
    ("pression_moins_1", "Alt+F17",      "-0.1",            "Pression -1 kPa (pneus cochés)"),
    ("pression_moins_2", "Alt+F18",      "-0.2",            "Pression -2 kPa"),
    ("pression_moins_3", "Alt+F19",      "-0.3",            "Pression -3 kPa"),
    ("pression_plus_1",  "Alt+F20",      "+0.1",            "Pression +1 kPa"),
    ("pression_plus_2",  "Alt+F21",      "+0.2",            "Pression +2 kPa"),
    ("pression_plus_3",  "Alt+F22",      "+0.3",            "Pression +3 kPa"),
    ("info_susp",        "Alt+F23",      "SUSP",            "Touche SUSP : iRacing n'a pas de commande séparée (voir RÉPARATION)"),
    ("info_body",        "Alt+F24",      "BODY",            "Touche BODY : iRacing n'a pas de commande séparée (voir RÉPARATION)"),
    # sans touche par defaut (menu clic droit), a regler dans config.json si voulu
    ("q10", "", "10 L", "Prochain arrêt : 10 L"), ("q20", "", "20 L", "Prochain arrêt : 20 L"),
    ("q30", "", "30 L", "Prochain arrêt : 30 L"), ("q40", "", "40 L", "Prochain arrêt : 40 L"),
    ("q50", "", "50 L", "Prochain arrêt : 50 L"), ("q60", "", "60 L", "Prochain arrêt : 60 L"),
    ("marge_moins", "", "MARGE\n-", "Marge de sécurité -0,1 tour"),
    ("marge_plus", "", "MARGE\n+", "Marge de sécurité +0,1 tour"),
    ("cacher", "", "CACHER\nMONTRER", "Cacher ou montrer l'overlay"),
    ("taille_moins", "", "TAILLE\n-", "Texte plus petit"),
    ("taille_plus", "", "TAILLE\n+", "Texte plus grand"),
    ("langue", "", "FR EN IT", "Changer la langue (français, anglais, italien)"),
    # version 0.9.25 : fleche d'economie de carburant (Ctrl : libre sur presque tous les claviers avec F13)
    ("economie", "Ctrl+F13", "FUEL\nSAVING", "Fuel saving : flèche en direct oui / non"),
]

TOUCHES_DEFAUT = {nom: touche for nom, touche, _t, _d in ACTIONS}
PLAN = 2          # version 0.9.17 : nouveau plan des touches (profil PapaBinZ Puits)

MOD = {"alt": 0x0001, "ctrl": 0x0002, "control": 0x0002, "maj": 0x0004, "shift": 0x0004, "win": 0x0008}
MOD_NOREPEAT = 0x4000
WM_HOTKEY = 0x0312
WM_QUIT = 0x0012


def lire_combinaison(texte):
    """'Maj+F13' -> (modificateurs, code de touche Windows), ou None si illisible."""
    mods, vk = 0, None
    for morceau in str(texte).replace(" ", "").split("+"):
        m = morceau.lower()
        if m in MOD:
            mods |= MOD[m]
        elif m.startswith("f") and m[1:].isdigit() and 1 <= int(m[1:]) <= 24:
            vk = 0x70 + int(m[1:]) - 1            # VK_F1 = 0x70 ... VK_F24 = 0x87
        elif len(m) == 1 and m.isalnum():
            vk = ord(m.upper())
        else:
            return None
    return (mods, vk) if vk is not None else None


class RaccourcisStreamDeck:
    """Ecoute les touches globales dans un fil a part ; l'overlay les lit avec lire()."""

    def __init__(self, touches, diag=print):
        self.file = queue.Queue()
        self.diag = diag
        self.actives = {}          # numero -> (nom, texte)
        self.refusees = []
        self._fil = None
        self._id_fil = None
        if not sys.platform.startswith("win"):
            return
        self._touches = dict(touches)
        self._fil = threading.Thread(target=self._ecouter, name="StreamDeck", daemon=True)
        self._fil.start()

    def _ecouter(self):
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        self._id_fil = kernel32.GetCurrentThreadId()
        numero = 1
        for nom, texte in self._touches.items():
            if not str(texte or "").strip():          # action sans touche
                continue
            combo = lire_combinaison(texte)
            if not combo:
                self.refusees.append(f"{nom}={texte} (illisible)")
                continue
            mods, vk = combo
            if user32.RegisterHotKey(None, numero, mods | MOD_NOREPEAT, vk):
                self.actives[numero] = (nom, texte)
                numero += 1
            else:
                self.refusees.append(f"{nom}={texte} (déjà prise par un autre programme)")
        self.diag(f"Stream Deck : {len(self.actives)} touches actives"
                  + (f", refusées : {', '.join(self.refusees)}" if self.refusees else ""))
        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == WM_HOTKEY and msg.wParam in self.actives:
                self.file.put(self.actives[msg.wParam][0])
        for n in self.actives:
            user32.UnregisterHotKey(None, n)

    def lire(self):
        """Actions recues depuis le dernier appel (dans l'ordre)."""
        sortie = []
        while True:
            try:
                sortie.append(self.file.get_nowait())
            except queue.Empty:
                return sortie

    def arreter(self):
        if self._id_fil:
            try:
                import ctypes
                ctypes.windll.user32.PostThreadMessageW(self._id_fil, WM_QUIT, 0, 0)
            except Exception:
                pass
