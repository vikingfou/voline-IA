"""Entraînement du modèle génératif de VOLINE.

Le modèle apprend une seule chose, encore et encore : vu le début
d'un texte français, deviner le token suivant. De cette tâche simple
émergent, avec assez de données et de passages, la grammaire, le
vocabulaire, puis le style de VOLINE.

L'entraînement est **reprissable** : le point de contrôle
(data/generatif/modele.pt) garde la configuration et les poids ; on
relance avec --reprendre pour continuer à apprendre sur un corpus
enrichi — c'est l'apprentissage hors utilisation, côté génération.
"""

import argparse
import os
import sys
import time

import torch
from torch.utils.data import DataLoader

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)

from voline.generatif.donnees import charger_corpus
from voline.generatif.modele import Transformeur
from voline.generatif.tokeniseur import (
    TAILLE_VOCAB_DEFAUT,
    charger as charger_tokeniseur,
    entrainer as entrainer_tokeniseur,
)

CHEMIN_MODELE = os.path.join("data", "generatif", "modele.pt")
MARGE_VOCAB = 8  # marge au-dessus du vocabulaire (jetons spéciaux ajoutés
                 # par les outils de conversion : leurs ids doivent tenir)


def config_demo() -> dict:
    return {"taille_vocab": 4000, "d": 128, "tetes": 4, "blocs": 4,
            "contexte": 128, "epoques": 3, "lot": 8, "taux": 3e-4}


def config_grand() -> dict:
    """Config sérieuse : à lancer sur GPU avec un corpus étoffé."""
    return {"taille_vocab": TAILLE_VOCAB_DEFAUT, "d": 512, "tetes": 8,
            "blocs": 8, "contexte": 512, "epoques": 3, "lot": 16, "taux": 3e-4}


def entrainer(corpus: str = "corpus", sortie: str = CHEMIN_MODELE,
              reprendre: bool = False, verbeux: bool = True,
              graine: int = 0,
              dossier_tokeniseur: str = os.path.join("data", "generatif", "tokeniseur"),
              **parametres) -> dict:
    torch.manual_seed(graine)

    tokeniseur = charger_tokeniseur(dossier_tokeniseur)
    if tokeniseur is None:
        tokeniseur = entrainer_tokeniseur(corpus,
                                          taille_vocab=parametres.get("taille_vocab",
                                                                      TAILLE_VOCAB_DEFAUT),
                                          dossier_sortie=dossier_tokeniseur)
    taille_vocab = tokeniseur.get_vocab_size() + MARGE_VOCAB

    train, validation = charger_corpus(tokeniseur, corpus, parametres["contexte"])
    if verbeux:
        print(f"Corpus : {len(train)} blocs d'entraînement, "
              f"{len(validation)} de validation, vocabulaire {taille_vocab}")

    modele = Transformeur(taille_vocab, d=parametres["d"], tetes=parametres["tetes"],
                          blocs=parametres["blocs"], contexte=parametres["contexte"])
    if reprendre and os.path.exists(sortie):
        ancien = Transformeur.charger(sortie)
        if ancien.taille_vocab == taille_vocab and ancien.contexte == parametres["contexte"]:
            modele.load_state_dict(ancien.state_dict())
            if verbeux:
                print("Reprise du point de contrôle précédent.")
        elif verbeux:
            print("Point de contrôle incompatible (config changée) : reprise à zéro.")

    optimiseur = torch.optim.AdamW(modele.parameters(), lr=parametres["taux"],
                                   weight_decay=0.1)
    chargeurs = (
        DataLoader(train, batch_size=parametres["lot"], shuffle=True, drop_last=True),
        DataLoader(validation, batch_size=parametres["lot"]),
    )
    epoques = parametres.pop("epoques", 3)
    historique = []
    os.makedirs(os.path.dirname(sortie) or ".", exist_ok=True)
    for epoch in range(1, epoques + 1):
        modele.train()
        debut = time.time()
        pertes = []
        for entrees, cibles in chargeurs[0]:
            optimiseur.zero_grad()
            _, perte = modele(entrees, cibles)
            perte.backward()
            torch.nn.utils.clip_grad_norm_(modele.parameters(), 1.0)
            optimiseur.step()
            pertes.append(perte.item())
        modele.eval()
        with torch.no_grad():
            pertes_val = [modele(e, c)[1].item() for e, c in chargeurs[1]]
        tour = {
            "epoch": epoch,
            "perte_train": sum(pertes) / max(len(pertes), 1),
            "perte_validation": sum(pertes_val) / max(len(pertes_val), 1),
            "secondes": round(time.time() - debut, 1),
        }
        historique.append(tour)
        if verbeux:
            print(f"  époque {epoch}/{epoques} — perte train {tour['perte_train']:.3f}, "
                  f"validation {tour['perte_validation']:.3f} ({tour['secondes']}s)")
        modele.sauvegarder(sortie)

    return {
        "checkpoints": sortie,
        "historique": historique,
        "parametres": {**parametres, "taille_vocab": taille_vocab, "graine": graine},
    }


