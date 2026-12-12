"""Configuration de VOLINE.

Lit config.json à la racine du projet. Le fichier peut être édité à la
main pour choisir le modèle GGUF utilisé, la température, la taille de
contexte... Le modèle par défaut est détecté automatiquement dans
data/modeles/ (le plus récent).
"""

import json
import os

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHEMIN_CONFIG = os.path.join(RACINE, "config.json")

DEFAUTS = {
    "modele": "",
    "dossier_modeles": "data/modeles",
    "taille_contexte": 4096,
    "temperature": 0.8,
    "max_reponse": 320,
    "nb_echanges_memoire": 6,
    "seuil_intention": 0.35,
    "dossier_neurone": "data/neurone",
    "maj_auto": False,
    "intervalle_maj": 300,
    "sauvegarde_auto": True,
    "sauvegardes_gardees": 10,
    "apprentissage_auto": True,
    "apprentissage_web": True,
    "intervalle_etudes": 3600,
    "epoques_etudes": 1,
    "pages_etude": 10,
    "config_generatif": "demo",
    "exploration_pages": 5,
    "sites_exploration": ["wikipedia", "wikisource"],
    "bourse_symbole": "BTCUSDT",
    "bourse_intervalle": 5,
    "bourse_source": "binance",
    "bourse_unite": "M1",
    "ctrader_client_id": "",
    "ctrader_secret": "",
    "ctrader_redirect": "http://localhost:8080/",
    "ctrader_compte": "demo",
    "threads": 0,
}


class ErreurConfiguration(Exception):
    pass


def charger_config() -> dict:
    config = dict(DEFAUTS)
    if os.path.exists(CHEMIN_CONFIG):
        try:
            with open(CHEMIN_CONFIG, encoding="utf-8") as fichier:
                donnees = json.load(fichier)
            config.update({c: v for c, v in donnees.items() if v is not None})
        except (json.JSONDecodeError, OSError) as erreur:
            raise ErreurConfiguration(
                f"config.json est illisible : {erreur}\n"
                "Corrige-le ou supprime-le pour retrouver les valeurs par défaut."
            )
    return config


def resoudre_chemin(chemin_relatif: str) -> str:
    if os.path.isabs(chemin_relatif):
        return chemin_relatif
    return os.path.join(RACINE, chemin_relatif)
