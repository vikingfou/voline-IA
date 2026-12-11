"""Collecte de connaissances sur le web libre, pour l'étude de VOLINE.

Source : Wikipédia francophone (contenu libre CC BY-SA), via son API
publique. Chaque page est enregistrée dans corpus/internet/ avec sa
source en première ligne (attribution). Tempo respectueuse : une page
à la fois, pause entre chaque, reprise après un refus temporaire.

Pages déjà collectées : jamais retéléchargées (le nom de fichier sert
de marque). Rien n'est envoyé : VOLINE lit, elle ne publie rien.
"""

import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

URL_API = "https://fr.wikipedia.org/w/api.php"
AGENT = "VOLINE-apprentissage-local/1.0 (projet educatif; lecture seule)"
PAUSE_SECONDES = 2.0
PAUSE_429 = 30.0

SUJETS_DEFAUT = [
    "Bourse des valeurs", "Analyse technique", "Analyse fondamentale",
    "Inflation", "Banque centrale", "Dividende", "Marché des changes",
    "Cryptomonnaie", "Effet de levier", "Indice boursier",
    "Obligation (finance)", "Matière première", "Capitalisation boursière",
    "Fonds indiciel (ETF)", "Trading algorithmique", "Valeur mobilière",
    "Taux d'intérêt", "Risque financier",
]


def _demander(titre: str) -> dict:
    params = urllib.parse.urlencode({
        "action": "query", "format": "json", "prop": "extracts",
        "explaintext": 1, "redirects": 1, "titles": titre,
    })
    requete = urllib.request.Request(
        f"{URL_API}?{params}", headers={"User-Agent": AGENT})
    with urllib.request.urlopen(requete, timeout=30) as reponse:
        return json.load(reponse)


def _demander_patient(titre: str) -> dict:
    try:
        return _demander(titre)
    except urllib.error.HTTPError as erreur:
        if erreur.code != 429:
            raise
        time.sleep(PAUSE_429)
        return _demander(titre)


def extraire_pages(reponse: dict) -> dict:
    """Réponse de l'API → {titre: texte}. Les pages absentes sont ignorées."""
    pages = (reponse.get("query") or {}).get("pages") or {}
    extraits = {}
    for identifiant, page in pages.items():
        if identifiant == "-1":
            continue
        texte = page.get("extract", "").strip()
        if texte:
            extraits[page.get("title", "inconnu")] = texte
    return extraits


def nettoyer(texte: str) -> str:
    """Aère le texte : jamais plus d'une ligne vide consécutive."""
    return re.sub(r"\n{3,}", "\n\n", texte).strip() + "\n"


def slug(titre: str) -> str:
    """Titre → nom de fichier sûr, sans accents ni espaces."""
    sans_accents = titre.replace("é", "e").replace("è", "e").replace("ê", "e")
    sans_accents = (sans_accents.replace("à", "a").replace("ù", "u")
                    .replace("ç", "c").replace("î", "i").replace("ô", "o"))
    propre = re.sub(r"[^A-Za-z0-9]+", "_", sans_accents).strip("_").lower()
    return propre[:60] or "page"


def collecter(sujets: list, dossier_corpus: str = "corpus",
              max_pages: int = 10, verbeux: bool = True) -> list:
    """Télécharge les sujets manquants. Renvoie les nouveaux fichiers."""
    dossier = os.path.join(dossier_corpus, "internet")
    os.makedirs(dossier, exist_ok=True)
    nouveaux = []
    for titre in sujets:
        if len(nouveaux) >= max_pages:
            break
        chemin = os.path.join(dossier, f"{slug(titre)}.txt")
        if os.path.exists(chemin):
            continue
        try:
            pages = extraire_pages(_demander_patient(titre))
        except (urllib.error.URLError, OSError, ValueError) as erreur:
            if verbeux:
                print(f"  [web] {titre} : indisponible ({erreur})")
            time.sleep(PAUSE_SECONDES)
            continue
        if not pages:
            if verbeux:
                print(f"  [web] {titre} : page introuvable")
            continue
        titre_reel, texte = next(iter(pages.items()))
        with open(chemin, "w", encoding="utf-8") as fichier:
            fichier.write(f"Source : Wikipédia — {titre_reel}\n"
                          f"https://fr.wikipedia.org/wiki/"
                          f"{urllib.parse.quote(titre_reel.replace(' ', '_'))}\n\n")
            fichier.write(nettoyer(texte))
        nouveaux.append(chemin)
        if verbeux:
            print(f"  [web] + {titre_reel} ({len(texte)} caractères)")
        time.sleep(PAUSE_SECONDES)
    return nouveaux
