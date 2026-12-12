"""Export du cerveau génératif de VOLINE au format GGUF.

Le GGUF est écrit **directement par le projet** (via la bibliothèque
gguf, pip install gguf) : aucun dépôt à cloner, aucun convertisseur
externe. Les poids écrits sont exactement ceux, entraînés par nous,
de VOLINE — seul le conteneur change de format.

Le format est celui d'un GPT2 : mêmes noms de tenseurs, mêmes
métadonnées, pré-tokeniseur « gpt2 » (notre BPE ByteLevel suit la
même segmentation). C'est le moteur maison de VOLINE
(voline/moteur/proprietaire.py) qui lit ce fichier pour la
conversation. L'ancien GGUF est toujours sauvegardé avant d'être
remplacé : le cerveau actuel n'est jamais écrasé sans repli.
"""

import argparse
import json
import os
import shutil
import sys

import numpy as np
import torch

RACINE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, RACINE)

from voline.generatif.modele import Transformeur

EXPORT_DEFAUT = os.path.join("data", "generatif", "export_gguf")
CHECKPOINT_DEFAUT = os.path.join("data", "generatif", "modele.pt")
TOKENISEUR_DEFAUT = os.path.join("data", "generatif", "tokeniseur")


def exporter_gpt2(chemin_modele: str, dossier_tokeniseur: str,
                  dossier_export: str) -> str:
    """Écrit aussi une copie au format GPT2 (utile pour inspection).

    Ce dossier n'est plus nécessaire à la conversion : le GGUF est
    écrit directement. Il sert de débogage et de compatibilité.
    """
    modele = Transformeur.charger(chemin_modele)
    os.makedirs(dossier_export, exist_ok=True)

    with open(os.path.join(dossier_export, "config.json"), "w", encoding="utf-8") as f:
        json.dump(modele.config_gpt2(), f, ensure_ascii=False, indent=2)

    for nom in ("vocab.json", "merges.txt", "tokeniseur.json"):
        source = os.path.join(dossier_tokeniseur, nom)
        cible = "tokenizer.json" if nom == "tokeniseur.json" else nom
        if os.path.exists(source):
            shutil.copy(source, os.path.join(dossier_export, cible))

    torch.save(modele.etat_gpt2(), os.path.join(dossier_export, "pytorch_model.bin"))
    return dossier_export


def _vocabulaire(dossier_tokeniseur: str, taille_cible: int):
    """vocab.json + merges.txt → (tokens triés par id, types, merges)."""
    with open(os.path.join(dossier_tokeniseur, "vocab.json"), encoding="utf-8") as f:
        vocab = json.load(f)
    tokens = [tok for tok, _ in sorted(vocab.items(), key=lambda kv: kv[1])]
    types = [3 if tok == "<|fin|>" else 1 for tok in tokens]  # CONTROL / NORMAL

    # Le modèle possède taille_cible lignes d'embedding (vocabulaire +
    # marge) : si le tokeniseur est plus petit (réentraîné sur un corpus
    # différent), on garnit avec des jetons inutilisés, jamais lus —
    # les dimensions du GGUF restent cohérentes avec le modèle.
    while len(tokens) < taille_cible:
        i = len(tokens)
        tokens.append(f"<|inutilisé_{i}|>")
        types.append(5)  # UNUSED
    merges = []
    chemin_merges = os.path.join(dossier_tokeniseur, "merges.txt")
    if os.path.exists(chemin_merges):
        with open(chemin_merges, encoding="utf-8") as f:
            merges = [ligne.rstrip("\n") for ligne in f if ligne and not ligne.startswith("#")]
    return tokens, types, merges


