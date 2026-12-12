"""Batterie de tests conversationnels de VOLINE.

Chaque test rejoue une conversation complète, avec des formulations
variées, et vérifie le comportement réel — pas un test artificiel.

Lancement :
    python -m unittest tests.tester_conversations -v
"""

import os
import re
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from voline.core.cerveau_regles import Cerveau
from voline.memory.memoire import Memoire


def cerveau_neuf():
    memoire = Memoire(db_path=os.path.join(tempfile.mkdtemp(), "conv.db"))
    return Cerveau(memoire)


class TestConversationsObligatoires(unittest.TestCase):
    """Les 10 tests conversationnels de la spécification VOLINE."""

    def test_1_presentation(self):
        v = cerveau_neuf()
        reponse = v.repondre("Je m'appelle Antonin.")
        self.assertIn("Antonin", reponse)
        self.assertEqual(v.memoire.profil_lire("prenom"), "Antonin")

    def test_2_reformulation(self):
        v = cerveau_neuf()
        reponse = v.repondre("Mon prénom c'est Antonin.")
        self.assertIn("Antonin", reponse)
        reponse2 = v.repondre("Moi c'est Antonin")
        self.assertIn("Antonin", reponse2)
        reponse3 = v.repondre("appelle moi Antonin")
        self.assertIn("Antonin", reponse3)

    def test_3_memoire_apres_plusieurs_echanges(self):
        v = cerveau_neuf()
        v.repondre("Salut !")
        v.repondre("Je m'appelle Antonin.")
        v.repondre("Ca va ?")
        v.repondre("Tu connais des blagues ?")
        reponse = v.repondre("Comment je m'appelle ?")
        self.assertIn("Antonin", reponse)
        reponse2 = v.repondre("quel est mon prénom ?")
        self.assertIn("Antonin", reponse2)

    def test_4_pseudonyme_sans_ecraser_prenom(self):
        v = cerveau_neuf()
        v.repondre("Je m'appelle Antonin.")
        reponse = v.repondre("Mon pseudo est Vifou.")
        self.assertIn("Vifou", reponse)
        self.assertEqual(v.memoire.profil_lire("prenom"), "Antonin")
        self.assertEqual(v.memoire.profil_lire("pseudo"), "Vifou")
        self.assertIn("Vifou", v.repondre("quel est mon pseudo ?"))

    def test_5_correction_explicite(self):
        v = cerveau_neuf()
        v.repondre("Mon pseudo est Vifou.")
        v.repondre("en fait non")
        reponse = v.repondre("Non, je voulais dire Anton.")
        self.assertIn("Anton", reponse)
        self.assertEqual(v.memoire.profil_lire("pseudo"), "Anton")
        correction = v.memoire.rechercher_echanges("pseudo")
        self.assertTrue(correction)

    def test_6_fautes_et_familier(self):
        v = cerveau_neuf()
        reponse = v.repondre("salu voline sava ?")
        self.assertTrue(reponse)
        self.assertNotIn("peu importe", reponse.lower())
        reponse2 = v.repondre("jsui content auj")
        self.assertTrue(reponse2)

    def test_7_pourquoi_le_ciel_est_bleu(self):
        v = cerveau_neuf()
        reponse = v.repondre("Pourquoi le ciel est bleu ?")
        self.assertIn("lumière", reponse.lower())
        reponse2 = v.repondre("c'est quoi le ciel ?")
        self.assertTrue(reponse2)

    def test_8_probleme_de_pommes(self):
        v = cerveau_neuf()
        reponse = v.repondre("J'ai trois pommes et j'en donne une. Combien m'en reste-t-il ?")
        self.assertIn("deux", reponse.lower())
        reponse2 = v.repondre("j'ai cinq billes et j'en perds deux, combien m'en reste-t-il ?")
        self.assertIn("trois", reponse2.lower())

    def test_9_changement_de_sujet(self):
        v = cerveau_neuf()
        v.repondre("c'est quoi un quark ?")
        reponse = v.repondre("bref, passons à autre chose. tu aimes le foot ?")
        self.assertNotIn("quark", reponse.lower())
        reponse2 = v.repondre("c'est quoi un quark ?")
        self.assertIn("particule", reponse2.lower())

    def test_10_information_inconnue(self):
        v = cerveau_neuf()
        reponse = v.repondre("c'est quoi la théorie des cordes ?")
        self.assertTrue(re.search(r"(connais pas|dit rien|sèche|explique)", reponse.lower()))
        reponse2 = v.repondre("je sais pas trop, c'est de la physique compliquée")
        self.assertIn("physique compliquée", reponse2.lower())


