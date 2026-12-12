"""Classifieur d'intentions de VOLINE : notre premier neurone entraîné.

Ce module associe la vectorisation (`texte.py`) et le réseau from
scratch (`reseau.py`) pour reconnaître l'intention d'un message
(salutation, humeur, question, apprentissage...), en complément de
l'analyseur à motifs : les règles restent la référence sur les messages
évidents, le réseau prend le relais sur les messages ambigus ou
inattendus — et il s'améliore à chaque entraînement hors utilisation.

Le modèle appris est sauvegardé dans data/neurone/ ; il n'existe pas
au départ : tant qu'aucun entraînement n'a eu lieu, `charger()`
renvoie None et VOLINE fonctionne comme avant.
"""

import json
import os

import numpy as np

from voline.neuronal.reseau import ReseauNeuronal
from voline.neuronal.texte import DIM_DEFAUT, matrice

DOSSIER_DEFAUT = os.path.join("data", "neurone")
FICHIER_POIDS = "intentions.npz"
FICHIER_ETIQUETTES = "etiquettes.json"


class ClassifieurIntention:
    """Un réseau entraîné à reconnaître les intentions de VOLINE."""

    def __init__(self, reseau: ReseauNeuronal, etiquettes):
        self.reseau = reseau
        self.etiquettes = list(etiquettes)

    # ---- apprentissage ------------------------------------------------------

    @staticmethod
    def entrainer(exemples, dim: int = DIM_DEFAUT, epoques: int = 40,
                  graine=None) -> "ClassifieurIntention":
        """exemples : liste de couples (texte, intention)."""
        if len(exemples) < 4:
            raise ValueError(
                "pas assez d'exemples pour entraîner le classifieur "
                f"({len(exemples)} reçu(s), 4 minimum)"
            )
        textes = [t for t, _ in exemples]
        etiquettes = sorted({e for _, e in exemples})
        if len(etiquettes) < 2:
            raise ValueError("il faut au moins deux intentions différentes")
        index = {e: i for i, e in enumerate(etiquettes)}
        cibles = np.array([index[e] for _, e in exemples], dtype=np.int64)

        reseau = ReseauNeuronal([dim, 128, 64, len(etiquettes)], graine=graine)
        reseau.entrainer(matrice(textes, dim), cibles, epoques=epoques)
        return ClassifieurIntention(reseau, etiquettes)

    # ---- utilisation --------------------------------------------------------

    def predire(self, texte: str):
        """Un message → (intention, confiance)."""
        X = matrice([texte], self.reseau.tailles[0])
        proba = self.reseau.predire_proba(X)[0]
        i = int(np.argmax(proba))
        return self.etiquettes[i], float(proba[i])

    # ---- persistance --------------------------------------------------------

    def sauvegarder(self, dossier: str = DOSSIER_DEFAUT):
        os.makedirs(dossier, exist_ok=True)
        self.reseau.sauvegarder(os.path.join(dossier, FICHIER_POIDS))
        with open(os.path.join(dossier, FICHIER_ETIQUETTES), "w", encoding="utf-8") as fichier:
            json.dump(self.etiquettes, fichier, ensure_ascii=False, indent=2)

    @classmethod
    def charger(cls, dossier: str = DOSSIER_DEFAUT):
        """Charge le modèle appris, ou None s'il n'existe pas encore."""
        chemin_poids = os.path.join(dossier, FICHIER_POIDS)
        chemin_etiquettes = os.path.join(dossier, FICHIER_ETIQUETTES)
        if not (os.path.exists(chemin_poids) and os.path.exists(chemin_etiquettes)):
            return None
        try:
            reseau = ReseauNeuronal.charger(chemin_poids)
            with open(chemin_etiquettes, encoding="utf-8") as fichier:
                etiquettes = json.load(fichier)
            if len(etiquettes) != reseau.tailles[-1]:
                return None
            return cls(reseau, etiquettes)
        except (OSError, ValueError, KeyError):
            return None
