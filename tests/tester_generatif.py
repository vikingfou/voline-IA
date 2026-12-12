"""Tests du cerveau génératif de VOLINE (tokeniseur, transformeur, export).

Rapides par construction : dimensions minuscules, entraînements de
quelques pas. Ils vérifient que la chaîne complète fonctionne :
tokeniseur → données → modèle → export GPT2 (la conversion GGUF
elle-même dépend de llama.cpp et est testée à la main).

Lancement :
    python -m unittest tests.tester_generatif -v
"""

import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import torch

from voline.generatif.donnees import JeuDeBlocs
from voline.generatif.modele import Transformeur
from voline.generatif.tokeniseur import JETON_FIN, charger, entrainer


def ecrire_corpus(textes):
    dossier = tempfile.mkdtemp()
    for i, texte in enumerate(textes):
        with open(os.path.join(dossier, f"corpus_{i}.txt"), "w", encoding="utf-8") as f:
            f.write(texte)
    return dossier


class TestTokeniseur(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.corpus = ecrire_corpus([
            "VOLINE : coucou ! tu vas bien aujourd'hui ?\nUtilisateur : ça va super.\n" * 20,
            "La bourse est un marché. Une action est une part d'entreprise. " * 20,
        ])
        cls.dossier_tokeniseur = os.path.join(cls.corpus, "tokeniseur")
        cls.tokeniseur = entrainer(cls.corpus, taille_vocab=400,
                                   dossier_sortie=cls.dossier_tokeniseur)

    def test_aller_retour(self):
        phrase = "salut VOLINE, c'est quoi la bourse ?"
        ids = self.tokeniseur.encode(phrase).ids
        self.assertTrue(ids)
        self.assertEqual(self.tokeniseur.decode(ids), phrase)

    def test_jetons_speciaux_et_sauvegarde(self):
        self.assertIsNotNone(self.tokeniseur.token_to_id(JETON_FIN))
        self.assertTrue(os.path.exists(
            os.path.join(self.dossier_tokeniseur, "tokeniseur.json")))
        self.assertTrue(os.path.exists(
            os.path.join(self.dossier_tokeniseur, "vocab.json")))
        self.assertTrue(os.path.exists(
            os.path.join(self.dossier_tokeniseur, "merges.txt")))
        recharge = charger(self.dossier_tokeniseur)
        self.assertIsNotNone(recharge)
        self.assertEqual(recharge.get_vocab_size(),
                         self.tokeniseur.get_vocab_size())


class TestTransformeur(unittest.TestCase):
    def petit_modele(self, vocab=100):
        torch.manual_seed(0)
        return Transformeur(vocab, d=16, tetes=2, blocs=1, contexte=16)

    def test_formes_et_perte(self):
        modele = self.petit_modele()
        entrees = torch.randint(0, 100, (2, 16))
        cibles = torch.randint(0, 100, (2, 16))
        logits, perte = modele(entrees, cibles)
        self.assertEqual(tuple(logits.shape), (2, 16, 100))
        self.assertTrue(torch.isfinite(perte))

    def test_initialisation_aleatoire_differente(self):
        torch.manual_seed(1)
        a = Transformeur(100, d=16, tetes=2, blocs=1, contexte=16)
        torch.manual_seed(2)
        b = Transformeur(100, d=16, tetes=2, blocs=1, contexte=16)
        self.assertFalse(torch.allclose(a.wte.weight, b.wte.weight))

    def test_apprentissage_baisse_la_perte(self):
        modele = self.petit_modele()
        entrees = torch.randint(0, 100, (8, 16))
        cibles = torch.randint(0, 100, (8, 16))
        optimiseur = torch.optim.AdamW(modele.parameters(), lr=1e-2)
        avant = modele(entrees, cibles)[1].item()
        for _ in range(30):
            optimiseur.zero_grad()
            _, perte = modele(entrees, cibles)
            perte.backward()
            optimiseur.step()
        self.assertLess(modele(entrees, cibles)[1].item(), avant)

    def test_generation(self):
        modele = self.petit_modele()
        modele.eval()
        depart = torch.randint(0, 100, (1, 4))
        suite = modele.generer(depart, nouveaux=10, temperature=0.8, top_k=20)
        self.assertEqual(suite.shape[1], 14)

    def test_etat_gpt2_noms_et_formes(self):
        modele = self.petit_modele()
        etat = modele.etat_gpt2()
        self.assertIn("transformer.wte.weight", etat)
        self.assertIn("transformer.h.0.attn.c_attn.weight", etat)
        qkv = etat["transformer.h.0.attn.c_attn.weight"]
        self.assertEqual(tuple(qkv.shape), (16, 48))
        self.assertTrue(torch.equal(etat["transformer.wte.weight"],
                                    modele.wte.weight.data))

    def test_sauvegarde_et_rechargement(self):
        modele = self.petit_modele()
        chemin = os.path.join(tempfile.mkdtemp(), "modele.pt")
        modele.sauvegarder(chemin)
        copie = Transformeur.charger(chemin)
        entrees = torch.randint(0, 100, (1, 8))
        self.assertTrue(torch.allclose(modele(entrees)[0], copie(entrees)[0]))


class TestDonneesEtExport(unittest.TestCase):
    def test_blocs(self):
        corpus = ecrire_corpus(["mot " * 500])
        tokeniseur = entrainer(corpus, taille_vocab=400,
                               dossier_sortie=os.path.join(corpus, "tokeniseur"))
        jeu = JeuDeBlocs(tokeniseur,
                         [os.path.join(corpus, "corpus_0.txt")], contexte=16)
        self.assertGreater(len(jeu), 1)
        entrees, cibles = jeu[0]
        self.assertEqual(entrees.shape[0], 16)
        self.assertEqual(cibles.shape[0], 16)

    def test_export_gpt2_ecrit_les_fichiers(self):
        modele = Transformeur(100, d=16, tetes=2, blocs=1, contexte=16)
        chemin = os.path.join(tempfile.mkdtemp(), "modele.pt")
        modele.sauvegarder(chemin)

        from voline.generatif import exporter as module_export

        dossier_tokeniseur = ecrire_corpus(["x"])
        export = os.path.join(tempfile.mkdtemp(), "export")
        module_export.exporter_gpt2(chemin, dossier_tokeniseur, export)
        self.assertTrue(os.path.exists(os.path.join(export, "config.json")))
        self.assertTrue(os.path.exists(os.path.join(export, "pytorch_model.bin")))
        with open(os.path.join(export, "config.json"), encoding="utf-8") as f:
            config = json.load(f)
        self.assertEqual(config["model_type"], "gpt2")
        self.assertEqual(config["vocab_size"], 100)


if __name__ == "__main__":
    unittest.main()
