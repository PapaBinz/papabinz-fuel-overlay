# -*- coding: utf-8 -*-
"""
Langue de l'affichage (version iRacing 0.14, version LMU 0.2) : anglais (par defaut) ou italien.

Les textes sont ecrits en anglais dans le code. En italien, chaque texte est traduit
juste avant d'etre dessine (canvas.create_text) : les calculs ne changent jamais.
1. Phrases exactes (EXACT_IT).
2. Phrases avec des chiffres (MOTIFS_IT, expressions regulieres), dans l'ordre.
Les alertes vocales passent aussi en italien, si Windows a une voix italienne installee
(sinon elles restent en anglais). Le menu du clic droit reste en anglais.
"""
import re

LANGUES = ("en", "it")

EXACT_IT = {
    # entete et attente
    "for iRacing": "per iRacing",
    "Waiting for iRacing...": "In attesa di iRacing...",
    "MUTE": "MUTO",
    "SOUND": "AUDIO",
    # pneus
    "FL": "AS", "FR": "AD", "RL": "PS", "RR": "PD",
    "EXT": "EST", "INT": "INT",
    "IN THE PITS": "AI BOX",
    "IN THE PITS · iRacing reading": "AI BOX · lettura iRacing",
    "IN THE RED": "IN ROSSO",
    "change at the next stop": "cambiare alla prossima sosta",
    "before red": "prima del rosso",
    "laps: --": "giri: --",
    "after 1 full lap": "dopo 1 giro completo",
    "LOCK-UP": "BLOCCO",
    "WHEELSPIN": "PATTINA",
    "Tread °C bands: real after the 1st stop": "Fasce °C battistrada: reali dopo la 1ª sosta",
    "Not calibrated": "Non calibrato",
    "Provisional (1 lap)": "Provvisorio (1 giro)",
    # incident devant
    "INCIDENT": "INCIDENTE",
    "AHEAD": "AVANTI",
    # degats et appui
    "DOWNFORCE LOSS": "PERDITA DI CARICO",
    "FRONT + REAR": "ANT + POST",
    "FRONT": "ANTERIORE",
    "REAR": "POSTERIORE",
    "FRONT + REAR DOWNFORCE LOSS": "PERDITA DI CARICO ANT + POST",
    "FRONT DOWNFORCE LOSS": "PERDITA DI CARICO ANTERIORE",
    "REAR DOWNFORCE LOSS": "PERDITA DI CARICO POSTERIORE",
    "estimated from ride height": "stimata dall'altezza da terra",
    "Downforce: no ride height data": "Carico: niente dati di altezza",
    "Downforce: learned": "Carico: appreso",
    # messages
    "Sound alerts off": "Avvisi sonori disattivati",
    "Sound alerts on": "Avvisi sonori attivati",
    "Incident warning on": "Avviso incidente attivato",
    "Incident warning off": "Avviso incidente disattivato",
    "Damage and downforce loss on": "Danni e perdita di carico attivati",
    "Damage and downforce loss off": "Danni e perdita di carico disattivati",
    "Impact zones cleared": "Zone d'impatto cancellate",
    "Calibration cleared": "Calibrazione cancellata",
    "Stop without an iRacing reading": "Sosta senza lettura di iRacing",
    # version LMU 0.2 : textes propres a Le Mans Ultimate
    "Waiting for LMU...": "In attesa di LMU...",
    "DEMO MODE · not LMU": "MODALITÀ DEMO · non LMU",
    "LMU not connected": "LMU non connesso",
    "not connected": "non connesso",
    "Live LMU wear": "Usura LMU in diretta",
    "Live · saved wear rate": "In diretta · usura salvata",
    "measured from LMU downforce": "misurata dal carico LMU",
    "IN THE PITS · LMU reading": "AI BOX · lettura LMU",
    "Language: English": "Language: English",
    "Lingua: italiano": "Lingua: italiano",
}

_ZONES = {"FRONT L": "ANT SX", "FRONT R": "ANT DX", "REAR L": "POST SX", "REAR R": "POST DX",
          "FRONT": "ANT", "REAR": "POST", "LEFT": "SX", "RIGHT": "DX"}
_FORCES = {"light": "leggero", "medium": "medio", "heavy": "forte"}

