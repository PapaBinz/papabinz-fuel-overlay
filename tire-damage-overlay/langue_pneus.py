# -*- coding: utf-8 -*-
"""
Langue de l'affichage (version 0.14) : anglais (par defaut) ou italien ; francais depuis la version 0.16.

Les textes sont ecrits en anglais dans le code. En italien, chaque texte est traduit
juste avant d'etre dessine (canvas.create_text) : les calculs ne changent jamais.
1. Phrases exactes (EXACT_IT).
2. Phrases avec des chiffres (MOTIFS_IT, expressions regulieres), dans l'ordre.
Les alertes vocales passent aussi en italien, si Windows a une voix italienne installee
(sinon elles restent en anglais). Le menu du clic droit reste en anglais.
"""
import re

LANGUES = ("en", "it", "fr")

EXACT_IT = {
    "Updates: check on": "Aggiornamenti: controllo attivo",
    "Updates: check off": "Aggiornamenti: controllo spento",
    "Position locked": "Posizione bloccata",
    "Position unlocked: drag to move": "Posizione libera: trascina per spostare",
    "Position locked: right-click to unlock": "Posizione bloccata: clic destro per sbloccarla",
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
]
# version 0.19 : « FRONT DOWNFORCE LOSS -35 % »
MOTIFS_IT.insert(0, (r"^(FRONT \+ REAR|FRONT|REAR) DOWNFORCE LOSS(?= -)",
                      lambda m: EXACT_IT[m.group(0)]))
MOTIFS_IT.insert(0, (r"^New version ([\d.]+) available \(right-click\)$", r"Nuova versione \1 disponibile (clic destro)"))   # version 0.20
_MOTIFS_IT = [(re.compile(m), r) for m, r in MOTIFS_IT]


# ======================================================= francais (version 0.16)
EXACT_FR = {
    # entete et attente
    "for iRacing": "pour iRacing",
    "DEMO · PapaBinZ Tire/Damage": "DÉMO · PapaBinZ Tire/Damage",
    "Waiting for iRacing...": "En attente d'iRacing...",
    "MUTE": "MUET",
    "SOUND": "SON",
    # pneus
    "FL": "AVG", "FR": "AVD", "RL": "ARG", "RR": "ARD",
    "EXT": "EXT", "INT": "INT",
    "IN THE PITS": "AU PUITS",
    "IN THE PITS · iRacing reading": "AU PUITS · lecture iRacing",
    "IN THE RED": "DANS LE ROUGE",
    "change at the next stop": "à changer au prochain arrêt",
    "before red": "avant le rouge",
    "laps: --": "tours : --",
    "after 1 full lap": "après 1 tour complet",
    "LOCK-UP": "BLOCAGE",
    "WHEELSPIN": "PATINAGE",
    "Tread °C bands: real after the 1st stop": "Bandes °C de la gomme : réelles après le 1er arrêt",
    "Not calibrated": "Pas calibré",
    "Provisional (1 lap)": "Provisoire (1 tour)",
    # incident devant
    "INCIDENT": "INCIDENT",
    "AHEAD": "DEVANT",
    # degats et appui
    "DOWNFORCE LOSS": "PERTE D'APPUI",
    "FRONT + REAR": "AVANT + ARRIÈRE",
    "FRONT": "AVANT",
    "REAR": "ARRIÈRE",
    "FRONT + REAR DOWNFORCE LOSS": "PERTE D'APPUI AVANT + ARRIÈRE",
    "FRONT DOWNFORCE LOSS": "PERTE D'APPUI AVANT",
    "REAR DOWNFORCE LOSS": "PERTE D'APPUI ARRIÈRE",
    "estimated from ride height": "estimée par la hauteur de caisse",
    "Downforce: no ride height data": "Appui : pas de données de hauteur",
    "Downforce: learned": "Appui : appris",
    # messages
    "Sound alerts off": "Alertes sonores coupées",
    "Sound alerts on": "Alertes sonores activées",
    "Incident warning on": "Alerte incident activée",
    "Incident warning off": "Alerte incident coupée",
    "Damage and downforce loss on": "Dégâts et perte d'appui activés",
    "Damage and downforce loss off": "Dégâts et perte d'appui coupés",
    "Impact zones cleared": "Zones d'impact effacées",
    "Calibration cleared": "Calibration effacée",
    "Stop without an iRacing reading": "Arrêt sans lecture d'iRacing",
    "Language: English": "Language: English",
    "Lingua: italiano": "Lingua: italiano",
    "Langue : français": "Langue : français",
    "Updates: check on": "Mises à jour : vérification activée",
    "Updates: check off": "Mises à jour : vérification désactivée",
    "Position locked": "Position verrouillée",
    "Position unlocked: drag to move": "Position libre : glissez pour déplacer",
    "Position locked: right-click to unlock": "Position verrouillée : clic droit pour la libérer",
    "Tablet: off": "Tablette : désactivée",
    "Tablet: port in use": "Tablette : port déjà utilisé",
}

_ZONES_FR = {"FRONT L": "AVANT G", "FRONT R": "AVANT D", "REAR L": "ARRIÈRE G", "REAR R": "ARRIÈRE D",
             "FRONT": "AVANT", "REAR": "ARRIÈRE", "LEFT": "GAUCHE", "RIGHT": "DROITE"}
