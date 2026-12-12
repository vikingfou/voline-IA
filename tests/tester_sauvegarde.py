"""Tests des sauvegardes locales de VOLINE (versionnement et restauration).

Ils travaillent dans un faux projet temporaire : aucun appel réseau,
aucun fichier du vrai projet touché.

Lancement :
    python -m unittest tests.tester_sauvegarde -v
"""

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from voline.sauvegarde import (
    ErreurSauvegarde, _dossier_objets, charger_manifeste, creer, lister,
    proteger_fichier, restaurer,
)


class FauxProjet(unittest.TestCase):
    def projet(self, contenu=None):
        dossier = tempfile.mkdtemp()
        os.makedirs(os.path.join(dossier, "data"), exist_ok=True)
        with open(os.path.join(dossier, "config.json"), "w", encoding="utf-8") as f:
            f.write('{"modele": ""}')
        with open(os.path.join(dossier, "data", "voline.db"), "wb") as f:
            f.write(b"memoire")
        for rel, texte in (contenu or {}).items():
            chemin = os.path.join(dossier, rel)
            os.makedirs(os.path.dirname(chemin) or ".", exist_ok=True)
            with open(chemin, "w", encoding="utf-8") as f:
                f.write(texte)
        return dossier


class TestSauvegardes(FauxProjet):
    def test_creer_puis_lister(self):
        dossier = self.projet()
        identifiant = creer(dossier, raison="test", verbeux=False)
        self.assertTrue(identifiant)
        sauvegardes = lister(dossier)
        self.assertEqual(len(sauvegardes), 1)
        self.assertEqual(sauvegardes[0]["id"], identifiant)
        self.assertEqual(sauvegardes[0]["raison"], "test")
        self.assertGreaterEqual(sauvegardes[0]["nb_fichiers"], 2)

    def test_deduplication_objets_identiques(self):
        dossier = self.projet()
        creer(dossier, raison="premiere", verbeux=False)
        creer(dossier, raison="deuxieme", verbeux=False)
        objets = sum(len(n) for _, _, n in os.walk(_dossier_objets(dossier)))
        self.assertEqual(len(lister(dossier)), 2)
        self.assertEqual(objets, 2)

    def test_roundtrip_sauvegarde_et_restauration(self):
        dossier = self.projet({"corpus/notes.txt": "version 1"})
        identifiant = creer(dossier, raison="test", verbeux=False)
        with open(os.path.join(dossier, "corpus/notes.txt"), "w",
                  encoding="utf-8") as f:
            f.write("version 2 cassee")
        os.remove(os.path.join(dossier, "config.json"))
        restaurer(identifiant, dossier, verbeux=False)
        with open(os.path.join(dossier, "corpus/notes.txt"), encoding="utf-8") as f:
            self.assertEqual(f.read(), "version 1")
        self.assertTrue(os.path.exists(os.path.join(dossier, "config.json")))

    def test_restauration_ne_supprime_pas_les_nouveaux_fichiers(self):
        dossier = self.projet()
        identifiant = creer(dossier, raison="test", verbeux=False)
        with open(os.path.join(dossier, "nouveau.txt"), "w", encoding="utf-8") as f:
            f.write("apparu apres")
        restaurer(identifiant, dossier, verbeux=False)
        self.assertTrue(os.path.exists(os.path.join(dossier, "nouveau.txt")))

    def test_restauration_cree_un_point_de_restauration(self):
        dossier = self.projet()
        identifiant = creer(dossier, raison="test", verbeux=False)
        with open(os.path.join(dossier, "config.json"), "w", encoding="utf-8") as f:
            f.write('{"modele": "modifie"}')
        point = restaurer(identifiant, dossier, verbeux=False)
        raisons = [m["raison"] for m in lister(dossier)]
        self.assertTrue(any(r.startswith("avant-restauration") for r in raisons))
        self.assertTrue(point)

    def test_restauration_inconnue_erreur_claire(self):
        dossier = self.projet()
        with self.assertRaises(ErreurSauvegarde):
            charger_manifeste("20000101-000000", dossier)

    def test_retenue_garde_les_dernieres_et_leurs_objets(self):
        dossier = self.projet()
        ids = [creer(dossier, raison=f"n{i}", garde=2, verbeux=False)
               for i in range(4)]
        restantes = [m["id"] for m in lister(dossier)]
        self.assertEqual(len(restantes), 2)
        self.assertIn(ids[-1], restantes)
        for identifiant in restantes:
            manifeste = charger_manifeste(identifiant, dossier)
            for empreinte in manifeste["fichiers"].values():
                objet = os.path.join(_dossier_objets(dossier),
                                     empreinte[:2], empreinte)
                self.assertTrue(os.path.exists(objet))

    def test_protection_fichier_cerveau(self):
        dossier = self.projet({"data/modeles/voline.gguf": "ancien cerveau"})
        chemin = os.path.join(dossier, "data/modeles/voline.gguf")
        identifiant = proteger_fichier(chemin, raison="avant-nouveau-cerveau",
                                       dossier=dossier)
        self.assertTrue(identifiant)
        with open(chemin, "w", encoding="utf-8") as f:
            f.write("nouveau cerveau")
        restaurer(identifiant, dossier, verbeux=False)
        with open(chemin, encoding="utf-8") as f:
            self.assertEqual(f.read(), "ancien cerveau")

    def test_protection_fichier_absent_ne_fait_rien(self):
        dossier = self.projet()
        self.assertIsNone(
            proteger_fichier(os.path.join(dossier, "data/nexistent.gguf"),
                             raison="test", dossier=dossier))

    def test_exclusions(self):
        dossier = self.projet()
        os.makedirs(os.path.join(dossier, "__pycache__"), exist_ok=True)
        with open(os.path.join(dossier, "__pycache__", "x.pyc"), "wb") as f:
            f.write(b"cache")
        manifeste = charger_manifeste(creer(dossier, verbeux=False), dossier)
        self.assertFalse(any("pycache" in rel for rel in manifeste["fichiers"]))


if __name__ == "__main__":
    unittest.main()
