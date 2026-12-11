"""Études automatiques de VOLINE : lire, s'entraîner, publier son cerveau.

Une « session d'études » enchaîne :
1. la collecte de nouvelles pages web libres (si « apprentissage_web ») ;
2. un entraînement repris sur tout le corpus (semences, dialogues,
   connaissances, pages collectées) ;
3. l'export du nouveau GGUF — l'ancien cerveau est mis à l'abri
   automatiquement par l'exporteur : rien n'est jamais écrasé sans
   sauvegarde.

Lançable à la demande (python etudier.py) ou en tâche de fond à chaque
démarrage de VOLINE (EtudiantAuto, si « apprentissage_auto »). L'étude
n'empêche jamais de discuter : elle vit dans son propre fil, et le
nouveau cerveau s'applique au prochain démarrage.
"""

import threading
import time

from voline.apprentissage.collecte_web import SUJETS_DEFAUT, collecter, collecter_aleatoire

DELAI_PREMIERES_ETUDES = 30.0
INTERVALLE_MINI = 300


def config_generatif(nom: str) -> dict:
    from voline.generatif.entrainer import config_demo, config_grand
    return config_grand() if nom == "grand" else config_demo()


def etudier(config: dict, verbeux: bool = True, dossier_corpus: str = "corpus",
            sortie: str = "data/generatif/modele.pt",
            fichier_gguf: str = "data/modeles/voline.gguf",
            dossier_tokeniseur: str = "data/generatif/tokeniseur") -> dict:
    """Une session complète : collecte + entraînement + export."""
    rapport = {"pages": [], "entrainement": None, "gguf": None, "erreurs": []}

    if config.get("apprentissage_web", True):
        try:
            rapport["pages"] = collecter(
                config.get("sujets_etude") or SUJETS_DEFAUT,
                dossier_corpus=dossier_corpus,
                max_pages=int(config.get("pages_etude", 10)),
                verbeux=verbeux)
            exploration = int(config.get("exploration_pages", 5))
            for site in config.get("sites_exploration") or ["wikipedia", "wikisource"]:
                rapport["pages"].extend(collecter_aleatoire(
                    exploration, site=site, dossier_corpus=dossier_corpus,
                    verbeux=verbeux))
        except Exception as erreur:
            rapport["erreurs"].append(f"collecte web : {erreur}")

    parametres = dict(config_generatif(config.get("config_generatif", "demo")))
    parametres.update(config.get("parametres_generatif") or {})
    parametres["epoques"] = int(config.get("epoques_etudes", 1))

    from voline.generatif.entrainer import entrainer as entrainer_modele
    rapport["entrainement"] = entrainer_modele(
        corpus=dossier_corpus, sortie=sortie, reprendre=True,
        dossier_tokeniseur=dossier_tokeniseur, verbeux=verbeux, **parametres)

    from voline.generatif.exporter import exporter as exporter_gguf
    rapport["gguf"] = exporter_gguf(
        chemin_modele=sortie, dossier_tokeniseur=dossier_tokeniseur,
        dossier_export="data/generatif/export_gguf",
        fichier_gguf=fichier_gguf, verbeux=verbeux)
    return rapport


class EtudiantAuto:
    """Apprend en tâche de fond : au démarrage puis à intervalle régulier."""

    def __init__(self, config: dict, intervalle: int = 3600):
        self.config = config
        self.intervalle = max(int(intervalle or 0), INTERVALLE_MINI)
        self.fil = None

    def demarrer(self):
        self.fil = threading.Thread(target=self._boucle, daemon=True)
        self.fil.start()

    def _boucle(self):
        time.sleep(DELAI_PREMIERES_ETUDES)
        while True:
            try:
                rapport = etudier(self.config, verbeux=False)
                if rapport["gguf"]:
                    perte = ""
                    historique = (rapport["entrainement"] or {}).get("historique")
                    if historique:
                        perte = (f" (perte validation "
                                 f"{historique[-1]['perte_validation']:.3f})")
                    print(f"\n[études] Nouveau cerveau prêt{perte} : "
                          f"{len(rapport['pages'])} nouvelle(s) page(s) lue(s). "
                          "Redémarre VOLINE pour en profiter.")
            except Exception as erreur:
                print(f"\n[études] Session interrompue : {erreur}\n"
                      "[études] Je réessaierai plus tard.")
            time.sleep(self.intervalle)
