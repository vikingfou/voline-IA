"""Moteur de recherche dans les connaissances de VOLINE.

Recherche par nom (tolérante aux fautes, insensible aux accents et aux
articles), par définition et par attribut. Fusionne deux sources :

1. la base intégrée (donnees.py), chargée avec VOLINE ;
2. les connaissances apprises de l'utilisateur (mémoire durable SQLite),
   qui priment toujours.

C'est ici que vivront plus tard les correspondances apprises par notre
réseau neuronal (étape 6), avec la même interface.
"""

import unicodedata
from difflib import SequenceMatcher

from voline.knowledge.donnees import ENTITES, FAITS
from voline.memory.memoire import Memoire

ARTICLES = ("le ", "la ", "les ", "l'", "un ", "une ", "des ", "du ", "de la ", "de ")
SIMILARITE_MIN = 0.8


def _sans_accents(texte: str) -> str:
    decompose = unicodedata.normalize("NFD", texte.lower())
    return "".join(c for c in decompose if unicodedata.category(c) != "Mn")


def _cle(nom: str) -> str:
    """« La France » → « france », « l'ADN » → « adn »."""
    cle = _sans_accents(nom.strip())
    for article in ARTICLES:
        if cle.startswith(article):
            cle = cle[len(article):]
            break
    return cle.strip(" '’-")


class BaseDeConnaissances:
    """Recherche structurée dans la base intégrée + les savoirs appris."""

    def __init__(self, memoire: Memoire):
        self.memoire = memoire
        self._index: dict = {}
        self._charger_base_integree()

    # ---- construction de l'index -------------------------------------------

    def _charger_base_integree(self):
        for entite in ENTITES:
            for nom in entite["noms"]:
                self._index[_cle(nom)] = entite
        self._faits = [(_cle(s), v, d) for s, v, d in FAITS]
        for sujet, valeur in self.memoire.lister_connaissances():
            if sujet not in self._index:
                self._index[sujet] = {
                    "noms": [sujet], "type": "appris",
                    "definition": valeur, "attributs": {},
                }

    # ---- recherche d'entité --------------------------------------------------

    def chercher_entite(self, texte: str):
        """Trouve l'entité correspondant à un texte, même avec des fautes."""
        cle = _cle(texte)
        if not cle:
            return None
        if cle in self._index:
            return self._index[cle]

        meilleure, score = None, 0.0
        for cle_ref, entite in self._index.items():
            score_ref = SequenceMatcher(None, cle, cle_ref).ratio()
            if score_ref > score:
                meilleure, score = entite, score_ref
        if score >= SIMILARITE_MIN:
            return meilleure
        return None

    def definition(self, texte: str):
        """Définition d'un sujet : d'abord appris, puis base intégrée."""
        cle = _cle(texte)
        for cle_essai in (texte.lower().strip(), cle):
            valeur = self.memoire.connaitre(cle_essai)
            if valeur:
                return valeur, "appris"
        entite = self.chercher_entite(texte)
        if entite:
            return entite["definition"], entite["type"]
        for sujet, valeur_fait, detail in self._faits:
            if sujet == cle or cle in sujet or sujet in cle:
                return valeur_fait, "fait général"
        return None, None

    def attribut(self, texte: str, relation: str):
        """Valeur d'un attribut d'une entité (« capitale de la France »).

        Les relations apprises de l'utilisateur priment sur la base
        intégrée.
        """
        cle = _cle(texte)
        valeur_apprise = self.memoire.connaitre(f"{cle} {relation}")
        if valeur_apprise:
            return valeur_apprise, cle
        entite = self.chercher_entite(texte)
        if not entite:
            return None, None
        for cle_attr, valeur in entite["attributs"].items():
            if _cle(relation) == _cle(cle_attr) or _cle(relation) in _cle(cle_attr):
                return valeur, entite["noms"][0]
        return None, None

    def attributs_connus(self, texte: str) -> dict:
        entite = self.chercher_entite(texte)
        return dict(entite["attributs"]) if entite else {}

    def enrichir(self, sujet: str, relation: str, valeur: str):
        """Mémorise une relation apprise (« Paris est la capitale de la France »)."""
        self.memoire.retenir(f"{_cle(sujet)} {relation}", valeur, confiance=1.0)

    def relation_apprise(self, texte: str, relation: str):
        return self.memoire.connaitre(f"{_cle(texte)} {relation}")

    def taille(self) -> int:
        return len(self._index) + len(self._faits)
