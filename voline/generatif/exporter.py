"""Export du cerveau génératif de VOLINE au format GGUF.

Deux étapes :
1. écrire le modèle au format GPT2 lisible par llama.cpp
   (config.json + vocab.json + merges.txt + pytorch_model.bin) dans
   data/generatif/export_gguf/ ;
2. convertir en GGUF avec le script officiel de llama.cpp
   (convert_hf_to_gguf.py) — c'est un simple traducteur de format :
   les poids restent ceux, entraînés par nous, de VOLINE.

Le script de conversion est cherché dans $CHEMIN_LLAMA_CPP, puis à
côté du projet, puis dans /opt/llama.cpp. S'il est absent, VOLINE
écrit quand même l'export GPT2 et affiche la marche à suivre.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys

import torch

RACINE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, RACINE)

from voline.generatif.modele import Transformeur

EXPORT_DEFAUT = os.path.join("data", "generatif", "export_gguf")
CHECKPOINT_DEFAUT = os.path.join("data", "generatif", "modele.pt")
TOKENISEUR_DEFAUT = os.path.join("data", "generatif", "tokeniseur")
CANDIDATS_LLAMA_CPP = [
    os.environ.get("CHEMIN_LLAMA_CPP", ""),
    os.path.join(RACINE, "llama.cpp"),
    "/opt/llama.cpp",
    os.path.expanduser("~/llama.cpp"),
]


def trouver_script_conversion() -> str:
    for dossier in CANDIDATS_LLAMA_CPP:
        if not dossier:
            continue
        candidat = os.path.join(dossier, "convert_hf_to_gguf.py")
        if os.path.exists(candidat):
            return candidat
    return ""


def exporter_gpt2(chemin_modele: str, dossier_tokeniseur: str,
                  dossier_export: str) -> str:
    """Écrit l'export GPT2 (config, vocabulaire, poids)."""
    modele = Transformeur.charger(chemin_modele)
    os.makedirs(dossier_export, exist_ok=True)

    with open(os.path.join(dossier_export, "config.json"), "w", encoding="utf-8") as f:
        json.dump(modele.config_gpt2(), f, ensure_ascii=False, indent=2)

    for nom in ("vocab.json", "merges.txt", "tokeniseur.json"):
        source = os.path.join(dossier_tokeniseur, nom)
        cible = "tokenizer.json" if nom == "tokeniseur.json" else nom
        if os.path.exists(source):
            shutil.copy(source, os.path.join(dossier_export, cible))

    torch.save(modele.etat_gpt2(), os.path.join(dossier_export, "pytorch_model.bin"))
    return dossier_export


def convertir_en_gguf(dossier_export: str, fichier_gguf: str) -> str:
    script = trouver_script_conversion()
    if not script:
        raise FileNotFoundError(
            "Script de conversion llama.cpp introuvable.\n"
            "Installe le dépôt (outil de conversion, pas un cerveau) :\n"
            "    git clone https://github.com/ggerganov/llama.cpp\n"
            "    pip install gguf transformers\n"
            "Puis indique son dossier :\n"
            "    export CHEMIN_LLAMA_CPP=/chemin/vers/llama.cpp\n"
            "Et relance : python exporter_gguf.py"
        )
    import importlib.util

    dossier_script = os.path.dirname(script)
    sys.path.insert(0, dossier_script)
    spec = importlib.util.spec_from_file_location("convert_hf_to_gguf", script)
    convertisseur = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(convertisseur)

    # Notre tokeniseur ByteLevel découpe le texte exactement comme celui
    # de GPT2 (même regex) : on déclare "gpt2" comme pré-tokeniseur. Sans
    # ce patch, le convertisseur essaie de reconnaître le vocabulaire
    # maison par empreinte et échoue — il n'a pas de réponse pour un
    # vocabulaire qui n'existe que chez nous.
    import importlib

    base_conversion = importlib.import_module("conversion.base")
    base_conversion.TextModel.get_vocab_base_pre = lambda self, tokenizer: "gpt2"

    sys.argv = ["convert_hf_to_gguf.py", dossier_export,
                "--outfile", fichier_gguf, "--outtype", "f16"]
    try:
        convertisseur.main()
    except SystemExit as erreur:
        if erreur.code not in (0, None):
            raise RuntimeError(
                f"La conversion en GGUF a échoué (code {erreur.code})"
            ) from erreur
    return fichier_gguf


def exporter(chemin_modele: str = CHECKPOINT_DEFAUT,
             dossier_tokeniseur: str = TOKENISEUR_DEFAUT,
             dossier_export: str = EXPORT_DEFAUT,
             fichier_gguf: str = os.path.join("data", "modeles", "voline.gguf"),
             verbeux: bool = True) -> str:
    if not os.path.exists(chemin_modele):
        raise FileNotFoundError(
            f"{chemin_modele} introuvable : entraîne d'abord le modèle "
            "avec python entrainer_generateur.py"
        )
    exporter_gpt2(chemin_modele, dossier_tokeniseur, dossier_export)
    if verbeux:
        print(f"Export GPT2 écrit dans {dossier_export}")
    os.makedirs(os.path.dirname(fichier_gguf) or ".", exist_ok=True)
    convertir_en_gguf(dossier_export, fichier_gguf)
    if verbeux:
        taille = os.path.getsize(fichier_gguf) / (1024 * 1024)
        print(f"GGUF de VOLINE : {fichier_gguf} ({taille:.0f} Mo)")
        print("Place-le dans data/modeles/ puis lance : python main.py")
    return fichier_gguf


def main(argv=None):
    parseur = argparse.ArgumentParser(
        description="Exporte le cerveau de VOLINE en GGUF."
    )
    parseur.add_argument("--modele", default=CHECKPOINT_DEFAUT)
    parseur.add_argument("--sortie", default=os.path.join("data", "modeles", "voline.gguf"))
    arguments = parseur.parse_args(argv)
    try:
        exporter(fichier_gguf=arguments.sortie)
    except (FileNotFoundError, RuntimeError) as erreur:
        print(erreur)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
