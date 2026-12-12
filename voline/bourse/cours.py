"""Cours en direct pour la fenêtre bourse de VOLINE.

Première étape : une source publique gratuite (API publique Binance,
sans clé ni inscription) qui donne le prix, la variation sur 24 h et
les extrêmes du jour. L'étape suivante branchera l'API officielle
cTrader (openapi.ctrader.com) à la place — la fenêtre n'aura qu'à
changer de source, rien d'autre.

Rien n'est envoyé : VOLINE lit les prix, elle ne passe aucun ordre.
"""

import json
import threading
import time
import urllib.error
import urllib.request
from collections import deque

URL_TICKER = "https://api.binance.com/api/v3/ticker/24hr"
AGENT = "VOLINE-bourse-locale/1.0 (projet educatif; lecture seule)"
TAILLE_HISTORIQUE = 600


def lire_ticker(symbole: str = "BTCUSDT", url: str = URL_TICKER,
                demande=None) -> dict:
    """Interroge l'API publique et renvoie un cours lisible en français.

    `demande` permet d'injecter une fonction de requête (tests) ; sans
    elle, urllib fait la vraie requête réseau.
    """
    if demande is None:
        requete = urllib.request.Request(
            f"{url}?symbol={symbole}", headers={"User-Agent": AGENT})
        with urllib.request.urlopen(requete, timeout=10) as reponse:
            brut = json.load(reponse)
    else:
        brut = demande(symbole)
    return {
        "symbole": brut.get("symbol", symbole),
        "prix": float(brut["lastPrice"]),
        "variation_pct": float(brut.get("priceChangePercent", 0.0)),
        "plus_haut": float(brut.get("highPrice", 0.0)),
        "plus_bas": float(brut.get("lowPrice", 0.0)),
        "horodatage": time.time(),
    }


class SurveillantCours(threading.Thread):
    """Thread daemon qui rafraîchit le cours en tâche de fond.

    L'interface lit simplement `surveillant.dernier()` et
    `surveillant.historique()` : jamais de blocage, jamais de gel de
    fenêtre si le réseau traîne.
    """

    def __init__(self, symbole: str = "BTCUSDT", intervalle: float = 10.0,
                 verbeux: bool = False):
        super().__init__(daemon=True)
        self.symbole = symbole
        self.intervalle = max(intervalle, 3.0)
        self.verbeux = verbeux
        self.actif = threading.Event()
        self._verrou = threading.Lock()
        self._dernier = None
        self._erreur = None
        self._historique = deque(maxlen=TAILLE_HISTORIQUE)

    def run(self):
        while self.actif.is_set():
            try:
                ticker = lire_ticker(self.symbole)
                with self._verrou:
                    self._dernier = ticker
                    self._historique.append(ticker["prix"])
                    self._erreur = None
                if self.verbeux:
                    print(f"  [bourse] {ticker['symbole']} "
                          f"{ticker['prix']:.2f} $ ({ticker['variation_pct']:+.2f} %)")
            except (urllib.error.URLError, OSError, ValueError,
                    KeyError) as erreur:
                with self._verrou:
                    self._erreur = str(erreur)
                if self.verbeux:
                    print(f"  [bourse] indisponible : {erreur}")
            self.actif.wait(self.intervalle)

    def arreter(self):
        self.actif.clear()

    def dernier(self):
        with self._verrou:
            return self._dernier

    def erreur(self):
        with self._verrou:
            return self._erreur

    def historique(self):
        with self._verrou:
            return list(self._historique)
