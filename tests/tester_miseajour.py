"""Tests de la mise à jour automatique de VOLINE.

Ils n'appellent jamais le réseau : seule la mécanique locale est
vérifiée (détection ZIP/git, messages, bornes d'intervalle, fil de fond).

Lancement :
    python -m unittest tests.tester_miseajour -v
"""

import os
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from voline.miseajour import (
    INTERVALLE_MINI, SurveillantMiseAJour, est_depot_git, mettre_a_jour,
    verifier,
)

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestMiseAJour(unittest.TestCase):
    def test_detection_depot_git(self):
        self.assertTrue(est_depot_git(RACINE))
        self.assertFalse(est_depot_git(tempfile.mkdtemp()))

    def test_installation_zip_message_sans_exception(self):
        statut, detail = verifier(tempfile.mkdtemp())
        self.assertEqual(statut, "zip")
        self.assertIn("ZIP", detail)
        message = mettre_a_jour(tempfile.mkdtemp(), verbeux=False)
        self.assertIn("ZIP", message)

    def test_mise_a_jour_ne_leve_jamais(self):
        message = mettre_a_jour(os.path.join(RACINE, "n_importe_quoi"), verbeux=False)
        self.assertIsInstance(message, str)

    def test_intervalle_borne(self):
        self.assertEqual(SurveillantMiseAJour(0).intervalle, INTERVALLE_MINI)
        self.assertEqual(SurveillantMiseAJour(300).intervalle, 300)

    def test_fil_de_fond_daemon_et_actif(self):
        surveillant = SurveillantMiseAJour(
            intervalle=INTERVALLE_MINI, dossier=tempfile.mkdtemp())
        surveillant.demarrer()
        self.assertTrue(surveillant.fil.daemon)
        time.sleep(0.2)
        self.assertTrue(surveillant.fil.is_alive())


if __name__ == "__main__":
    unittest.main()
