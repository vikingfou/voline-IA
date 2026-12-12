"""Tests du moteur maison de VOLINE (lecture GGUF + inférence numpy).

Ils vérifient que le GGUF écrit par le projet peut être relu et fait
parler VOLINE sans aucun moteur externe, et que les calculs numpy
retrouvent ceux du modèle PyTorch entraîné.

Lancement :
    python -m unittest tests.tester_moteur_proprietaire -v
"""

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np
import torch

from voline.generatif.modele import Transformeur
from voline.generatif.tokeniseur import entrainer
from voline.moteur.neuronal import ErreurMoteur
from voline.moteur.proprietaire import MoteurVoline, creer_moteur, est_modele_voline


def ecrire_corpus(textes):
    dossier = tempfile.mkdtemp()
    for i, texte in enumerate(textes):
        with open(os.path.join(dossier, f"corpus_{i}.txt"), "w", encoding="utf-8") as f:
            f.write(texte)
    return dossier


class BaseMoteur(unittest.TestCase):
    """Un mini modèle entraînable + son GGUF exporté dans un dossier temporaire."""

    @classmethod
    def setUpClass(cls):
        corpus = ecrire_corpus([
            "VOLINE : coucou ! la bourse est un marché. \n"
            "Utilisateur : ça va ? \n" * 15,
        ])
        cls.dossier_tokeniseur = os.path.join(corpus, "tokeniseur")
        tokeniseur = entrainer(corpus, taille_vocab=300,
                               dossier_sortie=cls.dossier_tokeniseur)
        torch.manual_seed(0)
        cls.modele = Transformeur(
            tokeniseur.get_vocab_size() + 8, d=16, tetes=2, blocs=2, contexte=16)
        cls.chemin_modele = os.path.join(tempfile.mkdtemp(), "modele.pt")
        cls.modele.sauvegarder(cls.chemin_modele)
        cls.chemin_gguf = os.path.join(tempfile.mkdtemp(), "voline.gguf")
        from voline.generatif.exporter import convertir_en_gguf
        convertir_en_gguf(cls.chemin_modele, cls.dossier_tokeniseur, cls.chemin_gguf)

    def config(self, **surcharge):
        base = {
            "modele": self.chemin_gguf,
            "dossier_tokeniseur": self.dossier_tokeniseur,
            "temperature": 0.8, "top_k": 20, "max_reponse": 30, "graine": 7,
        }
        base.update(surcharge)
        return base


class TestMoteurVoline(BaseMoteur):
    def test_le_gguf_est_reconnu_comme_voline(self):
        self.assertTrue(est_modele_voline(self.chemin_gguf))

    def test_chargement_et_infos(self):
        moteur = MoteurVoline(self.config(), "systeme")
        self.assertIn("moteur maison", moteur.infos())
        self.assertEqual(moteur.d, 16)
        self.assertEqual(moteur.tetes, 2)
        self.assertEqual(len(moteur.blocs), 2)

    def test_logits_numpy_fideles_au_modele_torch(self):
        moteur = MoteurVoline(self.config(), "systeme")
        ids = moteur.tokeniseur.encode("VOLINE : coucou").ids
        ids = (ids * 3)[:moteur.contexte]
        with torch.no_grad():
            logits_torch = self.modele(torch.tensor([ids]))[0][0].numpy()
        logits_np = moteur.logits(ids)
        proba_torch = np.exp(logits_torch - logits_torch.max(-1, keepdims=True))
        proba_torch /= proba_torch.sum(-1, keepdims=True)
        proba_np = np.exp(logits_np - logits_np.max(-1, keepdims=True))
        proba_np /= proba_np.sum(-1, keepdims=True)
        self.assertLess(float(np.abs(proba_torch - proba_np).max()), 0.01)
        self.assertGreaterEqual(
            float((proba_torch.argmax(-1) == proba_np.argmax(-1)).mean()), 0.95)

    def test_generation_deterministe_avec_graine(self):
        config = self.config()
        texte1 = MoteurVoline(config, "systeme").generer(
            [], "salut !")
        texte2 = MoteurVoline(config, "systeme").generer(
            [], "salut !")
        self.assertIsInstance(texte1, str)
        self.assertEqual(texte1, texte2)

    def test_generation_arrete_avant_utilisateur(self):
        moteur = MoteurVoline(self.config(max_reponse=15), "systeme")
        texte = moteur.generer(
            [{"role": "utilisateur", "message": "bonjour"}], "la bourse ?")
        self.assertNotIn("Utilisateur :", texte)

    def test_tokeniseur_manquant_erreur_claire(self):
        with self.assertRaises(ErreurMoteur):
            MoteurVoline(
                self.config(dossier_tokeniseur=tempfile.mkdtemp()), "systeme")

    def test_fabrique_choisit_le_moteur_maison(self):
        moteur = creer_moteur(self.config(), "systeme")
        self.assertIsInstance(moteur, MoteurVoline)

    def test_fabrique_rejette_un_gguf_etranger(self):
        from gguf import GGUFWriter
        chemin = os.path.join(tempfile.mkdtemp(), "autre.gguf")
        ecrivain = GGUFWriter(chemin, arch="autre")
        ecrivain.add_name("AUTRE")
        ecrivain.write_header_to_file()
        ecrivain.close()
        self.assertFalse(est_modele_voline(chemin))


class TestEpuration(BaseMoteur):
    def epure(self, texte, **surcharge):
        moteur = MoteurVoline(self.config(**surcharge), "systeme")
        return moteur._epurer(texte)

    def test_lignes_vides_et_espaces_reduits(self):
        self.assertEqual(self.epure("bonjour\n\n\nla bourse"), "bonjour la bourse")

    def test_mots_repetes_coupees(self):
        self.assertEqual(self.epure("voir voir voir voir fort"), "voir fort")

    def test_ponctuation_orpheline_en_tete(self):
        self.assertEqual(self.epure(". , c'un-il dans la"), "c'un-il dans la")

    def test_limite_de_phrases(self):
        texte = self.epure("un mot. deux mots ! trois mots ? quatre mots. cinq.", max_phrases=2)
        self.assertEqual(texte, "un mot. deux mots !")


if __name__ == "__main__":
    unittest.main()
