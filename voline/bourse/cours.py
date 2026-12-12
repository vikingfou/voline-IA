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
URL_BOUGIES = "https://api.binance.com/api/v3/klines"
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


def lire_bougies(symbole: str = "BTCUSDT", unite: str = "1m", n: int = 60,
                 url: str = URL_BOUGIES, demande=None) -> list:
    """Les n dernières bougies OHLC (chandeliers) d'une unité de temps.

    Renvoie une liste de dicts : ouverture, plus_haut, plus_bas,
    cloture, volume, horodatage (ouverture de la bougie, en ms).
    """
    if demande is None:
        requete = urllib.request.Request(
            f"{url}?symbol={symbole}&interval={unite}&limit={n}",
            headers={"User-Agent": AGENT})
        with urllib.request.urlopen(requete, timeout=10) as reponse:
            brut = json.load(reponse)
    else:
        brut = demande(symbole, unite, n)
    bougies = []
    for ligne in brut:
        bougies.append({
            "horodatage": int(ligne[0]),
            "ouverture": float(ligne[1]),
            "plus_haut": float(ligne[2]),
            "plus_bas": float(ligne[3]),
            "cloture": float(ligne[4]),
            "volume": float(ligne[5]),
        })
    return bougies


class SurveillantCours(threading.Thread):
    """Thread daemon qui rafraîchit le cours en tâche de fond.

    L'interface lit simplement `surveillant.dernier()` et
    `surveillant.historique()` : jamais de blocage, jamais de gel de
    fenêtre si le réseau traîne.

    Si `unite_bougies` est fournie ("1m", "5m"...), il récupère aussi
    les chandeliers OHLC à chaque tour — `bougies()` les expose, la
    dernière bougie étant mise à jour avec le prix en direct.
    """

    def __init__(self, symbole: str = "BTCUSDT", intervalle: float = 10.0,
                 verbeux: bool = False, unite_bougies: str = None):
        super().__init__(daemon=True)
        self.symbole = symbole
        self.intervalle = max(intervalle, 3.0)
        self.verbeux = verbeux
        self.actif = threading.Event()
        self._verrou = threading.Lock()
        self._unite_bougies = unite_bougies
        self._dernier = None
        self._erreur = None
        self._bougies = []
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
                self._rafraichir_bougies(ticker["prix"])
            except (urllib.error.URLError, OSError, ValueError,
                    KeyError) as erreur:
                with self._verrou:
                    self._erreur = str(erreur)
                if self.verbeux:
                    print(f"  [bourse] indisponible : {erreur}")
            self.actif.wait(self.intervalle)

    def _rafraichir_bougies(self, prix: float):
        unite = self._unite_sous_verrou()
        if not unite:
            return
        bougies = lire_bougies(self.symbole, unite)
        if bougies:
            bougies[-1]["cloture"] = prix
            bougies[-1]["plus_haut"] = max(bougies[-1]["plus_haut"], prix)
            bougies[-1]["plus_bas"] = min(bougies[-1]["plus_bas"], prix)
        with self._verrou:
            self._bougies = bougies

    def _unite_sous_verrou(self):
        with self._verrou:
            return self._unite_bougies

    def changer_unite(self, unite: str):
        """Change l'unité de temps des chandeliers et vide le graphe."""
        with self._verrou:
            self._unite_bougies = unite
            self._bougies = []

    def bougies(self):
        with self._verrou:
            return list(self._bougies)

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
