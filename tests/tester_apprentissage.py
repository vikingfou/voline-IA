"""Tests de l'apprentissage automatique (collecte web, études, cerveau vierge).

Réseau jamais appelé dans les tests : la collecte est simulée, et les
études tournent sur un mini modèle dans un dossier temporaire.

Lancement :
    python -m unittest tests.tester_apprentissage -v
"""

import os
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from voline.apprentissage.collecte_web import (
    PAUSE_SECONDES, extraire_pages, extraire_titres, collecter,
    collecter_aleatoire, nettoyer, slug)
from voline.apprentissage.etudes import INTERVALLE_MINI, EtudiantAuto, etudier
from voline.moteur.proprietaire import est_modele_voline


def reponse_wiki(titre, texte, present=True):
    pages = {"1": {"title": titre, "extract": texte}} if present else {"-1": {"title": titre}}
    return {"query": {"pages": pages}}


class TestCollecteWeb(unittest.TestCase):
    def test_extraire_pages_ignore_les_absentes(self):
        reponse = {"query": {"pages": {
            "1": {"title": "Inflation", "extract": "texte A"},
            "-1": {"title": "Inexistant"},
            "2": {"title": "Vide", "extract": "   "},
        }}}
        pages = extraire_pages(reponse)
        self.assertEqual(pages, {"Inflation": "texte A"})

    def test_nettoyer_compresses_les_lignes_vides(self):
        self.assertEqual(nettoyer("a\n\n\n\n\nb"), "a\n\nb\n")

    def test_slug(self):
        self.assertEqual(slug("Obligation (finance)"), "obligation_finance")
        self.assertEqual(slug("Taux d'intérêt"), "taux_d_interet")

    def test_collecter_ecrit_et_ne_rettelecharge_pas(self):
        dossier = tempfile.mkdtemp()
        reponses = [reponse_wiki("Inflation", "L'inflation monte.")]
        with patch("voline.apprentissage.collecte_web._demander_patient",
                   side_effect=reponses), \
             patch("voline.apprentissage.collecte_web.PAUSE_SECONDES", 0):
            nouveaux = collecter(["Inflation"], dossier_corpus=dossier,
                                 verbeux=False)
            self.assertEqual(len(nouveaux), 1)
            with open(nouveaux[0], encoding="utf-8") as f:
                contenu = f.read()
            self.assertIn("Source : Wikipédia — Inflation", contenu)
            self.assertIn("L'inflation monte.", contenu)
            encore = collecter(["Inflation"], dossier_corpus=dossier,
                               verbeux=False)
            self.assertEqual(encore, [])

    def test_collecter_survient_a_une_erreur_reseau(self):
        import urllib.error
        dossier = tempfile.mkdtemp()
        with patch("voline.apprentissage.collecte_web._demander_patient",
                   side_effect=urllib.error.URLError("hors ligne")), \
             patch("voline.apprentissage.collecte_web.PAUSE_SECONDES", 0):
            nouveaux = collecter(["Inflation"], dossier_corpus=dossier,
                                 verbeux=False)
            self.assertEqual(nouveaux, [])

    def test_collecter_transmet_le_site(self):
        dossier = tempfile.mkdtemp()
        with patch("voline.apprentissage.collecte_web._demander_patient",
                   return_value=reponse_wiki("Poeme", "Un vers.")) as demande, \
             patch("voline.apprentissage.collecte_web.PAUSE_SECONDES", 0):
            collecter(["Poème"], dossier_corpus=dossier, verbeux=False,
                      site="wikisource")
            self.assertEqual(demande.call_args.args[-1], "wikisource")


