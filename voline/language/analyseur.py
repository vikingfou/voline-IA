"""Analyse sémantique des messages : le vrai système de compréhension.

Contrairement à un simple mot-clé, chaque message est analysé selon
plusieurs dimensions et chaque intention candidate reçoit un score ;
celle qui obtient le meilleur score (pondéré par des priorités) est
retenue. Le module extrait aussi les informations portées par le
message : prénom, pseudonyme, lieu, préférences, définitions,
corrections, calculs.

C'est le point d'entrée unique du cerveau : rien n'est répondu sans
être passé par ici.
"""

import re
from dataclasses import dataclass, field

from voline.language import normalizer

# --------------------------------------------------------------------------
# Entités extraites
# --------------------------------------------------------------------------

MOT_ETAT = (
    "fatigué", "fatiguee", "fatiguée", "content", "contente", "triste",
    "heureux", "heureuse", "mal", "bien", "malade", "malad", "désolé",
    "desole", "prêt", "pret", "sûr", "sur", "d'accord", "la", "là",
    "sérieux", "serieux", "ravi", "ravie", "morton", "mort", "vivant",
    " Stressé".strip().lower(), "stressé", "stressée", "énervé", "enervé",
    "d accord", "daccord", "en train", "la", " humain".strip(),
)

REGEX_PRENOM = re.compile(
    r"(?:je m'appelle|mon pr[eé]nom (?:est|c'est)|mon nom (?:est|c'est)"
    r"|moi c'est|moi je suis|appelle[- ]moi)\s+(?P<valeur>[\w' -]+)"
)
REGEX_PSEUDO = re.compile(
    r"(?:mon pseudo (?:est|c'est)|mon surnom (?:est|c'est)"
    r"|mon blase (?:est|c'est))\s+(?P<valeur>[\w' -]+)"
)
REGEX_LIEU = re.compile(
    r"j'habite (?:à|a|au|en|dans le|dans la|dans)\s+(?P<valeur>[\w' -]+)"
)
REGEX_PREFERENCE_POSITIVE = re.compile(
    r"j(?:'aime|'adore|'kiffe|e suis fan de)\s+(?P<valeur>[\w' -]+)"
)
REGEX_PREFERENCE_NEGATIVE = re.compile(
    r"(?:je d[eé]teste|je n'aime pas|je hais)\s+(?P<valeur>[\w' -]+)"
)
REGEX_CORRECTION = re.compile(
    r"^(?:non,?\s*)?(?:je voulais dire|je voulais plut[oô]t dire"
    r"|en fait c'est|en fait je|c'est faux,? c'est|pas ça,? c'est"
    r"|me suis tromp[eéée]+,? c'est)\s+(?P<valeur>.+)"
)

# --------------------------------------------------------------------------
# Intentions : motifs et scores
# --------------------------------------------------------------------------

# (intention, regex, score) — le meilleur score l'emporte ; en cas
# d'égalité, l'ordre de la liste fait foi.
INDICES = [
    ("AUREVOIR", r"\b(au revoir|bye|à demain|bonne nuit|ciao|adieu|a\+)\b", 4),
    ("SALUTATION", r"\b(salut|bonjour|bonsoir|coucou|hello|yo|hey)\b", 3),
    ("MERCI", r"\b(merci|nickel)\b", 3),
    ("PLEASANTERIE", r"\b(raconte une blague|une blague|des blagues|fais moi rire|tu connais (?:une|des) blagues?|mdr|ptdr|lol)\b", 3),
    ("CHANGEMENT_SUJET", r"\b(passons à autre chose|autre chose|parlons de|on change de sujet|bref)\b", 3),
    ("REPRENDRE", r"\b(où on en [ée]tait|on reprenait|reprends où|on en [ée]tait où|on en etait|où est[- ]ce qu'on en est|on reprenait où)\b", 3),
    ("HEURE_DATE", r"\b(quelle heure|il est quelle heure|quel jour|quelle date|on est quel jour)\b", 3),
    ("CALCUL", r"\d\s*[+\-*/×÷]|\b(?:combien font|combien fait|calcule)\b", 3),
    ("CORRECTION", r"\b(je voulais dire|c'est faux|tu te trompes|pas ça|me suis tromp|en fait c'est)\b", 3),
    ("QUESTION_PROFIL", r"\b(comment je m'appelle|quel est mon (?:pr[eé]nom|nom|pseudo|surnom)|qui suis[- ]je|tu te souviens de mon|tu te rappelles de mon|mon pr[eé]nom c'est quoi)\b", 4),
    ("PSEUDO", r"\bmon (?:pseudo|surnom) (?:est|c'est)\b", 5),
    ("PRESENTATION", r"\b(je m'appelle|mon pr[eé]nom (?:est|c'est)|mon nom (?:est|c'est)|moi c'est|appelle[- ]moi)\b", 4),
    ("QUESTION_CAPITALE", r"\bcapitale\s+(d[eu]|des|de la|de l')\b", 3),
    ("QUESTION_LOCALISATION", r"\b(où se trouve|ou se trouve|où est situé|dans quel pays|dans quelle ville|dans quelle région)\b", 3),
    ("QUESTION_PERSONNE", r"^qui (est|était|etait|sont)\s+\w", 3),
    ("QUESTION_DEF", r"\b(c'est quoi|qu'est[- ]ce que|qu'est[- ]ce qu'|que veut dire|que signifie|tu sais ce que c'est)\b", 3),
    ("QUESTION_POURQUOI", r"\bpourquoi\b", 2),
    ("QUESTION_COMMENT", r"\b(comment (ça marche|tu fonctionnes|tu marches|tu sais faire)|comment ça marche)\b", 2),
    ("HUMEUR_POSITIVE", r"\b(je vais bien|ça va bien|super|génial|je suis (content|heureux|heureuse|ravi))\b", 2),
    ("HUMEUR_NEGATIVE", r"\b(je vais (pas|mal)|pas bien|je suis (triste|fatigué|fatiguée|déprimé|stressé|mal))\b", 2),
    ("COMMENT_VA", r"\b(ça va|comment vas[- ]tu|comment tu vas|comment tu te sens)\b", 2),
    ("ET_TOI", r"\b(et toi|et vous)\b", 1),
    ("COMPLIMENT", r"\b(tu es (super|géniale|génial|sympa|intelligente)|bien joué|bravo)\b", 2),
    ("CRITIQUE", r"\b(tu es (bête|nulle|nul)|c'est nul|tu fais pas l'affaire)\b", 2),
    ("OUBLIER", r"\b(oublie|efface|supprime)\b", 3),
    ("APPRENDRE", r"^(apprends que|retiens que|note que)s?\s+.+", 5),
    ("AFFIRMATION", r"^(oui|ouais|yes|ok|d'accord|daccord|bien sûr|voui|yep|carrément)\b", 1),
    ("NEGATION", r"^(non|nan|nope|pas du tout|jamais)\b", 2),
]