MOTIFS_IT = [
    # degats : « FRONT L HIT (medium) +1 · PIT REQUIRED »
    (r"^(FRONT L|FRONT R|REAR L|REAR R|FRONT|REAR|LEFT|RIGHT) HIT \((light|medium|heavy)\)",
     lambda m: f"COLPO {_ZONES[m.group(1)]} ({_FORCES[m.group(2)]})"),
    (r"^DAMAGE · ", "DANNI · "),
    (r"\bPIT REQUIRED\b", "BOX OBBLIGATORIO"),
    (r"\bREPAIR AVAILABLE\b", "RIPARAZIONE DISPONIBILE"),
    (r"^Repair (\d+) s", r"Riparazione \1 s"),
    (r"\boptional (\d+) s", r"opzionale \1 s"),
    (r"\bfast repairs: ", "riparazioni rapide: "),
    (r"^Downforce: learning (\d+) %", r"Carico: apprendimento \1 %"),
    # piste, relais, calibration
    (r"\bTrack (-?\d+)°C", r"Pista \1°C"),
    (r"^Stint (\d+) laps · ", r"Stint \1 giri · "),
    (r"^Stint: 1 lap$", "Stint: 1 giro"),
    (r"^Stint: (\d+) laps$", r"Stint: \1 giri"),
    (r"^Stint 1 giri · ", "Stint 1 giro · "),
    (r"^~ (\d+) laps$", r"~ \1 giri"),
    (r"^~ 1 giri$", "~ 1 giro"),
    (r"^Calibrated \(1 stop\)", "Calibrato (1 sosta)"),
    (r"^Calibrated \((\d+) stops\)", r"Calibrato (\1 soste)"),
    # categorie de voiture (bas du panneau)
    (r"^Prototype · ", "Prototipo · "),
    (r"^Single-seater · ", "Monoposto · "),
    # messages
    (r"^Opacity (\d+) %", r"Opacità \1 %"),
    (r"^Size (\d+) %", r"Dimensione \1 %"),
    (r"^Recalibrated: max gap ", "Ricalibrato: scarto max "),
    (r"^Outline: ", "Sagoma: "),
    (r"\(DEMO\)", "(DEMO)"),
    # version LMU 0.2
    (r"^Live · 1 lap measured$", "In diretta · 1 giro misurato"),
    (r"^Live · (\d+) laps measured$", r"In diretta · \1 giri misurati"),
    (r"^PUNCTURE (.+)$", lambda m: "FORATURA " + " + ".join(_ZONES.get(z, z) for z in m.group(1).split(" + "))),
]
_MOTIFS_IT = [(re.compile(m), r) for m, r in MOTIFS_IT]


def traduire(texte, langue="en"):
    """Texte affiche dans la langue choisie ('en' : inchange)."""
    if langue != "it" or not isinstance(texte, str) or not texte:
        return texte
    t = EXACT_IT.get(texte)
    if t is None:
        t = texte
        for motif, rempl in _MOTIFS_IT:
            t = motif.sub(rempl, t)
        t = EXACT_IT.get(t, t)
    # en italien, la virgule decimale : 12.5 % -> 12,5 %
    return re.sub(r"(\d)\.(\d)", r"\1,\2", t)


# ------------------------------------------------------------ voix
_NOMS_IT = {"front left": "anteriore sinistra", "front right": "anteriore destra",
            "rear left": "posteriore sinistra", "rear right": "posteriore destra"}

VOIX_IT = [
    (r"^Test\. Front right tyre, 48 percent\. Front right tyre overheating\.$",
     "Prova. Gomma anteriore destra, 48 percento. Gomma anteriore destra surriscaldata."),
    (r"^(front left|front right|rear left|rear right) tyre overheating, (\d+) degrees$",
     lambda m: f"Gomma {_NOMS_IT[m.group(1)]} surriscaldata, {m.group(2)} gradi"),
    (r"^(front left|front right|rear left|rear right) tyre, (\d+) percent$",
     lambda m: f"Gomma {_NOMS_IT[m.group(1)]}, {m.group(2)} percento"),
    (r"^Tyres up to temperature$", "Gomme in temperatura"),
    (r"^Cold tyres, careful$", "Gomme fredde, attenzione"),
]
_VOIX_IT = [(re.compile(m, re.I), r) for m, r in VOIX_IT]


def traduire_voix(texte):
    """Phrase dite par la voix, en italien (inchangee si elle n'est pas connue)."""
    for motif, rempl in _VOIX_IT:
        if motif.search(texte):
            return motif.sub(rempl, texte)
    return texte