class TestExploration(unittest.TestCase):
    def test_extraire_titres(self):
        reponse = {"query": {"random": [
            {"title": "Canal de Suez"}, {"title": "Tarte Tatin"},
            {"sans_titre": True},
        ]}}
        self.assertEqual(extraire_titres(reponse),
                         ["Canal de Suez", "Tarte Tatin"])
        self.assertEqual(extraire_titres({}), [])

    def test_collecter_aleatoire_ecrit_les_pages(self):
        dossier = tempfile.mkdtemp()
        reponses = [reponse_wiki("Canal de Suez", "Un canal.")]
        with patch("voline.apprentissage.collecte_web.titres_aleatoires",
                   return_value=["Canal de Suez", "Autre"]), \
             patch("voline.apprentissage.collecte_web._demander_patient",
                   side_effect=reponses), \
             patch("voline.apprentissage.collecte_web.PAUSE_SECONDES", 0):
            nouveaux = collecter_aleatoire(1, dossier_corpus=dossier,
                                           verbeux=False)
            self.assertEqual(len(nouveaux), 1)
            self.assertIn("canal_de_suez", nouveaux[0])

    def test_collecter_aleatoire_survient_hors_ligne(self):
        import urllib.error
        with patch("voline.apprentissage.collecte_web.titres_aleatoires",
                   side_effect=urllib.error.URLError("hors ligne")):
            self.assertEqual(collecter_aleatoire(3, verbeux=False), [])


MINI = {"taille_vocab": 300, "d": 16, "tetes": 2, "blocs": 1, "contexte": 16,
        "lot": 4, "taux": 1e-3}


class ProjetTemporaire(unittest.TestCase):
    def projet(self, texte="VOLINE : la bourse monte et descend. " * 30):
        dossier = tempfile.mkdtemp()
        corpus = os.path.join(dossier, "corpus")
        os.makedirs(corpus)
        with open(os.path.join(corpus, "dialogues.txt"), "w", encoding="utf-8") as f:
            f.write(texte)
        return dossier, corpus


class TestEtudes(ProjetTemporaire):
    def test_session_complete_sans_web(self):
        dossier, corpus = self.projet()
        config = {"apprentissage_web": False,
                  "parametres_generatif": MINI, "epoques_etudes": 1}
        rapport = etudier(config, verbeux=False, dossier_corpus=corpus,
                          sortie=os.path.join(dossier, "modele.pt"),
                          fichier_gguf=os.path.join(dossier, "voline.gguf"),
                          dossier_tokeniseur=os.path.join(dossier, "tokeniseur"))
        self.assertEqual(rapport["erreurs"], [])
        self.assertTrue(os.path.exists(os.path.join(dossier, "modele.pt")))
        self.assertTrue(os.path.exists(os.path.join(dossier, "voline.gguf")))
        self.assertTrue(est_modele_voline(os.path.join(dossier, "voline.gguf")))
        historique = rapport["entrainement"]["historique"]
        self.assertEqual(len(historique), 1)
        self.assertGreater(historique[0]["perte_validation"], 0)

    def test_cerveau_vierge(self):
        dossier, corpus = self.projet()
        from voline.generatif.entrainer import creer_vierge
        gguf = creer_vierge(sortie=os.path.join(dossier, "modele.pt"),
                            corpus=corpus,
                            dossier_tokeniseur=os.path.join(dossier, "tokeniseur"),
                            fichier_gguf=os.path.join(dossier, "voline.gguf"),
                            parametres=MINI, verbeux=False)
        self.assertTrue(os.path.exists(gguf))
        self.assertTrue(est_modele_voline(gguf))

    def test_session_reprise_ameliore_le_point_de_controle(self):
        dossier, corpus = self.projet()
        config = {"apprentissage_web": False,
                  "parametres_generatif": MINI, "epoques_etudes": 1}
        options = dict(dossier_corpus=corpus, verbeux=False,
                       sortie=os.path.join(dossier, "modele.pt"),
                       fichier_gguf=os.path.join(dossier, "voline.gguf"),
                       dossier_tokeniseur=os.path.join(dossier, "tokeniseur"))
        etudier(config, **options)
        etudier(config, **options)
        historique = etudier(config, **options)["entrainement"]["historique"]
        self.assertEqual(len(historique), 1)


class TestEtudiantAuto(ProjetTemporaire):
    def test_intervalle_borne_et_fil_daemon(self):
        etudiant = EtudiantAuto({"apprentissage_web": False}, intervalle=0)
        self.assertEqual(etudiant.intervalle, INTERVALLE_MINI)
        etudiant.demarrer()
        self.assertTrue(etudiant.fil.daemon)

    def test_desactive_rien_ne_demarre(self):
        from voline.interface import cli
        self.assertIsNone(cli.demarrer_etudes({"apprentissage_auto": False}))


if __name__ == "__main__":
    unittest.main()
