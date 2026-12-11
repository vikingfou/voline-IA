# VOLINE AI

VOLINE est une intelligence artificielle conversationnelle **construite
from scratch**, 100 % locale, en Python pur, sans aucune dépendance à une
IA externe (pas d'OpenAI, pas de Gemini, pas de Mistral, pas d'Ollama,
pas de modèle pré-entraîné, pas d'API).

## Lancement

```bash
python main.py
```

Tests :
```bash
python -m unittest tests.tester_comprehension tests.tester_conversations -v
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
│   ├── cerveau.py        pipeline de compréhension en 7 étapes (voir plus bas)
│   └── personnalite.py   ton, humour, variations de style (jamais 2× la même phrase)
├── knowledge/
│   ├── donnees.py        base de connaissances intégrée (écrite à la main)
│   └── base.py           moteur de recherche tolérant aux fautes
├── language/
│   ├── normalizer.py     « salu sava » → « salut ça va » (dictionnaire + similarité)
│   ├── analyseur.py      analyse sémantique : intentions scorées + extraction d'entités
│   └── intent.py         détecteur d'intentions historique (conservé pour compatibilité)
├── memory/
│   └── memoire.py        5 mémoires : immédiate, conversationnelle, durable,
│                         profil (infos confirmées vs suppositions), corrections
├── reasoning/
│   └── problemes.py      petits problèmes énoncés en mots (« j'ai trois pommes... »)
└── interface/
    └── cli.py            chat dans le terminal
tests/
├── tester_comprehension.py   tests unitaires
└── tester_conversations.py   10 tests conversationnels obligatoires + cohérence
data/
└── voline.db             mémoire durable (créée automatiquement)
```

## Le pipeline de compréhension

Chaque message traverse sept étapes avant qu'une réponse parte :

1. **Compréhension** : normalisation (fautes, abréviations, accents),
   puis analyse sémantique ;
2. **Intention** : chaque intention candidate reçoit un score, la
   meilleure gagne (se présenter, poser une question, donner une
   information, corriger, raconter, plaisanterie, changer de sujet,
   reprendre...) ;
3. **Contexte** : attentes en cours (question restée sans réponse,
   prénom demandé, correction en attente de confirmation), sujet courant ;
4. **Mémoire** : profil utilisateur (prénom, pseudo, habitation,
   préférences), connaissances, échanges indexés mot à mot (recherche
   sans relire tout l'historique) ;
5. **Connaissances** : base intégrée + connaissances apprises, avec
   relations structurées (capitale, pays, pourquoi...) ;
6. **Construction** : réponse adaptée, courte par défaut ;
7. **Vérification** : la réponse répond-elle vraiment à la question ?
   Sinon, VOLINE demande une précision au lieu de changer de sujet.

Règle d'or de la mémoire : une information **confirmée** n'est jamais
remacée par une supposition — seule une correction explicite la modifie,
et chaque correction est historisée.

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
- Retenir ton **profil** : prénom, pseudonyme, habitation, préférences
  (« j'adore le foot », « j'habite à Lyon ») — et y répondre ensuite
  (« tu sais ce que j'aime ? »).
- Accepter tes **corrections** (« non, je voulais dire... ») et corriger
  la bonne information, la bonne entité ou la bonne question en attente.
- Résoudre des **petits problèmes en mots** : « j'ai trois pommes et
  j'en donne une, combien m'en reste-t-il ? » → deux (avec l'explication).
- Expliquer ses réponses (« pourquoi le ciel est bleu ? ») et reconnaître
  ce qu'elle ne sait pas.
- Reprendre une conversation (« on en était où ? ») et suivre un
  changement de sujet sans rester bloquée.

## Feuille de route

1. ✅ Architecture propre + premier cœur conversationnel
2. ✅ Compréhension du français (normalisation + intentions)
3. ✅ Mémoire persistante à 3 niveaux
4. ✅ Raisonnement de base (contexte, hypothèses, confirmation)
5. ✅ Vraies connaissances : base intégrée (~60 entités), questions
   structurées (capitale, localisation, biographie, définition),
   calcul mental, heure/date
6. ✅ Refonte de la compréhension : analyse sémantique à intentions
   scorées, profil utilisateur structuré, mémoires des corrections,
   raisonnement sur petits problèmes en mots, vérification des
   réponses, 10 tests conversationnels obligatoires (46 tests au total)
7. ⬜ Moteur neuronal écrit from scratch (numpy)
8. ⬜ Apprentissage progressif par feedback
9. ⬜ Personnalité affinée et apprise
10. ⬜ Tests approfondis + interface graphique

## Règles du projet

- Aucun modèle d'IA pré-entraîné.
- Aucune API d'IA externe.
- Aucune autre IA ne génère les réponses de VOLINE.
- Chaque module est documenté et testé avant de passer à la suite.
- Les fonctionnalités validées ne sont jamais cassées par les suivantes.
