"""Tests de la bourse (lecture des cours, thread de surveillance).

Réseau jamais appelé dans les tests : les réponses sont simulées.

Lancement :
    python -m unittest tests.tester_bourse -v
"""

import os
import sys
import time
import unittest
import unittest.mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from voline.bourse.cours import SurveillantCours, lire_ticker

REPONSE = {
    "symbol": "BTCUSDT", "lastPrice": "47675.00000000",
    "priceChangePercent": "1.913", "highPrice": "48000.10",
    "lowPrice": "46000.50",
}


class TestLectureTicker(unittest.TestCase):
    def test_lire_ticker_renvoie_des_nombres(self):
        ticker = lire_ticker(demande=lambda symbole: REPONSE)
        self.assertEqual(ticker["symbole"], "BTCUSDT")
        self.assertEqual(ticker["prix"], 47675.0)
        self.assertEqual(ticker["variation_pct"], 1.913)
        self.assertEqual(ticker["plus_haut"], 48000.10)
        self.assertEqual(ticker["plus_bas"], 46000.50)
        self.assertLessEqual(ticker["horodatage"], time.time())

    def test_symbole_transmis_a_la_requete(self):
        vu = {}

        def demande(symbole):
            vu["symbole"] = symbole
            return REPONSE

        lire_ticker(symbole="ETHUSDT", demande=demande)
        self.assertEqual(vu["symbole"], "ETHUSDT")


class TestSurveillantCours(unittest.TestCase):
    def test_surveille_et_stocke_l_historique(self):
        def cours(prix):
            return {"symbole": "BTCUSDT", "prix": prix,
                    "variation_pct": 1.9, "plus_haut": prix + 1,
                    "plus_bas": prix - 1, "horodatage": time.time()}

        with unittest.mock.patch(
                "voline.bourse.cours.lire_ticker",
                side_effect=[cours(100.0), cours(101.5)]):
            surveillant = SurveillantCours(intervalle=0.05)
            surveillant.actif.set()
            surveillant.start()
            for _ in range(100):
                if len(surveillant.historique()) >= 2:
                    break
                time.sleep(0.02)
            surveillant.arreter()
            surveillant.join(timeout=2)
        self.assertIsNone(surveillant.erreur())
        historique = surveillant.historique()
        self.assertEqual(historique, [100.0, 101.5])
        self.assertEqual(surveillant.dernier()["prix"], 101.5)

    def test_erreur_reseau_stockee_sans_bloquer(self):
        import urllib.error
        with unittest.mock.patch(
                "voline.bourse.cours.lire_ticker",
                side_effect=urllib.error.URLError("hors ligne")):
            surveillant = SurveillantCours(intervalle=0.05)
            surveillant.actif.set()
            surveillant.start()
            for _ in range(100):
                if surveillant.erreur():
                    break
                time.sleep(0.02)
            surveillant.arreter()
            surveillant.join(timeout=2)
        self.assertIn("hors ligne", surveillant.erreur())
        self.assertIsNone(surveillant.dernier())

    def test_fil_daemon_et_intervalle_borne(self):
        surveillant = SurveillantCours(intervalle=0)
        self.assertEqual(surveillant.intervalle, 3.0)
        self.assertTrue(surveillant.daemon)


if __name__ == "__main__":
    unittest.main()
