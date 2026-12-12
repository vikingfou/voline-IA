"""Connexion officielle cTrader (Open API) pour la fenêtre bourse.

Fonctionnement : l'utilisateur crée une application sur
openapi.ctrader.com (client id + secret), autorise VOLINE une fois via
le navigateur (jeton d'accès), puis la connexion websocket fournit les
prix en direct (spots) et les bougies OHLC (trendbars).

Le jeton est stocké localement (data/ctrader_jeton.json) et ne quitte
jamais le PC. Lecture seule : VOLINE consulte, elle ne passe aucun ordre.

Dépendance : pip install ctrader-open-api
"""

import json
import os
import threading
import time
from collections import deque

from ctrader_open_api import Client, EndPoints, Protobuf, TcpProtocol
from ctrader_open_api.auth import Auth
from ctrader_open_api.messages.OpenApiMessages_pb2 import (
    ProtoOAAccountAuthReq, ProtoOAApplicationAuthReq,
    ProtoOAGetAccountListByAccessTokenReq, ProtoOAGetTrendbarsReq,
    ProtoOASymbolsListReq, ProtoOASubscribeSpotsReq)
from ctrader_open_api.messages.OpenApiModelMessages_pb2 import (
    ProtoOAPayloadType, ProtoOATrendbarPeriod)
from twisted.internet import reactor

from voline.bourse.cours import TAILLE_HISTORIQUE

DIVISEUR_PRIX = 100000.0

PERIODES = {"M1": (ProtoOATrendbarPeriod.M1, 60),
            "M5": (ProtoOATrendbarPeriod.M5, 300),
            "M15": (ProtoOATrendbarPeriod.M15, 900),
            "M30": (ProtoOATrendbarPeriod.M30, 1800),
            "H1": (ProtoOATrendbarPeriod.H1, 3600),
            "H4": (ProtoOATrendbarPeriod.H4, 14400),
            "D1": (ProtoOATrendbarPeriod.D1, 86400)}
N_BOUGIES = 60


class ErreurCtrader(Exception):
    pass


def url_autorisation(client_id: str, redirect_uri: str) -> str:
    """Le lien à ouvrir dans le navigateur pour autoriser VOLINE."""
    return Auth(client_id, "", redirect_uri).getAuthUri()


def echanger_code(client_id: str, client_secret: str, code: str,
                  redirect_uri: str, demande=None) -> dict:
    """Code d'autorisation → jeton (access + refresh).

    `demande` permet d'injecter une fonction de requête (tests).
    """
    if demande is not None:
        url = (f"{EndPoints.TOKEN_URI}?grant_type=authorization_code"
               f"&code={code}&redirect_uri={redirect_uri}"
               f"&client_id={client_id}&client_secret={client_secret}")
        return demande(url)
    return Auth(client_id, client_secret, redirect_uri).getToken(code)


def rafraichir_jeton(client_id: str, client_secret: str,
                     refresh_token: str) -> dict:
    """Jeton expiré → nouveau jeton, sans repasser par le navigateur."""
    return Auth(client_id, client_secret, "").refreshToken(refresh_token)


def sauver_connexion(chemin: str, donnees: dict):
    os.makedirs(os.path.dirname(chemin) or ".", exist_ok=True)
    with open(chemin, "w", encoding="utf-8") as fichier:
        json.dump(donnees, fichier, indent=2)


def charger_connexion(chemin: str) -> dict:
    with open(chemin, encoding="utf-8") as fichier:
        return json.load(fichier)


def bougies_depuis_trendbars(trendbars) -> list:
    """Messages ProtoOATrendbar → bougies OHLC lisibles (prix en $)."""
    bougies = []
    for t in trendbars:
        bougies.append({
            "horodatage": t.utcTimestampInMinutes * 60,
            "ouverture": (t.low + t.deltaOpen) / DIVISEUR_PRIX,
            "plus_haut": (t.low + t.deltaHigh) / DIVISEUR_PRIX,
            "plus_bas": t.low / DIVISEUR_PRIX,
            "cloture": (t.low + t.deltaClose) / DIVISEUR_PRIX,
            "volume": float(t.volume),
        })
    return bougies


def _nom_propre(nom: str) -> str:
    return nom.upper().replace(" ", "").replace("/", "").replace("-", "")


def chercher_symbole(liste_symboles, symbole_voulu: str):
    """Trouve (symbolId, nom) dans la liste des symboles du compte."""
    voulu = _nom_propre(symbole_voulu)
    for symbole in liste_symboles.symbol:
        if _nom_propre(symbole.symbolName) == voulu:
            return symbole.symbolId, symbole.symbolName
    for symbole in liste_symboles.symbol:
        if voulu in _nom_propre(symbole.symbolName):
            return symbole.symbolId, symbole.symbolName
    return None, None


