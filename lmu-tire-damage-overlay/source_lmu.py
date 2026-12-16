# -*- coding: utf-8 -*-
"""
PapaBinZ Tire/Damage Overlay LMU - Lecture de Le Mans Ultimate
==============================================================
Lit UNIQUEMENT la memoire partagee officielle de LMU (« LMU_Data »), publiee par le
jeu lui-meme depuis la version 1.2. Il faut activer, dans LMU :
    Reglages > Jouabilite (Gameplay) > Enable Plugins = ON
Lecture seule : rien n'est ecrit dans le jeu, aucune action sur le volant ni les pedales,
aucune lecture de la memoire interne du programme.

Les structures viennent de pyLMUSharedMemory (TinyPedal, licence MIT), elles-memes tirees
du fichier officiel de Studio 397 : Le Mans Ultimate\\Support\\SharedMemoryInterface.

Pour reutiliser tout le reste de l'overlay, les donnees de LMU sont rangees sous les
memes noms que les variables du SDK d'iRacing (Speed, LatAccel, LFwearM, ...).
Difference importante : LMU publie l'usure, les temperatures et les degats EN DIRECT.
"""
import ctypes
import math
import mmap
import random
import sys
import time

from pyLMUSharedMemory import lmu_data

NOM_MEMOIRE = "LMU_Data"
PROCESSUS = "le mans ultimate"            # Le Mans Ultimate.exe
PNEUS = ["LF", "RF", "LR", "RR"]          # ordre des roues dans LMU : AV G, AV D, AR G, AR D
TAILLE = ctypes.sizeof(lmu_data.LMUObjectOut)
CAUTION = 0x4000 | 0x8000                 # meme valeur que dans papabinz_pneus_lmu.py
WINDOWS = sys.platform.startswith("win")


def _octet(c):
    """mYellowFlagState est un 'char' : -1 invalide, 0 aucun, 1 a 6 = drapeau jaune de toute la piste."""
    if isinstance(c, (bytes, bytearray)):
        c = c[0] if c else 0
    return c - 256 if c > 127 else c


def _txt(b):
    return b.split(b"\0", 1)[0].decode("utf-8", "replace").strip()


# ----------------------------------------------------------- jeu lance ?
def lmu_lance():
    """True si Le Mans Ultimate.exe tourne (liste des processus Windows, lecture seule)."""
    if not WINDOWS:
        return False
    from ctypes import wintypes

    class PROCESSENTRY32W(ctypes.Structure):
        _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
                    ("th32ProcessID", wintypes.DWORD), ("th32DefaultHeapID", ctypes.c_size_t),
                    ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                    ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", ctypes.c_long),
                    ("dwFlags", wintypes.DWORD), ("szExeFile", ctypes.c_wchar * 260)]

    k32 = ctypes.windll.kernel32
    k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    snap = k32.CreateToolhelp32Snapshot(0x00000002, 0)        # TH32CS_SNAPPROCESS
    if not snap or snap == wintypes.HANDLE(-1).value:
        return False
    try:
        e = PROCESSENTRY32W()
        e.dwSize = ctypes.sizeof(PROCESSENTRY32W)
        ok = k32.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            if e.szExeFile.lower().startswith(PROCESSUS):
                return True
            ok = k32.Process32NextW(snap, ctypes.byref(e))
    finally:
        k32.CloseHandle(snap)
    return False


def memoire_existe():
    """True si LMU a cree sa memoire partagee (sans la creer nous-memes)."""
    if not WINDOWS:
        return False
    k32 = ctypes.windll.kernel32
    k32.OpenFileMappingW.restype = ctypes.c_void_p
    h = k32.OpenFileMappingW(0x0004, False, NOM_MEMOIRE)       # FILE_MAP_READ
    if h:
        k32.CloseHandle(ctypes.c_void_p(h))
        return True
    return False


