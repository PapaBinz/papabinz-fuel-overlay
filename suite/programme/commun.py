# -*- coding: utf-8 -*-
"""
PapaBinZ Suite - ouvrir, fermer et voir l'etat des overlays inclus dans la Suite.
Aucun fichier des overlays n'est modifie. Rien n'est envoye a iRacing.
"""
import json
import os
import re
import socket
import string
import subprocess
import sys
import threading
import time

VERSION = "1.2"
WINDOWS = sys.platform.startswith("win")
DOSSIER = os.path.dirname(os.path.abspath(__file__))
SUITE = os.path.dirname(DOSSIER)

# cle, nom, script, port du verrou (deja dans l'overlay), dossier dans overlays, noms possibles du demarrage automatique
OVERLAYS = [
    ("fuel", "Fuel", "papabinz_carburant.py", 47831, "PapaBinZ-Fuel-Overlay", ["PapaBinZ Fuel Overlay"]),
    ("tire", "Tire-Damage", "papabinz_pneus.py", 47832, "PapaBinZ-Tire-Damage-Overlay",
     ["PapaBinZ Tire-Damage Overlay"]),
    ("wind", "Wind & Draft", "papabinz_vent.py", 47834, "PapaBinZ-Wind-Draft",
     ["PapaBinZ Wind & Draft", "PapaBinZ Wind Overlay"]),
    ("engineer", "Race Engineer", "papabinz_ingenieur.py", 47833, "PapaBinZ-Race-Engineer", ["PapaBinZ Race Engineer"]),
    ("radio", "Spotter", "papabinz_radio.py", 47835, "PapaBinZ-Radio", ["PapaBinZ Radio"]),
]
PAR_CLE = {o[0]: o for o in OVERLAYS}
PAGE = "https://github.com/PapaBinz/papabinz-overlay-suite/releases"
DECALAGE = 100                       # port de fermeture = port du verrou + 100
MOT = b"PAPABINZ FERMER"
IGNORER = {"appdata", "node_modules", "windows", "program files", "program files (x86)", "programdata",
           "$recycle.bin", "system volume information", "__pycache__", "steamlibrary", "recovery", "perflogs"}


def dossier_de(cle):
    """La Suite ouvre toujours SA copie : jamais une ancienne trouvee ailleurs sur le PC."""
    return os.path.join(SUITE, "overlays", PAR_CLE[cle][4])


def existe(cle):
    return os.path.isfile(os.path.join(dossier_de(cle), PAR_CLE[cle][2]))


def version_de(script):
    try:
        with open(script, encoding="utf-8", errors="replace") as f:
            m = re.search(r'^VERSION\s*=\s*"([\d.]+)"', f.read(), re.M)
        return m[1] if m else ""
    except OSError:
        return ""


def _numeros(v):
    return tuple(int(x) for x in v.split(".") if x) if v else ()


def racines():
    maison = os.path.expanduser("~")
    res = [(maison, 7)]
    if WINDOWS:
        for lettre in string.ascii_uppercase:
            d = lettre + ":\\"
            try:
                import ctypes
                if ctypes.windll.kernel32.GetDriveTypeW(d) == 3:      # disques internes seulement
                    res.append((d, 4))
            except Exception:
                pass
    return res


# ---------------------------------------------------------------- rappel des mises a jour
# Une simple lecture publique de la page GitHub, au plus une fois par jour. Rien n'est telecharge ni installe.
API = "https://api.github.com/repos/PapaBinz/papabinz-overlay-suite/releases?per_page=100"
ETIQUETTES = {"fuel": "v", "tire": "tire-v", "wind": "wind-v", "engineer": "engineer-v", "radio": "radio-v",
              "suite": "suite-v"}


