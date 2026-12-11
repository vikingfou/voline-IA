"""Transformeur génératif de VOLINE, écrit from scratch (PyTorch).

Architecture : décodeur de type GPT2, écrit à la main —
- embeddings de tokens + embeddings de position (appris) ;
- n blocs : LayerNorm → attention causale multi-têtes → LayerNorm →
  MLP (amplification ×4, GELU approximé) ;
- couche finale LayerNorm + tête de prédiction liée aux embeddings.

Règles du projet : initialisation **aléatoire** (aucun poids
pré-entraîné n'est jamais chargé), rétropropagation laissée à PyTorch
(bibliothèque de calcul autorisée), export au format GPT2 compatible
llama.cpp pour produire le GGUF de VOLINE.
"""

import json
import math
import os

import torch
import torch.nn as nn
import torch.nn.functional as F


class AttentionCausale(nn.Module):
    """QKV combinés, masque triangulaire, projection finale."""

    def __init__(self, d: int, tetes: int):
        super().__init__()
        if d % tetes != 0:
            raise ValueError("d doit être divisible par tetes")
        self.tetes = tetes
        self.qkv = nn.Linear(d, 3 * d)
        self.projet = nn.Linear(d, d)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        B, T, C = x.shape
        q, k, v = self.qkv(x).split(C, dim=2)
        vues = lambda t: t.view(B, T, self.tetes, C // self.tetes).transpose(1, 2)
        q, k, v = vues(q), vues(k), vues(v)
        scores = (q @ k.transpose(-2, -1)) / math.sqrt(C // self.tetes)
        masque = torch.triu(
            torch.ones(T, T, dtype=torch.bool, device=x.device), diagonal=1
        )
        scores = scores.masked_fill(masque, float("-inf"))
        x = (F.softmax(scores, dim=-1) @ v).transpose(1, 2).reshape(B, T, C)
        return self.projet(x)


class Bloc(nn.Module):
    def __init__(self, d: int, tetes: int):
        super().__init__()
        self.ln1 = nn.LayerNorm(d, eps=1e-5)
        self.attn = AttentionCausale(d, tetes)
        self.ln2 = nn.LayerNorm(d, eps=1e-5)
        self.fc = nn.Linear(d, 4 * d)
        self.projet_mlp = nn.Linear(4 * d, d)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        x = x + self.attn(self.ln1(x))
        x = x + self.projet_mlp(F.gelu(self.fc(self.ln2(x)), approximate="tanh"))
        return x


class Transformeur(nn.Module):
    """Le cerveau génératif de VOLINE, de l'initialisation aléatoire."""

    def __init__(self, taille_vocab: int, d: int = 256, tetes: int = 8,
                 blocs: int = 6, contexte: int = 256):
        super().__init__()
        self.taille_vocab = taille_vocab
        self.d = d
        self.tetes = tetes
        self.blocs = blocs
        self.contexte = contexte
        self.wte = nn.Embedding(taille_vocab, d)
        self.wpe = nn.Embedding(contexte, d)
        self.couches = nn.ModuleList(Bloc(d, tetes) for _ in range(blocs))
        self.ln_f = nn.LayerNorm(d, eps=1e-5)
        self.tete = nn.Linear(d, taille_vocab, bias=False)
        self.tete.weight = self.wte.weight
        self.appliquer_init()

    def appliquer_init(self):
        """Initialisation aléatoire, style GPT2 — notre point de départ à nous."""
        for parametre in self.parameters():
            if parametre.dim() > 1:
                nn.init.normal_(parametre, mean=0.0, std=0.02)
        for bloc in self.couches:
            nn.init.normal_(bloc.attn.projet.weight, std=0.02 / math.sqrt(2 * self.blocs))
            nn.init.normal_(bloc.projet_mlp.weight, std=0.02 / math.sqrt(2 * self.blocs))

    def forward(self, indices: torch.Tensor, cibles: torch.Tensor = None):
        T = indices.shape[1]
        if T > self.contexte:
            raise ValueError(f"séquence de {T} tokens > contexte {self.contexte}")
        positions = torch.arange(T, device=indices.device)
        x = self.wte(indices) + self.wpe(positions)
        for bloc in self.couches:
            x = bloc(x)
        x = self.ln_f(x)
        logits = self.tete(x)
        if cibles is None:
            return logits, None
        perte = F.cross_entropy(
            logits.view(-1, logits.size(-1)), cibles.reshape(-1)
        )
        return logits, perte

    @torch.no_grad()
    def generer(self, indices: torch.Tensor, nouveaux: int = 60,
                temperature: float = 0.8, top_k: int = 50) -> torch.Tensor:
        """Prolonge la séquence token par token (échantillonnage top-k)."""
        self.eval()
        for _ in range(nouveaux):
            entree = indices[:, -self.contexte:]
            logits, _ = self(entree)
            logits = logits[:, -1, :] / max(temperature, 1e-6)
            if top_k:
                seuil = torch.topk(logits, top_k).values[:, -1:]
                logits = torch.where(logits < seuil, float("-inf"), logits)
            probs = F.softmax(logits, dim=-1)
            suivant = torch.multinomial(probs, 1)
            indices = torch.cat([indices, suivant], dim=1)
        return indices

    # ---- export au format GPT2 (pour llama.cpp) ----------------------------

    def etat_gpt2(self) -> dict:
        """État transposé/nommé exactement comme un GPT2LMHeadModel HF.

        Conv1D de HF stocke les poids en (entrée, sortie) : on transpose
        nos Linear (sortie, entrée). La tête est liée à wte.
        """
        etat = {
            "transformer.wte.weight": self.wte.weight.data,
            "transformer.wpe.weight": self.wpe.weight.data,
            "transformer.ln_f.weight": self.ln_f.weight.data,
            "transformer.ln_f.bias": self.ln_f.bias.data,
        }
        for i, bloc in enumerate(self.couches):
            prefixe = f"transformer.h.{i}"
            etat[f"{prefixe}.ln_1.weight"] = bloc.ln1.weight.data
            etat[f"{prefixe}.ln_1.bias"] = bloc.ln1.bias.data
            etat[f"{prefixe}.attn.c_attn.weight"] = bloc.attn.qkv.weight.data.T.contiguous()
            etat[f"{prefixe}.attn.c_attn.bias"] = bloc.attn.qkv.bias.data
            etat[f"{prefixe}.attn.c_proj.weight"] = bloc.attn.projet.weight.data.T.contiguous()
            etat[f"{prefixe}.attn.c_proj.bias"] = bloc.attn.projet.bias.data
            etat[f"{prefixe}.ln_2.weight"] = bloc.ln2.weight.data
            etat[f"{prefixe}.ln_2.bias"] = bloc.ln2.bias.data
            etat[f"{prefixe}.mlp.c_fc.weight"] = bloc.fc.weight.data.T.contiguous()
            etat[f"{prefixe}.mlp.c_fc.bias"] = bloc.fc.bias.data
            etat[f"{prefixe}.mlp.c_proj.weight"] = bloc.projet_mlp.weight.data.T.contiguous()
            etat[f"{prefixe}.mlp.c_proj.bias"] = bloc.projet_mlp.bias.data
        return etat

    def config_gpt2(self) -> dict:
        return {
            "architectures": ["GPT2LMHeadModel"],
            "model_type": "gpt2",
            "vocab_size": self.taille_vocab,
            "n_embd": self.d,
            "n_layer": self.blocs,
            "n_head": self.tetes,
            "n_positions": self.contexte,
            "n_ctx": self.contexte,
            "layer_norm_epsilon": 1e-5,
            "activation_function": "gelu_new",
            "tie_word_embeddings": True,
            "bos_token_id": 0,
            "eos_token_id": 0,
        }

    def sauvegarder(self, chemin: str):
        os.makedirs(os.path.dirname(chemin) or ".", exist_ok=True)
        torch.save(
            {
                "config": {
                    "taille_vocab": self.taille_vocab, "d": self.d,
                    "tetes": self.tetes, "blocs": self.blocs,
                    "contexte": self.contexte,
                },
                "etat": self.state_dict(),
            },
            chemin,
        )

    @classmethod
    def charger(cls, chemin: str) -> "Transformeur":
        paquet = torch.load(chemin, map_location="cpu", weights_only=True)
        modele = cls(**paquet["config"])
        modele.load_state_dict(paquet["etat"])
        return modele
