"""Normalisation du langage naturel français.

VOLINE doit comprendre « salu sava », « sa va », « komans »... sans demander
de correction. Ce module transforme un message brut en texte propre :

1. mise en minuscules et nettoyage de la ponctuation,
2. correction des abréviations et fautes courantes (dictionnaire SMS/chat),
3. correction phonétique des mots inconnus par similarité avec un
   vocabulaire de référence.

Aucune dépendance externe : uniquement la bibliothèque standard.
"""

import re
import unicodedata
from difflib import SequenceMatcher

ABREVIATIONS = {
    "salu": "salut", "slut": "salut", "slt": "salut", "coucouu": "coucou",
    "cc": "coucou", "bjr": "bonjour", "bsr": "bonsoir",
    "koment": "comment", "komen": "comment", "comman": "comment",
    "sava": "ça va", "sa va": "ça va", "savva": "ça va", "cava": "ça va",
    "cv": "ça va", "koman": "comment", "coment": "comment", "komment": "comment",
    "keske": "qu'est-ce que", "koi": "quoi", "kwa": "quoi", "pk": "pourquoi",
    "pq": "pourquoi", "km": "comme", "vs": "vous", "tt": "tout", "tjr": "toujours",
    "bcp": "beaucoup", "bcpo": "beaucoup", "bc": "beaucoup",
    "pr": "pour", "ds": "dans", "dc": "donc", "mdr": "mort de rire",
    "lol": "mort de rire", "ptdr": "pété de rire", "xd": "mort de rire",
    "svp": "s'il te plaît", "stp": "s'il te plaît", "mci": "merci",
    "mrci": "merci", "mercii": "merci", "prsk": "parce que", "pcq": "parce que",
    "pqsk": "parce que", "jms": "jamais", "tjrs": "toujours",
    "auj": "aujourd'hui", "aujourdhui": "aujourd'hui", "dem1": "demain",
    "preske": "presque", "peutetre": "peut-être", "pe": "peut-être",
    "aprem": "après-midi", "aprm": "après-midi", "a+" : "au revoir",
    "@+": "au revoir", "alr": "alors", "alor": "alors", "etrange": "étrange",
    "meme": "même", "tres": "très", "apres": "après", "franais": "français",
    "et toi": "et toi", "jtmd": "je t'aime", "jsui": "je suis", "jsuis": "je suis",
    "jesuis": "je suis", "tes": "tu es", "t es": "tu es", "tet": "tu es",
    "jai": "j'ai", "jé": "j'ai", "tva": "tu vas", "t vas": "tu vas",
    "srx": "sérieux", "serieux": "sérieux", "b1": "bien", "bin": "bien",
    "ps": "pas", "pa": "pas", "pl1": "plein", "ac": "avec", "ek": "avec",
    "kan": "quand", "qand": "quand", "mnt": "maintenant", "mtn": "maintenant",
    "kel": "quel", "kelkun": "quelqu'un", "qqn": "quelqu'un",
    "kelkun": "quelqu'un", "sa": "ça", "ca": "ça", "vrm": "vraiment",
    "vraiement": "vraiment", "vu que": "vu que", "norml": "normal",
    "nrml": "normal", "parceque": "parce que", "parsque": "parce que",
    "desole": "désolé", "dsl": "désolé", "dzc": "désolé",
    "ok": "ok", "oki": "ok", "okey": "ok", "k": "ok", "oké": "ok",
}