def creer_vierge(sortie: str = CHEMIN_MODELE, grand: bool = False,
                 corpus: str = "corpus",
                 dossier_tokeniseur: str = os.path.join("data", "generatif", "tokeniseur"),
                 fichier_gguf: str = os.path.join("data", "modeles", "voline.gguf"),
                 parametres: dict = None, verbeux: bool = True) -> str:
    """Initialise un cerveau tout neuf (poids aléatoires) et exporte son GGUF.

    Aucun entraînement : c'est le point de départ vierge, prêt pour
    apprendre. Si un tokeniseur existe déjà il est réutilisé (le cerveau
    vierge reste lisible par VOLINE) ; sinon il est entraîné sur corpus/.
    """
    reglages = dict(config_grand() if grand else config_demo())
    if parametres:
        reglages.update(parametres)
    reglages.pop("epoques", None)

    tokeniseur = charger_tokeniseur(dossier_tokeniseur)
    if tokeniseur is None:
        tokeniseur = entrainer_tokeniseur(corpus,
                                          taille_vocab=reglages.get("taille_vocab",
                                                                    TAILLE_VOCAB_DEFAUT),
                                          dossier_sortie=dossier_tokeniseur)
    taille_vocab = tokeniseur.get_vocab_size() + MARGE_VOCAB

    modele = Transformeur(taille_vocab, d=reglages["d"], tetes=reglages["tetes"],
                          blocs=reglages["blocs"], contexte=reglages["contexte"])
    os.makedirs(os.path.dirname(sortie) or ".", exist_ok=True)
    modele.sauvegarder(sortie)
    if verbeux:
        print(f"Cerveau vierge créé : {sortie} "
              f"(d={reglages['d']}, {reglages['blocs']} blocs, contexte {reglages['contexte']})")

    from voline.generatif.exporter import exporter as exporter_gguf
    return exporter_gguf(chemin_modele=sortie,
                         dossier_tokeniseur=dossier_tokeniseur,
                         fichier_gguf=fichier_gguf, verbeux=verbeux)


def main(argv=None):
    parseur = argparse.ArgumentParser(
        description="Entraîne le cerveau génératif de VOLINE."
    )
    parseur.add_argument("--corpus", default="corpus")
    parseur.add_argument("--reprendre", action="store_true",
                         help="continue depuis le dernier point de contrôle")
    parseur.add_argument("--grand", action="store_true",
                         help="config sérieuse (GPU vivement conseillé)")
    parseur.add_argument("--epoques", type=int, default=None)
    arguments = parseur.parse_args(argv)

    parametres = config_grand() if arguments.grand else config_demo()
    if arguments.epoques:
        parametres["epoques"] = arguments.epoques
    print("Configuration :", parametres)
    rapport = entrainer(corpus=arguments.corpus, reprendre=arguments.reprendre,
                        **parametres)
    derniere = rapport["historique"][-1]
    print(f"Modèle sauvegardé : {rapport['checkpoints']} "
          f"(perte validation {derniere['perte_validation']:.3f})")
    print("Prochaine étape : python exporter_gguf.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
