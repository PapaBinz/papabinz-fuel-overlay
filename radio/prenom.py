# -*- coding: utf-8 -*-
"""
PapaBinZ Radio - le nom du pilote.

Les phrases de Mike sont enregistrees d'avance. Son nom est un petit son joue juste avant la phrase :
  - prenom courant : deja enregistre avec la voix de Mike (sons/nom_*.wav, sons_fr/nom_*.wav) ;
  - autre nom : dit une fois par la voix de Windows, garde dans le dossier prenoms. Rien ne passe par Internet.
"""
import array
import os
import re
import unicodedata
import wave

DOSSIER = os.path.dirname(os.path.abspath(__file__))
LANGUES = {"en": "sons", "fr": "sons_fr"}
LONGUEUR = 24


def propre(nom):
    """Lettres, chiffres, espace, apostrophe, point et trait d'union seulement."""
    nom = "".join(c for c in str(nom or "") if c.isalnum() or c in " -'’.")
    return re.sub(r"\s+", " ", nom).strip(" -'’.")[:LONGUEUR].strip()


def cle(nom):
    return "nom_" + "".join(c for c in unicodedata.normalize("NFD", propre(nom).lower()) if c.isalnum())


def de_mike(nom, langue):
    p = os.path.join(DOSSIER, LANGUES[langue], cle(nom) + ".wav")
    return p if len(cle(nom)) > 4 and os.path.exists(p) else None


def de_windows(nom, langue):
    """Le nom exact compte ici : « Zoe » et « Zoé » ne se disent pas pareil."""
    code = "".join(c if c.isascii() and c.isalnum() else f"_{ord(c):x}" for c in propre(nom).lower())
    return os.path.join(DOSSIER, "prenoms", langue, "win_" + code + ".wav")


def son(nom, langue):
    """Le son de ce nom, ou None s'il n'existe pas (encore)."""
    if not propre(nom):
        return None
    p = de_mike(nom, langue) or de_windows(nom, langue)
    return p if os.path.exists(p) else None


def finir(brut, but):
    """Coupe les silences, met au niveau de la voix de Mike et ajoute une courte pause."""
    with wave.open(brut) as w:
        if (w.getnchannels(), w.getsampwidth(), w.getframerate()) != (1, 2, 24000):
            raise ValueError("format de son inattendu")
        a = array.array("h", w.readframes(w.getnframes()))
    fort = [i for i, x in enumerate(a) if abs(x) > 260]
    if not fort:
        raise ValueError("son vide")
    a = a[max(0, fort[0] - 720):fort[-1] + 1200]
    voix = [x * x for x in a if abs(x) > 650] or [1]
    k = min(0.16 * 32767 / (sum(voix) / len(voix)) ** 0.5, 0.85 * 32767 / max(abs(x) for x in a))
    os.makedirs(os.path.dirname(but), exist_ok=True)
    with wave.open(but + ".tmp", "wb") as w:
        w.setparams((1, 2, 24000, 0, "NONE", ""))
        w.writeframes(array.array("h", (int(x * k) for x in a)).tobytes() + b"\0\0" * 1200)
    os.replace(but + ".tmp", but)
