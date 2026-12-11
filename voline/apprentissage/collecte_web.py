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

SITES = {
    "wikipedia": "https://fr.wikipedia.org/w/api.php",
    "wikisource": "https://fr.wikisource.org/w/api.php",
}

NOMS_SITES = {
    "wikipedia": "Wikipédia",
    "wikisource": "Wikisource",
}

SUJETS_DEFAUT = [
    "Langue française", "Grammaire française", "Orthographe française",
    "Vocabulaire", "Conversation", "Littérature française",
    "Culture française", "Histoire de France", "Philosophie",
    "Sciences", "Géographie", "Musique", "Cinéma", "Sport",
    "Cuisine française", "Voyage", "Nature", "Humour",
]

SUJETS_BOURSE = [
    "Bourse des valeurs", "Analyse technique", "Analyse fondamentale",
    "Inflation", "Banque centrale", "Dividende", "Marché des changes",
    "Cryptomonnaie", "Effet de levier", "Indice boursier",
    "Obligation (finance)", "Matière première", "Capitalisation boursière",
    "Fonds indiciel (ETF)", "Trading algorithmique", "Valeur mobilière",
    "Taux d'intérêt", "Risque financier",
]


def _api(site: str) -> str:
    return SITES.get(site, SITES["wikipedia"])


def _url_page(site: str, titre: str) -> str:
    base = _api(site).replace("/w/api.php", "/wiki/")
    return f"{base}{urllib.parse.quote(titre.replace(' ', '_'))}"


def _demander(titre: str, site: str = "wikipedia") -> dict:
    params = urllib.parse.urlencode({
        "action": "query", "format": "json", "prop": "extracts",
        "explaintext": 1, "redirects": 1, "titles": titre,
    })
    requete = urllib.request.Request(
        f"{_api(site)}?{params}", headers={"User-Agent": AGENT})
    with urllib.request.urlopen(requete, timeout=30) as reponse:
        return json.load(reponse)


def _demander_patient(titre: str, site: str = "wikipedia") -> dict:
    try:
        return _demander(titre, site)
    except urllib.error.HTTPError as erreur:
        if erreur.code != 429:
            raise
        time.sleep(PAUSE_429)
        return _demander(titre, site)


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
              max_pages: int = 10, verbeux: bool = True,
              site: str = "wikipedia") -> list:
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
            pages = extraire_pages(_demander_patient(titre, site))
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
        nom_site = NOMS_SITES.get(site, "Wikipédia")
        with open(chemin, "w", encoding="utf-8") as fichier:
            fichier.write(f"Source : {nom_site} — {titre_reel}\n"
                          f"{_url_page(site, titre_reel)}\n\n")
            fichier.write(nettoyer(texte))
        nouveaux.append(chemin)
        if verbeux:
            print(f"  [web] + {titre_reel} ({len(texte)} caractères)")
        time.sleep(PAUSE_SECONDES)
    return nouveaux


def extraire_titres(reponse: dict) -> list:
    """Réponse d'un tirage aléatoire → liste de titres."""
    tirage = (reponse.get("query") or {}).get("random") or []
    return [page.get("title") for page in tirage if page.get("title")]


def titres_aleatoires(site: str = "wikipedia", n: int = 5) -> list:
    """n articles au hasard sur le site (découverte, culture générale)."""
    params = urllib.parse.urlencode({
        "action": "query", "format": "json", "list": "random",
        "rnnamespace": 0, "rnlimit": min(max(n, 1), 20),
    })
    requete = urllib.request.Request(
        f"{_api(site)}?{params}", headers={"User-Agent": AGENT})
    with urllib.request.urlopen(requete, timeout=30) as reponse:
        return extraire_titres(json.load(reponse))


def collecter_aleatoire(n: int = 5, site: str = "wikipedia",
                        dossier_corpus: str = "corpus",
                        verbeux: bool = True) -> list:
    """Découverte : n pages prises au hasard, jamais retéléchargées."""
    try:
        titres = titres_aleatoires(site, n * 2)
    except (urllib.error.URLError, OSError, ValueError) as erreur:
        if verbeux:
            print(f"  [web] découverte {site} indisponible ({erreur})")
        return []
    return collecter(titres, dossier_corpus=dossier_corpus, max_pages=n,
                     verbeux=verbeux, site=site)
