"""Tests de l'interface en terminal (erreurs affichées, pas de crash).

Lancement :
    python -m unittest tests.tester_cli -v
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from voline.interface import cli


class TestCli(unittest.TestCase):
    def test_erreurs_moteur_importees_pour_la_boucle(self):
        self.assertTrue(hasattr(cli, "ErreurMoteur"))
        self.assertTrue(hasattr(cli, "ErreurConfiguration"))
        self.assertTrue(hasattr(cli, "creer_moteur"))
        self.assertTrue(hasattr(cli, "sauvegarder_au_demarrage"))
        self.assertTrue(hasattr(cli, "afficher_sauvegardes"))


if __name__ == "__main__":
    unittest.main()
