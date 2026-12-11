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
├── knowledge/
│   ├── donnees.py        base de connaissances intégrée (écrite à la main)
│   └── base.py           moteur de recherche tolérant aux fautes
├── language/
│   ├── normalizer.py     « salu sava » → « salut ça va » (dictionnaire + similarité)
│   └── intent.py         identification de l'intention derrière un message
├── memory/
│   └── memoire.py        3 niveaux : immédiate, conversationnelle, durable (SQLite)
└── interface/
    └── cli.py            chat dans le terminal
tests/
└── tester_comprehension.py   24 tests (python -m unittest tests.tester_comprehension -v)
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
- Répondre à de vraies questions grâce à sa base de connaissances
  intégrée (~60 entités : géographie, sciences, astronomie, personnes
  célèbres, culture, informatique) :
  - « c'est quoi la capitale de la franse ? » → **Paris** (faute tolérée)
  - « où se trouve Lyon ? » → en France
  - « qui est Einstein ? » → biographie courte
  - « c'est quoi un quark ? » → définition scientifique
  - « combien font 12 plus 5 » → calcul en lettres ou en chiffres
  - « quelle heure est-il ? » → heure et date locales
- Distinguer enseignement explicite et question : « retiens que Tokyo
  est la capitale du Japon » enrichit sa base, puis « c'est quoi la
  capitale du Japon ? » fonctionne immédiatement.
- Prioriser ce que l'utilisateur lui a appris sur la base intégrée.

## Feuille de route

1. ✅ Architecture propre + premier cœur conversationnel
2. ✅ Compréhension du français (normalisation + intentions)
3. ✅ Mémoire persistante à 3 niveaux
4. ✅ Raisonnement de base (contexte, hypothèses, confirmation)
5. ✅ Vraies connaissances : base intégrée (~60 entités), questions
   structurées (capitale, localisation, biographie, définition),
   calcul mental, heure/date — 24 tests automatisés
6. ⬜ Moteur neuronal écrit from scratch (numpy)
7. ⬜ Apprentissage progressif par feedback
8. ⬜ Personnalité affinée et apprise
9. ⬜ Tests approfondis + interface graphique

## Règles du projet

- Aucun modèle d'IA pré-entraîné.
- Aucune API d'IA externe.
- Aucune autre IA ne génère les réponses de VOLINE.
- Chaque module est documenté et testé avant de passer à la suite.
- Les fonctionnalités validées ne sont jamais cassées par les suivantes.