class TestCoherenceConversationnelle(unittest.TestCase):
    """Vérifications complémentaires sur le comportement réel."""

    def test_pas_de_repetition_daccueil(self):
        v = cerveau_neuf()
        v.repondre("salut")
        v.repondre("salut")
        derniers = [e["message"] for e in v.memoire.derniers_echanges(4)
                    if e["role"] == "voline"]
        self.assertNotEqual(derniers[-1], derniers[-2])

    def test_demande_precision_plutot_que_hors_sujet(self):
        v = cerveau_neuf()
        v.repondre("salut")
        v.repondre("Je m'appelle Antonin.")
        reponse = v.repondre("zkjehfzkjehf")
        self.assertTrue(re.search(r"(compris|précision|reformul|précise)", reponse.lower()))

    def test_info_confirmee_pas_ecrasee_par_supposition(self):
        v = cerveau_neuf()
        v.repondre("Je m'appelle Antonin.")
        echec = v.memoire.profil_retenir("prenom", "Quelqu'un", statut="suppose")
        self.assertFalse(echec)
        self.assertEqual(v.memoire.profil_lire("prenom"), "Antonin")

    def test_question_indirecte_preNom(self):
        v = cerveau_neuf()
        v.repondre("Je m'appelle Antonin.")
        reponse = v.repondre("tu te souviens de mon prénom ?")
        self.assertIn("Antonin", reponse)

    def test_preferances_personnelles(self):
        v = cerveau_neuf()
        reponse = v.repondre("j'adore le foot")
        self.assertTrue(reponse)
        reponse2 = v.repondre("tu sais ce que j'aime ?")
        self.assertIn("foot", reponse2.lower())

    def test_lieu_habitation(self):
        v = cerveau_neuf()
        reponse = v.repondre("j'habite à Paris")
        self.assertTrue(reponse)
        self.assertEqual(v.memoire.profil_lire("habitation"), "Paris")

    def test_correction_sujet_en_attente(self):
        v = cerveau_neuf()
        v.repondre("Je m'appelle Antonin.")
        v.repondre("c'est quoi un trou noir ?")
        reponse = v.repondre("non je voulais dire un trou de ver")
        self.assertIn("trou de ver", reponse.lower())
        reponse2 = v.repondre("j'en sais rien, c'est un tunnel dans l'espace")
        self.assertIn("tunnel", reponse2.lower())
        reponse3 = v.repondre("c'est quoi un trou de ver ?")
        self.assertIn("tunnel", reponse3.lower())

    def test_apprentissage_nabsorbe_pas_une_question(self):
        v = cerveau_neuf()
        v.repondre("c'est quoi un quark ?")
        reponse = v.repondre("et le soleil, tu connais ?")
        self.assertIn("étoile", reponse.lower())
        self.assertIsNone(v.memoire.connaitre("soleil"))

    def test_reprise_apres_redemarrage(self):
        v1 = Cerveau(Memoire(db_path=os.path.join(tempfile.mkdtemp(), "pers.db")))
        v1.repondre("salut")
        v1.repondre("Je m'appelle Antonin.")
        v1.repondre("Mon pseudo est Vifou.")
        v1.memoire.fermer()

        v2 = Cerveau(Memoire(db_path=v1.memoire.db_path))
        self.assertIn("Antonin", v2.repondre("comment je m'appelle ?"))
        self.assertIn("Vifou", v2.repondre("et mon pseudo ?"))


if __name__ == "__main__":
    unittest.main()
