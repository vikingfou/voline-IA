"""Sauvegardes locales de VOLINE, en ligne de commande.

Lancement :
    python sauvegarder.py                      nouvelle sauvegarde
    python sauvegarder.py --liste              historique des sauvegardes
    python sauvegarder.py --restaurer derniere remettre un état antérieur
    python sauvegarder.py --restaurer 20250101-120000
    python sauvegarder.py --purger             applique la rétention

Tout reste sur le PC, dans data/sauvegardes/ : aucun service externe.
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from voline.sauvegarde import ErreurSauvegarde, charger_manifeste, creer, lister, restaurer


def afficher_liste():
    sauvegardes = lister()
    if not sauvegardes:
        print("Aucune sauvegarde pour le moment : lance python sauvegarder.py")
        return
    print(f"{len(sauvegardes)} sauvegarde(s), de la plus récente à la plus ancienne :")
    for manifeste in sauvegardes:
        print(f"  {manifeste['id']}  {manifeste['date']}  "
              f"{manifeste['nb_fichiers']} fichiers  ({manifeste['raison']})")


def demander_confirmation(manifeste) -> bool:
    print(f"Restaurer l'état du {manifeste['date']} "
          f"({manifeste['nb_fichiers']} fichiers) ?")
    print("L'état actuel sera sauvegardé avant, rien ne sera perdu.")
    reponse = input("Écris OUI pour confirmer : ").strip().upper()
    return reponse == "OUI"


def main(argv=None):
    parseur = argparse.ArgumentParser(description="Sauvegardes locales de VOLINE.")
    parseur.add_argument("--liste", action="store_true",
                         help="affiche l'historique des sauvegardes")
    parseur.add_argument("--restaurer", metavar="ID",
                         help="remet un état antérieur (id ou « derniere »)")
    parseur.add_argument("--purger", action="store_true",
                         help="supprime les sauvegardes au-delà de la limite")
    arguments = parseur.parse_args(argv)

    try:
        if arguments.liste:
            afficher_liste()
            return 0
        if arguments.restaurer:
            identifiant = arguments.restaurer
            if identifiant == "derniere":
                sauvegardes = lister()
                if not sauvegardes:
                    print("Aucune sauvegarde à restaurer.")
                    return 1
                identifiant = sauvegardes[0]["id"]
            if not demander_confirmation(charger_manifeste(identifiant)):
                print("Restauration annulée, rien n'a été modifié.")
                return 0
            restaurer(identifiant)
            return 0
        creer(raison="manuelle")
        return 0
    except ErreurSauvegarde as erreur:
        print(f"[ERREUR] {erreur}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
