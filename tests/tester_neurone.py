"""Tests du cerveau neuronal from scratch et de l'entraînement hors
utilisation.

Ces tests ne nécessitent ni modèle GGUF ni connexion : ils vérifient la
vectorisation du français, l'apprentissage réel du réseau (il doit
réussir un problème qu'il ne connaît pas), la persistance des poids,
la généralisation sur des phrases jamais vues et l'intégration au
cerveau sans rien casser de l'existant.

Lancement :
    python -m unittest tests.tester_neurone -v
"""

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from voline.core.cerveau import Cerveau
from voline.entrainement.collecte import exemples_semences, rassembler
from voline.entrainement.semences import SEMENCES
from voline.language.analyseur import analyser
from voline.memory.memoire import Memoire
from voline.neuronal.classifieur import ClassifieurIntention
from voline.neuronal.reseau import ReseauNeuronal
from voline.neuronal.texte import DIM_DEFAUT, matrice, vecteur

GRANDE = 12


def entrainer_classifieur(dim=DIM_DEFAUT, epoques=GRANDE * 5):
    return ClassifieurIntention.entrainer(exemples_semences(), dim=dim,
                                          epoques=epoques, graine=7)


class TestVectorisation(unittest.TestCase):
    def test_deterministe_et_normalise(self):
        a = vecteur("salut ça va ?")
        b = vecteur("salut ça va ?")
        self.assertTrue((a == b).all())
        self.assertAlmostEqual(float((a ** 2).sum()), 1.0, places=5)

    def test_fautes_d_orthographe_proches(self):
        propre = vecteur("je suis fatigué ce soir")
        fautif = vecteur("je suis fatigue se soir")
        autre = vecteur("quelle heure est il")
        proche_faute = float(propre @ fautif)
        loin = float(propre @ autre)
        self.assertGreater(proche_faute, loin)
        self.assertGreater(proche_faute, 0.3)

    def test_matrice_vide(self):
        self.assertEqual(matrice([]).shape, (0, DIM_DEFAUT))


class TestReseauNeuronal(unittest.TestCase):
    def test_initialisation_aleatoire_differente(self):
        r1 = ReseauNeuronal([8, 16, 3], graine=1)
        r2 = ReseauNeuronal([8, 16, 3], graine=2)
        self.assertFalse((r1.poids[0] == r2.poids[0]).all())

    def test_apprentissage_reel(self):
        classes = {
            "SALUTATION": ["salut", "bonjour", "coucou", "hello", "yo salut",
                           "bonsoir", "slt toi", "hey coucou"],
            "HUMEUR_NEGATIVE": ["je suis fatigué", "pas le moral", "je suis triste",
                                "journée pourrie", "je vais mal", "chui crevé",
                                "je suis déprimé", "trop stressé"],
            "AUREVOIR": ["au revoir", "à demain", "bonne nuit", "ciao",
                         "je m'en vais", "bye bye", "adieu", "je pars"],
        }
        exemples = [(t, c) for c, textes in classes.items() for t in textes]
        classifieur = ClassifieurIntention.entrainer(exemples, dim=256,
                                                     epoques=60, graine=3)
        self.assertGreater(classifieur.reseau.exactitude(
            matrice([t for t, _ in exemples], 256),
            [classifieur.etiquettes.index(c) for _, c in exemples],
        ), 0.9)

    def test_refuse_une_seule_classe(self):
        reseau = ReseauNeuronal([4, 8, 2], graine=0)
        X = matrice(["oui", "ouais", "ok"], 4)
        with self.assertRaises(ValueError):
            reseau.entrainer(X, [0, 0, 0])

    def test_sauvegarde_et_rechargement(self):
        reseau = ReseauNeuronal([16, 8, 3], graine=5)
        X = matrice(["un deux trois", "quatre cinq six", "sept huit neuf"], 16)
        chemin = os.path.join(tempfile.mkdtemp(), "reseau.npz")
        reseau.sauvegarder(chemin)
        copie = ReseauNeuronal.charger(chemin)
        self.assertEqual(copie.tailles, reseau.tailles)
        self.assertTrue((copie.predire(X) == reseau.predire(X)).all())