def _ecrire_gguf(modele: Transformeur, dossier_tokeniseur: str,
                 fichier_gguf: str) -> str:
    """Écrit le GGUF de VOLINE directement (bibliothèque gguf).

    Convention d'orientation : identique à celle du convertisseur
    officiel — les matrices sont écrites en layout Linear (sortie,
    entrée), la bibliothèque gguf inversant ensuite les dimensions ;
    les embeddings et les normes restent tels quels.
    """
    from gguf import GGUFWriter, TokenType

    os.makedirs(os.path.dirname(fichier_gguf) or ".", exist_ok=True)
    ecrivain = GGUFWriter(fichier_gguf, arch="gpt2")
    ecrivain.add_name("VOLINE")
    ecrivain.add_file_type(1)  # F16
    ecrivain.add_uint32("general.quantization_version", 2)
    ecrivain.add_string("general.type", "model")

    ecrivain.add_uint32("gpt2.block_count", modele.blocs)
    ecrivain.add_uint32("gpt2.context_length", modele.contexte)
    ecrivain.add_uint32("gpt2.embedding_length", modele.d)
    ecrivain.add_uint32("gpt2.feed_forward_length", 4 * modele.d)
    ecrivain.add_uint32("gpt2.attention.head_count", modele.tetes)
    ecrivain.add_float32("gpt2.attention.layer_norm_epsilon", 1e-5)

    tokens, types, merges = _vocabulaire(dossier_tokeniseur, modele.taille_vocab)
    ecrivain.add_string("tokenizer.ggml.model", "gpt2")
    ecrivain.add_string("tokenizer.ggml.pre", "gpt-2")
    ecrivain.add_array("tokenizer.ggml.tokens", tokens)
    ecrivain.add_array("tokenizer.ggml.token_type",
                       [TokenType.CONTROL if t == 3 else TokenType.NORMAL for t in types])
    ecrivain.add_array("tokenizer.ggml.merges", merges)
    ecrivain.add_uint32("tokenizer.ggml.bos_token_id", 0)
    ecrivain.add_uint32("tokenizer.ggml.eos_token_id", 0)

    def np16(valeur):
        return valeur.detach().numpy().astype(np.float16)

    def np32(valeur):
        return valeur.detach().numpy().astype(np.float32)

    ecrivain.add_tensor("token_embd.weight", np16(modele.wte.weight.data))
    ecrivain.add_tensor("position_embd.weight", np32(modele.wpe.weight.data))
    ecrivain.add_tensor("output_norm.weight", np32(modele.ln_f.weight.data))
    ecrivain.add_tensor("output_norm.bias", np32(modele.ln_f.bias.data))
    for i, bloc in enumerate(modele.couches):
        source = f"blk.{i}"
        ecrivain.add_tensor(f"{source}.attn_norm.weight", np32(bloc.ln1.weight.data))
        ecrivain.add_tensor(f"{source}.attn_norm.bias", np32(bloc.ln1.bias.data))
        ecrivain.add_tensor(f"{source}.attn_qkv.weight", np16(bloc.attn.qkv.weight.data))
        ecrivain.add_tensor(f"{source}.attn_qkv.bias", np32(bloc.attn.qkv.bias.data))
        ecrivain.add_tensor(f"{source}.attn_output.weight", np16(bloc.attn.projet.weight.data))
        ecrivain.add_tensor(f"{source}.attn_output.bias", np32(bloc.attn.projet.bias.data))
        ecrivain.add_tensor(f"{source}.ffn_norm.weight", np32(bloc.ln2.weight.data))
        ecrivain.add_tensor(f"{source}.ffn_norm.bias", np32(bloc.ln2.bias.data))
        ecrivain.add_tensor(f"{source}.ffn_up.weight", np16(bloc.fc.weight.data))
        ecrivain.add_tensor(f"{source}.ffn_up.bias", np32(bloc.fc.bias.data))
        ecrivain.add_tensor(f"{source}.ffn_down.weight", np16(bloc.projet_mlp.weight.data))
        ecrivain.add_tensor(f"{source}.ffn_down.bias", np32(bloc.projet_mlp.bias.data))

    ecrivain.write_header_to_file()
    ecrivain.write_kv_data_to_file()
    ecrivain.write_tensors_to_file()
    ecrivain.close()
    return fichier_gguf


def convertir_en_gguf(chemin_modele: str, dossier_tokeniseur: str,
                      fichier_gguf: str) -> str:
    try:
        import gguf  # noqa: F401
    except ImportError:
        raise ImportError(
            "La bibliothèque gguf n'est pas installée (elle écrit le format GGUF) :\n"
            "    pip install gguf"
        )
    modele = Transformeur.charger(chemin_modele)
    return _ecrire_gguf(modele, dossier_tokeniseur, fichier_gguf)


def exporter(chemin_modele: str = CHECKPOINT_DEFAUT,
             dossier_tokeniseur: str = TOKENISEUR_DEFAUT,
             dossier_export: str = EXPORT_DEFAUT,
             fichier_gguf: str = os.path.join("data", "modeles", "voline.gguf"),
             verbeux: bool = True) -> str:
    if not os.path.exists(chemin_modele):
        raise FileNotFoundError(
            f"{chemin_modele} introuvable : entraîne d'abord le modèle "
            "avec python entrainer_generateur.py"
        )
    exporter_gpt2(chemin_modele, dossier_tokeniseur, dossier_export)
    if verbeux:
        print(f"Export GPT2 (copie de contrôle) écrit dans {dossier_export}")
    if os.path.exists(fichier_gguf):
        from voline.sauvegarde import proteger_fichier
        proteger_fichier(fichier_gguf, raison="avant-nouveau-cerveau")
        if verbeux:
            print("Ancien cerveau mis à l'abri dans data/sauvegardes")
    convertir_en_gguf(chemin_modele, dossier_tokeniseur, fichier_gguf)
    if verbeux:
        taille = os.path.getsize(fichier_gguf) / (1024 * 1024)
        print(f"GGUF de VOLINE : {fichier_gguf} ({taille:.0f} Mo)")
        print("Lance : python main.py")
    return fichier_gguf


def main(argv=None):
    parseur = argparse.ArgumentParser(
        description="Exporte le cerveau de VOLINE en GGUF."
    )
    parseur.add_argument("--modele", default=CHECKPOINT_DEFAUT)
    parseur.add_argument("--sortie", default=os.path.join("data", "modeles", "voline.gguf"))
    arguments = parseur.parse_args(argv)
    try:
        exporter(fichier_gguf=arguments.sortie)
    except (FileNotFoundError, RuntimeError) as erreur:
        print(erreur)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
