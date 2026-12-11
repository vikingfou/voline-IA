"""Session d'études de VOLINE, à la demande.

Lancement :
    python etudier.py              collecte web + entraînement + export GGUF
    python etudier.py --sans-web   entraînement sur le corpus local seulement
    python etudier.py --grand      modèle sérieux (GPU conseillé)

C'est l'apprentissage « hors utilisation » : VOLINE lit de nouvelles
pages libres (Wikipédia), s'entraîne sur tout son corpus, et publie un
nouveau cerveau. L'ancien est toujours mis à l'abri avant d'être
remplacé. Le même travail est fait automatiquement en tâche de fond à
chaque démarrage (clé « apprentissage_auto » de config.json).
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from voline.apprentissage.etudes import etudier


def main(argv=None):
    parseur = argparse.ArgumentParser(description="Études de VOLINE.")
    parseur.add_argument("--sans-web", action="store_true",
                         help="pas de collecte web, corpus local seulement")
    parseur.add_argument("--grand", action="store_true",
                         help="modèle sérieux (GPU vivement conseillé)")
    parseur.add_argument("--epoques", type=int, default=None)
    parseur.add_argument("--pages", type=int, default=None,
                         help="nombre maximum de nouvelles pages web")
    arguments = parseur.parse_args(argv)

    config = {
        "apprentissage_web": not arguments.sans_web,
        "config_generatif": "grand" if arguments.grand else "demo",
    }
    if arguments.epoques:
        config["epoques_etudes"] = arguments.epoques
    if arguments.pages:
        config["pages_etude"] = arguments.pages

    print("Session d'études de VOLINE :")
    rapport = etudier(config, verbeux=True)
    if rapport["erreurs"]:
        print("Avertissements :", "; ".join(rapport["erreurs"]))
    historique = (rapport["entrainement"] or {}).get("historique") or []
    if historique:
        print(f"Entraînement : perte validation {historique[-1]['perte_validation']:.3f}")
    print(f"Pages web lues : {len(rapport['pages'])}")
    print(f"Cerveau publié : {rapport['gguf']}")
    print("Redémarre VOLINE pour parler avec ce nouveau cerveau.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