def dernieres(liste):
    """{cle: [version, page]} : la plus recente version publiee de chaque overlay, et de la Suite."""
    res = {}
    for v in liste:
        if v.get("draft") or v.get("prerelease"):
            continue
        for c, debut in ETIQUETTES.items():
            m = re.fullmatch(re.escape(debut) + r"(\d+(?:\.\d+)+)", v.get("tag_name") or "")
            if m and (c not in res or _numeros(m[1]) > _numeros(res[c][0])):
                page = v.get("html_url") or ""
                res[c] = [m[1], page if page.startswith(PAGE) else PAGE]
    return res


def lire_github():
    """Les versions publiees, ou None sans Internet."""
    import urllib.request
    try:
        q = urllib.request.Request(API, headers={"User-Agent": "PapaBinZ-Suite", "Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(q, timeout=8) as r:
            return dernieres(json.loads(r.read().decode("utf-8")))
    except Exception:
        return None


def installee(cle):
    return VERSION if cle == "suite" else version_de(os.path.join(dossier_de(cle), PAR_CLE[cle][2]))


def nouvelles(connues):
    """{cle: (version installee, nouvelle version, page)}"""
    res = {}
    for c in ETIQUETTES:
        try:
            v, page = connues[c]
            ici = installee(c)
            if ici and _numeros(v) > _numeros(ici) and page.startswith(PAGE):
                res[c] = (ici, v, page)
        except (KeyError, ValueError, TypeError, AttributeError):
            pass
    return res


# ---------------------------------------------------------------- etat reel (sans deranger l'overlay)
def _tables_windows():
    """{port: pid} des ports locaux en ecoute."""
    import ctypes
    from ctypes import wintypes as w
    f = ctypes.WinDLL("iphlpapi").GetExtendedTcpTable
    f.argtypes = [ctypes.c_void_p, ctypes.POINTER(w.DWORD), w.BOOL, w.ULONG, ctypes.c_int, w.ULONG]
    n = w.DWORD(0)
    f(None, ctypes.byref(n), False, 2, 3, 0)                 # IPv4, ports en ecoute + programme
    for _ in range(5):
        tampon = ctypes.create_string_buffer(n.value + 2048)
        n = w.DWORD(len(tampon))
        if f(tampon, ctypes.byref(n), False, 2, 3, 0) == 0:
            break
    else:
        raise OSError("liste des ports illisible")
    t = (w.DWORD * (len(tampon) // 4)).from_buffer(tampon)
    return {socket.ntohs(t[1 + i * 6 + 2] & 0xFFFF): t[1 + i * 6 + 5] for i in range(t[0])}


def _tables_linux():
    res = {}
    with open("/proc/net/tcp") as f:
        for l in f.readlines()[1:]:
            c = l.split()
            if c[3] == "0A":
                res[int(c[1].split(":")[1], 16)] = 0
    return res


def _pid_visibles():
    """Programmes qui ont au moins une fenetre visible a l'ecran."""
    import ctypes
    from ctypes import wintypes as w
    u, res = ctypes.WinDLL("user32"), set()
    rappel = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)

    def voir(h, _l):
        if u.IsWindowVisible(h):
            pid = w.DWORD()
            u.GetWindowThreadProcessId(h, ctypes.byref(pid))
            res.add(pid.value)
        return True
    u.IsWindowVisible.argtypes = [w.HWND]
    u.GetWindowThreadProcessId.argtypes = [w.HWND, ctypes.POINTER(w.DWORD)]
    u.EnumWindows.argtypes = [rappel, w.LPARAM]
    u.EnumWindows(rappel(voir), 0)
    return res


def etats():
    """{cle: ("on" | "cache" | "off", pid, fermeture_propre)}"""
    ports = _tables_windows() if WINDOWS else _tables_linux()
    vis = _pid_visibles() if WINDOWS else None
    res = {}
    for o in OVERLAYS:
        if o[3] in ports:
            pid = ports[o[3]]
            res[o[0]] = ("on" if vis is None or pid in vis else "cache", pid, o[3] + DECALAGE in ports)
        else:
            res[o[0]] = ("off", 0, False)
    return res


# ---------------------------------------------------------------- ouvrir et fermer
OPTIONS = ["-E", "-s"]                # le moteur inclus ignore tout autre Python installe sur ce PC


def pythonw():
    p = os.path.join(SUITE, "moteur", "pythonw.exe")
    return p if WINDOWS and os.path.exists(p) else sys.executable


def ouvrir(cle, langue=None):
    """langue : celle du bouton FR / EN, donnee directement a l'overlay."""
    env = dict(os.environ, PAPABINZ_LANGUE=langue) if langue else None
    subprocess.Popen([pythonw(), *OPTIONS, os.path.join(DOSSIER, "ouvrir.py"), cle], cwd=DOSSIER, env=env)


def fermer(cle):
    """Demande a l'overlay de faire son propre Quitter (il sauvegarde tout)."""
    with socket.create_connection(("127.0.0.1", PAR_CLE[cle][3] + DECALAGE), timeout=2) as s:
        s.sendall(MOT)


# ---------------------------------------------------------------- demarrage automatique de Windows
def dossier_demarrage():
    return os.path.join(os.environ.get("APPDATA", DOSSIER), "Microsoft", "Windows", "Start Menu", "Programs", "Startup")


def automatiques():
    """{cle: [raccourcis]} des overlays qui s'ouvrent tout seuls avec Windows."""
    res = {}
    for o in OVERLAYS:
        l = [p for p in (os.path.join(dossier_demarrage(), n + ".lnk") for n in o[5]) if os.path.exists(p)]
        if l:
            res[o[0]] = l
    return res


def ranger(fichier, sous_dossier):
    """Deplace un raccourci dans un dossier de la Suite : rien n'est supprime."""
    import shutil
    d = os.path.join(DOSSIER, sous_dossier)
    os.makedirs(d, exist_ok=True)
    nom, ext = os.path.splitext(os.path.basename(fichier))
    but, i = os.path.join(d, nom + ext), 2
    while os.path.exists(but):
        but, i = os.path.join(d, f"{nom} ({i}){ext}"), i + 1
    shutil.move(fichier, but)
    return but


def arreter_automatiques():
    """Plus rien ne s'ouvre seul avec Windows : raccourcis ranges, pas supprimes. Rend les noms concernes."""
    noms = []
    for c, l in automatiques().items():
        for p in l:
            ranger(p, "demarrages_ranges")
        noms.append(PAR_CLE[c][1])
    return noms


# ---------------------------------------------------------------- fermeture quand on quitte iRacing
F_OPTIONS = os.path.join(DOSSIER, "options.json")
# le menu d'iRacing et le simulateur ; le service d'iRacing, toujours actif, ne compte pas
SIMULATEUR = {"iracingsim64dx11.exe", "iracingsim64.exe", "iracingsim.exe"}
IRACING = SIMULATEUR | {"iracingui.exe"}


def fermer_avec_iracing(valeur=None):
    """Lit l'option (activee au depart), ou l'enregistre si une valeur est donnee."""
    if valeur is not None:
        with open(F_OPTIONS + ".tmp", "w", encoding="utf-8") as f:
            json.dump({"fermer_avec_iracing": bool(valeur)}, f)
        os.replace(F_OPTIONS + ".tmp", F_OPTIONS)
        return bool(valeur)
    try:
        with open(F_OPTIONS, encoding="utf-8") as f:
            return bool(json.load(f).get("fermer_avec_iracing", True))
    except (OSError, ValueError, AttributeError):
        return True


def programmes():
    """Noms des programmes ouverts, comme dans le Gestionnaire des taches. Aucun programme n'est ouvert ni lu."""
    import ctypes
    from ctypes import wintypes as w

    class Entree(ctypes.Structure):
        _fields_ = [("dwSize", w.DWORD), ("cntUsage", w.DWORD), ("pid", w.DWORD), ("tas", ctypes.c_size_t),
                    ("module", w.DWORD), ("threads", w.DWORD), ("parent", w.DWORD), ("prio", ctypes.c_long),
                    ("flags", w.DWORD), ("nom", w.WCHAR * 260)]
    k = ctypes.WinDLL("kernel32")
    k.CreateToolhelp32Snapshot.argtypes, k.CreateToolhelp32Snapshot.restype = [w.DWORD, w.DWORD], w.HANDLE
    k.Process32FirstW.argtypes = k.Process32NextW.argtypes = [w.HANDLE, ctypes.POINTER(Entree)]
    k.CloseHandle.argtypes = [w.HANDLE]
    h = k.CreateToolhelp32Snapshot(2, 0)
    if h in (None, ctypes.c_void_p(-1).value):
        raise OSError("liste des programmes illisible")
    try:
        e, noms = Entree(), set()
        e.dwSize = ctypes.sizeof(Entree)
        suite = k.Process32FirstW(h, ctypes.byref(e))
        while suite:
            noms.add(e.nom.lower())
            suite = k.Process32NextW(h, ctypes.byref(e))
    finally:
        k.CloseHandle(h)
    if not noms:
        raise OSError("liste des programmes vide")
    return noms


class Veille:
    """Dit quand iRacing est vraiment quitte : menu ET simulateur fermes depuis 30 secondes.
    Changer de piste ne compte pas : le menu d'iRacing reste ouvert."""
    PAUSE, ABSENCES = 5.0, 6

    def __init__(self):
        self.vu, self.absences = False, 0

    def fini(self):
        try:
            present = bool(programmes() & IRACING)
        except Exception:
            return False                       # dans le doute, on ne ferme rien
        if present:
            self.vu, self.absences = True, 0
        elif self.vu:                          # jamais vu iRacing : l'overlay a ete ouvert avant lui, on attend
            self.absences += 1
            if self.absences >= self.ABSENCES:
                self.vu, self.absences = False, 0
                return fermer_avec_iracing()
        return False

    def surveiller(self, action):
        def boucle():
            while True:
                if self.fini():
                    action()
                time.sleep(self.PAUSE)
        if WINDOWS:
            threading.Thread(target=boucle, daemon=True).start()


# ---------------------------------------------------------------- en piste ?
class Piste:
    """Dit si le pilote est dans sa voiture : une seule valeur, IsOnTrack, lue avec le SDK officiel.
    Sert seulement a demander un deuxieme clic avant de fermer. Si le simulateur tourne et que la valeur
    ne se lit pas, on fait comme si on etait en piste : au pire, un clic de plus."""

    def __init__(self):
        self.en_piste, self.ir = False, None

    def lire(self):
        if not programmes() & SIMULATEUR:
            if self.ir is not None:
                self.ir.shutdown()
                self.ir = None
            return False
        if self.ir is None:
            import irsdk
            self.ir = irsdk.IRSDK()
        if not (self.ir.is_initialized and self.ir.is_connected):
            self.ir.shutdown()
            if not self.ir.startup():
                return True
        v = self.ir["IsOnTrack"]
        return True if v is None else bool(v)

    def demarrer(self):
        def boucle():
            while True:
                try:
                    self.en_piste = self.lire()
                except Exception:
                    self.en_piste, self.ir = True, None
                time.sleep(1)
        if WINDOWS:
            threading.Thread(target=boucle, daemon=True).start()


def unique(port):
    """Une seule fenetre : un deuxieme double-clic ramene la premiere devant. None = deja ouverte."""
    for _ in range(3):
        s = socket.socket()
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        else:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind(("127.0.0.1", port))
            s.listen(2)
            return s
        except OSError:
            s.close()
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=2) as c:
                c.sendall(b"VOIR")
            return None
        except OSError:
            time.sleep(0.5)
    return False
