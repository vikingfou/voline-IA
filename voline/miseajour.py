"""Mise à jour automatique de VOLINE.

VOLINE peut se tenir à jour toute seule : au démarrage, puis toutes les
« intervalle_maj » secondes (5 minutes par défaut), un fil de fond
récupère discrètement les nouveautés du projet avec git. Rien n'est
jamais bloquant : si git est absent, si le réseau est coupé ou si le
projet a été installé en ZIP, VOLINE continue de fonctionner normalement
et réessaiera plus tard.

Le script racine mettre_a_jour.py fait la même vérification à la demande.
"""

import os
import subprocess
import threading
import time

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

INTERVALLE_MINI = 30


def est_depot_git(dossier: str = RACINE) -> bool:
    return os.path.isdir(os.path.join(dossier, ".git"))


def verifier(dossier: str = RACINE):
    """Un git pull discret. Renvoie (statut, détail) sans jamais lever.

    statut : "a_jour", "maj", "zip" (pas un dépôt git), "sans_git",
    "erreur".
    """
    if not est_depot_git(dossier):
        return "zip", (
            "VOLINE a été installée en ZIP : pas de mise à jour automatique.\n"
            "Pour rester à jour : re-télécharge le projet, ou installe Git\n"
            "(https://git-scm.com) puis clone-le une fois pour toutes."
        )
    try:
        resultat = subprocess.run(
            ["git", "pull", "--ff-only"],
            cwd=dossier, capture_output=True, text=True, timeout=120,
        )
    except FileNotFoundError:
        return "sans_git", (
            "Git n'est pas installé : pas de mise à jour automatique.\n"
            "Installe Git (https://git-scm.com) pour l'activer."
        )
    except subprocess.TimeoutExpired:
        return "erreur", "Mise à jour trop lente (réseau ?)."
    except OSError:
        return "erreur", "Mise à jour impossible ici."

    if resultat.returncode != 0:
        return "erreur", (
            "Mise à jour impossible pour le moment (hors ligne ?) :\n"
            f"{(resultat.stderr or '').strip()}"
        )

    sortie = (resultat.stdout + resultat.stderr).strip()
    if "up to date" in sortie.lower() or "à jour" in sortie.lower():
        return "a_jour", "VOLINE est déjà à jour."
    return "maj", f"VOLINE s'est mise à jour :\n{sortie}"


def mettre_a_jour(dossier: str = RACINE, verbeux: bool = True) -> str:
    """Vérifie une fois et affiche (ou non) le résultat."""
    statut, detail = verifier(dossier)
    if statut == "a_jour":
        message = "VOLINE est déjà à jour."
    elif statut == "maj":
        message = detail
    elif statut in ("zip", "sans_git"):
        message = detail
    else:
        message = f"{detail}\nVOLINE continue de fonctionner normalement."
    if verbeux:
        print(message)
    return message


class SurveillantMiseAJour:
    """Vérifie les nouveautés en tâche de fond, à intervalle régulier."""

    def __init__(self, intervalle: int = 300, dossier: str = RACINE):
        self.intervalle = max(int(intervalle or 0), INTERVALLE_MINI)
        self.dossier = dossier
        self.fil = None

    def demarrer(self):
        self.fil = threading.Thread(target=self._boucle, daemon=True)
        self.fil.start()

    def _boucle(self):
        while True:
            statut, detail = verifier(self.dossier)
            if statut == "maj":
                print(f"\n[mise à jour] {detail}\n"
                      "[mise à jour] Redémarre VOLINE pour en profiter.")
            time.sleep(self.intervalle)
