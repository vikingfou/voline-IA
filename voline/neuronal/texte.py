"""Transformation d'un texte français en vecteur numérique.

Le réseau neuronal ne sait manipuler que des nombres : cette étape de
vectorisation est la première couche de lecture du français. Elle est
écrite from scratch, sans tokenizer externe :

1. le texte est mis en minuscules et nettoyé ;
2. on extrait les mots et leurs n-grammes de caractères (3 à 5), ce qui
   rend la lecture robuste aux fautes d'orthographe (« salu » ≈ « salut ») ;
3. chaque fragment est projeté dans un vecteur de taille fixe par
   hachage (technique du « feature hashing » : aucun vocabulaire à
   apprendre, donc aucun mot inconnu) ;
4. le vecteur est normalisé (norme L2) pour que les phrases courtes et
   longues soient comparables.
"""

import re
import zlib

import numpy as np

DIM_DEFAUT = 2048

_MOTS = re.compile(r"[a-zàâäéèêëîïôöùûüçœ0-9']+")


def normaliser(texte: str) -> str:
    """Minuscules + espaces réduits (les accents sont conservés)."""
    texte = (texte or "").lower().strip()
    return re.sub(r"\s+", " ", texte)


def _fragments(texte: str):
    """Mots entiers + n-grammes de caractères bornés (« <salut> »)."""
    for mot in _MOTS.findall(texte):
        borne = f"<{mot}>"
        yield borne
        if len(borne) > 3:
            for taille in (3, 4, 5):
                for i in range(len(borne) - taille + 1):
                    yield borne[i:i + taille]


def vecteur(texte: str, dim: int = DIM_DEFAUT) -> np.ndarray:
    """Un texte → un vecteur creux, haché et normalisé (float32)."""
    v = np.zeros(dim, dtype=np.float32)
    fragments = list(_fragments(normaliser(texte)))
    if not fragments:
        return v
    for fragment in fragments:
        v[zlib.crc32(fragment.encode("utf-8")) % dim] += 1.0
    norme = float(np.linalg.norm(v))
    if norme > 0:
        v /= norme
    return v


def matrice(textes, dim: int = DIM_DEFAUT) -> np.ndarray:
    """Une liste de textes → une matrice (n_textes, dim)."""
    if not textes:
        return np.zeros((0, dim), dtype=np.float32)
    return np.stack([vecteur(t, dim) for t in textes])
