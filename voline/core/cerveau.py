"""Cœur neuronal de VOLINE.

Le modèle GGUF assure la compréhension et la génération du langage :
aucune réponse n'est préprogrammée. Le rôle du cerveau est :

1. d'analyser le message pour la **gestion de la mémoire** (informations
   personnelles, enseignements explicites, corrections, oublis) ;
2. de construire le prompt : personnalité + mémoire pertinente
   (profil, connaissances, attentes) + derniers échanges ;
3. de demander la réponse au moteur neuronal ;
4. de vérifier qu'une réponse non vide a bien été produite.

La base de connaissances et les mémoires restent gérées par le projet :
le modèle ne « rêve » pas la mémoire de VOLINE, il la reçoit.
"""

import re

from voline.configuration import resoudre_chemin
from voline.knowledge.base import BaseDeConnaissances
from voline.memory.memoire import Memoire
from voline.moteur.prompt import PROMPT_SYSTEME, contexte_memoire
from voline.neuronal.classifieur import ClassifieurIntention
from voline.reasoning import problemes
from voline.language.analyseur import analyser
from voline.language import normalizer


class Cerveau:
    """Un objet Cerveau = une VOLINE vivante, adossée à son modèle GGUF."""

    def __init__(self, memoire: Memoire, moteur):
        self.memoire = memoire
        self.moteur = moteur
        self.savoir = BaseDeConnaissances(memoire)
        self.seuil_intention = float(
            getattr(moteur, "config", {}).get("seuil_intention", 0.35)
        )
        self.neurone = ClassifieurIntention.charger(
            resoudre_chemin(
                getattr(moteur, "config", {}).get("dossier_neurone", "data/neurone")
            )
        )
        self.prenom = memoire.profil_lire("prenom")
        self.pseudo = memoire.profil_lire("pseudo")
        self.attente_correction = None
        self.premier_contact = self.memoire.compter_echanges() == 0
        if self.premier_contact:
            self.memoire.attente_presentation = True

    # ---- point d'entrée ----------------------------------------------------

    def repondre(self, brut: str) -> str:
        analyse = analyser(brut, normalizer.normaliser(brut))
        self._affiner_intention(analyse)
        self.memoire.ajouter_echange("utilisateur", brut)

        self._gerer_memoire(analyse)

        probleme = problemes.resoudre(analyse.normalise)
        message = brut if not probleme else (
            f"{brut}\n"
            f"(Indication de raisonnement à utiliser naturellement : {probleme})"
        )

        reponse = self.moteur.generer(
            self.memoire.derniers_echanges(self._nb_echanges()),
            message,
            contexte=self.contexte(),
        )
        reponse = self._nettoyer(reponse)
        self.memoire.ajouter_echange("voline", reponse)
        return reponse

    def _nb_echanges(self) -> int:
        return max(2, int(self.moteur.config.get("nb_echanges_memoire", 6)))

    def _affiner_intention(self, analyse):
        """Le réseau neuronal prend le relais sur les messages ambigus.

        L'analyseur à motifs reste maître sur les messages évidents
        (confiance haute) : les règles explicites, notamment APPRENDRE
        et les corrections, ne sont jamais contredites. Sur un message
        douteux, le classifieur entraîné hors utilisation donne son avis.
        """
        if self.neurone is None or analyse.confiance >= self.seuil_intention:
            return analyse
        intention, confiance = self.neurone.predire(analyse.normalise)
        if confiance >= self.seuil_intention:
            analyse.intention = intention
            analyse.confiance = confiance
        return analyse

    @staticmethod
    def _nettoyer(reponse: str) -> str:
        reponse = reponse.strip()
        if reponse.startswith("VOLINE :"):
            reponse = reponse[len("VOLINE") + 2:].strip()
        return reponse or "Je cherche mes mots... redemande-moi !"

    # ---- contexte fourni au modèle -----------------------------------------

    def contexte(self) -> str:
        return contexte_memoire(
            self.memoire.profil_lister(),
            self.memoire.lister_connaissances()[:8],
            {
                "attente_presentation": self.memoire.attente_presentation,
                "attente_correction": self.attente_correction,
            },
        )

    # ---- gestion de la mémoire (pas de génération de phrases ici) ---------

    def _gerer_memoire(self, analyse):
        entites = analyse.entites

        if entites.get("pseudo"):
            nouveau = entites["pseudo"]
            if self.pseudo and self.pseudo != nouveau:
                self.memoire.profil_retenir("pseudo", nouveau, forcer=True)
            elif not self.pseudo:
                self.pseudo = nouveau
                self.memoire.profil_retenir("pseudo", nouveau)
            self.memoire.derniere_info = {"pseudo": nouveau}

        if entites.get("prenom"):
            nouveau = entites["prenom"]
            if self.prenom and self.prenom != nouveau:
                self.memoire.profil_retenir("prenom", nouveau, forcer=True)
            elif not self.prenom:
                self.prenom = nouveau
                self.memoire.profil_retenir("prenom", nouveau)
                self.premier_contact = False
                self.memoire.attente_presentation = False
            self.memoire.derniere_info = {"prenom": nouveau}

        for attribut in ("habitation", "aime", "n'aime pas"):
            if entites.get(attribut):
                self.memoire.profil_retenir(attribut, entites[attribut])
                self.memoire.derniere_info = {attribut: entites[attribut]}

        if analyse.intention == "APPRENDRE":
            self._apprendre(analyse.normalise)

        if analyse.correction and analyse.correction[1]:
            self._corriger(analyse.correction)

        if analyse.intention == "OUBLIER":
            sujet = self._sujet_oubli(analyse.normalise)
            if sujet:
                self.memoire.oublier(sujet)

        if (self.memoire.attente_apprentissage
                and analyse.intention in ("DISCOURS", "AFFIRMATION")
                and not entites):
            self._apprendre_implicite(analyse.normalise)

    def _apprendre(self, texte: str):
        fait = re.sub(r"^(apprends que|retiens que|note que)s?\s+", "", texte)
        decoupe = self._decouper(fait)
        if decoupe:
            sujet, valeur = decoupe
            self.memoire.retenir(sujet, valeur, source="utilisateur", confiance=1.0)
            self.memoire.attente_apprentissage = None

    def _apprendre_implicite(self, texte: str):
        sujet = self.memoire.attente_apprentissage
        valeur = texte.strip(" .!?")
        decoupe = self._decouper(valeur)
        if decoupe:
            valeur = decoupe[1]
        if len(valeur) >= 2:
            self.memoire.retenir(sujet, valeur, source="utilisateur", confiance=1.0)
        self.memoire.attente_apprentissage = None

    def _corriger(self, correction):
        cible, nouvelle = correction
        if not nouvelle:
            return
        derniere = self.memoire.derniere_info
        if derniere:
            attribut, ancienne_valeur = next(iter(derniere.items()))
            if attribut in ("prenom", "pseudo"):
                self.memoire.profil_retenir(attribut, nouvelle.capitalize(),
                                            forcer=True)
                if attribut == "prenom":
                    self.prenom = nouvelle.capitalize()
                else:
                    self.pseudo = nouvelle.capitalize()
            elif attribut == "definition" and self.memoire.connaitre(ancienne_valeur):
                self.memoire.retenir(ancienne_valeur, nouvelle,
                                     source="correction utilisateur")
        elif self.memoire.attente_apprentissage:
            self.memoire.attente_apprentissage = nouvelle
        self.memoire.ajouter_echange("correction", f"{cible}: {nouvelle}")

    @staticmethod
    def _sujet_oubli(texte: str):
        extraction = re.search(
            r"(?:oublie|efface|supprime)\s+(?:que\s+|tout sur\s+)?(.+)", texte)
        return extraction.group(1).strip(" ?!.") if extraction else ""

    @staticmethod
    def _decouper(fait: str):
        for separateur in (" est ", " c'est ", " = ", " signifie ", " veut dire "):
            if separateur in fait:
                sujet, valeur = fait.split(separateur, 1)
                sujet, valeur = sujet.strip(" ,.!?"), valeur.strip(" ,.!?")
                if sujet and valeur:
                    return sujet, valeur
        return None
