# VOLINE AI

VOLINE est une intelligence artificielle conversationnelle **construite
from scratch**, 100 % locale, en Python pur, sans aucune dépendance à une
IA externe (pas d'OpenAI, pas de Gemini, pas de Mistral, pas d'Ollama,
pas de modèle pré-entraîné, pas d'API).

## Lancement

```bash
python main.py
```

Aucune installation, aucune bibliothèque externe : uniquement la
bibliothèque standard Python (≥ 3.10).

## Commandes dans le chat

| Commande | Effet |
|---|---|
| `/aide` | affiche l'aide |
| `/memoire` | liste ce que VOLINE a retenu durablement |
| `/oublier <sujet>` | supprime une connaissance (correction) |
| `/quitter` | ferme VOLINE (la mémoire persiste) |

## Architecture

```
voline/
├── core/
│   ├── cerveau.py        orchestrateur : comprend, raisonne, répond
│   └── personnalite.py   ton, humour, variations de style
├── language/
│   ├── normalizer.py     « salu sava » → « salut ça va » (dictionnaire + similarité)
│   └── intent.py         identification de l'intention derrière un message
├── memory/
│   └── memoire.py        3 niveaux : immédiate, conversationnelle, durable (SQLite)
└── interface/
    └── cli.py            chat dans le terminal
data/
└── voline.db             mémoire durable (créée automatiquement)
```

## Ce que VOLINE sait faire (phase 1)

- Comprendre le français familier et fautif (« salu sava », « jsui fatigué »).
- Identifier l'intention : salutation, humeur, question, apprentissage...
- Retenir ton prénom et t'appeler par ton nom.
- Apprendre explicitement : « retiens que Paris est la capitale de la France ».
- Apprendre implicitement : pose-lui une question, elle ne sait pas,
  réponds-lui → elle mémorise ta réponse et te remercie.
- Poser des hypothèses quand elle devine un fait (« X est Y ») et demander
  confirmation avant d'y croire.
- Se souvenir de tout après fermeture et redémarrage (SQLite).
- Consulter sa mémoire (`/memoire`) et la corriger (`/oublier <sujet>`).
- Répondre avec sa personnalité : féminine, joyeuse, un peu taquine,
  avec de l'humour, des avis, et plusieurs formulations différentes
  pour un même type de réponse.

## Feuille de route

1. ✅ Architecture propre + premier cœur conversationnel
2. ✅ Compréhension du français (normalisation + intentions)
3. ✅ Mémoire persistante à 3 niveaux
4. ✅ Raisonnement de base (contexte, hypothèses, confirmation)
5. ⬜ Moteur neuronal écrit from scratch (numpy)
6. ⬜ Apprentissage progressif par feedback
7. ⬜ Personnalité affinée et apprise
8. ⬜ Tests approfondis + interface graphique

## Règles du projet

- Aucun modèle d'IA pré-entraîné.
- Aucune API d'IA externe.
- Aucune autre IA ne génère les réponses de VOLINE.
- Chaque module est documenté et testé avant de passer à la suite.
- Les fonctionnalités validées ne sont jamais cassées par les suivantes.
