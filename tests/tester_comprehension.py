"""Tests de la compréhension et des connaissances de VOLINE.

Lancement :
    python -m unittest tests.tester_comprehension -v
"""

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from voline.core.cerveau_regles import Cerveau
from voline.language import normalizer
from voline.language.intent import Message, analyser
from voline.memory.memoire import Memoire


class CerveauDeTest(Cerveau):
    """Cerveau branché sur une base SQLite jetable."""

    def __init__(self):
        memoire_test = Memoire(db_path=os.path.join(tempfile.mkdtemp(), "test.db"))
        super().__init__(memoire_test)


class TestNormalisation(unittest.TestCase):
    def test_abreviations(self):
        self.assertEqual(normalizer.normaliser("salu sava"), "salut ça va")
        self.assertEqual(normalizer.normaliser("jsui fatigué"), "je suis fatigué")

    def test_accents_et_majuscules(self):
        resultat = normalizer.normaliser("COMMENT TU VAS ?")
        self.assertEqual(resultat, "comment tu vas ?")

    def test_correction_phonetique(self):
        resultat = normalizer.normaliser("koment tu vas")
        self.assertIn("comment", resultat)

    def test_noms_propres_proteges(self):
        resultat = normalizer.normaliser("capitale de la france")
        self.assertIn("france", resultat)


class TestIntentions(unittest.TestCase):
    def analyser(self, texte):
        return analyser(Message(texte, normalizer.normaliser(texte)))

    def test_capitale(self):
        self.assertEqual(self.analyser("quelle est la capitale de la france").type, "CAPITALE")

    def test_localisation(self):
        self.assertEqual(self.analyser("où se trouve paris").type, "LOCALISATION")

    def test_calcul_chiffres(self):
        self.assertEqual(self.analyser("combien font 12 + 5").type, "CALCUL")

    def test_calcul_lettres(self):
        self.assertEqual(self.analyser("combien font 12 plus 5").type, "CALCUL")

    def test_heure(self):
        self.assertEqual(self.analyser("quelle heure est-il").type, "HEURE_DATE")

    def test_qui_est(self):
        self.assertEqual(self.analyser("qui est einstein").type, "QUI_EST")

    def test_definition(self):
        self.assertEqual(self.analyser("c'est quoi un atome").type, "DEMANDE_DEF")

    def test_salutation(self):
        self.assertEqual(self.analyser("salu").type, "SALUTATION")


class TestConnaissances(unittest.TestCase):
    def setUp(self):
        self.cerveau = CerveauDeTest()

    def test_capitale_france(self):
        reponse = self.cerveau.repondre("quelle est la capitale de la France ?")
        self.assertIn("Paris", reponse)

    def test_capitale_faute(self):
        reponse = self.cerveau.repondre("c'est quoi la capitale de la franse ?")
        self.assertIn("Paris", reponse)

    def test_localisation_paris(self):
        reponse = self.cerveau.repondre("où se trouve Paris ?")
        self.assertIn("France", reponse)

    def test_definition_atome(self):
        reponse = self.cerveau.repondre("c'est quoi un atome ?")
        self.assertIn("matière", reponse.lower())

    def test_qui_est_einstein(self):
        reponse = self.cerveau.repondre("qui est Einstein ?")
        self.assertIn("relativité", reponse)

    def test_definition_apprise_avant_base(self):
        self.cerveau.repondre("retiens que Eole est le dieu du vent")
        reponse = self.cerveau.repondre("c'est quoi Eole ?")
        self.assertIn("dieu du vent", reponse.lower())

    def test_relation_apprise(self):
        self.cerveau.repondre("retiens que Lyon est la capitale de la gastronomie")
        reponse = self.cerveau.repondre("quelle est la capitale de la gastronomie ?")
        self.assertIn("Lyon", reponse)


class TestPresentationEtApprentissage(unittest.TestCase):
    """Scénarios réels : prénom direct, « je m'appelle », apprentissage sans doublon."""

    def setUp(self):
        self.cerveau = CerveauDeTest()

    def test_prenom_donner_directement(self):
        self.cerveau.repondre("salut")
        reponse = self.cerveau.repondre("antonin")
        self.assertIn("Antonin", reponse)
        self.assertIn("Antonin", self.cerveau.repondre("salut"))

    def test_presentation_je_m_appelle(self):
        self.cerveau.repondre("salut")
        reponse = self.cerveau.repondre("je m'appelle vifou")
        self.assertIn("Vifou", reponse)

    def test_apprentissage_implicite_sans_doublon(self):
        self.cerveau.repondre("tu veux parler de quoi ?")
        self.cerveau.repondre("parler c'est avoir une conversation avec quelqu'un")
        reponse = self.cerveau.repondre("tu veux parler de quoi ?")
        self.assertIn("avoir une conversation", reponse)
        self.assertNotIn("parler c'est parler", reponse)


class TestCalcul(unittest.TestCase):
    def setUp(self):
        self.cerveau = CerveauDeTest()

    def test_addition(self):
        self.assertIn("17", self.cerveau.repondre("combien font 12 + 5"))

    def test_multiplication_lettres(self):
        self.assertIn("35", self.cerveau.repondre("combien font 7 fois 5"))

    def test_division(self):
        self.assertIn("4", self.cerveau.repondre("combien font 20 divisé par 5"))

    def test_division_par_zero(self):
        reponse = self.cerveau.repondre("combien font 5 / 0")
        self.assertIn("zéro", reponse.lower())

    def test_calcul_invalide(self):
        reponse = self.cerveau.repondre("combien font banane + poire")
        self.assertIn("calcul", reponse.lower())


if __name__ == "__main__":
    unittest.main()
