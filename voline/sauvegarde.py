"""Sauvegardes locales de VOLINE : son historique, versionné sur le PC.

Chaque sauvegarde est un « manifeste » décrivant l'état du projet à un
instant T. Le contenu des fichiers est stocké une seule fois, identifié
par son empreinte SHA-256 (dossier objets/) : sauvegarder deux fois un
fichier inchangé ne coûte rien, un gros GGUF modifié n'est copié qu'une
fois. C'est ce qui permet de sauvegarder souvent, sans gonfler le disque.

Points clés :
- tout vit dans data/sauvegardes/, sur le PC, sans aucun service externe ;
- restaurer crée D'ABORD un point de restauration de l'état actuel ;
- rien n'est jamais supprimé automatiquement : la rétention n'oublie
  que les manifestes au-delà de la limite, et jamais un objet encore
  référencé par un manifeste conservé ;
- restaurer n'efface pas les fichiers apparus depuis (ils sont signalés).

Le script racine sauvegarder.py pilote tout cela en ligne de commande.
"""

import hashlib
import json
import os
import shutil
import time
from datetime import datetime

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DOSSIERS_EXCLUS = {".git", "__pycache__", "data/sauvegardes",
                   "data/generatif/export_gguf"}
SUFFIXES_EXCLUS = {".pyc", ".pyo", ".db-journal", ".tmp"}


class ErreurSauvegarde(Exception):
    """La sauvegarde ou la restauration n'a pas pu se faire."""


def _dossier_sauvegardes(dossier: str) -> str:
    return os.path.join(dossier, "data", "sauvegardes")


def _dossier_objets(dossier: str) -> str:
    return os.path.join(_dossier_sauvegardes(dossier), "objets")


def _dossier_manifestes(dossier: str) -> str:
    return os.path.join(_dossier_sauvegardes(dossier), "manifestes")


def _cibles(dossier: str, fichiers=None):
    """Liste des chemins (relatifs) à sauvegarder."""
    if fichiers:
        return sorted(fichiers)
    chemins = []
    for racine_sous, dossiers, noms in os.walk(dossier):
        rel_racine = os.path.relpath(racine_sous, dossier).replace(os.sep, "/")
        gardees = []
        for d in dossiers:
            rel_dossier = d if rel_racine == "." else f"{rel_racine}/{d}"
            if rel_dossier in DOSSIERS_EXCLUS or d in DOSSIERS_EXCLUS:
                continue
            gardees.append(d)
        dossiers[:] = gardees
        for nom in noms:
            if os.path.splitext(nom)[1] in SUFFIXES_EXCLUS:
                continue
            rel = nom if rel_racine == "." else f"{rel_racine}/{nom}"
            chemins.append(rel)
    return sorted(chemins)


def _empreinte(chemin: str) -> str:
    hacheur = hashlib.sha256()
    with open(chemin, "rb") as fichier:
        for morceau in iter(lambda: fichier.read(1024 * 1024), b""):
            hacheur.update(morceau)
    return hacheur.hexdigest()


def _stocker_objet(chemin_source: str, empreinte: str, dossier: str) -> bool:
    """Range le fichier dans le magasin d'objets. Renvoie True si nouveau."""
    cible = os.path.join(_dossier_objets(dossier), empreinte[:2], empreinte)
    if os.path.exists(cible):
        return False
    os.makedirs(os.path.dirname(cible), exist_ok=True)
    temporaire = cible + ".tmp"
    shutil.copyfile(chemin_source, temporaire)
    os.replace(temporaire, cible)
    return True


def _ecrire_manifeste(manifeste: dict, dossier: str) -> str:
    dossier_manifestes = _dossier_manifestes(dossier)
    os.makedirs(dossier_manifestes, exist_ok=True)
    identifiant = manifeste["id"]
    chemin = os.path.join(dossier_manifestes, f"{identifiant}.json")
    numero = 1
    while os.path.exists(chemin):
        numero += 1
        identifiant = f"{manifeste['id']}-{numero}"
        chemin = os.path.join(dossier_manifestes, f"{identifiant}.json")
    manifeste["id"] = identifiant
    with open(chemin, "w", encoding="utf-8") as fichier:
        json.dump(manifeste, fichier, ensure_ascii=False, indent=2)
    return identifiant


def creer(dossier: str = RACINE, raison: str = "manuelle", garde: int = 10,
          fichiers=None, verbeux: bool = True) -> str:
    """Capture l'état du projet. Renvoie l'identifiant de la sauvegarde."""
    manifeste = {
        "id": datetime.now().strftime("%Y%m%d-%H%M%S-%f"),
        "date": time.strftime("%Y-%m-%d %H:%M:%S"),
        "raison": raison,
        "fichiers": {},
    }
    nouveaux = 0
    for rel in _cibles(dossier, fichiers):
        chemin = os.path.join(dossier, rel)
        if not os.path.isfile(chemin):
            continue
        empreinte = _empreinte(chemin)
        if _stocker_objet(chemin, empreinte, dossier):
            nouveaux += 1
        manifeste["fichiers"][rel] = empreinte
    if not manifeste["fichiers"]:
        raise ErreurSauvegarde("rien à sauvegarder : aucun fichier trouvé.")
    identifiant = _ecrire_manifeste(manifeste, dossier)
    purger(garde=garde, dossier=dossier)
    if verbeux:
        print(f"Sauvegarde {identifiant} : {len(manifeste['fichiers'])} fichiers "
              f"({nouveaux} nouveaux), raison : {raison}")
    return identifiant


