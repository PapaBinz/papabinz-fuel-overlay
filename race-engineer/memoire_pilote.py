# -*- coding: utf-8 -*-
"""
PapaBinZ Race Engineer 0.2 - memoire du pilote (seulement vous)
===============================================================
Un seul fichier sur votre PC : memoire_pilote.json. Rien ne part sur Internet.

- La memoire appartient au compte iRacing du proprietaire (votre DriverUserID, note la premiere fois).
  Si quelqu'un d'autre roule avec ce programme sur ce PC (ou un coequipier avec votre copie),
  l'ingenieur affiche son compte rendu mais N'APPREND RIEN de ses tours.
- Pour chaque voiture + piste : la carte des virages, chaque relais (temps, mesures, reglage),
  chaque changement et son resultat (aide / pire / a confirmer), et vos meilleurs passages par virage.
"""
import json
import os
from datetime import datetime

VERSION_MEMOIRE = 1
MAX_RELAIS = 200


class MemoirePilote:
    def __init__(self, chemin, user_id, nom, cle):
        self.chemin = chemin
        self.user_id = str(user_id or "inconnu")
        self.nom = nom or ""
        self.cle = cle
        self.data = self._charger()
        p = self.data["pilotes"].setdefault(self.user_id, {"nom": self.nom, "combos": {}})
        if self.nom:
            p["nom"] = self.nom
        self.combo = p["combos"].setdefault(cle, {"carte": None, "relais": [], "changements": [],
                                                  "records": {}, "meilleur_tour": None})

    def _charger(self):
        try:
            with open(self.chemin, "r", encoding="utf-8") as f:
                d = json.load(f)
            if isinstance(d, dict) and "pilotes" in d:
                return d
        except (OSError, ValueError):
            pass
        return {"version": VERSION_MEMOIRE, "pilotes": {}}

    def sauver(self):
        tmp = self.chemin + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.data, f, indent=1, ensure_ascii=False)
            os.replace(tmp, self.chemin)
        except OSError as e:
            print("Memoire : sauvegarde impossible", e)

    # ------------------------------------------------------------ carte des virages
    def carte(self):
        return self.combo.get("carte")

    def fixer_carte(self, carte):
        self.combo["carte"] = carte

    # ------------------------------------------------------------ relais
    def relais(self):
        return self.combo["relais"]

    def dernier_relais(self):
        return self.combo["relais"][-1] if self.combo["relais"] else None

    def deja_appris(self, dossier, n):
        return any(r.get("dossier") == os.path.basename(dossier) and r.get("n") == n for r in self.combo["relais"])

    def ajouter_relais(self, rec):
        self.combo["relais"].append(rec)
        del self.combo["relais"][:-MAX_RELAIS]
        if rec.get("meilleur") and (not self.combo["meilleur_tour"] or rec["meilleur"] < self.combo["meilleur_tour"]["t"]):
            self.combo["meilleur_tour"] = {"t": rec["meilleur"], "date": rec["date"]}
        for nom, t in (rec.get("virages_meilleurs") or {}).items():
            r = self.combo["records"].get(nom)
            if r is None or t < r["t"]:
                self.combo["records"][nom] = {"t": t, "date": rec["date"]}

    # ------------------------------------------------------------ changements et verdicts
    def changements(self):
        return self.combo["changements"]

    def noter_changement(self, ch):
        self.combo["changements"].append(ch)

    def verdicts_action(self, action_id):
        return [c.get("verdict") for c in self.combo["changements"] if c.get("action") == action_id]

    def records(self):
        return self.combo["records"]

    def meilleur_tour(self):
        return self.combo.get("meilleur_tour")

    def effacer_combo(self):
        self.combo.update({"carte": None, "relais": [], "changements": [], "records": {}, "meilleur_tour": None})
        self.sauver()


def maintenant():
    return f"{datetime.now():%Y-%m-%d %H:%M}"