MOTS_INTERROGATIFS = {
    "quoi": "quoi", "qui": "qui", "ou": "où", "où": "où", "pourquoi": "pourquoi",
    "comment": "comment", "quand": "quand", "combien": "combien", "quel": "quel",
    "quelle": "quel", "quels": "quel", "quelles": "quel", "est-ce": "quoi",
}


@dataclass
class Analyse:
    """Résultat complet de l'analyse d'un message."""
    brut: str
    normalise: str
    intention: str
    confiance: float
    type_question: str = None
    entites: dict = field(default_factory=dict)
    donnee: tuple = None
    correction: tuple = None
    est_question: bool = False


def _nettoyer_valeur(valeur: str) -> str:
    """« Antonin. » → « Antonin » ; « le foot lol » → « le foot »."""
    valeur = valeur.strip(" .!?,:;")
    valeur = re.sub(
        r"\s+(mais|et puis|parce que|parce|car|bref|quoi|lol|mdr|ptdr|xd|hehe|hihi)\b.*$",
        "", valeur,
    )
    return valeur.strip(" .!?,:;")


def _est_prenom_valide(mot: str) -> bool:
    """Un prénom : un seul mot alphabétique, pas un état ni un mot courant."""
    mot = mot.strip().lower()
    if not mot or not mot.replace("-", "").isalpha():
        return False
    if mot in MOT_ETAT:
        return False
    return len(mot) >= 2


def extraire_entites(texte: str) -> dict:
    """Extrait les informations personnelles d'un message normalisé."""
    entites = {}

    m = REGEX_PSEUDO.search(texte)
    if m:
        valeur = _nettoyer_valeur(m.group("valeur"))
        if _est_prenom_valide(valeur.split()[0]):
            entites["pseudo"] = valeur.split()[0].capitalize()

    m = REGEX_PRENOM.search(texte)
    if m:
        valeur = _nettoyer_valeur(m.group("valeur"))
        premier = valeur.split()[0] if valeur.split() else ""
        if _est_prenom_valide(premier) and "pseudo" not in entites:
            entites["prenom"] = premier.capitalize()

    m = REGEX_LIEU.search(texte)
    if m:
        valeur = _nettoyer_valeur(m.group("valeur"))
        if valeur:
            entites["habitation"] = valeur.split()[0].capitalize()

    m = REGEX_PREFERENCE_NEGATIVE.search(texte)
    if m:
        valeur = _nettoyer_valeur(m.group("valeur"))
        if valeur:
            entites["n'aime pas"] = valeur

    m = REGEX_PREFERENCE_POSITIVE.search(texte)
    if m:
        valeur = _nettoyer_valeur(m.group("valeur"))
        if valeur:
            entites["aime"] = valeur

    return entites


