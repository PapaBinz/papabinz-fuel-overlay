"""PapaBinZ Fuel Overlay - touches pneus et options du puits (version 0.9.17).

Utilise par le profil Stream Deck « PapaBinZ Puits » (page 2 de la photo du pilote).
Tout passe par la commande officielle du SDK d'iRacing (pit_command), comme le carburant :
iRacing coche ou decoche les cases de la boite noire, exactement comme avec les macros #lf, #ws...
Rien n'est lu dans la memoire cachee et rien ne touche au volant ni aux pedales.

Bits de PitSvFlags (irsdk_PitSvFlags) :
  0x01 pneu AVG, 0x02 AVD, 0x04 ARG, 0x08 ARD, 0x10 carburant, 0x20 tear-off, 0x40 reparation rapide.

Le SDK n'a pas de commande pour decocher un seul pneu. Pour enlever un pneu, on decoche les
quatre (clear_tires) puis on recoche les autres en gardant leur pression (0 = pression actuelle).
"""

PNEUS = [            # (nom, bit, commande, variable de pression, texte)
    ("avg", 0x01, "lf", "PitSvLFP", "AVG"),
    ("avd", 0x02, "rf", "PitSvRFP", "AVD"),
    ("arg", 0x04, "lr", "PitSvLRP", "ARG"),
    ("ard", 0x08, "rr", "PitSvRRP", "ARD"),
]
TEAR_OFF = 0x20
REPARATION = 0x40
PSI_KPA = 6.894757


class CommandesPneus:
    def __init__(self, src, cfg):
        self.src = src
        self.cfg = cfg            # section "pneus" de config.json

    # ------------------------------------------------------------- lecture
    def _flags(self):
        try:
            return int(self.src.get("PitSvFlags") or 0)
        except (TypeError, ValueError):
            return 0

    def _pression(self, var):
        try:
            v = float(self.src.get(var) or 0.0)
            return v if v > 0 else None
        except (TypeError, ValueError):
            return None

    def _cocher(self, pneus_gardes):
        """Laisse exactement ces pneus coches (pression actuelle gardee)."""
        self.src.pit_command("clear_tires", 0)
        for nom, _b, cmd, _v, _t in PNEUS:
            if nom in pneus_gardes:
                self.src.pit_command(cmd, 0)

    def _coches(self):
        f = self._flags()
        return [nom for nom, b, _c, _v, _t in PNEUS if f & b]

    # ------------------------------------------------------------- actions
    def action(self, nom):
        """Execute une touche. Retourne le texte a montrer dans l'overlay."""
        if nom == "pneus_4":
            self._cocher([p[0] for p in PNEUS])
            return "Pneus : les 4 cochés"
        if nom == "pneus_basculer":
            if self._coches():
                self.src.pit_command("clear_tires", 0)
                return "Pneus : aucun"
            self._cocher([p[0] for p in PNEUS])
            return "Pneus : les 4 cochés"
        for p, _b, _c, _v, texte in PNEUS:
            if nom == "pneu_" + p:
                coches = self._coches()
                if p in coches:
                    coches.remove(p)
                    self._cocher(coches)
                    return f"Pneu {texte} : non"
                self._cocher(coches + [p])
                return f"Pneu {texte} : changé"
        if nom.startswith("pression_"):
            return self._pression_pas(nom)
        if nom == "tear_off":
            if self._flags() & TEAR_OFF:
                self.src.pit_command("clear_ws", 0)
                return "Tear-off : non"
            self.src.pit_command("ws", 0)
            return "Tear-off : oui"
        if nom == "reparation":
            if self._flags() & REPARATION:
                self.src.pit_command("clear_fr", 0)
                return "Réparation rapide : non"
            self.src.pit_command("fr", 0)
            return "Réparation rapide : oui"
        if nom in ("pluie", "sec"):
            idx = self._indice_gomme(nom == "pluie")
            if idx is None:
                return "Pneus pluie : pas pour cette voiture" if nom == "pluie" else "Pneus secs : inconnus"
            self.src.pit_command("tc", idx)
            return "Pneus pluie" if nom == "pluie" else "Pneus secs"
        if nom == "annuler_options":
            self.src.pit_command("clear_tires", 0)
            self.src.pit_command("clear_ws", 0)
            self.src.pit_command("clear_fr", 0)
            return "Pneus, tear-off, réparation : annulés"
        return ""

    def _indice_gomme(self, pluie):
        """Numero du type de pneu dans la liste d'iRacing (0 = premier), lu dans les infos de session."""
        try:
            liste = self.src.gommes()
        except Exception:
            liste = []
        for idx, genre in liste:
            if ("wet" in str(genre).lower()) == pluie:
                return idx
        if not liste:          # liste illisible : iRacing met d'habitude le sec en 0 et la pluie en 1
            return 1 if pluie else 0
        return None

    def _pression_pas(self, nom):
        """pression_plus_1 ... pression_moins_3 : sur les pneus coches (les 4 si aucun)."""
        signe = 1 if "_plus_" in nom else -1
        n = int(nom.rsplit("_", 1)[1])                 # 1, 2 ou 3 (touches 0.1, 0.2, 0.3)
        unite = str(self.cfg.get("unite_pression", "kpa")).lower()
        if unite == "psi":
            delta = signe * n * 0.1 * PSI_KPA
        else:                                          # « kpa » : 0.1 = 1 kPa, 0.2 = 2 kPa, 0.3 = 3 kPa
            delta = signe * n * float(self.cfg.get("kpa_par_dixieme", 1.0))
        coches = self._coches() or [p[0] for p in PNEUS]
        faits = []
        for p, _b, cmd, var, texte in PNEUS:
            if p not in coches:
                continue
            actuel = self._pression(var)
            if actuel is None:
                continue
            nouveau = int(round(actuel + delta))
            if nouveau == int(round(actuel)):          # au moins 1 kPa (la boite noire va par kPa entiers)
                nouveau += signe
            self.src.pit_command(cmd, max(nouveau, 1))
            faits.append(f"{texte} {nouveau}")
        if not faits:
            return "Pression illisible"
        return "Pression : " + "  ".join(faits) + " kPa"
