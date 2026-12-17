# -*- coding: utf-8 -*-
"""
Langue de l'affichage (version 0.10) : francais ou anglais.

Les textes sont ecrits en francais dans le code. En anglais, chaque texte est traduit
juste avant d'etre dessine (canvas.create_text) : les calculs ne changent jamais.
1. Phrases exactes (EXACT).
2. Phrases avec des chiffres (MOTIFS, expressions regulieres), dans l'ordre.
3. En anglais, la virgule decimale devient un point : 7,5 -> 7.5.
Le menu du clic droit reste en francais.
"""
import re

EXACT = {
    # Stream Deck (version 0.9.15)
    "Affichage détaillé": "Detailed display",
    "Affichage compact": "Compact display",
    "Affichage banderole": "Banner display",
    "Réservoir inconnu": "Tank size unknown",
    "Hors course : c'est votre quantité": "Off race: it is your amount",
    # saisie au clavier (version 0.9.13)
    "Quantité à ajouter": "Amount to add",
    "Quantité à ajouter au prochain arrêt": "Amount to add at the next stop",
    "Litres": "Liters",
    "Gallons": "Gallons",
    "OK": "OK",
    "Annuler": "Cancel",
    "Calcul de l'overlay": "Overlay calculation",
    "Entrez un nombre (0 ou plus)": "Enter a number (0 or more)",
    "Calcul pas encore prêt": "Calculation not ready yet",
    "Retour au calcul de l'overlay": "Back to the overlay calculation",
    # entete et attente
    "MODE DÉMO · pas iRacing": "DEMO MODE · not iRacing",
    "DÉMO": "DEMO",
    "DÉMO · iRacing": "DEMO · iRacing",            # version 0.9.18
    "pour iRacing": "for iRacing",                 # version 0.9.21
    "DÉMO · pour iRacing": "DEMO · for iRacing",
    "Pit Exit pour iRacing": "Pit Exit for iRacing",
    "DÉMO · PapaBinZ Fuel": "DEMO · PapaBinZ Fuel",
    "iRacing non connecté": "iRacing not connected",
    "non connecté": "not connected",
    "En attente d'iRacing...": "Waiting for iRacing...",
    "Montez dans la voiture": "Get in the car",
    # incident devant (version 0.9.8)
    "INCIDENT DEVANT": "INCIDENT AHEAD",
    # fenetre Pit Exit (version 0.9.20)
    "DÉMO · PapaBinZ Pit Exit": "DEMO · PapaBinZ Pit Exit",
    "DÉMO · Pit Exit": "DEMO · Pit Exit",
    "FENÊTRE D'ARRÊT": "PIT WINDOW",
    "ouverte": "open",
    "un arrêt suffit pour finir": "one stop to finish",
    "trop tôt pour un seul arrêt": "too early for one stop",
    "aucun arrêt": "no stop",
    "carburant suffisant": "enough fuel",
    "puits": "pits",
    "à mesurer au puits": "measure in the pits",
    "Compétiteurs : en attente": "Rivals: waiting",
    "Sortie des puits désactivée": "Pit exit turned off",
    "Pit Exit : fenêtre montrée": "Pit Exit: window shown",
    "Pit Exit : fenêtre cachée": "Pit Exit: window hidden",
    # fin de course au leader (version 0.9.19)
    "TOUR DE PLUS POSSIBLE": "EXTRA LAP POSSIBLE",
    "DEVANT": "AHEAD",
    # carburant
    "À BORD": "ON BOARD",
    "TOURS RESTANTS": "LAPS LEFT",
    "TEMPS RESTANT": "TIME LEFT",
    "TOURS": "LAPS",
    "TEMPS": "TIME",
    "À AJOUTER": "TO ADD",
    "Conso dernier tour": "Last lap fuel",
    "Conso moyenne": "Average fuel",
    "Conso mémoire": "Stored average",
    "Course": "Race",
    "Course terminée": "Race finished",
    "terminée": "finished",
    "chrono de course": "race clock",
    "estimé": "estimated",
    "damier": "checkered",
    "mesure en cours": "measuring",
    "après 1 tour propre": "after 1 clean lap",
    "séance sans fin de course": "session with no race end",
    "Carburant suffisant": "Enough fuel",
    "aucun ajout": "nothing to add",
    "2 arrêts nécessaires": "2 stops needed",
    "jusqu'à l'arrivée": "to the finish",
    "AutoFuel iRacing actif : le désactiver": "iRacing AutoFuel on: turn it off",
    "Essai : en attente du setup": "Practice: waiting for the setup",
    "case carburant décochée": "fuel box unchecked",
    "votre choix": "your choice",
    "Essai : votre quantité": "Practice: your amount",
    "Un autre outil modifie le carburant": "Another tool is changing the fuel",
    # boutons
    "Marge": "Margin",
    "Alerte": "Alert",
    "MANUEL": "MANUAL",
    "Arrêt": "Stop",
    # signal de depart (sans point d'exclamation, comme PIT)
    "RISQUE": "RISK",
    "ATTENTION": "CAUTION",
    # sortie des puits, fenetre, competiteurs
    "Fenêtre d'arrêt": "Pit window",
    "ouverte · un arrêt suffit pour finir": "open · one stop to finish",
    "aucun arrêt nécessaire": "no stop needed",
    "COMPÉTITEURS À VOTRE SORTIE DES PUITS": "RIVALS AT YOUR PIT EXIT",
    "Compétiteurs : en attente de la sortie des puits": "Rivals: waiting for the pit exit",
    "Compétiteurs : classement pas encore connu": "Rivals: standings not known yet",
    # case Arret
    "vide · faites un arrêt au puits pour le mesurer": "empty · make a pit stop to measure it",
    # messages
    "Largeur minimale (place du texte)": "Minimum width (room for the text)",
    "Hauteur minimale (place du texte)": "Minimum height (room for the text)",
    "AUTO : l'overlay règle la boîte noire": "AUTO: the overlay sets the pit box",
    "MANUEL : la boîte noire n'est plus touchée": "MANUAL: the pit box is left alone",
    "Mémoire de consommation effacée": "Fuel memory cleared",
    "Arrêt mesuré effacé": "Measured stop cleared",
    "Envoi à la boîte noire impossible": "Could not send to the pit box",
    "Temps d'arrêt effacé": "Stop time cleared",
    "Sortie des puits : votre classe seulement": "Pit exit: your class only",
    "Sortie des puits : toutes les classes": "Pit exit: all classes",
    "Pneus : repérée seule (après le plein par défaut)": "Tires: found by itself (after fuel by default)",
    "Pneus : pneus après le plein": "Tires: after fuel",
    "Pneus : pneus et plein en même temps": "Tires: at the same time as fuel",
}

