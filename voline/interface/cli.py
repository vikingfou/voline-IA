"""Interface de conversation en terminal.

Au démarrage, VOLINE charge son modèle GGUF (détection automatique dans
data/modeles/ ou chemin indiqué dans config.json). Si le modèle est
absent ou impossible à charger, une erreur claire est affichée.

Commandes disponibles :
  /aide            affiche l'aide
  /memoire         profil, corrections et connaissances retenus
  /sauvegardes     historique des sauvegardes locales
  /oublier <sujet> supprime une connaissance (correction utilisateur)
  /quitter         ferme VOLINE (la mémoire persiste)
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from voline.configuration import charger_config, ErreurConfiguration
from voline.core.cerveau import Cerveau
from voline.memory.memoire import Memoire
from voline.miseajour import SurveillantMiseAJour
from voline.moteur.neuronal import ErreurMoteur
from voline.moteur.proprietaire import MoteurVoline, creer_moteur
from voline.moteur.prompt import PROMPT_SYSTEME
from voline.sauvegarde import ErreurSauvegarde, lister as lister_sauvegardes

BANNIERE = r"""
  ██╗   ██╗ ██████╗ ██╗     ██╗███╗   ██╗███████╗
  ██║   ██║██╔═══██╗██║     ██║████╗  ██║██╔════╝
  ██║   ██║██║   ██║██║     ██║██╔██╗ ██║█████╗
  ╚██╗ ██╔╝██║   ██║██║     ██║██║╚██╗██║██╔══╝
   ╚████╔╝ ╚██████╔╝███████╗██║██║ ╚████║███████╗
    ╚═══╝   ╚═════╝ ╚══════╝╚═╝╚═╝  ╚═══╝╚══════╝
     IA locale · cerveau GGUF maison · mémoire persistante
"""

AIDE = """Commandes :
  /aide             cette aide
  /memoire          ce que j'ai retenu (profil, corrections, connaissances)
  /sauvegardes      mes sauvegardes locales (historique restaurable)
  /oublier <sujet>  j'oublie un sujet (tu peux me corriger)
  /quitter          je m'en vais (ma mémoire reste en place)

Apprends-moi des choses : « retiens que Paris est la capitale de la France »
et corrige-moi quand je me trompe : je le noterai."""


def afficher_memoire(cerveau):
    memoire = cerveau.memoire
    profil = memoire.profil_lister()
    if profil:
        print(f"  Ton profil ({len(profil)} info(s)) :")
        for attribut, valeur, statut in profil:
            print(f"  • {attribut} → {valeur}  ({statut})")
    corrections = memoire.compter_corrections()
    if corrections:
        print(f"  Corrections apprises : {corrections}")
    connaissances = memoire.lister_connaissances()
    if connaissances:
        print(f"  {len(connaissances)} connaissance(s) en mémoire durable :")
        for sujet, valeur, confiance in connaissances[:20]:
            print(f"  • {sujet} → {valeur}  (confiance {confiance:.0%})")
    if not profil and not connaissances:
        print("  (ma mémoire durable est encore vide, apprends-moi des choses !)")


def demarrer_cerveau(config: dict):
    """Charge le moteur (maison ou llama.cpp) puis le cerveau."""
    memoire = Memoire()
    moteur = creer_moteur(config, PROMPT_SYSTEME)
    return Cerveau(memoire, moteur), moteur


def sauvegarder_au_demarrage(config: dict):
    if not config.get("sauvegarde_auto", True):
        return
    try:
        from voline.sauvegarde import creer
        creer(raison="demarrage",
              garde=int(config.get("sauvegardes_gardees", 10)))
    except (ErreurSauvegarde, OSError) as erreur:
        print(f"[sauvegarde] ignorée : {erreur}")


def afficher_sauvegardes():
    sauvegardes = lister_sauvegardes()
    if not sauvegardes:
        print("  (aucune sauvegarde : lance python sauvegarder.py)")
        return
    print(f"  {len(sauvegardes)} sauvegarde(s) sur ton PC (data/sauvegardes) :")
    for manifeste in sauvegardes[:10]:
        print(f"  • {manifeste['id']}  {manifeste['date']}  "
              f"({manifeste['raison']})")
    print("  Restauration : python sauvegarder.py --restaurer derniere")


def demarrer_etudes(config: dict):
    if not config.get("apprentissage_auto", True):
        return
    from voline.apprentissage.etudes import EtudiantAuto
    intervalle = int(config.get("intervalle_etudes", 3600))
    EtudiantAuto(config, intervalle).demarrer()
    print(f"Études automatiques : je lis et je m'entraîne en tâche de fond "
          f"(session toutes les {intervalle // 60} min).")


def surveiller_mises_a_jour(config: dict):
    if not config.get("maj_auto", False):
        return
    intervalle = int(config.get("intervalle_maj", 300))
    SurveillantMiseAJour(intervalle).demarrer()
    print(f"Mise à jour automatique : je vérifie les nouveautés "
          f"toutes les {intervalle // 60} min.")


def boucle():
    print(BANNIERE)
    try:
        config = charger_config()
        sauvegarder_au_demarrage(config)
        surveiller_mises_a_jour(config)
        demarrer_etudes(config)
        cerveau, moteur = demarrer_cerveau(config)
    except (ErreurMoteur, ErreurConfiguration) as erreur:
        print("\n[ERREUR] VOLINE ne peut pas démarrer.\n")
        print(erreur)
        sys.exit(1)

    print(f"\n{moteur.infos()}")
    if cerveau.premier_contact:
        print("VOLINE : Salut ! Je suis VOLINE, très heureuse de te rencontrer.")
        print("VOLINE : Comment tu t'appelles ?")
    else:
        suffixe = f" {cerveau.prenom}" if cerveau.prenom else ""
        print(f"VOLINE : Me revoilà{suffixe} ! "
              "Ma mémoire n'a rien perdu depuis la dernière fois.")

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
        if commande in ("/sauvegardes", "/sauvegarde"):
            afficher_sauvegardes()
            continue
        if commande.startswith("/oublier"):
            sujet = brut[len("/oublier"):].strip()
            if sujet and cerveau.memoire.oublier(sujet):
                print(f"VOLINE : C'est fait, j'ai oublié « {sujet} »")
            else:
                print("VOLINE : Je n'ai rien trouvé à oublier avec ça.")
            continue

        try:
            print("VOLINE : " + cerveau.repondre(brut))
        except ErreurMoteur as erreur:
            print(f"\n[ERREUR] {erreur}\n")
            break

    cerveau.memoire.fermer()


if __name__ == "__main__":
    boucle()
