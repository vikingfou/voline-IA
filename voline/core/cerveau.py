"""Cœur conversationnel de VOLINE.

Le cerveau orchestre les modules : il normalise le message, identifie
l'intention, interroge sa mémoire, raisonne sur le contexte, puis
construit la réponse avec sa personnalité.

Boucles d'apprentissage gérées ici :
- présentation (« je m'appelle X ») → mémorise le prénom ;
- enseignement explicite (« retiens que X est Y ») → confiance 1.0 ;
- enseignement implicite : quand VOLINE ne sait pas et que la phrase
  suivante de l'utilisateur ressemble à une réponse, elle l'associe au
  dernier sujet inconnu (confiance 0.9) et demande confirmation ;
- « et toi ? » → répond en fonction de sa dernière question.
"""

from voline.language import normalizer, intent as intentions
from voline.memory.memoire import Memoire
from voline.core import personnalite


class Cerveau:
    """Orchestrateur principal : un objet Cerveau = une VOLINE vivante."""

    def __init__(self, memoire: Memoire = None):
        self.memoire = memoire or Memoire()
        self.premier_contact = self.memoire.compter_echanges() == 0
        if not self.premier_contact:
            self.prenom = self.memoire.connaitre("prenom de l'utilisateur")
        else:
            self.prenom = None

    # ---- point d'entrée ----------------------------------------------------

    def repondre(self, brut: str) -> str:
        """Traite un message utilisateur brut et retourne la réponse."""
        message = self._preparer(brut)
        self.memoire.ajouter_echange("utilisateur", brut)

        reponse = self._router(message)
        self.memoire.ajouter_echange("voline", reponse)
        return reponse

    # ---- analyse ------------------------------------------------------------

    def _preparer(self, brut: str) -> intentions.Message:
        texte = normalizer.nettoyer(brut)
        return intentions.Message(
            brut=brut,
            normalise=normalizer.normaliser(brut),
            est_question="?" in texte,
            est_exclamation="!" in texte,
        )

    def _router(self, message: intentions.Message) -> str:
        intention = intentions.analyser(message)

        # contexte : l'utilisateur répond à une question que VOLINE a posée
        if self.memoire.attente_apprentissage and intention.type in (
            "DISCOURS", "AFFIRMATION", "QUESTION_LIBRE"
        ):
            return self._apprendre_implicite(message.normalise)
        if self.memoire.attente_presentation and intention.type in (
            "DISCOURS", "AFFIRMATION"
        ):
            return self._retenir_prenom(message.normalise)

        gestions = {
            "SALUTATION": self._salutation,
            "AUREVOIR": self._aurevoir,
            "COMMENT_VA": self._comment_va,
            "ET_TOI": self._et_toi,
            "MERCI": lambda m: personnalite.merci(),
            "PRESENTATION": self._presentation,
            "DEMANDER_NOM": lambda m: personnalite.demande_nom(),
            "DEMENDER_AGE": lambda m: personnalite.donne_age(),
            "HUMEUR_POSITIVE": lambda m: personnalite.humeur_positive(),
            "HUMEUR_NEGATIVE": lambda m: personnalite.humeur_negative(),
            "APPRENDRE": self._apprendre_explicite,
            "BLAGUE": lambda m: personnalite.lance_blague(),
            "CAPACITES": lambda m: personnalite.capacites(),
            "CONFIANCE": lambda m: personnalite.critique(),
            "COMPLIMENT": lambda m: personnalite.compliment(),
            "OUBLIER": self._oublier,
        }

        if intention.type in gestions:
            return gestions[intention.type](message)

        return self._raisonner(message, intention)

    # ---- raisonnement (étape 5, version de base) ---------------------------

    def _raisonner(self, message, intention) -> str:
        texte = message.normalise

        # cas 1 : question sur une connaissance durable
        if intention.type in ("QUESTION_LIBRE", "DEMANDE_DEF", "DEMANDE_SOUVENIR"):
            sujet = intention.slots.get("sujet") or self._extraire_sujet(texte)
            if sujet:
                self.memoire.sujet_courant = sujet
                valeur = self.memoire.connaitre(sujet)
                if valeur:
                    return personnalite.fait_reconnu(sujet, valeur)
                self.memoire.attente_apprentissage = sujet
                self.memoire.derniere_question = None
                return personnalite.demande_apprentissage(sujet)

        # cas 2 : affirmation nommée « X est Y » → connaissance candidate
        decouverte = self._detecter_definition(texte)
        if decouverte:
            sujet, valeur = decouverte
            if self.memoire.connaitre(sujet):
                return personnalite.fait_reconnu(sujet, self.memoire.connaitre(sujet))
            self.memoire.retenir(sujet, valeur, source="hypothèse", confiance=0.5)
            return personnalite.demande_confirmation(f"{sujet} est {valeur}")

        # cas 3 : question libre inconnue
        if intention.type == "QUESTION_LIBRE":
            sujet = self._extraire_sujet(texte)
            if sujet:
                self.memoire.attente_apprentissage = sujet
            return personnalite.ignore(sujet)

        # cas 4 : conversation libre → relance avec le contexte
        return self._relancer(message)

    def _relancer(self, message) -> str:
        if self.memoire.sujet_courant:
            sujet = self.memoire.sujet_courant
            return personnalite.demande_confirmation(
                f"qu'on parlait de {sujet}"
            ).replace("c'est bien ça ?", "on en reparle ?")
        if not self.prenom:
            self.memoire.attente_presentation = True
            return "Au fait, je ne connais pas encore ton prénom ! Tu t'appelles comment ?"
        return personnalite.salutation(self.prenom)

    # ---- apprentissage -------------------------------------------------------

    def _apprendre_explicite(self, message) -> str:
        fait = self.memoire.attente_apprentissage
        intention = intentions.analyser(message)
        brut = intention.slots.get("fait") or message.normalise
        decoupe = self._decouper_fait(brut)
        if not decoupe:
            self.memoire.attente_apprentissage = None
            return "Hmm, je n'ai pas compris la leçon. Essaie : « retiens que X est Y »"
        sujet, valeur = decoupe
        self.memoire.retenir(sujet, valeur, source="utilisateur", confiance=1.0)
        self.memoire.attente_apprentissage = None
        self.memoire.sujet_courant = sujet
        return personnalite.remercie_apprentissage(sujet, valeur)

    def _apprendre_implicite(self, reponse: str) -> str:
        sujet = self.memoire.attente_apprentissage
        valeur = reponse.strip(" .!?")
        if len(valeur) < 2 or intentions.analyser(
            intentions.Message(valeur, valeur)
        ).type == "NEGATION":
            self.memoire.attente_apprentissage = None
            return "D'accord, je note que tu ne voulais pas m'apprendre ça hehe"
        self.memoire.retenir(sujet, valeur, source="utilisateur", confiance=1.0)
        self.memoire.attente_apprentissage = None
        self.memoire.sujet_courant = sujet
        return personnalite.remercie_apprentissage(sujet, valeur)

    def _presentation(self, message) -> str:
        nom = message.slots.get("nom")
        return self._retenir_prenom(nom or message.normalise)

    def _retenir_prenom(self, texte: str) -> str:
        nom = texte.strip(" .!?")
        if len(nom.split()) > 2 or len(nom) < 2:
            self.memoire.attente_presentation = False
            return "Bon, peu importe ! On peut bavarder d'autre chose si tu veux"
        nom = nom.capitalize()
        self.prenom = nom
        self.memoire.retenir("prenom de l'utilisateur", nom, confiance=1.0)
        self.memoire.attente_presentation = False
        return personnalite.salutation(nom) + " J'ai bien retenu ton prénom !"

    def _oublier(self, message) -> str:
        sujet = self.message_slots_oublier(message)
        if sujet and self.memoire.oublier(sujet):
            if sujet == "prenom de l'utilisateur":
                self.prenom = None
            return f"C'est fait, j'ai tout oublié sur « {sujet} »"
        return "Je n'ai rien trouvé à oublier avec ça. Essaie : /oublier <sujet>"

    @staticmethod
    def message_slots_oublier(message) -> str:
        intention = intentions.analyser(message)
        return intention.slots.get("sujet")

    # ---- réponses contextuelles ---------------------------------------------

    def _salutation(self, message) -> str:
        if self.premier_contact:
            self.premier_contact = False
            self.memoire.attente_presentation = True
            return (
                personnalite.salutation(None) + " "
                "Je suis toute nouvelle ! Comment tu t'appelles ?"
            )
        if self.memoire.attente_presentation:
            return personnalite.salutation(None)
        return personnalite.salutation(self.prenom)

    def _aurevoir(self, message) -> str:
        return personnalite.aurevoir(self.prenom)

    def _comment_va(self, message) -> str:
        self.memoire.derniere_question = "comment va l'utilisateur"
        return personnalite.comment_va()

    def _et_toi(self, message) -> str:
        if self.memoire.derniere_question == "comment va l'utilisateur":
            return (
                "Ah non, c'est moi qui te demande hehe ! Alors, "
                "de ton côté, ça va ?"
            )
        return "Moi ? Toujours en forme, mes circuits tournent bien ! Et toi ?"

    # ---- outils ---------------------------------------------------------------

    @staticmethod
    def _decouper_fait(fait: str):
        """« X est Y » / « X c'est Y » / « X = Y » → (X, Y)."""
        for separateur in (" est ", " c'est ", " = ", " signifie ", " veut dire "):
            if separateur in fait:
                sujet, valeur = fait.split(separateur, 1)
                sujet, valeur = sujet.strip(), valeur.strip(" .!?")
                if sujet and valeur:
                    return sujet, valeur
        return None

    def _detecter_definition(self, texte: str):
        decoupe = self._decouper_fait(texte)
        if not decoupe:
            return None
        sujet, valeur = decoupe
        if sujet in ("ça", "cela", "ce", "il", "elle", "c"):
            return None
        if len(sujet.split()) > 4 or len(valeur.split()) > 12:
            return None
        return sujet, valeur

    @staticmethod
    def _extraire_sujet(texte: str) -> str:
        mots_vides = {
            "qu", "est", "ce", "que", "qui", "quoi", "comment", "pourquoi",
            "ou", "où", "quand", "tu", "je", "il", "elle", "on", "nous",
            "vous", "le", "la", "les", "un", "une", "des", "de", "du",
            "sais", "sait", "connais", "connaît", "penses", "pense",
            "veux", "peux", "peut", "dis", "dit", "moi", "toi", "c'est",
            "c", "ça", "se", "sa", "son", "et", "à", "a", "au", "aux",
            "en", "sur", "pour", "par", "pas", "ne", "plus", "mais",
        }
        mots = [
            m.strip("?!.,'") for m in texte.replace("c'est quoi", "")
            .replace("qu'est-ce que", "").replace("tu te souviens de", "")
            .split()
        ]
        mots = [m for m in mots if m and m not in mots_vides and len(m) > 1]
        return " ".join(mots) if mots else None
