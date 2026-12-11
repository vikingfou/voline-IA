"""Collecte des données d'entraînement de VOLINE.

Deux sources, mélangées à chaque entraînement :

1. **Les semences** (voline/entrainement/semences.py) : incluses
   intégralement, sans plafond — c'est le garde-fou contre l'oubli
   catastrophique.
2. **Les conversations réelles** (mémoire durable SQLite) : chaque
   message utilisateur est repassé dans l'analyseur à motifs ; seuls
   les messages reconnus avec une confiance suffisante deviennent des
   exemples (auto-étiquetage prudent). Un plafond limite leur poids
   pour que les nouveautés enrichissent VOLINE sans écraser ses bases.

Le jeu final est mélangé : l'ordre des données ne doit rien apprendre
de faux au réseau.
"""

import random

from voline.entrainement import semences
from voline.language.analyseur import analyser

SEUIL_CONFIANCE = 0.6
LIMITE_CONVERSATIONS = 400


def exemples_semences() -> list:
    """Toutes les semences, sans exception."""
    return [
        (texte, intention)
        for intention, textes in semences.SEMENCES.items()
        for texte in textes
    ]


def exemples_conversations(memoire, limite: int = LIMITE_CONVERSATIONS) -> list:
    """Auto-étiquetage prudent des vraies conversations."""
    exemples = []
    for brut in memoire.echanges_tous(role="utilisateur", limite=limite):
        analyse = analyser(brut)
        if analyse.confiance >= SEUIL_CONFIANCE:
            exemples.append((brut, analyse.intention))
    return exemples


def rassembler(memoire=None, limite_conversations: int = LIMITE_CONVERSATIONS,
               graine=None) -> list:
    """Jeu d'entraînement complet : semences + conversations, mélangées."""
    exemples = exemples_semences()
    if memoire is not None:
        exemples += exemples_conversations(memoire, limite_conversations)
    random.Random(graine).shuffle(exemples)
    return exemples
