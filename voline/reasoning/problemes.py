"""Raisonnement sur les petits problèmes énoncés en mots.

« J'ai trois pommes et j'en donne une. Combien m'en reste-t-il ? »

Ce module décode les nombres écrits en lettres, identifie la
possession, l'opération (donner, perdre, acheter, gagner...) et
construit une réponse expliquée. C'est du raisonnement construit,
pas une réponse préprogrammée.
"""

import re

NOMBRES_LETTRES = {
    "zero": 0, "un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4,
    "cinq": 5, "six": 6, "sept": 7, "huit": 8, "neuf": 9, "dix": 10,
    "onze": 11, "douze": 12, "treize": 13, "quatorze": 14, "quinze": 15,
    "seize": 16, "dix-sept": 17, "dix-huit": 18, "dix-neuf": 19,
    "vingt": 20, "trente": 30, "quarante": 40, "cinquante": 50,
    "soixante": 60, "cent": 100,
}

NOMBRES_MOTS = {
    0: "zéro", 1: "un", 2: "deux", 3: "trois", 4: "quatre", 5: "cinq",
    6: "six", 7: "sept", 8: "huit", 9: "neuf", 10: "dix", 11: "onze",
    12: "douze", 13: "treize", 14: "quatorze", 15: "quinze", 16: "seize",
    17: "dix-sept", 18: "dix-huit", 19: "dix-neuf", 20: "vingt",
}

OPÉRATIONS_MOINS = ("donne", "donn", "mange", "mang", "perds", "perd",
                    "offre", "offr", "casse", "cass", "vends", "vend",
                    "utilise", "utilis")
OPÉRATIONS_PLUS = ("achète", "achete", "achet", "gagne", "gagn",
                   "reçois", "recois", "recçois", "ramasse", "ramass",
                   "trouve", "trouv")

REGEX_POSSESSION = re.compile(
    r"(?:j'ai|j'avais|j'av)\s+(?P<quantite>\d+|[a-zà-ÿ-]+)\s+"
    r"(?P<objet>[a-zà-ÿ' -]+?)(?:\s+et\b|\s*\.\s|\s*\?|$|,)"
)
REGEX_OPERATION = re.compile(
    r"\b(?:j'en\s+|je\s+les\s+|je\s+en\s+)?"
    r"(?P<verbe>[a-zà-ÿ]+)\s+(?P<quantite>une|un|deux|trois|quatre|cinq|"
    r"six|sept|huit|neuf|dix|onze|douze|treize|quatorze|quinze|seize|\d+)\b"
)
REGEX_QUESTION_RESTE = re.compile(
    r"\bcombien\b.*\b(reste|resterai|en ai|il en|m'en reste)\b"
)


def _vers_nombre(mot: str):
    mot = mot.lower()
    if mot.isdigit():
        return int(mot)
    return NOMBRES_LETTRES.get(mot)


def mot_nombre(n: int) -> str:
    return NOMBRES_MOTS.get(n, str(n))


def resoudre(texte: str):
    """Résout un petit problème en mots. Retourne la réponse expliquée
    ou None si le texte n'est pas un problème identifiable."""
    texte = texte.strip(" ?!.")

    if not REGEX_QUESTION_RESTE.search(texte) and not re.search(
        r"\bcombien\b", texte
    ):
        return None

    possession = REGEX_POSSESSION.search(texte)
    if not possession:
        return None
    total = _vers_nombre(possession.group("quantite"))
    if total is None:
        return None
    objet = possession.group("objet").strip()

    total_final = total
    operations = []
    for m in REGEX_OPERATION.finditer(texte):
        verbe = m.group("verbe").lower()
        quantite = _vers_nombre(m.group("quantite"))
        if quantite is None:
            continue
        if any(verbe.startswith(op) for op in OPÉRATIONS_MOINS):
            operations.append((verbe, -quantite))
        elif any(verbe.startswith(op) for op in OPÉRATIONS_PLUS):
            operations.append((verbe, +quantite))

    if not operations:
        return None
    for _, delta in operations:
        total_final += delta

    verbe, delta = operations[-1]
    if delta < 0:
        verbe_conjugue = verbe if verbe.endswith("s") else verbe + "s"
        reponse = (
            f"Tu avais {mot_nombre(total)} {objet}, tu en {verbe_conjugue} "
            f"{mot_nombre(abs(delta))}... il t'en reste "
            f"{mot_nombre(total_final)} !"
        )
    else:
        reponse = (
            f"Tu avais {mot_nombre(total)} {objet}, tu en gagnes "
            f"{mot_nombre(abs(delta))}... tu en as maintenant "
            f"{mot_nombre(total_final)} !"
        )
    return reponse