class SourceCtrader:
    """Prix et bougies en direct via l'Open API cTrader.

    Même interface que SurveillantCours : dernier(), erreur(),
    bougies(), historique(), changer_unite(), arreter() — la fenêtre
    n'a pas à savoir d'où viennent les prix.
    """

    def __init__(self, connexion: dict, symbole: str = "BTCUSD",
                 unite: str = "M1"):
        self.client_id = connexion["client_id"]
        self.client_secret = connexion["client_secret"]
        self.jeton = connexion["access_token"]
        self.compte_id = int(connexion["account_id"])
        self.symbole_voulu = symbole
        self.unite = unite.upper() if unite.upper() in PERIODES else "M1"
        self._unite_souhaitee = self.unite
        self.actif = threading.Event()
        self.actif.set()

        self._verrou = threading.Lock()
        self._dernier = None
        self._erreur = None
        self._bougies = []
        self._historique = deque(maxlen=TAILLE_HISTORIQUE)
        self._symbol_id = None
        self._nom_symbole = None
        self._unite_bougies = self.unite

        hote = (EndPoints.PROTOBUF_LIVE_HOST if connexion.get("compte_type") == "live"
                else EndPoints.PROTOBUF_DEMO_HOST)
        self.client = Client(hote, EndPoints.PROTOBUF_PORT, TcpProtocol)
        self.client.setConnectedCallback(self._connecte)
        self.client.setDisconnectedCallback(self._deconnecte)
        self.client.setMessageReceivedCallback(self._message)
        self._fil_reactor = threading.Thread(
            target=reactor.run,
            kwargs={"installSignalHandlers": False}, daemon=True)
        self._fil_reactor.start()
        self.client.startService()

    # ---- interface commune -------------------------------------------------

    def dernier(self):
        with self._verrou:
            return self._dernier

    def erreur(self):
        with self._verrou:
            return self._erreur

    def bougies(self):
        with self._verrou:
            return list(self._bougies)

    def historique(self):
        with self._verrou:
            return list(self._historique)

    def changer_unite(self, unite: str):
        unite = unite.upper()
        with self._verrou:
            self._unite_souhaitee = unite
            self._bougies = []
        if self._symbol_id is not None:
            reactor.callFromThread(self._charger_bougies)

    def arreter(self):
        self.actif.clear()
        try:
            reactor.callFromThread(self.client.stopService)
        except Exception:
            pass

    # ---- séquence d'authentification (dans le fil reactor) -----------------

    def _connecte(self, client):
        demande = ProtoOAApplicationAuthReq()
        demande.clientId = self.client_id
        demande.clientSecret = self.client_secret
        deferred = client.send(demande)
        deferred.addCallback(lambda reponse: self._app_authentifiee())
        deferred.addErrback(self._echec, "authentification application")

    def _app_authentifiee(self):
        demande = ProtoOAAccountAuthReq()
        demande.ctidTraderAccountId = self.compte_id
        demande.accessToken = self.jeton
        deferred = self.client.send(demande)
        deferred.addCallback(lambda reponse: self._compte_authentifie())
        deferred.addErrback(self._echec, "authentification compte")

    def _compte_authentifie(self):
        demande = ProtoOASubscribeSpotsReq()
        demande.ctidTraderAccountId = self.compte_id
        deferred = self.client.send(demande)
        deferred.addErrback(self._echec, "abonnement aux cours")
        self._charger_symboles()

    def _echec(self, echec, etape):
        with self._verrou:
            self._erreur = f"{etape} : {echec.getErrorMessage()}"

    def _defaut(self, texte):
        with self._verrou:
            self._erreur = texte

    # ---- symboles et bougies ----------------------------------------------

    def _charger_symboles(self):
        demande = ProtoOASymbolsListReq()
        demande.ctidTraderAccountId = self.compte_id
        deferred = self.client.send(demande, responseTimeoutInSeconds=15)
        deferred.addCallback(self._symboles_recus)
        deferred.addErrback(self._echec, "liste des symboles")

    def _symboles_recus(self, reponse):
        reponse = Protobuf.extract(reponse)
        symbol_id, nom = chercher_symbole(reponse, self.symbole_voulu)
        if symbol_id is None:
            self._defaut(f"symbole « {self.symbole_voulu} » introuvable "
                         "chez ton courtier cTrader")
            return
        with self._verrou:
            self._symbol_id = symbol_id
            self._nom_symbole = nom
        self._charger_bougies()

    def _charger_bougies(self):
        with self._verrou:
            self._unite_bougies = self._unite_souhaitee
            symbol_id = self._symbol_id
        if symbol_id is None:
            return
        demande = ProtoOAGetTrendbarsReq()
        demande.ctidTraderAccountId = self.compte_id
        demande.period = PERIODES[self._unite_bougies][0]
        demande.fromTimestamp = int(time.time()) - PERIODES[self._unite_bougies][1] * N_BOUGIES
        demande.toTimestamp = int(time.time())
        deferred = self.client.send(demande, responseTimeoutInSeconds=15)
        deferred.addCallback(self._bougies_recues)
        deferred.addErrback(self._echec, "bougies")

    def _bougies_recues(self, reponse):
        reponse = Protobuf.extract(reponse)
        bougies = bougies_depuis_trendbars(reponse.trendbar)
        with self._verrou:
            self._bougies = bougies

    # ---- événements du serveur ---------------------------------------------

    def _deconnecte(self, client, raison):
        with self._verrou:
            self._erreur = f"déconnecté : {raison}"

    def _message(self, client, message):
        if message.payloadType == ProtoOAPayloadType.ProtoOASpotEvent:
            self._spot(message)

    def _spot(self, message):
        if message.HasField("bid"):
            prix = message.bid / DIVISEUR_PRIX
        elif message.HasField("ask"):
            prix = message.ask / DIVISEUR_PRIX
        else:
            return
        with self._verrou:
            ancien = self._dernier
            self._dernier = {
                "symbole": self._nom_symbole or self.symbole_voulu,
                "prix": prix,
                "variation_pct": ancien["variation_pct"] if ancien else 0.0,
                "plus_haut": max(ancien["plus_haut"], prix) if ancien else prix,
                "plus_bas": min(ancien["plus_bas"], prix) if ancien else prix,
                "horodatage": time.time(),
            }
            self._historique.append(prix)
            bougies = self._bougies
            unite = self._unite_bougies
        if not bougies:
            return
        _, secondes = PERIODES[unite]
        dernieres = list(bougies)
        bougie = dict(dernieres[-1])
        if time.time() >= bougie["horodatage"] + secondes:
            nouvelle = {"horodatage": bougie["horodatage"] + secondes,
                        "ouverture": prix, "plus_haut": prix,
                        "plus_bas": prix, "cloture": prix, "volume": 0.0}
            dernieres.append(nouvelle)
            dernieres = dernieres[-N_BOUGIES:]
        else:
            bougie["cloture"] = prix
            bougie["plus_haut"] = max(bougie["plus_haut"], prix)
            bougie["plus_bas"] = min(bougie["plus_bas"], prix)
            dernieres[-1] = bougie
        with self._verrou:
            self._bougies = dernieres