def detecter_correction(texte: str):
    """« non je voulais dire vifou » → ('utilisateur', 'vifou').

    Deux sortes de corrections :
    - « utilisateur » : l'utilisateur rectifie ce qu'il a dit lui-même
      (« je voulais dire », « en fait c'est », « je me suis trompé ») ;
    - « voline » : il rectifie ce que VOLINE a dit (« c'est faux »,
      « tu te trompes », « pas ça »).
    """
    correction_utilisateur = re.search(
        r"\b(je voulais dire|je voulais plut[oô]t dire|me suis tromp|"
        r"en fait c'est|en fait je voulais)\b", texte)
    correction_voline = re.search(
        r"\b(c'est faux|tu te trompes|pas ça|c'est pas ça)\b", texte)
    m = REGEX_CORRECTION.search(texte)
    valeur = _nettoyer_valeur(m.group("valeur")) if m else ""
    if correction_utilisateur:
        return ("utilisateur", valeur)
    if correction_voline:
        return ("voline", valeur)
    if re.match(r"^\s*non\b", texte):
        return ("utilisateur", valeur) if valeur else ("utilisateur", "")
    return None


def type_de_question(texte: str):
    """Identifie le type de question (quoi, qui, où, pourquoi...)."""
    for motif, nom_type in (
        (r"\bcapitale\s+(d[eu]|des|de la|de l')\b", "capitale"),
        (r"\b(où se trouve|ou se trouve|où est situé|dans quel pays|dans quelle ville)\b", "localisation"),
        (r"^qui (est|était|etait|sont)\s+\w", "personne"),
        (r"\b(c'est quoi|qu'est[- ]ce que|qu'est[- ]ce qu'|que veut dire|que signifie)\b", "definition"),
        (r"\b(comment je m'appelle|quel est mon (?:pr[eé]nom|nom|pseudo|surnom)|qui suis[- ]je|mon pr[eé]nom c'est quoi|tu te souviens de mon|tu te rappelles de mon)\b", "profil"),
        (r"\b(mon pr[eé]nom|mon pseudo|mon surnom|ce que j'aime|ce que je d[eé]teste|mes goûts)\b", "profil"),
        (r"\b(où (?:est[- ]ce que )?j'habite|j'habite où|où je vis|où est[- ]ce que je vis)\b", "profil"),
        (r"\bpourquoi\b", "pourquoi"),
        (r"\bcomment\b", "comment"),
        (r"\bcombien\b", "combien"),
        (r"\b(quand|quelle heure|quel jour)\b", "quand"),
        (r"\b(quel|quelle)s?\b", "quel"),
    ):
        if re.search(motif, texte):
            return nom_type
    return "generale" if "?" in texte else None


def analyser(brut: str, normalise: str = None) -> Analyse:
    """Analyse complète : intention dominante + entités + contexte."""
    normalise = normalise or normalizer.normaliser(brut)
    brut_propre = normalizer.nettoyer(brut)
    est_question = "?" in brut_propre
    entites = extraire_entites(normalise)
    correction = detecter_correction(normalise)

    meilleure, score_max = None, 0.0
    for intention, motif, score in INDICES:
        if re.search(motif, normalise):
            if score > score_max:
                meilleure, score_max = intention, score

    if correction and score_max < 4:
        meilleure, score_max = "CORRECTION", 3.5

    if meilleure is None:
        if est_question:
            meilleure = "QUESTION"
        elif entites:
            meilleure = "DONNER_INFO"
        else:
            meilleure = "DISCOURS"
        score_max = 1.0

    type_question = None
    if est_question or (meilleure or "").startswith("QUESTION"):
        type_question = type_de_question(normalise)

    donnee = None
    if meilleure in ("DISCOURS", "DONNER_INFO", "CORRECTION") and not entites:
        donnee = _detecter_information(normalise)

    return Analyse(
        brut=brut,
        normalise=normalise,
        intention=meilleure,
        confiance=min(1.0, score_max / 5),
        type_question=type_question,
        entites=entites,
        donnee=donnee,
        correction=correction,
        est_question=est_question,
    )


REGEX_INFORMATION = re.compile(
    r"^(?P<sujet>[\w' -]{2,40}?)\s+(?:c'est|est)\s+(?P<valeur>[\w' -]{2,}?)"
    r"(?:\s+(?:parce que|car|et donc|et alors).*)?$"
)

MOTS_VIDES_SUJET = {
    "ça", "cela", "ce", "il", "elle", "c", "je", "tu", "on", "me", "te",
    "moi", "toi", "en", "y", "le", "la", "les", "mon", "ton", "son",
    "ma", "ta", "sa", "mes", "tes", "ses", "un", "une", "des", "du",
    "de", "que", "qui", "quoi", "comment", "pourquoi", "tout", "rien",
}


def _detecter_information(normalise: str):
    """« parler c'est avoir une conversation » → ('parler', 'avoir une conversation')."""
    m = REGEX_INFORMATION.match(normalise.strip(" .!?"))
    if not m:
        return None
    sujet = m.group("sujet").strip()
    valeur = m.group("valeur").strip()
    mots_sujet = [mot for mot in sujet.split() if mot not in MOTS_VIDES_SUJET]
    if not mots_sujet or not valeur or valeur == sujet:
        return None
    if len(valeur.split()) > 15 or len(sujet.split()) > 5:
        return None
    return sujet, valeur