VOCABULAIRE = [
    "bonjour", "bonsoir", "salut", "coucou", "au revoir", "bye", "à demain",
    "ça va", "bien", "mal", "comment", "pourquoi", "quand", "où", "qui",
    "quoi", "merci", "d'accord", "ok", "oui", "non", "peut-être", "vraiment",
    "aujourd'hui", "demain", "hier", "maintenant", "après", "avant", "tout",
    "rien", "quelqu'un", "quelque chose", "personne", "jamais", "toujours",
    "beaucoup", "un peu", "trop", "très", "presque", "aussi", "avec", "sans",
    "je", "tu", "il", "elle", "nous", "vous", "ils", "elles", "on", "moi",
    "toi", "mon", "ton", "son", "ma", "ta", "sa", "mes", "tes", "ses",
    "est", "suis", "es", "sont", "avoir", "ai", "as", "fait", "fais",
    "vais", "va", "aller", "dire", "dis", "pense", "veux", "peux",
    "savoir", "connais", "comprends", "parle", "parler", "écoute",
    "content", "heureux", "triste", "fatigué", "stressé", "ravi",
    "voline", "nom", "prénom", "s'appelle", "appelle", "souviens",
    "mémoire", "oublie", "oublier", "apprends", "apprendre", "connaissance",
    "question", "réponse", "aide", "explique", "raconte", "histoire",
    "blague", "rigole", "rire", "fun", "humour", "amusant", "super",
    "génial", "cool", "nul", "bizarre", "sérieux", "normal", "étrange",
    "temps", "météo", "musique", "film", "série", "livre", "jeu",
    "manger", "manger", "boire", "dormir", "travail", "école", "sport",
    "ami", "amie", "famille", "amour", "cœur", "vie", "monde",
    "capitale", "pays", "ville", "continent", "langue", "monnaie",
    "heure", "jour", "date", "an", "année", "mois", "semaine",
    "paris", "lyon", "marseille", "bordeaux", "londres", "madrid",
    "rome", "berlin", "tokyo", "france", "espagne", "italie",
    "allemagne", "japon", "chine", "canada", "maroc", "russie",
    "terre", "lune", "soleil", "mars", "jupiter", "eau", "oxygène",
    "atome", "étoile", "planète", "chat", "chien", "dauphin",
    "ordinateur", "programme", "code", "python", "fichier", "projet",
]

PONCTUATION_KEPT = re.compile(r"[!?]")

MIN_LEN_FUZZY = 4
SIMILARITE_MIN = 0.82


def _retirer_accents_sauf_cedille(mot: str) -> str:
    """Transforme un mot en clé de comparaison (ç → c, e → é → e...)."""
    cle = mot.replace("ç", "c")
    cle = "".join(
        c for c in unicodedata.normalize("NFD", cle)
        if unicodedata.category(c) != "Mn"
    )
    return cle


VOCABULAIRE_CLES = {_retirer_accents_sauf_cedille(m): m for m in VOCABULAIRE}


def nettoyer(texte: str) -> str:
    """Minuscules, espaces normalisés, garde ? et ! comme indices d'intention."""
    texte = texte.strip().lower()
    texte = re.sub(r"\s+", " ", texte)
    return texte


def corriger_mot(mot: str) -> str:
    """Corrige un mot via le dictionnaire, puis par similarité phonétique."""
    bas = mot.lower()
    if bas in ABREVIATIONS:
        return ABREVIATIONS[bas]

    cle = _retirer_accents_sauf_cedille(bas)
    if cle in VOCABULAIRE_CLES:
        return VOCABULAIRE_CLES[cle]

    # les formes apostrophées (m'appelle, j'ai, qu'est-ce) portent la
    # grammaire : jamais de correction phonétique dessus
    if "'" in bas:
        return bas

    # un mot avec une majuscule est probablement un nom propre : on ne
    # doit pas le « corriger » (Eole ≠ école)
    if any(c.isupper() for c in mot):
        return bas

    if len(bas) >= MIN_LEN_FUZZY:
        meilleure, score = None, 0.0
        for ref_cle, ref in VOCABULAIRE_CLES.items():
            score_ref = SequenceMatcher(None, cle, ref_cle).ratio()
            if score_ref > score:
                meilleure, score = ref, score_ref
        if score >= SIMILARITE_MIN:
            return meilleure
    return bas


# ponctuation conservée : elle porte du sens (questions, calculs)
CARACTERES_GARDES = r"\w@'çéàèùêâôîûëïüÿœ+\-*/%?!=×÷"


def normaliser(texte: str) -> str:
    """Point d'entrée : message utilisateur → texte normalisé compréhensible."""
    texte = re.sub(r"\s+", " ", texte.strip())
    mots = []
    for brut in texte.split():
        mot = re.sub(
            rf"^[^{CARACTERES_GARDES}]+|[^{CARACTERES_GARDES}]$", "", brut
        )
        if not mot:
            continue
        mots.append(corriger_mot(mot))
    return " ".join(mots)