_FORCES_FR = {"light": "léger", "medium": "moyen", "heavy": "fort"}

MOTIFS_FR = [
    # degats : « FRONT L HIT (medium) +1 · PIT REQUIRED »
    (r"^(FRONT L|FRONT R|REAR L|REAR R|FRONT|REAR|LEFT|RIGHT) HIT \((light|medium|heavy)\)",
     lambda m: f"CHOC {_ZONES_FR[m.group(1)]} ({_FORCES_FR[m.group(2)]})"),
    (r"^DAMAGE · ", "DÉGÂTS · "),
    (r"\bPIT REQUIRED\b", "ARRÊT OBLIGATOIRE"),
    (r"\bREPAIR AVAILABLE\b", "RÉPARATION POSSIBLE"),
    (r"^Repair (\d+) s", r"Réparation \1 s"),
    (r"\boptional (\d+) s", r"optionnelle \1 s"),
    (r"\bfast repairs: ", "réparations rapides : "),
    (r"^Downforce: learning (\d+) %", r"Appui : apprentissage \1 %"),
    # piste, relais, calibration
    (r"\bTrack (-?\d+)°C", r"Piste \1°C"),
    (r"^Stint (\d+) laps · ", r"Relais \1 tours · "),
    (r"^Stint: ([01]) laps?$", r"Relais : \1 tour"),
    (r"^Stint: (\d+) laps$", r"Relais : \1 tours"),
    (r"^Relais 1 tours · ", "Relais 1 tour · "),
    (r"^~ (\d+) laps$", r"~ \1 tours"),
    (r"^~ ([01]) tours$", r"~ \1 tour"),
    (r"^Calibrated \(1 stop\)", "Calibré (1 arrêt)"),
    (r"^Calibrated \((\d+) stops\)", r"Calibré (\1 arrêts)"),
    # categorie de voiture (bas du panneau)
    (r"^Prototype · ", "Prototype · "),
    (r"^Single-seater · ", "Monoplace · "),
    # messages
    (r"^Opacity (\d+) %", r"Opacité \1 %"),
    (r"^Size (\d+) %", r"Taille \1 %"),
    (r"^Recalibrated: max gap ", "Recalibré : écart max "),
    (r"^Outline: ", "Silhouette : "),
    (r"^Tablet: ", "Tablette : "),
    (r"\(DEMO\)", "(DÉMO)"),
]
# version 0.19 : « FRONT DOWNFORCE LOSS -35 % »
MOTIFS_FR.insert(0, (r"^(FRONT \+ REAR|FRONT|REAR) DOWNFORCE LOSS(?= -)",
                      lambda m: EXACT_FR[m.group(0)]))
MOTIFS_FR.insert(0, (r"^New version ([\d.]+) available \(right-click\)$", r"Nouvelle version \1 disponible (clic droit)"))   # version 0.20
_MOTIFS_FR = [(re.compile(m), r) for m, r in MOTIFS_FR]


def traduire(texte, langue="en"):
    """Texte affiche dans la langue choisie ('en' : inchange, 'it' : italien, 'fr' : francais)."""
    if langue not in ("it", "fr") or not isinstance(texte, str) or not texte:
        return texte
    exact, motifs = (EXACT_IT, _MOTIFS_IT) if langue == "it" else (EXACT_FR, _MOTIFS_FR)
    t = exact.get(texte)
    if t is None:
        t = texte
        for motif, rempl in motifs:
            t = motif.sub(rempl, t)
        t = exact.get(t, t)
    # en italien et en francais, la virgule decimale : 12.5 % -> 12,5 % (pas dans une adresse web)
    if "http" in t or "version" in t.lower() or re.search(r"\d+\.\d+\.\d+", t):
        return t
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


_NOMS_FR = {"front left": "avant gauche", "front right": "avant droit",
            "rear left": "arrière gauche", "rear right": "arrière droit"}

VOIX_FR = [
    (r"^Test\. Front right tyre, 48 percent\. Front right tyre overheating\.$",
     "Essai. Pneu avant droit, 48 pour cent. Pneu avant droit en surchauffe."),
    (r"^(front left|front right|rear left|rear right) tyre overheating, (\d+) degrees$",
     lambda m: f"Pneu {_NOMS_FR[m.group(1)]} en surchauffe, {m.group(2)} degrés"),
    (r"^(front left|front right|rear left|rear right) tyre, (\d+) percent$",
     lambda m: f"Pneu {_NOMS_FR[m.group(1)]}, {m.group(2)} pour cent"),
    (r"^Tyres up to temperature$", "Pneus en température"),
    (r"^Cold tyres, careful$", "Pneus froids, attention"),
]
_VOIX_FR = [(re.compile(m, re.I), r) for m, r in VOIX_FR]


def traduire_voix(texte, langue="it"):
    """Phrase dite par la voix, en italien ou en francais (inchangee si elle n'est pas connue)."""
    for motif, rempl in (_VOIX_FR if langue == "fr" else _VOIX_IT):
        if motif.search(texte):
            return motif.sub(rempl, texte)
    return texte
