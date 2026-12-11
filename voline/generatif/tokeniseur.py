"""Tokeniseur de VOLINE : un BPE entraîné sur notre propre corpus.

Le tokeniseur est la première chose que VOLINE apprend : découper le
français (et ses fautes) en morceaux numérotés. Il est entraîné par le
projet sur les fichiers de corpus/ — rien n'est téléchargé, rien
n'est pré-entraîné. Sauvegarde double :

- tokeniseur.json : format interne de la bibliothèque tokenizers ;
- vocab.json + merges.txt : format GPT2, requis par la conversion GGUF.
"""

import glob
import os

from tokenizers import Tokenizer, decoders, models, pre_tokenizers, trainers

JETON_FIN = "<|fin|>"
NOM_FICHIER = "tokeniseur.json"
TAILLE_VOCAB_DEFAUT = 8000


def fichiers_corpus(dossier_corpus: str) -> list:
    fichiers = sorted(glob.glob(os.path.join(dossier_corpus, "*.txt")))
    if not fichiers:
        raise FileNotFoundError(
            f"aucun fichier .txt dans {dossier_corpus} : ajoute au moins "
            "corpus/dialogues.txt (des exemples de conversations de VOLINE)"
        )
    return fichiers


def entrainer(dossier_corpus: str = "corpus", taille_vocab: int = TAILLE_VOCAB_DEFAUT,
              dossier_sortie: str = os.path.join("data", "generatif", "tokeniseur")):
    """Entraîne le BPE sur tous les .txt du corpus et sauvegarde."""
    fichiers = fichiers_corpus(dossier_corpus)
    tokeniseur = Tokenizer(models.BPE())
    tokeniseur.pre_tokenizer = pre_tokenizers.ByteLevel(add_prefix_space=False)
    tokeniseur.decoder = decoders.ByteLevel()
    entraineur = trainers.BpeTrainer(
        vocab_size=taille_vocab,
        special_tokens=[JETON_FIN],
        initial_alphabet=pre_tokenizers.ByteLevel.alphabet(),
    )
    tokeniseur.train(fichiers, entraineur)

    os.makedirs(dossier_sortie, exist_ok=True)
    tokeniseur.save(os.path.join(dossier_sortie, NOM_FICHIER))
    tokeniseur.model.save(dossier_sortie)
    return tokeniseur


def charger(dossier: str = os.path.join("data", "generatif", "tokeniseur")):
    """Recharge le tokeniseur entraîné, ou None s'il n'existe pas."""
    chemin = os.path.join(dossier, NOM_FICHIER)
    if not os.path.exists(chemin):
        return None
    return Tokenizer.from_file(chemin)