def lister_comptes(connexion: dict) -> list:
    """Liste les comptes cTrader autorisés par le jeton (bloquant, court).

    Sert au script connecter_ctrader.py pour choisir le compte la
    première fois. Renvoie [{id, live}, ...].
    """
    import threading as _threading
    resultat = {"comptes": None, "erreur": None}
    hote = (EndPoints.PROTOBUF_LIVE_HOST if connexion.get("compte_type") == "live"
            else EndPoints.PROTOBUF_DEMO_HOST)
    client = Client(hote, EndPoints.PROTOBUF_PORT, TcpProtocol)

    def connecte(cli):
        demande = ProtoOAApplicationAuthReq()
        demande.clientId = connexion["client_id"]
        demande.clientSecret = connexion["client_secret"]
        cli.send(demande).addCallback(lambda _: authentifiee(cli))

    def authentifiee(cli):
        demande = ProtoOAGetAccountListByAccessTokenReq()
        demande.accessToken = connexion["access_token"]
        cli.send(demande, responseTimeoutInSeconds=15).addCallback(recue)

    def recue(reponse):
        reponse = Protobuf.extract(reponse)
        comptes = [{"id": compte.ctidTraderAccountId, "live": compte.isLive}
                   for compte in reponse.ctidTraderAccountList]
        resultat["comptes"] = comptes

    def raté(echec):
        resultat["erreur"] = echec.getErrorMessage()

    client.setConnectedCallback(connecte)
    client.setDisconnectedCallback(
        lambda cli, raison: resultat.update(
            {"erreur": f"connexion interrompue : {raison}"}))
    client.setMessageReceivedCallback(lambda cli, message: None)
    client.startService()

    for _ in range(150):
        if resultat["comptes"] is not None or resultat["erreur"]:
            break
        time.sleep(0.2)
    try:
        client.stopService()
    except Exception:
        pass
    if resultat["erreur"]:
        raise ErreurCtrader(resultat["erreur"])
    if resultat["comptes"] is None:
        raise ErreurCtrader("pas de réponse de cTrader (30 s)")
    return resultat["comptes"]
