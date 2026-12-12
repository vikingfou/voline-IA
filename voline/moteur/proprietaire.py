"""Le moteur maison de VOLINE : elle fait parler son propre GGUF, sans
llama.cpp.

Ce module lit le fichier GGUF de VOLINE (écrit par voline/generatif/
exporter.py), exécute son transformeur à la main en numpy et génère
ses réponses token par token. Aucun moteur externe n'intervient : le
GGUF est le seul fichier nécessaire, VOLINE parle avec ses propres
poids, ses propres maths.

Le modèle reste petit : l'inférence numpy est largement suffisante et
sans dépendance de compilation.

Si le GGUF trouvé n'est pas celui de VOLINE (un modèle externe
téléchargé), la fabrique creer_moteur bascule sur le moteur llama.cpp
(voline/moteur/neuronal.py) : les deux moteurs cohabitent.
"""

import glob
import os
import re
import time

import numpy as np

from voline.configuration import resoudre_chemin
from voline.moteur.neuronal import ErreurMoteur, detecter_modele

MESSAGE_TOKENISEUR = (
    "Le tokeniseur de VOLINE est introuvable.\n"
    "Il est créé avec le modèle par : python entrainer_generateur.py\n"
    "(puis python exporter_gguf.py pour produire son GGUF)."
)


def _gelu(x):
    """GELU approximé (tanh), la même formule que le modèle PyTorch."""
    return 0.5 * x * (1.0 + np.tanh(
        np.sqrt(2.0 / np.pi) * (x + 0.044715 * x ** 3)))


def _norme_couche(x, gamma, beta, eps):
    moyenne = x.mean(axis=-1, keepdims=True)
    variance = x.var(axis=-1, keepdims=True)
    return (x - moyenne) / np.sqrt(variance + eps) * gamma + beta


def _softmax(x):
    x = x - x.max(axis=-1, keepdims=True)
    e = np.exp(x)
    return e / e.sum(axis=-1, keepdims=True)


def est_modele_voline(chemin: str) -> bool:
    """Vrai si le GGUF est celui de VOLINE (métadonnée general.name)."""
    try:
        from gguf import GGUFReader
        lecteur = GGUFReader(chemin)
        champ = lecteur.fields.get("general.name")
        if champ is None or not champ.parts:
            return False
        return bytes(champ.parts[-1].tobytes()).decode("utf-8") == "VOLINE"
    except Exception:
        return False


def creer_moteur(config: dict, systeme: str):
    """Choisit le moteur : le GGUF de VOLINE → moteur maison, sinon llama.cpp."""
    chemin = detecter_modele(config)
    if est_modele_voline(chemin):
        return MoteurVoline(config, systeme)
    from voline.moteur.neuronal import MoteurGGUF
    return MoteurGGUF(config, systeme)