# (motif, remplacement), appliques dans l'ordre sur le texte entier
MOTIFS = [
    # bas du panneau et nom de la piste
    (r"^Marge en tours · alerte en tours", "Margin in laps · alert in laps"),
    (r"\(DÉMO\)", "(DEMO)"),
    # boutons - / + de A AJOUTER (version 0.9.9)
    (r"^calcul (\d+) L · correction ([+-]\d+) L$", r"calc \1 L · adjust \2 L"),
    (r"^Correction ([+-]\d+) L$", r"Adjust \1 L"),
    (r"^Correction remise à 0$", "Adjust reset to 0"),
    (r"^Boîte noire : seulement en roulant$", "Pit box: only while driving"),
    # bande SORTIE
    (r"^SORTIE : ", "EXIT: "),
    (r"\bDANS LE TRAFIC\b", "IN TRAFFIC"),
    (r"\bTRAFIC PROCHE\b", "TRAFFIC CLOSE"),
    (r"\bLIBRE\b", "CLEAR"),
    (r"arrêt à mesurer au puits", "stop to measure in the pits"),
    (r"arrêt à mesurer", "stop to measure"),
    (r"repérage de l'entrée et de la sortie", "finding pit entry and exit"),
    (r"temps au tour en mesure", "measuring lap time"),
    (r"derr\. #", "back #"),
    (r"dev\. #", "front #"),
    # competiteurs
    (r"^devant de (\S+) s à votre sortie", r"\1 s ahead at your exit"),
    (r"^derrière de (\S+) s à votre sortie", r"\1 s behind at your exit"),
    (r" · déjà arrêté", " · already pitted"),
    (r"vous êtes en tête de votre classe", "you lead your class"),
    (r"personne derrière vous", "nobody behind you"),
    (r"dans la voie des puits", "in the pit lane"),
    # fenetre d'arret
    (r"^dans (\S+) tours? · trop tôt pour un seul arrêt", r"in \1 laps · too early for one stop"),
    (r"^dans (\S+) tours? · trop tôt", r"in \1 laps · too early"),
    (r"^dans (\S+) tours?$", r"in \1 laps"),
    (r"^in 1 laps\b", "in 1 lap"),
    # case Arret
    (r"^voie ", "lane "),
    (r"\bsans plein\b", "no fuel"),
    (r"\bsans pneus\b", "no tires"),
    (r"\b(\d) pneus\b", r"\1 tires"),
    (r"^arrêt mesuré ", "measured stop "),
    (r"^mesuré : ", "measured: "),
    (r"\bpompe à mesurer\b", "pump to measure"),
    (r"\bpneus à mesurer\b", "tires to measure"),
    (r"\bpompe\b", "pump"),
    (r"\bpneus\b", "tires"),
    # carburant
    (r"^Conso moyenne \((\d+)\)", r"Average fuel (\1)"),
    (r"^Plein ", "Full "),
    (r" tours · au temps$", " laps · timed"),
    (r" tours · aux tours$", " laps · lap race"),
    (r" tours · terminée$", " laps · finished"),
    (r"\btours?\b · ", "laps · "),
    # boite noire (les mots peuvent etre coupes en fin de ligne)
    (r"^Boîte noire : ", "Pit box: "),
    (r"^Boîte : ", "Box: "),
    (r"case décochée", "unchecked"),
    (r"mise à jour au prochain tour", "updated next lap"),
    (r"au prochain tour", "next lap"),
    (r"prochain tour", "next lap"),
    (r"\bconfirmé\b", "confirmed"),
    (r"\bconfir$", "confirm"),
    (r"\(simulé\)", "(simulated)"),
    (r"\(simulé$", "(simulated"),
    (r"^Envoyé : ", "Sent: "),
    (r"^votre quantité · calcul (\d+) L", r"your amount · calc \1 L"),
    (r"^Prochain arrêt : ([\d.,]+) gal = (\d+) L", r"Next stop: \1 gal = \2 L"),
    (r"^Votre quantité : (\d+) L \(case décochée\)", r"Your amount: \1 L (box unchecked)"),
    (r"^Votre quantité : (\d+) L", r"Your amount: \1 L"),
    (r"^Essai : base (\d+) L · setup non touché", r"Practice: base \1 L · setup untouched"),
    (r"^essai : base (\d+) L", r"practice: base \1 L"),
    (r"^base (\d+) L · correction ([+-]\d+) L$", r"base \1 L · adjust \2 L"),
    (r"^Essai : course fictive de (\d+) tours", r"Practice: mock race of \1 laps"),
    (r"^Nouvelle course fictive de (\d+) tours", r"New mock race of \1 laps"),
    # messages
    (r"^Taille (\d+) %", r"Size \1 %"),
    (r"^Hauteur (\d+) % · largeur (\d+) %", r"Height \1 % · width \2 %"),
    (r"^Hauteur (\d+) %", r"Height \1 %"),
    (r"^Largeur (\d+) %", r"Width \1 %"),
    (r"^Opacité ", "Opacity "),
    (r"^Marge de sécurité : (\S+) tour", r"Safety margin: \1 lap"),
    (r"^Alerte à (\d+) tours restants", r"Alert at \1 laps left"),
    (r"^Temps d'arrêt : ", "Stop time: "),
]
_MOTIFS = [(re.compile(m), r) for m, r in MOTIFS]
_DECIMALE = re.compile(r"(\d),(\d)")


def traduire(texte, langue="fr"):
    """Texte affiche dans la langue choisie ('fr' : inchange)."""
    if langue != "en" or not isinstance(texte, str) or not texte:
        return texte
    t = EXACT.get(texte)
    if t is None:
        t = texte
        for motif, rempl in _MOTIFS:
            t = motif.sub(rempl, t)
        t = EXACT.get(t, t)
    return _DECIMALE.sub(r"\1.\2", t)