def lister(dossier: str = RACINE) -> list:
    """Les sauvegardes existantes, de la plus récente à la plus ancienne."""
    dossier_manifestes = _dossier_manifestes(dossier)
    if not os.path.isdir(dossier_manifestes):
        return []
    noms = sorted((n[:-5] for n in os.listdir(dossier_manifestes)
                   if n.endswith(".json")), reverse=True)
    liste = []
    for identifiant in noms:
        with open(os.path.join(dossier_manifestes, f"{identifiant}.json"),
                  encoding="utf-8") as f:
            manifeste = json.load(f)
        manifeste["nb_fichiers"] = len(manifeste.get("fichiers", {}))
        liste.append(manifeste)
    return liste


def charger_manifeste(identifiant: str, dossier: str = RACINE) -> dict:
    chemin = os.path.join(_dossier_manifestes(dossier), f"{identifiant}.json")
    if not os.path.exists(chemin):
        connus = ", ".join(m["id"] for m in lister(dossier)) or "aucune"
        raise ErreurSauvegarde(
            f"Sauvegarde inconnue : {identifiant}\nSauvegardes existantes : {connus}")
    with open(chemin, encoding="utf-8") as fichier:
        return json.load(fichier)


def restaurer(identifiant: str, dossier: str = RACINE,
              verbeux: bool = True) -> str:
    """Remet le projet dans l'état d'une sauvegarde.

    L'état actuel est sauvegardé d'abord (point de restauration) ; les
    fichiers absents de la sauvegarde ne sont jamais supprimés.
    """
    manifeste = charger_manifeste(identifiant, dossier)
    point = creer(dossier=dossier, raison=f"avant-restauration-{manifeste['id']}",
                  garde=1000, verbeux=False)
    rendus = 0
    manquants = []
    for rel, empreinte in manifeste["fichiers"].items():
        objet = os.path.join(_dossier_objets(dossier), empreinte[:2], empreinte)
        if not os.path.exists(objet):
            manquants.append(rel)
            continue
        chemin = os.path.join(dossier, rel)
        os.makedirs(os.path.dirname(chemin) or ".", exist_ok=True)
        shutil.copyfile(objet, chemin)
        rendus += 1
    if manquants:
        raise ErreurSauvegarde(
            "Objets manquants dans le magasin, restauration incomplète :\n"
            + "\n".join(manquants))
    if verbeux:
        print(f"Restauration {manifeste['id']} : {rendus} fichiers remis.\n"
              f"Point de restauration de l'état d'avant : {point}")
    return point


def purger(garde: int = 10, dossier: str = RACINE):
    """Ne garde que les « garde » manifestes les plus récents (et leurs objets)."""
    dossier_manifestes = _dossier_manifestes(dossier)
    if not os.path.isdir(dossier_manifestes):
        return
    noms = sorted((n[:-5] for n in os.listdir(dossier_manifestes)
                   if n.endswith(".json")))
    anciens = noms[:-garde] if garde > 0 else []
    references = set()
    for identifiant in noms:
        with open(os.path.join(dossier_manifestes, f"{identifiant}.json"),
                  encoding="utf-8") as f:
            manifeste = json.load(f)
        if identifiant not in anciens:
            references.update(manifeste.get("fichiers", {}).values())
    for identifiant in anciens:
        os.remove(os.path.join(dossier_manifestes, f"{identifiant}.json"))
    dossier_objets = _dossier_objets(dossier)
    if os.path.isdir(dossier_objets):
        for racine_sous, _, noms_objets in os.walk(dossier_objets):
            for nom in noms_objets:
                if nom.endswith(".tmp"):
                    continue
                if nom not in references:
                    os.remove(os.path.join(racine_sous, nom))


def proteger_fichier(chemin: str, raison: str, dossier: str = RACINE):
    """Sauvegarde ciblée d'un fichier sensible avant de le remplacer.

    Utilisé notamment avant d'écrire un nouveau GGUF : l'ancien cerveau
    reste récupérable. Ne fait rien si le fichier n'existe pas.
    """
    if not os.path.isfile(chemin):
        return None
    rel = os.path.relpath(chemin, dossier).replace(os.sep, "/")
    return creer(dossier=dossier, raison=raison, garde=1000,
                 fichiers=[rel], verbeux=False)
