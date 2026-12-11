"""Interface de conversation en terminal.

Commandes disponibles :
  /aide            affiche l'aide
  /memoire         liste ce que VOLINE a retenu durablement
  /oublier <sujet> supprime une connaissance (correction utilisateur)
  /quitter         ferme VOLINE

Le reste du texte est envoyé au cerveau comme message normal.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from voline.core.cerveau import Cerveau
from voline.memory.memoire import Memoire

BANNIERE = r"""
  ██╗   ██╗ ██████╗ ██╗     ██╗███╗   ██╗███████╗
  ██║   ██║██╔═══██╗██║     ██║████╗  ██║██╔════╝
  ██║   ██║██║   ██║██║     ██║██╔██╗ ██║█████╗
  ╚██╗ ██╔╝██║   ██║██║     ██║██║╚██╗██║██╔══╝
   ╚████╔╝ ╚██████╔╝███████╗██║██║ ╚████║███████╗
    ╚═══╝   ╚═════╝ ╚══════╝╚═╝╚═╝  ╚═══╝╚══════╝
        IA locale · indépendante · apprenante
"""

AIDE = """Commandes :
  /aide             cette aide
  /memoire          ce que j'ai retenu durablement
  /oublier <sujet>  j'oublie un sujet (tu peux me corriger)
  /quitter          je m'en vais (ma mémoire reste en place)

Apprends-moi des choses : « retiens que Paris est la capitale de la France »
ou répondez simplement quand je ne sais pas : je mémoriserai ta réponse."""


def afficher_memoire(cerveau: Cerveau):
    profil = cerveau.memoire.profil_lister()
    if profil:
        print(f"  Ton profil ({len(profil)} info(s)) :")
        for attribut, valeur, statut in profil:
            print(f"  • {attribut} → {valeur}  ({statut})")
    corrections = cerveau.memoire.compter_corrections()
    if corrections:
        print(f"  Corrections apprises : {corrections}")
    connaissances = cerveau.memoire.lister_connaissances()
    if not connaissances and not profil:
        print("  (ma mémoire durable est encore vide, apprends-moi des choses !)")
        return
    if connaissances:
        print(f"  {len(connaissances)} connaissance(s) en mémoire durable :")
        for sujet, valeur, confiance in connaissances[:20]:
            fiabilite = f"{confiance:.0%}"
            print(f"  • {sujet} → {valeur}  (confiance {fiabilite})")


def boucle():
    print(BANNIERE)
    cerveau = Cerveau()
    premier = cerveau.premier_contact
    if premier:
        print("VOLINE : Salut ! Je suis VOLINE, très heureuse de te rencontrer.")
        print("VOLINE : Je suis toute neuve, donc un peu bête... mais j'apprends vite !")
        print("VOLINE : Comment tu t'appelles ?")
    else:
        print("VOLINE : Me revoilà ! Ma mémoire n'a rien perdu depuis la dernière fois.")

    while True:
        try:
            brut = input("\nToi   : ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nVOLINE : À bientôt ! Je garde tout en mémoire ✨")
            break

        if not brut:
            continue
        commande = brut.lower()
        if commande in ("/quitter", "/quit", "/q", "exit"):
            print("VOLINE : À bientôt ! Je garde tout en mémoire ✨")
            break
        if commande in ("/aide", "/help"):
            print(AIDE)
            continue
        if commande == "/memoire":
            afficher_memoire(cerveau)
            continue
        if commande.startswith("/oublier"):
            sujet = brut[len("/oublier"):].strip()
            if sujet and cerveau.memoire.oublier(sujet):
                print(f"VOLINE : C'est fait, j'ai oublié « {sujet} »")
            else:
                print("VOLINE : Je n'ai rien trouvé à oublier avec ça.")
            continue

        print("VOLINE : " + cerveau.repondre(brut))

    cerveau.memoire.fermer()


if __name__ == "__main__":
    boucle()
