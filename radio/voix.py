# -*- coding: utf-8 -*-
"""
PapaBinZ Radio - la voix, sans rien installer et sans Internet.

Voix de Mike : phrases enregistrees (sons : anglais ; sons_fr : francais). Au choix : voix francaise de Windows.

Un petit processus PowerShell (voix.ps1) garde la voix prete. Choix automatique :
voix francaise du Canada, sinon de France, sinon une autre voix francaise.
Sans voix francaise, la radio se tait et la fenetre l'explique : une voix anglaise
qui lit du francais serait incomprehensible.
"""
import array
import base64
import os
import subprocess
import sys
import tempfile
import threading
import time
import wave

import prenom

DOSSIER = os.path.dirname(os.path.abspath(__file__))
WINDOWS = sys.platform.startswith("win")


def b64(t):
    return base64.b64encode(t.encode("utf-8")).decode("ascii")


def txt(b):
    return base64.b64decode(b).decode("utf-8", "replace")


def rang_langue(code):
    """0 = Canada, 1 = France, 2 = autre francais, None = pas du francais. Code SAPI en hexadecimal."""
    codes = []
    for m in str(code or "").split(";"):
        try:
            codes.append(int(m, 16))
        except ValueError:
            pass
    rangs = [0 if c == 0x0C0C else 1 if c == 0x040C else 2 for c in codes if c & 0x3FF == 0x0C]
    return min(rangs) if rangs else None


def duree(chemin):
    with wave.open(chemin) as w:
        return w.getnframes() / float(w.getframerate())


def au_volume(chemin, volume):
    """Le son au volume demande : copie dans le dossier temporaire de Windows, faite une seule fois."""
    if volume >= 100:
        return chemin
    d = os.path.join(tempfile.gettempdir(), "papabinz_radio", str(int(volume)),
                     os.path.basename(os.path.dirname(chemin)))
    copie = os.path.join(d, os.path.basename(chemin))
    if os.path.exists(copie) and os.path.getmtime(copie) >= os.path.getmtime(chemin):
        return copie
    os.makedirs(d, exist_ok=True)
    with wave.open(chemin) as w:
        p, a = w.getparams(), array.array("h", w.readframes(w.getnframes()))
    k = volume / 100.0
    with wave.open(copie, "wb") as w:
        w.setparams(p)
        w.writeframes(array.array("h", (int(x * k) for x in a)).tobytes())
    return copie