class TestClassifieurIntention(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.classifieur = entrainer_classifieur()

    def verifier(self, texte, attendue):
        intention, confiance = self.classifieur.predire(texte)
        self.assertEqual(intention, attendue,
                         f"« {texte} » → {intention} ({confiance:.0%}), "
                         f"attendu {attendue}")

    def test_phrases_jamais_vues(self):
        self.verifier("bonsoir, me voilà enfin", "SALUTATION")
        self.verifier("j'en ai marre, journée de fou, je suis épuisé",
                      "HUMEUR_NEGATIVE")
        self.verifier("merci infiniment pour tout", "MERCI")
        self.verifier("à demain, je vais me coucher", "AUREVOIR")

    def test_sauvegarde_et_chargement(self):
        dossier = tempfile.mkdtemp()
        self.classifieur.sauvegarder(dossier)
        copie = ClassifieurIntention.charger(dossier)
        self.assertIsNotNone(copie)
        self.assertEqual(copie.etiquettes, self.classifieur.etiquettes)
        self.assertEqual(copie.predire("salut toi"),
                         self.classifieur.predire("salut toi"))

    def test_charger_inexistant_renvoie_none(self):
        self.assertIsNone(ClassifieurIntention.charger(tempfile.mkdtemp()))


class TestCollecte(unittest.TestCase):
    def test_semences_couvertes_et_etiquetees(self):
        exemples = exemples_semences()
        self.assertGreater(len(exemples), 200)
        for texte, intention in exemples:
            self.assertIn(texte, SEMENCES[intention])

    def test_semences_coherentes_avec_analyseur(self):
        """La majorité des semences sont confirmées par les règles ; le
        reste est volontaire : fautes d'orthographe, familier et
        formulations que les règles manquent — exactement ce que le
        réseau doit apprendre par lui-même."""
        coherentes = 0
        total = 0
        for texte, intention in exemples_semences():
            if intention in ("QUESTION", "DONNER_INFO", "DISCOURS"):
                continue
            total += 1
            if analyser(texte).intention == intention:
                coherentes += 1
        self.assertGreater(coherentes / total, 0.80)

    def test_rassembler_avec_memoire(self):
        memoire = Memoire(db_path=os.path.join(tempfile.mkdtemp(), "collecte.db"))
        memoire.ajouter_echange("utilisateur", "bonjour voline")
        memoire.ajouter_echange("voline", "coucou !")
        memoire.ajouter_echange("utilisateur", "je suis fatigué ce soir")
        exemples = rassembler(memoire, graine=1)
        textes = [t for t, _ in exemples]
        self.assertIn("bonjour voline", textes)
        self.assertGreater(len(exemples), len(exemples_semences()))
        memoire.fermer()


class MoteurFactice:
    """Double de test : répond toujours pareil, sans modèle GGUF."""

    def __init__(self, config=None):
        self.config = config or {}

    def generer(self, historique, message, contexte=""):
        return "Réponse du modèle."


class TestIntegrationCerveau(unittest.TestCase):
    def test_cerveau_sans_neurone_fonctionne_comme_avant(self):
        memoire = Memoire(db_path=os.path.join(tempfile.mkdtemp(), "sans.db"))
        cerveau = Cerveau(memoire, MoteurFactice(
            {"dossier_neurone": os.path.join(tempfile.mkdtemp(), "vide")}))
        self.assertIsNone(cerveau.neurone)
        reponse = cerveau.repondre("salut !")
        self.assertTrue(reponse)
        memoire.fermer()

    def test_cerveau_avec_neurone_affine_les_messages_douteux(self):
        memoire = Memoire(db_path=os.path.join(tempfile.mkdtemp(), "avec.db"))
        cerveau = Cerveau(memoire, MoteurFactice(
            {"dossier_neurone": os.path.join(tempfile.mkdtemp(), "vide")}))
        cerveau.neurone = entrainer_classifieur()

        douteux = analyser("je suis au fond du trou", "je suis au fond du trou")
        self.assertLess(douteux.confiance, cerveau.seuil_intention)
        cerveau._affiner_intention(douteux)
        self.assertEqual(douteux.intention, "HUMEUR_NEGATIVE")

        evident = analyser("retiens que paris est la capitale de la france",
                           "retiens que paris est la capitale de la france")
        avant = evident.intention
        cerveau._affiner_intention(evident)
        self.assertEqual(evident.intention, avant)

        reponse = cerveau.repondre("je suis au fond du trou")
        self.assertTrue(reponse)
        memoire.fermer()


if __name__ == "__main__":
    unittest.main()
