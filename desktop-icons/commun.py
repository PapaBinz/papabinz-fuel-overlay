# -*- coding: utf-8 -*-
"""
PapaBinZ Icones - trouver, ouvrir, fermer et voir l'etat des overlays PapaBinZ.
Rien n'est lu dans iRacing et rien ne lui est envoye : on regarde seulement si son programme est ouvert.
Aucun fichier des overlays n'est modifie.
"""
import json
import os
import re
import socket
import string
import subprocess
import sys
import time

WINDOWS = sys.platform.startswith("win")
DOSSIER = os.path.dirname(os.path.abspath(__file__))
F_CHOIX = os.path.join(DOSSIER, "dossiers.json")

# cle, nom du raccourci, script, port du verrou (deja dans l'overlay), icone, noms possibles du demarrage automatique
OVERLAYS = [
    ("fuel", "PapaBinZ Fuel", "papabinz_carburant.py", 47831, "fuel", ["PapaBinZ Fuel Overlay"]),
    ("tire", "PapaBinZ Tire-Damage", "papabinz_pneus.py", 47832, "tire", ["PapaBinZ Tire-Damage Overlay"]),
    ("wind", "PapaBinZ Wind & Draft", "papabinz_vent.py", 47834, "wind",
     ["PapaBinZ Wind & Draft", "PapaBinZ Wind Overlay"]),
    ("engineer", "PapaBinZ Race Engineer", "papabinz_ingenieur.py", 47833, "engineer", ["PapaBinZ Race Engineer"]),
    ("radio", "PapaBinZ Radio", "papabinz_radio.py", 47835, "radio", ["PapaBinZ Radio"]),
    ("lmu", "PapaBinZ Tire-Damage LMU", "papabinz_pneus_lmu.py", 47852, "lmu", ["PapaBinZ Tire-Damage Overlay LMU"]),
]
PAR_CLE = {o[0]: o for o in OVERLAYS}
PAGE = "https://github.com/PapaBinz/papabinz-fuel-overlay/releases"
DECALAGE = 100                       # port de fermeture = port du verrou + 100
MOT = b"PAPABINZ FERMER"
IGNORER = {"appdata", "node_modules", "windows", "program files", "program files (x86)", "programdata",
           "$recycle.bin", "system volume information", "__pycache__", "steamlibrary", "recovery", "perflogs"}


# ---------------------------------------------------------------- trouver les dossiers
def version_de(script):
    try:
        with open(script, encoding="utf-8", errors="replace") as f:
            m = re.search(r'^VERSION\s*=\s*"([\d.]+)"', f.read(), re.M)
        return m[1] if m else ""
    except OSError:
        return ""


def _numeros(v):
    return tuple(int(x) for x in v.split(".") if x) if v else ()


def _derniere_utilisation(dossier):
    """Date du reglage ou du journal le plus recent : sert a departager deux copies de meme version."""
    t = 0
    for n in ("config.json", "erreurs.txt", "diagnostic.txt", "consommations.json", "calibrations.json"):
        try:
            t = max(t, os.path.getmtime(os.path.join(dossier, n)))
        except OSError:
            pass
    return t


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


def chercher(ou=None, duree_max=40):
    """{cle: [{dossier, version}, ...]}, la plus recente en premier."""
    scripts = {o[2]: o[0] for o in OVERLAYS}
    trouves, vus, debut = {}, set(), time.time()
    for racine, prof in [(DOSSIER, 2)] + list(ou or racines()):      # d'abord autour de ce dossier
        base = racine.rstrip("\\/").count(os.sep)
        for d, sous, fichiers in os.walk(racine):
            if time.time() - debut > duree_max:
                break
            if d.count(os.sep) - base >= prof:
                sous[:] = []
            sous[:] = [s for s in sous if s.lower() not in IGNORER and not s.startswith(".")]
            for f in fichiers:
                c = scripts.get(f.lower())
                p = os.path.normcase(os.path.abspath(d))
                if c and (c, p) not in vus:
                    vus.add((c, p))
                    trouves.setdefault(c, []).append({"dossier": d, "version": version_de(os.path.join(d, f))})
    for c in trouves:
        trouves[c].sort(key=lambda x: (_numeros(x["version"]), _derniere_utilisation(x["dossier"])), reverse=True)
    return trouves


def lire_choix():
    try:
        with open(F_CHOIX, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def ecrire_choix(ch):
    with open(F_CHOIX + ".tmp", "w", encoding="utf-8") as f:
        json.dump(ch, f, ensure_ascii=False, indent=2)
    os.replace(F_CHOIX + ".tmp", F_CHOIX)


def mise_a_jour(dossier, version):
    """(version, page) si l'overlay a deja vu une version plus recente sur GitHub (sa verification quotidienne)."""
    try:
        with open(os.path.join(dossier, "config.json"), encoding="utf-8-sig") as f:
            r = json.load(f).get("mise_a_jour") or {}
        v = str(r.get("version_dispo") or "")
        page = str(r.get("adresse") or "")
        if r.get("actif", True) and version and _numeros(v) > _numeros(version):
            return v, page if page.startswith("https://github.com/PapaBinz/") else PAGE
    except (OSError, ValueError, AttributeError):
        pass
    return None


def plus_recent(cle):
    """Copie a ouvrir maintenant : regarde vite autour du dossier connu et dans les endroits habituels."""
    a = lire_choix().get(cle) or {}
    if a.get("manuel") and existe(cle, a.get("dossier")):
        return a["dossier"]
    maison = os.path.expanduser("~")
    ou = [(os.path.join(maison, n), 3) for n in ("Desktop", "Downloads", "Documents")]
    copies = []
    if existe(cle, a.get("dossier")):
        copies = [{"dossier": a["dossier"], "version": version_de(os.path.join(a["dossier"], PAR_CLE[cle][2]))}]
        ou.insert(0, (os.path.dirname(os.path.dirname(a["dossier"])), 2))
    copies += chercher(ou, duree_max=3).get(cle, [])
    if not copies:
        copies = chercher().get(cle, [])
    copies.sort(key=lambda x: (_numeros(x["version"]), _derniere_utilisation(x["dossier"])), reverse=True)
    return copies[0]["dossier"] if copies else None


def existe(cle, dossier):
    return bool(dossier) and os.path.isfile(os.path.join(dossier, PAR_CLE[cle][2]))


def actualiser(trouves):
    """Garde un choix fait a la main ; sinon prend la version la plus recente."""
    ch = lire_choix()
    for c, copies in trouves.items():
        a = ch.get(c) or {}
        if not (a.get("manuel") and existe(c, a.get("dossier"))):
            ch[c] = dict(copies[0], manuel=False)
    ch = {c: a for c, a in ch.items() if c in PAR_CLE and existe(c, a.get("dossier"))}
    ecrire_choix(ch)
    return ch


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
def pythonw():
    p = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    return p if os.path.exists(p) else sys.executable


def ouvrir(cle):
    subprocess.Popen([pythonw(), os.path.join(DOSSIER, "ouvrir.py"), cle], cwd=DOSSIER)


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
    """Deplace un raccourci dans un dossier de PapaBinZ-Icones : rien n'est supprime."""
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
IRACING = {"iracingui.exe", "iracingsim64dx11.exe", "iracingsim64.exe", "iracingsim.exe"}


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
            import threading
            threading.Thread(target=boucle, daemon=True).start()
