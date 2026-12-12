"""Cœur conversationnel à règles de VOLINE — repli et tests.

Ce cerveau historique (réponses construites par règles) est conservé
comme repli sans modèle et comme socle de tests. En fonctionnement
normal, le cerveau neuronal (cerveau.py) assure la conversation.

Chaque message suit sept étapes :
1. compréhension (normalisation + analyse sémantique) ;
2. identification de l'intention (score la plus élevée) ;
3. examen du contexte (attentes en cours, sujet courant, dernière info) ;
4. consultation de la mémoire (profil, connaissances, échanges) ;
5. utilisation des connaissances structurées ;
6. construction d'une réponse adaptée ;
7. vérification de cohérence (la réponse répond-elle à la question ?).

Si VOLINE ne comprend pas, elle demande une précision au lieu de
changer de sujet. Les informations confirmées ne sont jamais remplacées
par des suppositions : seule une correction explicite les modifie.
"""

import re
import time

from voline.language import normalizer
from voline.language.analyseur import analyser, MOTS_VIDES_SUJET
from voline.knowledge.base import BaseDeConnaissances
from voline.memory.memoire import Memoire
from voline.core import personnalite
from voline.reasoning import problemes

JOURS_FR = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MOIS_FR = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
           "août", "septembre", "octobre", "novembre", "décembre"]

MOTS_CALCUL = [("divisé par", "/"), ("sur", "/"), ("plus", "+"), ("moins", "-"), ("fois", "*")]
EXPRESSION_VALIDE = re.compile(r"^[0-9+\-*/(). ]+$")


