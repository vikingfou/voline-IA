"""Mise à jour à la demande de VOLINE.

Lancement :
    python mettre_a_jour.py

Optionnel : récupère les dernières nouveautés du projet (git pull) puis
vérifie les bibliothèques installées. VOLINE fonctionne entièrement sans
cela — la mise à jour distante est désactivée par défaut (clé
« maj_auto » de config.json) et tout est sauvegardé localement
(python sauvegarder.py). Ce script ne sert que si tu utilises Git et
veux rafraîchir le code à la main.
"""

import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from voline.miseajour import mettre_a_jour


def rafraichir_dependances() -> int:
    try:
        code = subprocess.run(
            [sys.executable, "-m", "pip", "install", "-q", "-r", "requirements.txt"],
            timeout=600,
        ).returncode
    except (OSError, subprocess.TimeoutExpired):
        print("Impossible de vérifier les bibliothèques (réseau ?).")
        return 1
    if code == 0:
        print("Bibliothèques à jour.")
    return code


if __name__ == "__main__":
    mettre_a_jour()
    sys.exit(rafraichir_dependances())
