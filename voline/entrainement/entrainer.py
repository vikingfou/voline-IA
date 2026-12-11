"""Entraînement de VOLINE hors utilisation : orchestration complète.

Séquence :
1. collecte des données (semences + conversations réelles) ;
2. découpe entraînement / validation ;
3. entraînement du réseau from scratch (initialisation aléatoire) ;
4. rapport d'exactitude, honnête : si le réseau régresse, il n'est
   pas sauvegardé ;
5. sauvegarde dans data/neurone/ — au prochain démarrage, VOLINE
   utilise ce nouveau cerveau.

Lancement :
    python entrainer.py
    python entrainer.py --epoques 60
"""

import argparse
import random
import sys

import numpy as np

sys.path.insert(0, __import__("os").path.dirname(__file__))

from voline.memory.memoire import Memoire
from voline.neuronal.classifieur import DOSSIER_DEFAUT, ClassifieurIntention
from voline.neuronal.texte import matrice
from voline.entrainement.collecte import rassembler

PART_VALIDATION = 0.15


def entrainer(dossier: str = DOSSIER_DEFAUT, epoques: int = 40,
              graine=None, verbeux: bool = True) -> dict:
    """Entraîne, évalue, sauvegarde si c'est mieux qu'avant. Renvoie un rapport."""
    memoire = Memoire()
    exemples = rassembler(memoire, graine=graine)
    etiquettes = sorted({e for _, e in exemples})
    if verbeux:
        print(f"Données : {len(exemples)} exemples, {len(etiquettes)} intentions "
              f"(semences + conversations)")

    random.Random(graine).shuffle(exemples)
    n_validation = max(1, int(len(exemples) * PART_VALIDATION))
    validation, entrainement = exemples[:n_validation], exemples[n_validation:]

    classifieur = ClassifieurIntention.entrainer(entrainement, epoques=epoques, graine=graine)
    if verbeux:
        print("Réseau entraîné.")

    textes_val = [t for t, _ in validation]
    cibles_val = [e for _, e in validation]
    X_val = matrice(textes_val, classifieur.reseau.tailles[0])
    index = {e: i for i, e in enumerate(classifieur.etiquettes)}
    exactitude = float(np.mean(
        classifieur.reseau.predire(X_val) == [index[e] for e in cibles_val]
    )) if validation else 0.0

    rapport = {
        "exemples": len(exemples),
        "entrainement": len(entrainement),
        "validation": len(validation),
        "intentions": len(etiquettes),
        "exactitude_validation": round(exactitude, 3),
        "sauvegarde": False,
    }

    ancien = ClassifieurIntention.charger(dossier)
    if ancien is not None and validation:
        X_ancien = matrice(textes_val, ancien.reseau.tailles[0])
        index_ancien = {e: i for i, e in enumerate(ancien.etiquettes)}
        cibles_anciennes = [index_ancien.get(e, -1) for e in cibles_val]
        valide = [i for i, c in enumerate(cibles_anciennes) if c >= 0]
        exactitude_ancienne = float(np.mean(
            ancien.reseau.predire(X_ancien[valide]) == [cibles_anciennes[i] for i in valide]
        )) if valide else 0.0
    else:
        exactitude_ancienne = -1.0

    if exactitude >= exactitude_ancienne:
        classifieur.sauvegarder(dossier)
        rapport["sauvegarde"] = True
        if verbeux:
            print(f"Exactitude validation : {exactitude:.0%} "
                  f"(ancien cerveau : {max(exactitude_ancienne, 0):.0%}) → sauvegardé "
                  f"dans {dossier}")
    elif verbeux:
        print(f"Exactitude validation : {exactitude:.0%}, moins bien que "
              f"l'ancien cerveau ({exactitude_ancienne:.0%}) → rien sauvegardé")
    memoire.fermer()
    return rapport


def main(argv=None):
    parseur = argparse.ArgumentParser(description="Entraîne le cerveau de VOLINE.")
    parseur.add_argument("--epoques", type=int, default=40,
                         help="nombre de passages sur les données (défaut : 40)")
    parseur.add_argument("--dossier", default=DOSSIER_DEFAUT,
                         help="dossier de sauvegarde (défaut : data/neurone)")
    parseur.add_argument("--graine", type=int, default=None,
                         help="graine aléatoire pour des entraînements reproductibles")
    arguments = parseur.parse_args(argv)
    rapport = entrainer(dossier=arguments.dossier, epoques=arguments.epoques,
                        graine=arguments.graine)
    if not rapport["sauvegarde"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
