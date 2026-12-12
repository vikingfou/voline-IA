"""Tests du moteur neuronal GGUF et du cerveau neuronal.

Ces tests ne nécessitent pas de fichier GGUF : ils vérifient la
détection du modèle, les erreurs claires, la construction des prompts
et l'intégration mémoire via un moteur factice (double de test).

Lancement :
    python -m unittest tests.tester_moteur -v
"""

import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from voline.configuration import charger_config, resoudre_chemin, RACINE
from voline.core.cerveau import Cerveau
from voline.memory.memoire import Memoire
from voline.moteur.neuronal import detecter_modele, ErreurMoteur
from voline.moteur.prompt import PROMPT_SYSTEME, contexte_memoire


def memoire_test():
    return Memoire(db_path=os.path.join(tempfile.mkdtemp(), "moteur.db"))


class MoteurFactice:
    """Double de test : renvoie toujours la même réponse."""

    def __init__(self, config=None, reponse="Réponse du modèle."):
        self.config = config or {}
        self.reponse = reponse
        self.derniers_appels = []

    def generer(self, historique, message, contexte=""):
        self.derniers_appels.append({"historique": historique, "message": message,
                                     "contexte": contexte})
        return self.reponse


class TestConfiguration(unittest.TestCase):
    def test_config_par_defaut(self):
        config = charger_config()
        self.assertEqual(config["temperature"], 0.8)
        self.assertEqual(config["dossier_modeles"], "data/modeles")

    def test_resoudre_chemin(self):
        self.assertTrue(os.path.isabs(resoudre_chemin("data/modeles")))
        self.assertEqual(resoudre_chemin("/absolu"), "/absolu")


class TestDetectionModele(unittest.TestCase):
    def test_aucun_modele_message_clair(self):
        config = {"modele": "", "dossier_modeles": "data/inexistant"}
        with self.assertRaises(ErreurMoteur) as contexte:
            detecter_modele(config)
        message = str(contexte.exception)
        self.assertIn("GGUF", message)
        self.assertIn("data/modeles", message)
        self.assertIn("huggingface", message.lower())

    def test_modele_indique_introuvable(self):
        config = {"modele": "data/inexistant/model.gguf"}
        with self.assertRaises(ErreurMoteur) as contexte:
            detecter_modele(config)
        self.assertIn("config.json", str(contexte.exception))

    def test_detection_automatique_plus_recent(self):
        dossier = tempfile.mkdtemp()
        ancien = os.path.join(dossier, "a.gguf")
        recent = os.path.join(dossier, "b.gguf")
        for chemin in (ancien, recent):
            with open(chemin, "wb") as fichier:
                fichier.write(b"x")
        os.utime(ancien, (1, 1))
        config = {"modele": "", "dossier_modeles": dossier}
        self.assertEqual(detecter_modele(config), recent)

    def test_chemin_indique_valide(self):
        fichier = os.path.join(tempfile.mkdtemp(), "model.gguf")
        open(fichier, "wb").close()
        config = {"modele": fichier}
        self.assertEqual(detecter_modele(config), fichier)

    def test_config_existe_dans_projet(self):
        self.assertTrue(os.path.exists(os.path.join(RACINE, "config.json")))


class TestPrompt(unittest.TestCase):
    def test_personnalite_dans_le_systeme(self):
        for mot in ("VOLINE", "féminine", "humour", "courtes"):
            self.assertIn(mot, PROMPT_SYSTEME)

    def test_contexte_vide_si_aucune_memoire(self):
        self.assertEqual(contexte_memoire([], [], {}), "")

    def test_contexte_profil(self):
        texte = contexte_memoire(
            [("prenom", "Antonin", "confirme"), ("aime", "le foot", "confirme")],
            [], {})
        self.assertIn("Antonin", texte)
        self.assertIn("le foot", texte)

    def test_contexte_connaissances_et_attentes(self):
        texte = contexte_memoire(
            [], [("quark", "une particule")],
            {"attente_presentation": True})
        self.assertIn("quark", texte)
        self.assertIn("prénom", texte)


class TestCerveauNeuronal(unittest.TestCase):
    """Le cerveau neuronal, avec un modèle factice."""

    def setUp(self):
        self.moteur = MoteurFactice()
        self.cerveau = Cerveau(memoire_test(), self.moteur)

    def test_reponse_generee_par_le_moteur(self):
        self.assertEqual(self.cerveau.repondre("salut"), "Réponse du modèle.")
        self.assertEqual(len(self.moteur.derniers_appels), 1)
        appel = self.moteur.derniers_appels[0]
        self.assertEqual(appel["message"], "salut")

    def test_le_prompt_contient_personnalite_et_historique(self):
        self.cerveau.repondre("salut")
        self.cerveau.repondre("je m'appelle Antonin")
        appel = self.moteur.derniers_appels[-1]
        self.assertIn("VOLINE", PROMPT_SYSTEME)
        rôles = [e["role"] for e in appel["historique"]]
        self.assertIn("utilisateur", rôles)
        self.assertIn("voline", rôles)

    def test_profil_stocke_pendant_la_conversation(self):
        self.cerveau.repondre("je m'appelle Antonin")
        self.cerveau.repondre("mon pseudo est Vifou")
        self.cerveau.repondre("j'habite à Paris")
        self.cerveau.repondre("j'adore le foot")
        self.assertEqual(self.cerveau.memoire.profil_lire("prenom"), "Antonin")
        self.assertEqual(self.cerveau.memoire.profil_lire("pseudo"), "Vifou")
        self.assertEqual(self.cerveau.memoire.profil_lire("habitation"), "Paris")
        self.assertEqual(self.cerveau.memoire.profil_lire("aime"), "le foot")

    def test_contexte_envoye_au_moteur_contient_le_profil(self):
        self.cerveau.repondre("je m'appelle Antonin")
        self.cerveau.repondre("ça va ?")
        appel = self.moteur.derniers_appels[-1]
        self.assertIn("Antonin", appel["contexte"])

    def test_apprentissage_explicite(self):
        self.cerveau.repondre("retiens que Paris est la capitale de la France")
        self.assertEqual(
            self.cerveau.memoire.connaitre("paris"),
            "la capitale de la france",
        )

    def test_correction_prenom(self):
        self.cerveau.repondre("je m'appelle Antonin")
        self.cerveau.repondre("non je voulais dire Anton")
        self.assertEqual(self.cerveau.memoire.profil_lire("prenom"), "Anton")

    def test_reponse_vide_ne_passe_pas(self):
        self.cerveau.moteur.reponse = "   "
        self.assertTrue(self.cerveau.repondre("salut").strip())

    def test_nettoyage_prefixe(self):
        self.cerveau.moteur.reponse = "VOLINE : Bonjour toi !"
        self.assertEqual(self.cerveau.repondre("salut"), "Bonjour toi !")


if __name__ == "__main__":
    unittest.main()
