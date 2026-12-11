# VOLINE AI

VOLINE est une intelligence artificielle conversationnelle **locale et
indépendante** : son moteur neuronal charge un modèle GGUF directement
dans le projet (llama.cpp, via `llama-cpp-python`) — sans Ollama, sans
serveur, sans API externe, sans abonnement.

## Installation

```bash
pip install -r requirements.txt
```

## Le modèle neuronal (GGUF)

1. Télécharge un modèle au format GGUF, par exemple (par ordre de
   préférence pour le **français**) :
   - [Llama-3.2-3B-Instruct-GGUF](https://huggingface.co/bartowski/Llama-3.2-3B-Instruct-GGUF) (~2 Go, excellent français)
   - [Qwen2.5-3B-Instruct-GGUF](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF) (fichier `*Q4_K_M.gguf`, ~2 Go)
   - [Qwen2.5-0.5B-Instruct-GGUF](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF) (~400 Mo, pour petits PC, français plus limité)
   - [Mistral-7B-Instruct-GGUF](https://huggingface.co/TheBloke/Mistral-7B-Instruct-v0.2-GGUF) (~4,5 Go, très bon français, PC plus puissant conseillé)
2. Place le fichier dans `data/modeles/`.
3. Lance VOLINE — le modèle est détecté et chargé automatiquement.

```bash
python main.py
```

Si aucun GGUF n'est trouvé, ou s'il est illisible, VOLINE affiche une
erreur claire avec la marche à suivre.

## Configuration

`config.json`, à la racine, est éditable à la main :

| Clé | Rôle |
|---|---|
| `modele` | chemin exact d'un GGUF (vide = détection automatique dans `dossier_modeles`) |
| `dossier_modeles` | dossier scanné au démarrage (`data/modeles`) |
| `taille_contexte` | fenêtre de contexte du modèle (4096) |
| `temperature` | créativité des réponses (0.8) |
| `max_reponse` | longueur maximale d'une réponse en tokens (320) |
| `nb_echanges_memoire` | nombre d'échanges récents envoyés au modèle (6) |
| `threads` | cœurs CPU utilisés (0 = automatique) |

Le GGUF est remplaçable à tout moment : remplace le fichier ou change
la clé `modele`.

## Commandes dans le chat

| Commande | Effet |
|---|---|
| `/aide` | affiche l'aide |
| `/memoire` | profil, corrections et connaissances retenus |
| `/oublier <sujet>` | supprime une connaissance (correction) |
| `/quitter` | ferme VOLINE (la mémoire persiste) |

## Architecture

```
voline/
├── configuration.py       lecture de config.json, valeurs par défaut
├── core/
│   ├── cerveau.py         cœur neuronal : mémoire + prompt + génération
│   ├── cerveau_regles.py  cœur à règles historique (repli sans modèle, tests)
│   └── personnalite.py    personnalité historique + formulations variées
├── moteur/
│   ├── neuronal.py        chargement GGUF direct (llama-cpp-python) + génération
│   └── prompt.py          prompt système (personnalité) + contexte mémoire
├── knowledge/
│   ├── donnees.py         connaissances de départ, écrites à la main
│   └── base.py            recherche tolérante aux fautes, fusion avec l'appris
├── language/
│   ├── normalizer.py      normalisation du français fautif
│   ├── analyseur.py       analyse sémantique : intentions scorées + entités
│   └── intent.py          détecteur d'intentions historique
├── memory/
│   └── memoire.py         mémoires : immédiate, durable (SQLite), profil,
│                          corrections, index de recherche des conversations
├── reasoning/
│   └── problemes.py       petits problèmes énoncés en mots
└── interface/
    └── cli.py             chat dans le terminal
tests/                     65 tests (moteur, mémoire, conversations, compréhension)
data/modeles/              ← place ton fichier GGUF ici (non versionné)
```

## Comment ça fonctionne

- **Le modèle neuronal assure la compréhension et la génération** :
  aucune réponse de conversation n'est préprogrammée.
- **La mémoire reste gérée par le projet** : profil (prénom, pseudo,
  habitation, préférences), connaissances apprises (« retiens que... »),
  corrections, sujets abordés — tout est stocké en SQLite, persiste
  après redémarrage, est consultable via `/memoire` et corrigeable.
  Les informations utiles sont injectées dans le prompt à chaque tour.
- **Une information confirmée n'est jamais remplacée par une
  supposition** : seule une correction explicite la modifie, et chaque
  correction est historisée.
- Un indicateur de raisonnement (calculs en mots, « j'ai trois pommes
  et j'en donne une... ») est calculé par le projet et fourni au modèle,
  qui l'utilise naturellement dans sa réponse.

## Tests

```bash
python -m unittest discover -s tests -v
```

- `tester_moteur.py` : détection du GGUF, erreurs claires, prompts,
  intégration mémoire du cerveau neuronal (modèle simulé) ;
- `tester_conversations.py` : les 10 scénarios conversationnels
  obligatoires + cohérence (sur le cerveau à règles, qui reste le
  socle testable sans modèle) ;
- `tester_comprehension.py` : normalisation, intentions, connaissances.

## Feuille de route

1. ✅ Architecture + cœur conversationnel
2. ✅ Compréhension du français (normalisation, intentions, entités)
3. ✅ Mémoire persistante (profil, corrections, connaissances)
4. ✅ Moteur neuronal GGUF intégré (llama.cpp, 100 % local)
5. ✅ Conversation naturelle générée par le modèle
6. ⬜ Réglage de la personnalité sur de longues conversations
7. ⬜ Apprentissage progressif enrichi
8. ⬜ Interface graphique

## Règles du projet

- Fonctionnement 100 % local, aucun service ni API d'IA externe.
- Pas d'Ollama : le GGUF est chargé directement par le projet.
- Le fichier GGUF est remplaçable en une ligne de config.
- Les fonctionnalités validées ne sont jamais cassées par les suivantes.
- Priorité à la conversation naturelle avant toute spécialisation.
