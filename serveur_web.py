# -*- coding: utf-8 -*-
"""
PapaBinZ - affichage sur tablette (page web locale), version 1.0
================================================================
Un tout petit serveur web, dans l'overlay, sur le reseau Wi-Fi de la maison.
La tablette ouvre http://<adresse du PC>:8765 dans son navigateur et voit les chiffres.

Legalite : rien de nouveau cote iRacing. La page affiche seulement les chiffres que
l'overlay a deja calcules a partir du SDK officiel. La tablette ne peut rien envoyer :
le serveur ne repond qu'a deux lectures (la page et les chiffres), il n'a aucune commande.
Le meme fichier sert a l'overlay carburant (port 8765) et a l'overlay pneus (port 8766).
"""
import json
import os
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DOSSIER = os.path.dirname(os.path.abspath(__file__))
PAGE = os.path.join(DOSSIER, "tablette.html")


def adresse_locale():
    """Adresse du PC sur le reseau de la maison (ex. 192.168.1.23). Rien n'est envoye."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))        # aucune donnee ne part : sert a choisir la carte reseau
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


class ServeurWeb:
    def __init__(self, cle, port):
        self.cle = cle                  # "carburant" ou "pneus"
        self.port = int(port)
        self._etat = {}
        self._verrou = threading.Lock()
        self._serveur = None
        self.erreur = None

    # ---------------------------------------------------------------- etat
    def publier(self, etat):
        with self._verrou:
            self._etat = dict(etat, t=time.time())

    def _json(self):
        with self._verrou:
            return json.dumps({self.cle: self._etat}, ensure_ascii=False).encode("utf-8")

    @property
    def actif(self):
        return self._serveur is not None

    def adresse(self):
        return f"http://{adresse_locale()}:{self.port}"

    # ---------------------------------------------------------------- marche / arret
    def demarrer(self):
        if self._serveur:
            return True
        moi = self

        class Gestion(BaseHTTPRequestHandler):
            def do_GET(self):
                chemin = self.path.split("?")[0]
                if chemin == "/etat":
                    corps, type_ = moi._json(), "application/json; charset=utf-8"
                elif chemin in ("/", "/index.html", "/tablette.html"):
                    try:
                        with open(PAGE, "rb") as f:
                            corps = f.read()
                    except OSError:
                        corps = b"tablette.html manquant"
                    type_ = "text/html; charset=utf-8"
                else:
                    self.send_error(404)
                    return
                self.send_response(200)
                self.send_header("Content-Type", type_)
                self.send_header("Cache-Control", "no-store")
                self.send_header("Access-Control-Allow-Origin", "*")   # la page lit aussi l'autre overlay
                self.send_header("Content-Length", str(len(corps)))
                self.end_headers()
                self.wfile.write(corps)

            def log_message(self, *args):     # pas de texte dans la console
                pass

        class Serveur(ThreadingHTTPServer):
            allow_reuse_address = os.name != "nt"     # Windows : refuser un port deja pris par un autre programme
        try:
            self._serveur = Serveur(("0.0.0.0", self.port), Gestion)
        except OSError as e:
            self.erreur = str(e)
            self._serveur = None
            return False
        self._serveur.daemon_threads = True
        threading.Thread(target=self._serveur.serve_forever, daemon=True).start()
        self.erreur = None
        return True

    def arreter(self):
        if self._serveur:
            srv, self._serveur = self._serveur, None
            threading.Thread(target=lambda: (srv.shutdown(), srv.server_close()), daemon=True).start()