class Voix:
    def __init__(self, reglages, diag=print, commande=None):
        self.r, self.diag, self.commande = reglages, diag, commande
        self.voix, self.sorties = [], []         # [(numero, nom, rang)] et [(numero, nom)]
        self.etat = "demarrage"                  # demarrage / prete / sans_francais / erreur
        self.nom = ""
        self.parle = False
        self.lecteur = False                     # pret a jouer les phrases enregistrees
        self.secours = False                     # lecture simple de Windows si le lecteur refuse
        self.noms_rates = set()                  # (nom, langue) que Windows n'a pas pu dire
        self._son = None
        self._fin_secours = 0.0
        self._p = None
        self._t_dit = self._t_reponse = 0.0
        self._verrou = threading.Lock()
        threading.Thread(target=self._vivre, daemon=True).start()

    # ------------------------------------------------------------ processus
    def _vivre(self):
        cmd = self.commande
        if not cmd:
            if not WINDOWS:
                self.etat = "erreur"
                return
            ps = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"),
                              r"System32\WindowsPowerShell\v1.0\powershell.exe")
            cmd = [ps, "-NoLogo", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                   os.path.join(DOSSIER, "voix.ps1")]
        for essai in range(4):                   # la voix redemarre si elle s'arrete toute seule
            try:
                self._p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                           stderr=subprocess.DEVNULL,
                                           creationflags=0x08000000 if WINDOWS else 0)
                self.voix, self.sorties = [], []
                for ligne in self._p.stdout:
                    self._recevoir(ligne.decode("ascii", "replace").strip())
            except Exception as e:
                self.diag(f"Voix : {e!r}")
            self.parle = self.lecteur = False
            if self.etat == "fin":
                return
            self.etat = "erreur"
            self.diag(f"Voix arretee (essai {essai + 1})")
            time.sleep(2.0)

    def _envoyer(self, ligne):
        try:
            with self._verrou:
                self._p.stdin.write((ligne + "\n").encode("ascii"))
                self._p.stdin.flush()
            return True
        except Exception:
            return False

    def _recevoir(self, l):
        m = l.split("|")
        self._t_reponse = time.time()
        if m[0] == "VOIX" and len(m) == 4:
            self.voix.append((int(m[1]), txt(m[3]), rang_langue(m[2])))
        elif m[0] == "SORTIE":
            self.sorties.append((int(m[1]), txt(m[2])))
        elif m[0] == "PRET":
            self.diag("Voix trouvees : " + ("; ".join(f"{n} (francais : {'oui' if r is not None else 'non'})"
                                                      for _i, n, r in self.voix) or "aucune"))
            self.lecteur = True
            self.regler()
            self._candidates = [v[0] for v in self._classees()]
            self._essayer()
        elif m[0] == "CHOISI":
            self.nom = next((n for i, n, _r in self.voix if i == int(m[1])), "")
            self.regler()
            self.etat = "prete"
            self.diag("Voix choisie : " + self.nom)
        elif m[0] == "ETAT":
            if time.time() - self._t_dit > 0.15 and not self._fin_secours:
                self.parle = m[1] == "1"
        elif m[0] == "NOM" and len(m) == 5:
            nom, brut = txt(m[2]), txt(m[3])
            try:
                if m[4] != "1":
                    raise OSError("aucune voix de Windows n'a pu dire le nom")
                prenom.finir(brut, prenom.de_windows(nom, m[1]))
                self.diag(f"Nom enregistre avec la voix de Windows ({m[1]})")
            except Exception as e:
                self.noms_rates.add((nom, m[1]))
                self.diag(f"Nom non enregistre ({m[1]}) : {e}")
            finally:
                try:
                    os.remove(brut)
                except OSError:
                    pass
        elif m[0] == "RATE":
            self.diag(f"Voix, commande {m[1]} refusee : {txt(m[2])}")
            if m[1] == "CHOIX":
                self._essayer()
            elif m[1] in ("DIRE", "URGENT"):
                self.parle = False
            elif m[1] in ("JOUER", "JOUERU"):
                self.secours = True
                self.diag("Lecture de secours : haut-parleur par defaut de Windows")
                self.parle = bool(self._son and self._jouer_secours(self._son))
        elif m[0] == "ERREUR":
            self.diag("Voix : " + txt(m[1]))

    def francaises(self):
        return sorted((v for v in self.voix if v[2] is not None), key=lambda v: v[2])

    def _classees(self):
        voulue = self.r.get("nom_voix")
        return sorted(self.francaises(), key=lambda v: v[1] != voulue)

    def _essayer(self):
        """Essaie les voix francaises une par une : certaines refusent d'etre utilisees."""
        if self._candidates:
            self._envoyer(f"CHOIX|{self._candidates.pop(0)}")
        else:
            self.etat = "sans_francais"

    # ------------------------------------------------------------ commandes
    def choisir(self, numero, nom):
        self.r["nom_voix"] = nom
        self._candidates = [numero] + [v[0] for v in self.francaises() if v[0] != numero]
        self._essayer()

    def choisir_sortie(self, numero, nom):
        self.r["nom_sortie"] = nom
        self._envoyer(f"SON|{numero}")

    def regler(self):
        self._envoyer(f"VOLUME|{int(self.r.get('volume', 100))}")
        self._envoyer(f"VITESSE|{int(self.r.get('vitesse', 1))}")
        for i, n in self.sorties:
            if n == self.r.get("nom_sortie"):
                self._envoyer(f"SON|{i}")

    def dire(self, texte, urgent=False):
        if self.etat != "prete":
            return False
        self._t_dit = time.time()
        self.parle = True
        return self._envoyer(("URGENT|" if urgent else "DIRE|") + b64(texte))

    def jouer(self, chemin, urgent=False):
        """Joue une phrase enregistree ; urgent = coupe celle en cours."""
        try:
            son = self._son = au_volume(chemin, int(self.r.get("volume", 100)))
            if not os.path.exists(son):
                raise OSError("fichier absent : " + son)
        except Exception as e:
            self.diag(f"Son illisible : {e!r}")
            return False
        self._t_dit, self._fin_secours, self.parle = time.time(), 0.0, True
        if self.lecteur and not self.secours:
            if self._envoyer(("JOUERU|" if urgent else "JOUER|") + b64(son)):
                return True
        self.parle = self._jouer_secours(son)
        return self.parle

    def _jouer_secours(self, son):
        try:
            import winsound
            winsound.PlaySound(son, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
            self._fin_secours = time.time() + duree(son)
            return True
        except Exception as e:
            self.diag(f"Lecture de secours impossible : {e!r}")
            return False

    def couper(self):
        self._envoyer("COUPER")
        if self._fin_secours:
            self._fin_secours = 0.0
            self.parle = False
            try:
                import winsound
                winsound.PlaySound(None, 0)
            except Exception:
                pass

    def suivre(self):
        """A appeler souvent : demande si la phrase est finie (au plus 15 s par phrase)."""
        if self._fin_secours:
            if time.time() >= self._fin_secours:
                self._fin_secours, self.parle = 0.0, False
        elif self.parle:
            if time.time() - self._t_dit > 15:
                self.parle = False
            else:
                self._envoyer("ETAT")

    def preparer_nom(self, nom):
        """Fait dire par la voix de Windows un nom que Mike n'a pas. Rend False si la voix n'est pas prete."""
        ok = True
        for langue in prenom.LANGUES:
            if prenom.propre(nom) and not prenom.son(nom, langue):
                self.noms_rates.discard((nom, langue))
                brut = os.path.join(tempfile.gettempdir(), f"papabinz_nom_{langue}.wav")
                ok = self.lecteur and self._envoyer(f"NOM|{langue}|{b64(nom)}|{b64(brut)}") and ok
        return bool(ok)

    def fermer(self):
        self.etat = "fin"
        self.couper()
        self._envoyer("FIN")