class Cerveau:
    """Orchestrateur principal : un objet Cerveau = une VOLINE vivante."""

    def __init__(self, memoire: Memoire = None):
        self.memoire = memoire or Memoire()
        self.savoir = BaseDeConnaissances(self.memoire)
        self.premier_contact = self.memoire.compter_echanges() == 0
        self.prenom = self.memoire.profil_lire("prenom")
        self.pseudo = self.memoire.profil_lire("pseudo")
        self.attente_correction = None
        if self.premier_contact:
            self.memoire.attente_presentation = True

    # ---- point d'entrée ----------------------------------------------------

    def repondre(self, brut: str) -> str:
        """Traite un message utilisateur brut et retourne la réponse."""
        analyse = analyser(brut, normalizer.normaliser(brut))
        self.memoire.ajouter_echange("utilisateur", brut)

        reponse = self._pipeline(analyse)
        reponse = self._verifier(analyse, reponse)

        self.memoire.ajouter_echange("voline", reponse)
        return reponse

    # ---- pipeline : intention → contexte → réponse -------------------------

    def _pipeline(self, analyse) -> str:
        intention = analyse.intention

        # corrections en attente de confirmation
        if self.attente_correction and intention == "AFFIRMATION":
            attribut, valeur = self.attente_correction
            self.attente_correction = None
            return self._appliquer_correction(attribut, valeur, forcer=True)

        gestions = {
            "AUREVOIR": self._aurevoir,
            "SALUTATION": self._salutation,
            "MERCI": lambda a: personnalite.merci(),
            "PLEASANTERIE": lambda a: personnalite.lance_blague(),
            "CHANGEMENT_SUJET": self._changer_sujet,
            "REPRENDRE": self._reprendre,
            "HEURE_DATE": self._heure_date,
            "CALCUL": self._calculer,
            "PRESENTATION": self._presentation,
            "PSEUDO": self._pseudo,
            "QUESTION_PROFIL": self._question_profil,
            "CORRECTION": self._correction,
            "HUMEUR_POSITIVE": lambda a: personnalite.humeur_positive(),
            "HUMEUR_NEGATIVE": lambda a: personnalite.humeur_negative(),
            "COMMENT_VA": self._comment_va,
            "ET_TOI": self._et_toi,
            "COMPLIMENT": lambda a: personnalite.compliment(),
            "CRITIQUE": lambda a: personnalite.critique(),
            "OUBLIER": self._oublier,
        }

        if intention in gestions:
            reponse = gestions[intention](analyse)
            if intention != "SALUTATION" or not self.premier_contact:
                return reponse

        # questions : routage par type
        if intention == "QUESTION" or analyse.type_question:
            reponse = self._repondre_question(analyse)
            if reponse:
                return reponse

        # information donnée volontairement
        if analyse.entites:
            return self._enregistrer_infos(analyse)

        if intention == "APPRENDRE":
            return self._apprendre_explicite(analyse)

        # réponse à une attente en cours (uniquement si le message
        # ressemble vraiment à une réponse : courte ou de la forme X est Y,
        # jamais une nouvelle question)
        if self.memoire.attente_apprentissage and intention in (
            "DISCOURS", "AFFIRMATION"
 ):
            premier_mot = analyse.normalise.split()[0] if analyse.normalise else ""
            interrogatif = premier_mot in (
                "quel", "quelle", "quels", "quelles", "quand", "comment",
                "où", "ou", "combien", "pourquoi", "qui", "quoi", "est-ce",
            )
            reponse_probable = (self._decouper_fait(analyse.normalise)
                                or len(analyse.normalise.split()) <= 4) and not interrogatif
            if reponse_probable:
                return self._apprendre_implicite(analyse.normalise)

        if analyse.donnee:
            reponse = self._retenir_definition(analyse)
            self.memoire.attente_apprentissage = None
            return reponse

        if self.memoire.attente_presentation and intention in ("DISCOURS", "AFFIRMATION"):
            return self._enregistrer_prenom(analyse.normalise)

        return self._pas_compris(analyse)

    # ---- étape 7 : vérification -------------------------------------------

    def _verifier(self, analyse, reponse: str) -> str:
        """Vérifie la cohérence réponse ↔ question."""
        if not reponse or not reponse.strip():
            return personnalite.demande_precision()
        if analyse.est_question and self._reponse_hors_sujet(analyse, reponse):
            return personnalite.demande_precision()
        return reponse

    @staticmethod
    def _reponse_hors_sujet(analyse, reponse: str) -> bool:
        marques_incomprehension = (
            "peu importe", "reparle", "pas compris", "précision",
            "reformul", "en reparler",
        )
        return any(marque in reponse.lower() for marque in marques_incomprehension)

    def _pas_compris(self, analyse) -> str:
        if self.memoire.attente_presentation:
            return personnalite.demande_prenom()
        if self.prenom:
            return (
                f"Je ne suis pas sûre d'avoir compris, {self.prenom}. "
                "Tu peux reformuler ?"
            )
        return personnalite.demande_precision()

    # ---- questions ----------------------------------------------------------

    def _repondre_question(self, analyse):
        type_q = analyse.type_question or "generale"
        texte = analyse.normalise
        # une question déplace l'attention : les corrections à venir
        # viseront la question, plus la dernière info personnelle
        self.memoire.derniere_info = None

        if type_q == "profil":
            return self._question_profil(analyse)

        if type_q == "combien":
            probleme = problemes.resoudre(texte)
            if probleme:
                return probleme
            return self._calculer(analyse)

        if type_q == "pourquoi":
            return self._question_pourquoi(analyse)

        if type_q in ("capitale", "localisation", "personne", "definition",
                      "generale", "quel", "comment", "quand"):
            reponse = self._chercher_savoir(analyse, type_q)
            if reponse:
                return reponse
            if type_q == "comment":
                return personnalite.capacites()
            if type_q == "quand":
                return self._heure_date(analyse)

        # question sans réponse connue : demande d'apprentissage
        sujet = self._extraire_sujet(texte)
        if sujet:
            self.memoire.sujet_courant = sujet
            self.memoire.attente_apprentissage = sujet
            self.memoire.derniere_question = texte
            self.memoire.derniere_info = None
            return personnalite.demande_apprentissage(sujet)
        return personnalite.demande_precision()

    def _chercher_savoir(self, analyse, type_q):
        texte = analyse.normalise
        if type_q == "capitale":
            extraction = re.search(
                r"(?:capitale|capital)\s+(?:d[e']|du|des|de la|de l')\s*(.+)", texte)
            if not extraction:
                return None
            sujet = extraction.group(1).strip(" ?!.")
            valeur, nom = self.savoir.attribut(sujet, "capitale")
            if valeur:
                self.memoire.sujet_courant = nom
                return personnalite.fait_capitale(nom, valeur)
            self.memoire.attente_apprentissage = f"capitale de {sujet}"
            return personnalite.demande_apprentissage(f"la capitale de {sujet}")

        if type_q == "localisation":
            extraction = re.search(
                r"(?:où se trouve|ou se trouve|où est situé|dans quel pays"
                r"|dans quelle ville|dans quelle région|où est)\s*(.+)", texte)
            if not extraction:
                return None
            sujet = extraction.group(1).strip(" ?!.")
            valeur, nom = self.savoir.attribut(sujet, "pays")
            if valeur:
                self.memoire.sujet_courant = nom
                return personnalite.fait_localisation(nom, valeur)
            self.memoire.attente_apprentissage = f"où se trouve {sujet}"
            return personnalite.demande_apprentissage(f"où se trouve {sujet}")

        if type_q == "personne":
            sujet = re.sub(r"^qui (est|était|etait|sont)\s*", "", texte).strip(" ?!.")
            if not sujet:
                return None
            definition, type_sujet = self.savoir.definition(sujet)
            if definition:
                self.memoire.sujet_courant = sujet
                if type_sujet == "personne":
                    attributs = self.savoir.attributs_connus(sujet)
                    return personnalite.fait_personne(
                        sujet, definition, attributs.get("connu pour"))
                return personnalite.fait_definition(sujet, definition, type_sujet)
            self.memoire.attente_apprentissage = sujet
            return personnalite.demande_apprentissage(sujet)

        sujet = None
        extraction = re.search(
            r"(?:c'est quoi|qu'est-ce que|qu'est-ce qu'|que veut dire"
            r"|que signifie|tu sais ce que c'est)\s+(.+)", texte)
        if extraction:
            sujet = extraction.group(1).strip(" ?!.")
        else:
            sujet = self._extraire_sujet(texte)
        if not sujet:
            return None

        self.memoire.sujet_courant = sujet
        definition, type_sujet = self.savoir.definition(sujet)
        if definition:
            if type_sujet == "appris":
                return personnalite.fait_reconnu(sujet, definition)
            return personnalite.fait_definition(sujet, definition, type_sujet)

        if sujet == self.memoire.attente_apprentissage:
            return personnalite.demande_apprentissage(sujet)
        self.memoire.attente_apprentissage = sujet
        return personnalite.demande_apprentissage(sujet)

    def _question_pourquoi(self, analyse) -> str:
        texte = analyse.normalise
        sujet = re.sub(r"^pourquoi\s+(?:est-ce que\s+)?", "", texte).strip(" ?!.")
        sujet = re.sub(r"^(le|la|les|l'|un|une)\s+", "", sujet)
        sujet = sujet.split()[0] if sujet.split() else ""
        self.memoire.sujet_courant = sujet

        valeur, nom = self.savoir.attribut(sujet, "pourquoi")
        if valeur:
            return f"Alors ! {nom.capitalize()} : {valeur}"

        definition, type_sujet = self.savoir.definition(sujet)
        if definition:
            return (
                f"{sujet}, c'est {definition}. "
                "Pour le « pourquoi » exact, je ne sais pas encore... tu peux m'apprendre ?"
            )
        self.memoire.attente_apprentissage = f"pourquoi {sujet}"
        return personnalite.demande_apprentissage(f"pourquoi {sujet}")

    def _question_profil(self, analyse) -> str:
        texte = analyse.normalise
        if re.search(r"habite|vis", texte):
            valeur = self.memoire.profil_lire("habitation")
            if valeur:
                return f"Tu habites {valeur}, je m'en souviens !"
            return "Tu ne m'as pas encore dit où tu habites !"
        if re.search(r"j'aime|d[eé]teste|goûts", texte):
            valeur = self.memoire.profil_lire("aime")
            if valeur:
                return f"Tu aimes {valeur}, je m'en souviens !"
            return "Tu ne me l'as pas encore dit ! C'est quoi ?"
        if re.search(r"pseudo|surnom", texte):
            valeur = self.pseudo
            if valeur:
                return f"Ton pseudo, c'est {valeur} !"
            return "Tu ne m'as pas encore donné ton pseudo ! Il est quoi ?"
        valeur = self.prenom
        if valeur:
            return personnalite.fait_prenom(valeur)
        self.memoire.attente_presentation = True
        return personnalite.demande_prenom()

    # ---- informations personnelles ------------------------------------------

    def _presentation(self, analyse) -> str:
        nom = analyse.entites.get("prenom")
        return self._enregistrer_prenom(nom or analyse.normalise)

    def _pseudo(self, analyse) -> str:
        pseudo = analyse.entites.get("pseudo")
        if not pseudo:
            return personnalite.demande_precision()
        return self._enregistrer_pseudo(pseudo)

    def _enregistrer_prenom(self, texte: str) -> str:
        nom = texte.strip(" .!?")
        nom = re.sub(
            r"^(?:je m'appelle|moi c'est|moi je suis|je suis|mon nom est"
            r"|mon prénom est|mon prénom c'est|s'appelle)\s+", "", nom)
        if len(nom.split()) > 2 or len(nom) < 2 or not nom.replace("-", "").isalpha():
            self.memoire.attente_presentation = False
            return "Bon, peu importe ! On peut bavarder d'autre chose si tu veux"
        nom = nom.split()[0].capitalize()
        if self.prenom and self.prenom != nom:
            self.attente_correction = ("prenom", nom)
            return personnalite.demande_confirmation_correction(self.prenom, nom)
        self.prenom = nom
        self.premier_contact = False
        self.memoire.profil_retenir("prenom", nom, statut="confirme")
        self.memoire.derniere_info = {"prenom": nom}
        self.memoire.attente_presentation = False
        return personnalite.salutation(nom) + " J'ai bien retenu ton prénom !"

    def _enregistrer_pseudo(self, pseudo: str) -> str:
        ancien = self.pseudo
        if ancien and ancien != pseudo:
            self.attente_correction = ("pseudo", pseudo)
            return personnalite.demande_confirmation_correction(ancien, pseudo)
        self.pseudo = pseudo
        self.memoire.profil_retenir("pseudo", pseudo, statut="confirme")
        self.memoire.derniere_info = {"pseudo": pseudo}
        return personnalite.fait_pseudo(pseudo)

    def _enregistrer_infos(self, analyse) -> str:
        """Stocke les informations personnelles données (lieu, goûts...)."""
        reponses = []
        for attribut, valeur in analyse.entites.items():
            if attribut == "prenom":
                reponses.append(self._enregistrer_prenom(valeur))
                continue
            if attribut == "pseudo":
                reponses.append(self._enregistrer_pseudo(valeur))
                continue
            confirmé = self.memoire.profil_retenir(attribut, valeur, statut="confirme")
            if confirmé or self.memoire.profil_lire(attribut) == valeur:
                reponses.append(personnalite.fait_info_personnelle(attribut, valeur))
        self.memoire.derniere_info = analyse.entites
        if reponses:
            return " ".join(reponses)
        return self._pas_compris(analyse)

    # ---- corrections ----------------------------------------------------------

    def _correction(self, analyse) -> str:
        nouvelle = analyse.correction[1] if analyse.correction else ""
        cible = analyse.correction[0] if analyse.correction else "utilisateur"
        if self.attente_correction:
            attribut, _ = self.attente_correction
            return self._appliquer_correction(attribut, nouvelle, forcer=True)

        # « c'est faux / tu te trompes » : VOLINE corrige ses connaissances
        if cible == "voline":
            sujet = self.memoire.sujet_courant
            if sujet and nouvelle:
                ancienne_valeur = self.memoire.connaitre(sujet)
                if ancienne_valeur and ancienne_valeur.lower() != nouvelle.lower():
                    self.memoire.retenir(sujet, nouvelle, source="correction utilisateur")
                    self.memoire.ajouter_echange(
                        "correction", f"{sujet}: {ancienne_valeur} → {nouvelle}")
                    return personnalite.fait_correction(sujet, ancienne_valeur, nouvelle)
                if self.memoire.attente_apprentissage == sujet:
                    self.memoire.attente_apprentissage = nouvelle
                    self.memoire.sujet_courant = nouvelle
                    return personnalite.redirection_sujet(nouvelle)
            if nouvelle:
                return personnalite.demande_precision_sur_correction(nouvelle)
            return personnalite.demande_precision()

        # « je voulais dire / en fait » : l'utilisateur rectifie sa propre info
        derniere = self.memoire.derniere_info
        if not derniere and nouvelle and self.memoire.attente_apprentissage:
            self.memoire.attente_apprentissage = nouvelle
            self.memoire.sujet_courant = nouvelle
            return personnalite.redirection_sujet(nouvelle)
        if derniere:
            attribut, ancienne_valeur = next(iter(derniere.items()))
            if nouvelle and nouvelle.lower() != ancienne_valeur.lower():
                if attribut in ("prenom", "pseudo"):
                    return self._appliquer_correction(attribut, nouvelle, forcer=True)
                if attribut == "definition" and self.memoire.connaitre(ancienne_valeur):
                    self.memoire.retenir(ancienne_valeur, nouvelle,
                                         source="correction utilisateur")
                    self.memoire.derniere_info = None
                    return personnalite.fait_correction(ancienne_valeur,
                                                        "(ancienne définition)", nouvelle)
                self.memoire.profil_retenir(attribut, nouvelle, statut="confirme", forcer=True)
                self.memoire.derniere_info = {attribut: nouvelle}
                return personnalite.fait_correction(attribut, ancienne_valeur, nouvelle)

        if nouvelle:
            return personnalite.demande_precision_sur_correction(nouvelle)
        return personnalite.demande_precision()

    def _appliquer_correction(self, attribut: str, valeur: str, forcer: bool) -> str:
        ancienne_valeur = self.memoire.profil_lire(attribut)
        if not valeur or (ancienne_valeur and valeur.lower() == ancienne_valeur.lower()):
            self.attente_correction = None
            return personnalite.correction_abandonnee()
        valeur = valeur.split()[0].capitalize()
        self.memoire.profil_retenir(attribut, valeur, statut="confirme", forcer=True)
        if attribut == "prenom":
            self.prenom = valeur
        elif attribut == "pseudo":
            self.pseudo = valeur
        self.attente_correction = None
        return personnalite.fait_correction(attribut, ancienne_valeur, valeur)

    # ---- apprentissage ---------------------------------------------------------

    def _apprendre_explicite(self, analyse) -> str:
        brut = re.sub(r"^(apprends que|retiens que|note que)s?\s+", "",
                      analyse.normalise)
        decoupe = self._decouper_fait(brut)
        if not decoupe:
            self.memoire.attente_apprentissage = None
            return "Hmm, je n'ai pas compris la leçon. Essaie : « retiens que X est Y »"
        sujet, valeur = decoupe
        self.memoire.retenir(sujet, valeur, source="utilisateur", confiance=1.0)
        self._enregistrer_relations(sujet, valeur)
        self.memoire.attente_apprentissage = None
        self.memoire.sujet_courant = sujet
        return personnalite.remercie_apprentissage(sujet, valeur)

    def _apprendre_implicite(self, reponse: str) -> str:
        sujet = self.memoire.attente_apprentissage
        valeur = reponse.strip(" .!?")
        # « X c'est Y » : la réponse utile est toujours Y
        decoupe = self._decouper_fait(valeur)
        if decoupe:
            valeur = decoupe[1]
        if len(valeur) < 2 or re.match(r"^(non|nan|jamais|pas)\b", valeur.lower()):
            self.memoire.attente_apprentissage = None
            return "D'accord, je note que tu ne voulais pas m'apprendre ça hehe"
        self.memoire.retenir(sujet, valeur, source="utilisateur", confiance=1.0)
        self._enregistrer_relations(sujet, valeur)
        self.memoire.attente_apprentissage = None
        self.memoire.sujet_courant = sujet
        return personnalite.remercie_apprentissage(sujet, valeur)

    def _retenir_definition(self, analyse) -> str:
        sujet, valeur = analyse.donnee
        if self.memoire.connaitre(sujet):
            return personnalite.fait_reconnu(sujet, self.memoire.connaitre(sujet))
        self.memoire.retenir(sujet, valeur, source="utilisateur", confiance=1.0)
        self._enregistrer_relations(sujet, valeur)
        self.memoire.sujet_courant = sujet
        self.memoire.derniere_info = {"definition": sujet}
        return personnalite.remercie_apprentissage(sujet, valeur)

    def _enregistrer_relations(self, sujet: str, valeur: str):
        """« Paris est la capitale de la France » enrichit l'entité France."""
        capitale = re.search(
            r"(?:la |le )?(?:capitale|capital)\s+(?:d[e']|du|des|de la|de l')\s*(.+)",
            valeur,
        )
        if capitale:
            self.savoir.enrichir(capitale.group(1), "capitale", sujet.capitalize())

    # ---- conversations --------------------------------------------------------

    def _salutation(self, analyse) -> str:
        if self.premier_contact:
            self.premier_contact = False
            self.memoire.attente_presentation = True
            return (personnalite.salutation(None) + " "
                    "Je suis toute nouvelle ! Comment tu t'appelles ?")
        if self.memoire.attente_presentation:
            return personnalite.salutation(None)
        return personnalite.salutation(self.prenom)

    def _aurevoir(self, analyse) -> str:
        return personnalite.aurevoir(self.prenom)

    def _comment_va(self, analyse) -> str:
        self.memoire.derniere_question = "comment va l'utilisateur"
        return personnalite.comment_va()

    def _et_toi(self, analyse) -> str:
        if self.memoire.derniere_question == "comment va l'utilisateur":
            return ("Ah non, c'est moi qui te demande hehe ! Alors, "
                    "de ton côté, ça va ?")
        return "Moi ? Toujours en forme, mes circuits tournent bien ! Et toi ?"

    def _changer_sujet(self, analyse) -> str:
        self.memoire.sujet_courant = None
        self.memoire.attente_apprentissage = None
        self.attente_correction = None
        return personnalite.changement_sujet()

    def _reprendre(self, analyse) -> str:
        if self.memoire.sujet_courant:
            return personnalite.reprise_sujet(self.memoire.sujet_courant)
        if self.memoire.derniere_question:
            return "On parlait de ça justement ! Tu me donnais ta réponse ?"
        return "On commençait à peine, raconte !"

    def _oublier(self, analyse) -> str:
        extraction = re.search(r"(?:oublie|efface|supprime)\s+(?:que\s+|tout sur\s+|tout ce que je t'ai dit sur\s+)?(.+)",
                               analyse.normalise)
        sujet = extraction.group(1).strip(" ?!.") if extraction else ""
        if sujet and self.memoire.oublier(sujet):
            return f"C'est fait, j'ai tout oublié sur « {sujet} »"
        return "Je n'ai rien trouvé à oublier avec ça. Essaie : /oublier <sujet>"

    # ---- temps et calculs ------------------------------------------------------

    def _heure_date(self, analyse) -> str:
        if re.search(r"quelle heure|il est quelle heure", analyse.normalise):
            moment = time.localtime()
            return personnalite.donne_heure(f"{moment.tm_hour}h{moment.tm_min:02d}")
        moment = time.localtime()
        date_txt = (
            f"{JOURS_FR[(moment.tm_wday - 1) % 7]} {moment.tm_mday} "
            f"{MOIS_FR[moment.tm_mon - 1]} {moment.tm_year}"
        )
        return personnalite.donne_date(date_txt)

    def _calculer(self, analyse) -> str:
        probleme = problemes.resoudre(analyse.normalise)
        if probleme:
            return probleme
        expression = self._extraire_calcul(analyse.normalise)
        if expression is None:
            return personnalite.calcul_invalide()
        try:
            resultat = eval(expression, {"__builtins__": {}}, {})
        except ZeroDivisionError:
            return "Division par zéro ! Même moi je ne peux pas faire ça hehe"
        except Exception:
            return personnalite.calcul_invalide()
        if isinstance(resultat, float) and resultat.is_integer():
            resultat = int(resultat)
        joli = expression.replace("*", " × ").replace("/", " ÷ ").replace(" ", "")
        return personnalite.calcul(joli, resultat)

    @staticmethod
    def _extraire_calcul(texte: str):
        texte = texte.replace("×", "*").replace("÷", "/")
        for mot, symbole in MOTS_CALCUL:
            texte = texte.replace(mot, symbole)
        texte = texte.replace("combien font", "").replace("combien fait", "") \
                      .replace("combien ça fait", "").replace("calcule", "") \
                      .replace("ça fait", "").replace("egal", "").replace("=", " ")
        candidat = "".join(c for c in texte if c in "0123456789+-*/(). ")
        candidat = re.sub(r"\s+", " ", candidat).strip()
        if not candidat or not EXPRESSION_VALIDE.match(candidat):
            return None
        if not re.search(r"\d", candidat) or not re.search(r"[+\-*/]", candidat):
            return None
        return candidat

    # ---- outils -----------------------------------------------------------------

    @staticmethod
    def _decouper_fait(fait: str):
        """« X est Y » / « X c'est Y » / « X = Y » → (X, Y)."""
        for separateur in (" est ", " c'est ", " = ", " signifie ", " veut dire "):
            if separateur in fait:
                sujet, valeur = fait.split(separateur, 1)
                sujet, valeur = sujet.strip(" ,.!?"), valeur.strip(" ,.!?")
                if sujet and valeur:
                    return sujet, valeur
        return None

    @staticmethod
    def _extraire_sujet(texte: str) -> str:
        mots_vides = set(MOTS_VIDES_SUJET) | {
            "qu", "est", "ce", "que", "qui", "comment", "pourquoi",
            "ou", "où", "quand", "tu", "je", "il", "elle", "on", "nous",
            "vous", "le", "la", "les", "un", "une", "des", "de", "du",
            "sais", "sait", "connais", "connaît", "penses", "pense",
            "veux", "peux", "peut", "dis", "dit", "moi", "toi", "c'est",
            "ça", "se", "sa", "son", "et", "à", "a", "au", "aux",
            "en", "sur", "pour", "par", "pas", "ne", "plus", "mais",
        }
        mots = [
            m.strip("?!.,'") for m in texte.replace("c'est quoi", "")
            .replace("qu'est-ce que", "").replace("tu te souviens de", "")
            .split()
        ]
        mots = [m for m in mots if m and m not in mots_vides and len(m) > 1]
        return " ".join(mots) if mots else None
