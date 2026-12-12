"""Identification de l'intention derrière un message.

Phase 1 : classifieur à motifs (expressions régulières pondérées), simple,
lisible et extensible. La structure (Message, Intention) est conçue pour
accueillir plus tard un vrai classifieur entraîné par notre réseau neuronal
(étape 6 de la roadmap), sans rien changer au reste du code.
"""

import re
from dataclasses import dataclass, field


@dataclass
class Message:
    """Message utilisateur normalisé, avec sa ponctuation d'origine."""
    brut: str
    normalise: str
    est_question: bool = False
    est_exclamation: bool = False


@dataclass
class Intention:
    """Résultat de l'analyse : type d'intention + informations extraites."""
    type: str
    slots: dict = field(default_factory=dict)
    confiance: float = 1.0


MOTIFS = [
    ("HEURE_DATE", r"\b(quelle heure|il est quelle heure|quel jour|quelle date|on est quel jour)\b"),
    # l'enseignement explicite prime sur toute autre lecture
    ("APPRENDRE", r"^(apprends que|retiens que|note que)s?\s+(.+)|^(apprends|retiens)\s*:\s*(.+)"),
    ("CAPITALE", r"\b(capitale|capital)\s+(d[eu]|des|de la|de l')\s*\w"),
    ("LOCALISATION", r"\b(où se trouve|ou se trouve|où est situé|dans quel pays|dans quelle ville|dans quelle région|où est)\b"),
    ("QUI_EST", r"^qui (est|était|etait|sont)\s+\w"),
    ("QUE_VEUT_DIRE", r"\b(que veut dire|que signifie|ça veut dire quoi|c'est quoi le sens de)\b"),
    ("SALUTATION", r"\b(salut|bonjour|bonsoir|coucou|hello|yo|hey)\b"),
    ("AUREVOIR", r"\b(au revoir|bye|à\ demain|bonne nuit|ciao|adieu|a\+)\b"),
    ("COMMENT_VA", r"^(ça va|comment vas[- ]tu|comment tu vas|comment ca va|ca va|comment tu te sens)\b"),
    ("ET_TOI", r"\b(et toi|et vous|et toi ca va|toi)\b"),
    ("MERCI", r"\b(merci|merci beaucoup|nickel|super merci)\b"),
    ("PRESENTATION", r"\b(je m'appelle|moi c'est|mon (nom|prénom) est|moi je suis)\b"),
    ("DEMANDER_NOM", r"\b(comment tu t'appelles|ton (nom|prénom)|qui es[- ]tu|tu t'appelles comment)\b"),
    ("DEMENDER_AGE", r"\b(quel âge as[- ]tu|tu as quel âge|ton âge)\b"),
    ("HUMEUR_POSITIVE", r"\b(je vais bien|ça va bien|super|génial|je suis (content|heureux|heureuse|ravi))\b"),
    ("HUMEUR_NEGATIVE", r"\b(je vais (pas|mal)|pas bien|je suis (triste|fatigué|fatiguée|déprimé|stressé|mal))\b"),
    ("DEMANDE_DEF", r"\b(c'est quoi|qu'est-ce que|qu'est[- ]ce qu'|tu sais ce que c'est)\b"),
    ("DEMANDE_SOUVENIR", r"\b(qu'est[- ]ce que tu sais sur|tu te souviens de|tu connais (mon|ma|mes))\b"),
    ("BLAGUE", r"\b(raconte une blague|une blague|fais moi rire|tu connais une blague)\b"),
    ("CAPACITES", r"\b(que sais[- ]tu faire|tes capacités|tu peux faire quoi|tu sais faire quoi|comment tu marches|tu fonctionnes comment)\b"),
    ("CONFIANCE", r"\b(tu es (bête|nulle|nul)|tu te trompes|c'est faux|non c'est pas ça)\b"),
    ("COMPLIMENT", r"\b(tu es (super|géniale|génial|sympa|intelligente)|bien joué|bravo)\b"),
    ("OUBLIER", r"\b(oublie|oublie que|efface|supprime)\b"),
    ("AFFIRMATION", r"^(oui|ouais|yes|ok|d'accord|daccord|bien sûr|voui|yep)\b"),
    ("NEGATION", r"^(non|nan|nope|pas du tout|jamais)\b"),
]

COEUR = re.compile(r"\b(s 'appelle|s'appelle|je m'appelle)\s+(?P<valeur>[\w' -]+)")

INDICES_CALCUL = re.compile(r"\d\s*[+\-*/x×]"), re.compile(r"\b(combien font|combien fait|calcule|combien ça fait)\b")


def est_calcul(texte: str) -> bool:
    """Détecte un calcul écrit en chiffres ou en lettres."""
    if INDICES_CALCUL[0].search(texte):
        return True
    if INDICES_CALCUL[1].search(texte):
        return True
    mots_calcul = ("plus", "moins", "fois", "divisé")
    return bool(re.search(r"\d", texte) and any(m in texte for m in mots_calcul))


def analyser(message: Message) -> Intention:
    """Détermine l'intention dominante d'un message normalisé."""
    texte = message.normalise

    if est_calcul(texte):
        return Intention(type="CALCUL", confiance=0.9)

    for type_int, motif in MOTIFS:
        m = re.search(motif, texte)
        if not m:
            continue
        slots = {}
        if type_int == "PRESENTATION":
            extraction = re.search(
                r"(?:je m'appelle|moi c'est|mon (?:nom|prénom) est|moi je suis)\s+(.+)",
                texte,
            )
            if extraction:
                slots["nom"] = extraction.group(1).strip(" .!?")
        if type_int == "APPRENDRE":
            valeur = m.group(2) or m.group(4)
            slots["fait"] = valeur.strip()
        if type_int in ("DEMANDE_DEF", "DEMANDE_SOUVENIR"):
            extraction = re.search(
                r"(?:c'est quoi|qu'est-ce que|qu'est-ce qu'|tu sais ce que c'est|"
                r"qu'est-ce que tu sais sur|tu te souviens de)\s+(.+)",
                texte,
            )
            if extraction:
                slots["sujet"] = extraction.group(1).strip(" ?!.")
        if type_int == "OUBLIER":
            extraction = re.search(r"(?:oublie que|oublie|efface|supprime)\s+(.+)", texte)
            slots["sujet"] = (extraction.group(1) if extraction else "").strip(" ?!.")
        return Intention(type=type_int, slots=slots)

    if message.est_question:
        return Intention(type="QUESTION_LIBRE", confiance=0.4)
    return Intention(type="DISCOURS", confiance=0.3)
