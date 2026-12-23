# -*- coding: utf-8 -*-
"""
Verification des mises a jour (Fuel 0.9.27, Tire/Damage 0.20, Wind & Draft 0.1, Race Engineer 0.2.1).

Au plus une fois par jour, demande a GitHub la liste des versions publiees du depot
PapaBinz/papabinz-fuel-overlay et garde seulement celles de CET overlay (prefixe de l'etiquette) :
  Fuel        : v0.9.27, v0.9.28...
  Tire/Damage : tire-v0.20, tire-v0.21...
  Wind & Draft: wind-v0.1, wind-v0.2...
  Race Engineer: engineer-v0.2.1, engineer-v0.2.2...
Si une version plus recente existe, l'overlay affiche un message et le menu du clic droit
ouvre la page de telechargement dans le navigateur.

- Rien n'est telecharge ni installe automatiquement : l'utilisateur decide.
- Rien n'est envoye a iRacing ; aucune donnee personnelle n'est envoyee a GitHub
  (une simple demande publique, comme ouvrir la page dans un navigateur).
- Sans internet : aucune erreur, aucun message.
- Desactivable dans le menu du clic droit.
"""
import json
import re
import threading
import time
import urllib.request
import webbrowser

DEPOT = "PapaBinz/papabinz-fuel-overlay"
API = f"https://api.github.com/repos/{DEPOT}/releases?per_page=50"
PAGE = f"https://github.com/{DEPOT}/releases"
UN_JOUR = 24 * 3600


def numeros(version):
    """'0.9.27' -> (0, 9, 27) ; None si illisible."""
    try:
        return tuple(int(x) for x in str(version).strip().lstrip("v").split("."))
    except ValueError:
        return None


class VerifMaj:
    """motif : expression reguliere de l'etiquette, avec la version entre parentheses,
    par exemple r"^v(\\d+(?:\\.\\d+)+)$" pour le Fuel ou r"^tire-v(\\d+(?:\\.\\d+)+)$" pour Tire/Damage."""

    def __init__(self, version, motif, reglages):
        self.version = version
        self.motif = re.compile(motif)
        self.r = reglages                  # section "mise_a_jour" de config.json (modifiee sur place)
        self.r.setdefault("actif", True)
        self.r.setdefault("derniere_verif", 0)
        self.resultat = None               # (version, adresse) quand une version plus recente est trouvee
        self._fini = False

    # ------------------------------------------------------------ etat
    def disponible(self):
        """(version, adresse) si une version plus recente que celle-ci est connue, sinon None."""
        v, url = self.r.get("version_dispo"), self.r.get("adresse")
        if self.r.get("actif") and v and numeros(v) and numeros(self.version) \
                and numeros(v) > numeros(self.version):
            return v, url or PAGE
        return None

    def ouvrir_page(self):
        d = self.disponible()
        webbrowser.open(d[1] if d else PAGE)

    # ------------------------------------------------------------ verification (en arriere-plan)
    def lancer(self, force=False):
        """Demarre la verification si elle est permise (une fois par jour, sauf force)."""
        if not self.r.get("actif"):
            return False
        if not force and time.time() - float(self.r.get("derniere_verif") or 0) < UN_JOUR:
            return False
        self._fini = False
        threading.Thread(target=self._verifier, daemon=True).start()
        return True

    def termine(self):
        """True une seule fois, quand la verification en arriere-plan vient de finir."""
        if self._fini:
            self._fini = False
            return True
        return False

    def _verifier(self):
        try:
            req = urllib.request.Request(API, headers={"User-Agent": "PapaBinZ-Overlay",
                                                       "Accept": "application/vnd.github+json"})
            with urllib.request.urlopen(req, timeout=6) as rep:
                versions = json.loads(rep.read().decode("utf-8"))
            meilleure = None
            for v in versions:
                if v.get("draft") or v.get("prerelease"):
                    continue
                m = self.motif.match(v.get("tag_name", ""))
                n = numeros(m.group(1)) if m else None
                if n and (meilleure is None or n > meilleure[0]):
                    meilleure = (n, m.group(1), v.get("html_url") or PAGE)
            self.r["derniere_verif"] = int(time.time())
            if meilleure:
                self.r["version_dispo"], self.r["adresse"] = meilleure[1], meilleure[2]
        except Exception:
            pass                           # pas d'internet ou GitHub indisponible : on reessaiera demain
        self._fini = True
