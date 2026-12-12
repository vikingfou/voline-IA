"""Crée le cerveau VIERGE de VOLINE : un GGUF aux poids aléatoires.

Lancement :
    python creer_cerveau.py            taille démo (CPU, rapide)
    python creer_cerveau.py --grand    taille sérieuse (GPU conseillé)

C'est le point de départ : aucune connaissance, aucune donnée
pré-entraînée — juste une architecture et des paramètres initialisés
au hasard, exportés en GGUF. VOLINE apprendra ensuite toute seule
(python etudier.py, ou automatiquement à chaque démarrage).
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from voline.generatif.entrainer import creer_vierge


def main(argv=None):
    parseur = argparse.ArgumentParser(
        description="Crée le cerveau vierge (GGUF) de VOLINE.")
    parseur.add_argument("--grand", action="store_true",
                         help="taille sérieuse (GPU vivement conseillé)")
    arguments = parseur.parse_args(argv)
    fichier = creer_vierge(grand=arguments.grand, verbeux=True)
    print(f"GGUF vierge : {fichier}")
    print("Elle ne sait encore rien : lance python etudier.py pour la faire apprendre.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