class MoteurVoline:
    """Lit le GGUF de VOLINE et génère ses réponses en numpy pur."""

    def __init__(self, config: dict, systeme: str):
        self.config = config
        self.systeme = systeme
        self.chemin_modele = detecter_modele(config)
        self.graine = config.get("graine")
        self._charger_gguf()
        self._charger_tokeniseur()
        self.temps_chargement = 0.0

    # ---- chargement ---------------------------------------------------------

    def _charger_gguf(self):
        from gguf import GGUFReader

        lecteur = GGUFReader(self.chemin_modele)
        meta = {}
        for nom, champ in lecteur.fields.items():
            if not champ.parts:
                continue
            valeur = champ.parts[-1]
            if valeur.dtype == np.uint8:
                meta[nom] = bytes(valeur.tobytes()).decode("utf-8")
            elif valeur.size == 1:
                meta[nom] = valeur.reshape(-1)[0].item()

        tenseurs = {t.name: t.data.astype(np.float32) for t in lecteur.tensors}
        manquants = [nom for nom in
                     ("token_embd.weight", "position_embd.weight",
                      "output_norm.weight", "output_norm.bias")
                     if nom not in tenseurs]
        if manquants:
            raise ErreurMoteur(
                f"GGUF incomplet ({', '.join(manquants)} absents) :\n"
                f"  {self.chemin_modele}\n"
                "Régénère-le avec : python exporter_gguf.py"
            )

        self.wte = tenseurs["token_embd.weight"]
        self.wpe = tenseurs["position_embd.weight"]
        self.ln_f = (tenseurs["output_norm.weight"], tenseurs["output_norm.bias"])
        self.eps = float(meta.get("gpt2.attention.layer_norm_epsilon", 1e-5))
        self.d = self.wte.shape[1]
        self.taille_vocab = self.wte.shape[0]
        self.contexte = int(meta.get("gpt2.context_length", self.wpe.shape[0]))
        self.tetes = int(meta.get("gpt2.attention.head_count", 1))
        self.blocs = []
        for i in range(int(meta.get("gpt2.block_count", 0))):
            prefixe = f"blk.{i}"
            try:
                self.blocs.append({
                    "ln1": self._paire(tenseurs, f"{prefixe}.attn_norm"),
                    "qkv": tenseurs[f"{prefixe}.attn_qkv.weight"],
                    "bqkv": tenseurs[f"{prefixe}.attn_qkv.bias"],
                    "projet": tenseurs[f"{prefixe}.attn_output.weight"],
                    "bprojet": tenseurs[f"{prefixe}.attn_output.bias"],
                    "ln2": self._paire(tenseurs, f"{prefixe}.ffn_norm"),
                    "fc": tenseurs[f"{prefixe}.ffn_up.weight"],
                    "bfc": tenseurs[f"{prefixe}.ffn_up.bias"],
                    "mlp": tenseurs[f"{prefixe}.ffn_down.weight"],
                    "bmlp": tenseurs[f"{prefixe}.ffn_down.bias"],
                })
            except KeyError as erreur:
                raise ErreurMoteur(
                    f"GGUF incomplet (bloc {i}, tenseur {erreur} absent) :\n"
                    f"  {self.chemin_modele}\n"
                    "Régénère-le avec : python exporter_gguf.py"
                ) from erreur
        if not self.blocs:
            raise ErreurMoteur(
                f"GGUF sans blocs de transformeur :\n  {self.chemin_modele}\n"
                "Régénère-le avec : python exporter_gguf.py"
            )

    @staticmethod
    def _paire(tenseurs, prefixe):
        return tenseurs[f"{prefixe}.weight"], tenseurs[f"{prefixe}.bias"]

    def _charger_tokeniseur(self):
        dossier = resoudre_chemin(
            self.config.get("dossier_tokeniseur", "data/generatif/tokeniseur"))
        chemin = os.path.join(dossier, "tokeniseur.json")
        if not os.path.exists(chemin):
            raise ErreurMoteur(
                f"{MESSAGE_TOKENISEUR}\nAttendu ici : {chemin}")
        try:
            from tokenizers import Tokenizer
            self.tokeniseur = Tokenizer.from_file(chemin)
        except Exception as erreur:
            raise ErreurMoteur(
                f"Tokeniseur illisible ({chemin}) : {erreur}\n"
                "Réentraîne-le avec : python entrainer_generateur.py"
            ) from erreur
        self.jeton_fin = self.tokeniseur.token_to_id("<|fin|>")

    def infos(self) -> str:
        taille_mo = os.path.getsize(self.chemin_modele) / (1024 * 1024)
        return (
            f"Cerveau de VOLINE : {os.path.basename(self.chemin_modele)} "
            f"({taille_mo:.0f} Mo, {len(self.blocs)} blocs, moteur maison numpy)"
        )

    # ---- calcul (transformeur GPT2 en numpy) ---------------------------------

    def _bloc(self, x, bloc):
        T = x.shape[0]
        h = _norme_couche(x, bloc["ln1"][0], bloc["ln1"][1], self.eps)

        d_tete = self.d // self.tetes
        q, k, v = np.split(h @ bloc["qkv"].T + bloc["bqkv"], 3, axis=-1)
        vue = lambda t: t.reshape(T, self.tetes, d_tete).transpose(1, 0, 2)
        q, k, v = vue(q), vue(k), vue(v)

        scores = q @ k.transpose(0, 2, 1) / np.sqrt(d_tete)
        masque = np.triu(np.ones((T, T), dtype=bool), 1)
        scores = np.where(masque, -1e9, scores)
        attends = _softmax(scores) @ v
        attends = attends.transpose(1, 0, 2).reshape(T, self.d)

        x = x + attends @ bloc["projet"].T + bloc["bprojet"]

        h = _norme_couche(x, bloc["ln2"][0], bloc["ln2"][1], self.eps)
        h = _gelu(h @ bloc["fc"].T + bloc["bfc"])
        return x + h @ bloc["mlp"].T + bloc["bmlp"]

    def logits(self, ids: list) -> np.ndarray:
        """Logits du modèle pour une séquence d'ids (numpy, from scratch)."""
        ids = ids[-self.contexte:]
        x = self.wte[ids] + self.wpe[:len(ids)]
        for bloc in self.blocs:
            x = self._bloc(x, bloc)
        x = _norme_couche(x, self.ln_f[0], self.ln_f[1], self.eps)
        return x @ self.wte.T

    # ---- dialogue -------------------------------------------------------------

    def _prompt(self, historique: list, message: str, contexte: str) -> str:
        lignes = []
        if contexte:
            notes = " ".join(contexte.split())[:200]
            lignes.append(f"Utilisateur : retiens ça : {notes}")
            lignes.append("VOLINE : c'est noté, je m'en souviendrai !")
        for echange in historique:
            qui = "VOLINE" if echange["role"] == "voline" else "Utilisateur"
            lignes.append(f"{qui} : {echange['message']}")
        lignes.append(f"Utilisateur : {message}")
        return "\n".join(lignes) + "\nVOLINE :"

    def decoder(self, ids: list) -> str:
        ids = [i for i in ids if 0 <= i < self.tokeniseur.get_vocab_size()]
        return self.tokeniseur.decode(ids).replace("<|fin|>", "").strip()

    def generer(self, historique: list, message: str, contexte: str = "") -> str:
        """Génère la réponse de VOLINE (même interface que MoteurGGUF)."""
        temperature = float(self.config.get("temperature", 0.8))
        top_k = int(self.config.get("top_k", 40))
        max_nouveaux = int(self.config.get("max_reponse", 320))

        prompt = self._prompt(historique, message, contexte)
        ids = self.tokeniseur.encode(prompt).ids
        budget = self.contexte - min(max_nouveaux, self.contexte // 2)
        while len(ids) > max(budget, 1) and len(prompt.split("\n")) > 2:
            prompt = prompt.split("\n", 1)[1]
            ids = self.tokeniseur.encode(prompt).ids
        ids = ids[-(self.contexte - 1):]
        max_nouveaux = min(max_nouveaux, self.contexte - len(ids))

        rng = np.random.default_rng(self.graine)
        produits = []
        for _ in range(max(max_nouveaux, 1)):
            suite = self.logits(ids)[-1]
            if temperature <= 1e-6:
                suivant = int(np.argmax(suite))
            else:
                suite = suite / temperature
                if top_k and top_k < suite.shape[0]:
                    seuil = np.partition(suite, -top_k)[-top_k]
                    suite = np.where(suite < seuil, -1e9, suite)
                probs = _softmax(suite)
                suivant = int(rng.choice(self.taille_vocab, p=probs))
            if suivant == self.jeton_fin:
                break
            produits.append(suivant)
            ids.append(suivant)
            texte = self.decoder(produits)
            if "Utilisateur :" in texte:
                produits.pop()
                break

        return self._epurer(self.decoder(produits))

    def _epurer(self, texte: str) -> str:
        """Rend la réponse lisible : une ligne, pas de boucles, des phrases."""
        texte = re.sub(r"\s+", " ", texte).strip()
        texte = re.sub(r"\b(\S+)( \1){2,}\b", r"\1", texte)
        texte = texte.lstrip(" ,.;:!?\u00bf'\"\u00ab\u00bb-")
        max_phrases = int(self.config.get("max_phrases", 3))
        fins = [m.end() for m in re.finditer(r"[.!?]", texte)]
        if len(fins) > max_phrases:
            texte = texte[:fins[max_phrases - 1]]
        return texte.strip()
