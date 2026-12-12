"""Données d'entraînement : le corpus découpé en blocs de tokens.

Chaque document du corpus (un fichier .txt) est encodé puis terminé
par le jeton <|fin|>, pour que VOLINE apprenne où finit une histoire,
un dialogue, un texte. Le tout est découpé en blocs de longueur fixe
égale à la fenêtre de contexte : chaque bloc est un exemple complet de
« lire et deviner le mot suivant ».
"""

import os

import torch
from torch.utils.data import Dataset

from voline.generatif.tokeniseur import JETON_FIN


class JeuDeBlocs(Dataset):
    def __init__(self, tokeniseur, fichiers, contexte: int):
        self.contexte = contexte
        jeton_fin = tokeniseur.token_to_id(JETON_FIN)
        if jeton_fin is None:
            raise ValueError("le jeton <|fin|> manque au tokeniseur : réentraîne-le")
        flux = []
        for fichier in fichiers:
            with open(fichier, encoding="utf-8") as handle:
                texte = handle.read().strip()
            if not texte:
                continue
            flux.extend(tokeniseur.encode(texte).ids)
            flux.append(jeton_fin)
        if len(flux) <= contexte:
            raise ValueError(
                "corpus trop court : il faut au moins contexte+1 tokens "
                f"({contexte + 1}), ajoute du texte dans corpus/"
            )
        self.blocs = [
            torch.tensor(flux[i:i + contexte + 1], dtype=torch.long)
            for i in range(0, len(flux) - contexte, contexte)
        ]

    def __len__(self) -> int:
        return len(self.blocs)

    def __getitem__(self, index: int):
        bloc = self.blocs[index]
        return bloc[:-1], bloc[1:]


def charger_corpus(tokeniseur, dossier_corpus: str, contexte: int,
                   part_validation: float = 0.05):
    """Tous les .txt du corpus → (jeu d'entraînement, jeu de validation)."""
    fichiers = sorted(
        os.path.join(dossier_corpus, nom)
        for nom in os.listdir(dossier_corpus)
        if nom.endswith(".txt")
    )
    if not fichiers:
        raise FileNotFoundError(f"aucun fichier .txt dans {dossier_corpus}")
    jeu = JeuDeBlocs(tokeniseur, fichiers, contexte)
    n_validation = max(1, int(len(jeu) * part_validation))
    entrainement = torch.utils.data.Subset(jeu, range(n_validation, len(jeu)))
    validation = torch.utils.data.Subset(jeu, range(n_validation))
    return entrainement, validation