class SourceLMU:
    """Memes methodes que SourceIRacing : actualiser(), get(nom), voiture_piste(), ..."""
    direct = True             # usure / temperatures / degats publies en direct

    def __init__(self, cfg=None):
        lmu = (cfg or {}).get("lmu") or {}
        self.inv_lat = bool(lmu.get("inverser_lateral", False))
        self.inv_lon = bool(lmu.get("inverser_longitudinal", False))
        self.mm = None
        self.ok = False
        self.v = {}
        self.raison = "LMU is not running"
        self._t_proc = 0.0
        self._proc = False
        self._rayon = {p: None for p in PNEUS}      # rayon des roues appris en roulant (m)
        self._num, self._pace = {}, set()
        self._voiture = self._piste = ""
        self._km = None

    # ------------------------------------------------------------- connexion
    def _ouvrir(self):
        if not memoire_existe():
            self.raison = "LMU is running: turn on Enable Plugins"
            return False
        try:
            self.mm = mmap.mmap(-1, TAILLE, NOM_MEMOIRE, access=mmap.ACCESS_READ)
            return True
        except (OSError, ValueError) as e:
            self.mm = None
            self.raison = f"cannot read LMU memory ({e})"
            return False

    def _fermer(self):
        if self.mm is not None:
            try:
                self.mm.close()
            except Exception:
                pass
        self.mm = None

    def _lire_brut(self):
        """Copie complete de la memoire (environ 0,3 Mo) : les valeurs d'un meme instant."""
        return lmu_data.LMUObjectOut.from_buffer_copy(self.mm[:TAILLE])

    def actualiser(self):
        maint = time.time()
        if maint - self._t_proc > 2.0:              # le jeu tourne-t-il encore ?
            self._t_proc = maint
            self._proc = lmu_lance()
            if not self._proc:
                self._fermer()
                self.raison = "LMU is not running"
        if not self._proc:
            self.ok = False
            return False
        if self.mm is None and not self._ouvrir():
            self.ok = False
            return False
        try:
            d = self._lire_brut()
        except Exception as e:
            self._fermer()
            self.raison = f"read failed ({e})"
            self.ok = False
            return False
        self.ok = self.convertir(d)
        return self.ok

    # ------------------------------------------------------------- conversion
    def convertir(self, d):
        """LMUObjectOut -> dictionnaire aux noms du SDK d'iRacing. False si pas en voiture."""
        tele, sc = d.telemetry, d.scoring
        if not tele.playerHasVehicle:
            self.raison = "LMU: not in the car"
            return False
        info = sc.scoringInfo
        n = max(0, min(int(info.mNumVehicles), lmu_data.LMUConstants.MAX_MAPPED_VEHICLES))
        vehs = [sc.vehScoringInfo[i] for i in range(n)]
        joueur = next((i for i, s in enumerate(vehs) if s.mIsPlayer), None)
        t = tele.telemInfo[min(int(tele.playerVehicleIdx), lmu_data.LMUConstants.MAX_MAPPED_VEHICLES - 1)]
        s = vehs[joueur] if joueur is not None else None
        v = {}
        vel, acc = t.mLocalVel, t.mLocalAccel
        vitesse = math.sqrt(vel.x ** 2 + vel.y ** 2 + vel.z ** 2)
        # repere LMU / rFactor 2 : +x = gauche, +y = haut, +z = arriere de la voiture
        lon = -acc.z * (-1.0 if self.inv_lon else 1.0)
        lat = acc.x * (-1.0 if self.inv_lat else 1.0)            # > 0 = vers la gauche (comme iRacing)
        frein = max(0.0, min(1.0, t.mUnfilteredBrake))
        gaz = max(0.0, min(1.0, t.mUnfilteredThrottle))
        v.update(Speed=vitesse, LongAccel=lon, LatAccel=lat, Brake=frein, Throttle=gaz,
                 FuelLevel=t.mFuel, SessionTime=info.mCurrentET,
                 TrackTemp=info.mTrackTemp, TrackTempCrew=info.mTrackTemp,
                 FrontDownforce=t.mFrontDownforce, RearDownforce=t.mRearDownforce,
                 DentSeverity=[int(x) for x in t.mDentSeverity], Detached=bool(t.mDetached),
                 LastImpactET=t.mLastImpactET, LastImpactMagnitude=t.mLastImpactMagnitude,
                 WheelDetached=[bool(w.mDetached) for w in t.mWheels],
                 WheelFlat=[bool(w.mFlat) for w in t.mWheels])
        for i, p in enumerate(PNEUS):
            w = t.mWheels[i]
            # usure : LMU donne la gomme restante (1,0 = neuf), la meme pour les 3 bandes
            for b in "LMR":
                v[f"{p}wear{b}"] = max(0.0, min(1.0, w.mWear))
            # temperatures en Kelvin -> degres C ; gauche / milieu / droite de la roue
            # tempC = couche interne (proche de la carcasse, comme iRacing au puits), temp = surface
            for k, b in enumerate("LMR"):
                v[f"{p}tempC{b}"] = w.mTireInnerLayerTemperature[k] - 273.15
                v[f"{p}temp{b}"] = w.mTemperature[k] - 273.15
            v[f"{p}rideHeight"] = w.mRideHeight
            v[f"{p}shockDefl"] = w.mSuspensionDeflection
            v[f"{p}speed"] = self._vitesse_roue(p, w, vitesse, frein, gaz, lon)
        # --- piste, tour, puits
        long_m = info.mLapDist if info.mLapDist > 100 else None
        self._km = long_m / 1000.0 if long_m else None
        en_puits = bool(s.mInPits) if s else False
        arrete = bool(s and (s.mPitState == 3 or s.mInGarageStall))
        v.update(OnPitRoad=en_puits, PlayerCarInPitStall=arrete,
                 IsOnTrack=bool(info.mInRealtime) and not (s and s.mInGarageStall),
                 LapCompleted=int(s.mTotalLaps) if s else None,
                 LapDistPct=(s.mLapDist / long_m) % 1.0 if (s and long_m) else 0.0,
                 PlayerCarIdx=joueur,
                 # phase 5 = drapeau vert (comme SessionState 4 = course dans iRacing)
                 SessionState=4 if info.mGamePhase == 5 else 1,
                 SessionFlags=CAUTION if (info.mGamePhase == 6 or 1 <= _octet(info.mYellowFlagState) <= 6) else 0)
        # --- toutes les voitures (alerte INCIDENT DEVANT)
        pcts, surf, puits = [], [], []
        for x in vehs:
            pcts.append((x.mLapDist / long_m) % 1.0 if long_m else 0.0)
            if x.mPitState == 3 or x.mInGarageStall:
                surf.append(1)                    # dans son emplacement
            elif x.mInPits:
                surf.append(2)                    # voie des puits
            elif x.mTrackEdge > 0 and abs(x.mPathLateral) > x.mTrackEdge + 1.5:
                surf.append(0)                    # hors piste
            else:
                surf.append(3)                    # en piste
            puits.append(bool(x.mInPits))
        v.update(CarIdxLapDistPct=pcts, CarIdxTrackSurface=surf, CarIdxOnPitRoad=puits)
        # --- noms (une fois par seconde suffit)
        modele = _txt(t.mVehicleModel) or _txt(t.mVehicleName)
        self._voiture = modele or "Unknown car"
        self._piste = _txt(info.mTrackName) or "Unknown track"
        self._num, self._pace = {}, set()
        for i, x in enumerate(vehs):
            nom = _txt(x.mVehicleName)
            num = ""
            if "#" in nom:
                num = "".join(ch for ch in nom.split("#", 1)[1] if ch.isdigit())
            self._num[i] = num or str(x.mID)
            if "safety" in _txt(x.mVehicleClass).lower():
                self._pace.add(i)
        self.v = v
        return True

    def _vitesse_roue(self, p, w, vitesse, frein, gaz, lon):
        """Vitesse de la roue (m/s) = rotation x rayon. Le rayon est appris en roulant droit
        sans freiner ; au depart on prend le rayon publie par LMU (en cm)."""
        rot = abs(w.mRotation)
        if self._rayon[p] is None and 15 <= w.mStaticUndeflectedRadius <= 60:
            self._rayon[p] = w.mStaticUndeflectedRadius / 100.0
        if vitesse > 15 and rot > 1 and frein < 0.03 and abs(lon) < 2.0 and gaz < 0.95:
            r = vitesse / rot
            if 0.15 < r < 0.6:
                ancien = self._rayon[p] or r
                self._rayon[p] = ancien + 0.01 * (r - ancien)
        if self._rayon[p] is None:
            return None
        return rot * self._rayon[p]

    # ------------------------------------------------------------- interface commune
    def get(self, nom):
        return self.v.get(nom)

    def voiture_piste(self):
        return self._voiture, self._piste

    def numeros(self):
        return self._num

    def pace_cars(self):
        return self._pace

    def longueur_piste_km(self):
        return self._km if self._km and 0.3 < self._km < 30 else None
