"""Tests du connecteur cTrader (Open API) — réseau jamais appelé.

Lancement :
    python -m unittest tests.tester_bourse_ctrader -v
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from ctrader_open_api.messages.OpenApiMessages_pb2 import ProtoOASymbolsListRes
from ctrader_open_api.messages.OpenApiModelMessages_pb2 import (
    ProtoOATrendbar, ProtoOATrendbarPeriod)
from voline.bourse.ctrader import (
    bougies_depuis_trendbars, chercher_symbole, echanger_code,
    url_autorisation)


def trendbar(minutes, low, ouverture, haut, cloture, volume=100):
    t = ProtoOATrendbar()
    t.period = ProtoOATrendbarPeriod.M1
    t.utcTimestampInMinutes = minutes
    t.low = low
    t.deltaOpen = ouverture - low
    t.deltaHigh = haut - low
    t.deltaClose = cloture - low
    t.volume = volume
    return t


class TestBougiesTrendbars(unittest.TestCase):
    def test_conversion_ohlc(self):
        bougies = bougies_depuis_trendbars([
            trendbar(1000, 4600000000, 4610000000, 4620000000, 4615000000),
        ])
        self.assertEqual(len(bougies), 1)
        b = bougies[0]
        self.assertEqual(b["ouverture"], 46100.0)
        self.assertEqual(b["plus_haut"], 46200.0)
        self.assertEqual(b["plus_bas"], 46000.0)
        self.assertEqual(b["cloture"], 46150.0)
        self.assertEqual(b["horodatage"], 1000 * 60)

    def test_bougies_vides(self):
        self.assertEqual(bougies_depuis_trendbars([]), [])


class TestSymboles(unittest.TestCase):
    def liste(self, *noms):
        liste = ProtoOASymbolsListRes()
        for nom in noms:
            s = liste.symbol.add()
            s.symbolId = len(noms) + 100
            s.symbolName = nom
        return liste

    def test_trouve_le_nom_exact_sans_separateurs(self):
        identifiant, nom = chercher_symbole(self.liste("BTC/USD", "EURUSD"),
                                            "btc usd")
        self.assertIsNotNone(identifiant)
        self.assertEqual(nom, "BTC/USD")

    def test_trouve_par_inclusion(self):
        identifiant, nom = chercher_symbole(self.liste("BTCUSD.blah", "EURUSD"),
                                            "BTCUSD")
        self.assertIsNotNone(identifiant)

    def test_introuvable(self):
        identifiant, _ = chercher_symbole(self.liste("EURUSD"), "BTCUSD")
        self.assertIsNone(identifiant)


class TestAutorisation(unittest.TestCase):
    def test_url_contient_client_et_redirect(self):
        url = url_autorisation("mon_id", "http://localhost:8080/")
        self.assertIn("client_id=mon_id", url)
        self.assertIn("redirect_uri=http://localhost:8080/", url)

    def test_echange_code_utilise_le_bon_grant(self):
        vu = {}

        def demande_factice(url):
            vu["url"] = url
            return {"accessToken": "abc", "refreshToken": "def"}

        jeton = echanger_code("id", "secret", "CODE123",
                              "http://localhost:8080/", demande=demande_factice)
        self.assertEqual(jeton["accessToken"], "abc")
        self.assertIn("grant_type=authorization_code", vu["url"])
        self.assertIn("code=CODE123", vu["url"])


if __name__ == "__main__":
    unittest.main()
