"""Moteur neuronal de VOLINE : chargement d'un modèle GGUF externe.

Pour le GGUF de VOLINE elle-même, le projet utilise son propre moteur
maison (voline/moteur/proprietaire.py) : aucun moteur externe n'est
nécessaire. Ce module ne sert que pour un modèle GGUF téléchargé
(Qwen, Llama...) : il utilise llama-cpp-python (les liaisons Python de
llama.cpp) pour le charger directement dans le processus, sans Ollama,
sans serveur, sans API externe : tout tourne en local, dans le projet.

Détection du modèle :
1. config.json → « modele » si un chemin y est indiqué ;
2. sinon, le fichier .gguf le plus récent dans data/modeles/.

Si le fichier est absent ou impossible à charger, une ErreurMoteur est
levée avec un message clair indiquant quoi faire.
"""

import glob
import os
import time

from voline.configuration import resoudre_chemin


MESSAGE_INSTALLATION = (
    "La bibliothèque du moteur neuronal n'est pas installée.\n"
    "Installe-la avec :\n"
    "    pip install llama-cpp-python\n"
    "(elle exécute llama.cpp localement, sans Ollama ni service externe)."
)

MESSAGE_MODELE_MANQUANT = (
    "Aucun fichier GGUF trouvé.\n"
    "\n"
    "1. Crée le cerveau de VOLINE elle-même :\n"
    "      python entrainer_generateur.py\n"
    "      python exporter_gguf.py\n"
    "   (son GGUF atterrit dans data/modeles/voline.gguf)\n"
    "2. Ou télécharge un modèle externe au format GGUF, par exemple :\n"
    "   - https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF\n"
    "   - https://huggingface.co/bartowski/Llama-3.2-3B-Instruct-GGUF\n"
    "   (choisis un fichier *Q4_K_M.gguf : bon équilibre taille/qualité)\n"
    "   et place-le dans : data/modeles/\n"
    "\n"
    "Tu peux aussi indiquer le chemin exact du fichier dans config.json\n"
    "avec la clé « modele ».\n"
    "\n"
    "À noter : le GGUF de VOLINE parle avec le moteur maison du projet\n"
    "(sans llama.cpp) ; un modèle externe a besoin de llama-cpp-python."
)


class ErreurMoteur(Exception):
    """Le moteur neuronal n'a pas pu être chargé ou utilisé."""


def detecter_modele(config: dict) -> str:
    """Trouve le fichier GGUF à charger, selon la config ou le dossier."""
    chemin_config = config.get("modele", "").strip()
    if chemin_config:
        chemin = resoudre_chemin(chemin_config)
        if not os.path.exists(chemin):
            raise ErreurMoteur(
                "Le modèle indiqué dans config.json est introuvable :\n"
                f"  {chemin}\n"
                "Corrige le chemin, ou vide la clé « modele » pour la\n"
                "détection automatique dans data/modeles/."
            )
        return chemin

    dossier = resoudre_chemin(config.get("dossier_modeles", "data/modeles"))
    candidats = glob.glob(os.path.join(dossier, "**", "*.gguf"), recursive=True)
    if not candidats:
        raise ErreurMoteur(MESSAGE_MODELE_MANQUANT)
    return max(candidats, key=os.path.getmtime)


class MoteurGGUF:
    """Charge un GGUF en local et génère les réponses de VOLINE."""

    def __init__(self, config: dict, systeme: str):
        self.config = config
        self.systeme = systeme
        self.chemin_modele = detecter_modele(config)
        self._charger()

    def _charger(self):
        try:
            from llama_cpp import Llama
        except ImportError as erreur:
            raise ErreurMoteur(MESSAGE_INSTALLATION) from erreur

        threads = self.config.get("threads") or max(1, (os.cpu_count() or 2) - 1)
        debut = time.time()
        try:
            self.modele = Llama(
                model_path=self.chemin_modele,
                n_ctx=int(self.config.get("taille_contexte", 4096)),
                n_threads=threads,
                verbose=False,
            )
        except Exception as erreur:
            raise ErreurMoteur(
                "Impossible de charger le modèle :\n"
                f"  {self.chemin_modele}\n"
                f"Erreur : {erreur}\n"
                "Le fichier est peut-être corrompu ou incomplet :\n"
                "retélécharge-le, ou choisis-en un autre dans config.json."
            ) from erreur
        self.temps_chargement = time.time() - debut

    def infos(self) -> str:
        taille_mo = os.path.getsize(self.chemin_modele) / (1024 * 1024)
        return (
            f"Modèle : {os.path.basename(self.chemin_modele)} "
            f"({taille_mo:.0f} Mo, chargé en {self.temps_chargement:.1f}s)"
        )

    def generer(self, historique: list, message: str, contexte: str = "") -> str:
        """Génère la réponse du modèle.

        historique : liste de dictionnaires {"role": "utilisateur"/"voline",
        "message": ...} — les derniers échanges, déjà tronqués par le
        cerveau selon la taille de contexte.
        """
        systeme = self.systeme
        if contexte:
            systeme = f"{self.systeme}\n\n{contexte}"
        messages = [{"role": "system", "content": systeme}]
        for echange in historique:
            role = "assistant" if echange["role"] == "voline" else "user"
            messages.append({"role": role, "content": echange["message"]})
        messages.append({"role": "user", "content": message})

        try:
            resultat = self.modele.create_chat_completion(
                messages=messages,
                max_tokens=int(self.config.get("max_reponse", 320)),
                temperature=float(self.config.get("temperature", 0.8)),
                repeat_penalty=1.1,
            )
        except Exception as erreur:
            raise ErreurMoteur(
                f"Le modèle n'a pas pu générer de réponse : {erreur}"
            ) from erreur

        try:
            texte = resultat["choices"][0]["message"]["content"].strip()
        except (KeyError, IndexError, TypeError) as erreur:
            raise ErreurMoteur(f"Réponse du modèle inattendue : {resultat}") from erreur
        return texte
