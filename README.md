# VOLINE AI

VOLINE est une intelligence artificielle conversationnelle **locale et
indépendante**, sans Ollama, sans serveur, sans API externe, sans
abonnement. Son GGUF à elle (fabriqué et entraîné par le projet) est lu
et fait parler par **son propre moteur, écrit dans le projet** (numpy,
aucun moteur externe). Un modèle GGUF téléchargé (Qwen, Llama...) reste
possible : il passe alors par `llama-cpp-python`, installé au besoin
avec `pip install llama-cpp-python` (non requis pour VOLINE elle-même).

## Installation

```bash
pip install -r requirements.txt
```

(`torch` s'installe seul sur la plupart des machines ; sur un petit PC
sans carte graphique, préférer la version CPU :
`pip install torch --index-url https://download.pytorch.org/whl/cpu`.)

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

## Tout reste sur ton PC

VOLINE est **autonome** : elle démarre, discute, apprend et se
sauvegarde sans GitHub, sans serveur, sans réseau. Aucun `git pull` n'est
nécessaire — la mise à jour distante est désactivée par défaut
(`maj_auto: false` dans config.json ; remets `true` si tu utilises Git
et veux la réactiver).

### Sauvegardes automatiques

À chaque démarrage, VOLINE capture l'état complet du projet (code,
config, mémoire SQLite, cerveau entraîné, GGUF, corpus) dans
`data/sauvegardes/`. Le contenu est stocké **une seule fois** par
empreinte SHA-256 : sauvegarder souvent ne coûte presque rien, même
avec un gros cerveau. Avant tout remplacement du GGUF (nouvel export),
l'ancien cerveau est mis à l'abri automatiquement.

En ligne de commande :

```bash
python sauvegarder.py                      # nouvelle sauvegarde
python sauvegarder.py --liste              # historique
python sauvegarder.py --restaurer derniere # retour en arrière (confirmation)
python sauvegarder.py --purger             # ménage au-delà de la limite
```

Dans le chat : `/sauvegardes` affiche l'historique. Restaurer crée
**d'abord** un point de restauration de l'état actuel, et n'efface
jamais les fichiers apparus depuis. Rétention : les 10 dernières
sauvegardes (`sauvegardes_gardees` dans config.json).

À la demande, hors conversation, si tu utilises Git :

```bash
python mettre_a_jour.py        # nouveautés distantes + bibliothèques (optionnel)
```

Sous Windows, `voline.bat` (double-clic) lance VOLINE, sans rien
télécharger.

## Le GGUF de VOLINE : son propre cerveau génératif

VOLINE peut aussi **fabriquer son propre fichier GGUF** : un modèle
génératif from scratch (transformeur écrit à la main, initialisé
aléatoirement), entraîné sur son corpus, puis exporté au format GGUF
Aucun poids pré-entraîné n'est chargé à aucune étape — et le GGUF est
écrit **directement par le projet** : aucun dépôt à cloner, aucun
convertisseur externe. Il est ensuite **relu par le moteur maison de
VOLINE** (`voline/moteur/proprietaire.py`) qui exécute le transformeur
en numpy : la chaîne complète — modèle entraîné → GGUF → lecture →
génération — tient dans le projet, sans llama.cpp. Le moteur numpy
retrouve exactement les calculs du modèle PyTorch entraîné (écart
< 0.001 sur les logits).

```bash
python entrainer_generateur.py                 # config démo (CPU, quelques minutes)
python entrainer_generateur.py --reprendre     # continue l'entraînement sur corpus enrichi
python entrainer_generateur.py --grand         # config sérieuse (GPU conseillé)

python exporter_gguf.py                        # → data/modeles/voline.gguf
python main.py                                 # VOLINE parle avec son propre GGUF
```

(`gguf`, la bibliothèque qui écrit/lit le format, est dans
`requirements.txt`.)

Tu peux aussi créer d'abord un **cerveau vierge** (poids aléatoires, zéro
connaissance) et laisser l'étude automatique faire le reste :

```bash
python creer_cerveau.py        # GGUF vierge → data/modeles/voline.gguf
python etudier.py              # lecture + entraînement + nouveau GGUF
```

## Elle apprend toute seule, dès l'ouverture

À chaque démarrage (clé `apprentissage_auto`, activée par défaut),
VOLINE étudie en tâche de fond, sans jamais gêner la conversation :

1. **elle lit** de nouvelles pages libres sur Wikipédia (sujets généraux
   par défaut — langue française, culture, histoire, sciences... —
   réglables dans `sujets_etude`) **plus des pages prises au hasard**
   (`exploration_pages` par site, sur `sites_exploration` : Wikipédia et
   Wikisource) — une page à la fois, tempo respectueuse, source créditée
   en tête de chaque fichier (`corpus/internet/`, jamais retéléchargée) ;
2. **elle s'entraîne** sur tout son corpus (dialogues, connaissances,
   pages lues), en reprenant son cerveau là où il en était ;
3. **elle publie** un nouveau GGUF — l'ancien cerveau est mis à l'abri
   automatiquement, tout est réversible via les sauvegardes.

Quand un nouveau cerveau est prêt, elle te le dit : redémarre pour en
profiter. Réglages : `apprentissage_web` (couper le web),
`intervalle_etudes` (fréquence, 3600 s), `epoques_etudes` (intensité),
`pages_etude` (max de nouvelles pages par session), `config_generatif`
(`demo` ou `grand`). Hors conversation : `python etudier.py` (voir ses
options, dont `--sans-web` et `--grand`).

À savoir : plus elle lit et s'entraîne, mieux elle parle — c'est
progressif. L'exploration au hasard lui fait découvrir du vocabulaire et
des tournures que ta liste de sujets n'aurait pas prévus. Les pages
collectées restent sur ton PC.

Le point sur la bourse : mise en pause pour l'instant. Les sujets
financiers sont toujours prêts dans `voline/apprentissage/collecte_web.py`
(constante `SUJETS_BOURSE`) — il suffira de les remettre dans
`sujets_etude` quand tu voudras la spécialiser.

Le corpus de départ est dans `corpus/` :

- `dialogues.txt` — des conversations de VOLINE (sa personnalité, la
  conversation de tous les jours) ;
- `connaissances.txt` — ses connaissances boursières, écrites en français
  simple (en pause : la priorité est la conversation générale) ;
- `francais.txt` — du français général (domaine public). **Ajoute tes propres
  fichiers .txt ici** (articles, transcriptions, dialogues) : plus le corpus
  est gros et varié, plus elle parle bien. Relance ensuite l'entraînement
  avec `--reprendre`.

À savoir honnêtement : le modèle démo (entraîné sur ce petit corpus)
balbutie des phrases approximatives — c'est un point de départ, pas un
cerveau fini. Un vrai cerveau de conversation demande des centaines de
Mo à plusieurs Go de texte et beaucoup d'heures de GPU ; la chaîne est
toute prête, c'est le carburant qui manque. En attendant, le GGUF
downloadé (section suivante) lui donne une voix de qualité, et le
classifieur neuronal (section apprentissage) est déjà le sien.

## Apprentissage hors utilisation

Pendant les conversations, tout est consigné dans la mémoire durable.
Hors conversation, tu peux faire « étudier » VOLINE : son propre réseau
de neurones (écrit from scratch, initialisé aléatoirement, entraîné par
le projet) est réellement réentraîné sur les semences et sur tes
conversations. Aucun modèle pré-entraîné n'est chargé à cette occasion :
les poids appris sont les siens.

```bash
python entrainer.py
python entrainer.py --epoques 60
```

- Les **semences** (formulations fondatrices du français familier et
  fautif) sont incluses à chaque entraînement : VOLINE n'oublie pas ce
  qu'elle sait déjà (garde-fou contre l'oubli catastrophique).
- Les **conversations réelles** sont auto-étiquetées avec prudence et
  plafonnées : les nouveautés enrichissent, sans écraser les bases.
- Le nouveau cerveau n'est sauvegardé (`data/neurone/`) que s'il est au
  moins aussi bon que l'ancien sur des messages de validation.
- Au démarrage suivant, le classifieur neuronal prend le relais de
  l'analyseur à motifs sur les messages ambigus (`seuil_intention` dans
  `config.json`, 0.35 par défaut). Tant qu'aucun entraînement n'a eu
  lieu, VOLINE fonctionne exactement comme avant.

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
| `seuil_intention` | seuil de confiance sous lequel le classifieur neuronal prend le relais (0.35) |
| `dossier_neurone` | dossier du cerveau entraîné (`data/neurone`) |
| `dossier_tokeniseur` | tokeniseur du modèle génératif (`data/generatif/tokeniseur`) |
| `top_k` | échantillonnage : nombre de tokens candidats (40 ; 0 = tous) |
| `maj_auto` | mise à jour distante git — désactivée par défaut, tout est local (false) |
| `intervalle_maj` | intervalle entre deux vérifications en secondes (300 = 5 min) |
| `sauvegarde_auto` | capture de l'état du projet à chaque démarrage (true) |
| `sauvegardes_gardees` | nombre de sauvegardes conservées (10) |
| `apprentissage_auto` | session d'études en tâche de fond au démarrage (true) |
| `apprentissage_web` | collecte de pages Wikipédia pendant les études (true) |
| `intervalle_etudes` | secondes entre deux sessions d'études (3600) |
| `epoques_etudes` | passages d'entraînement par session (1) |
| `pages_etude` | nouvelles pages web max par session (10) |
| `config_generatif` | taille du cerveau génératif : `demo` ou `grand` |
| `sujets_etude` | pages Wikipédia à apprendre (liste, sujets généraux) |
| `exploration_pages` | pages prises au hasard par site à chaque session (5) |
| `sites_exploration` | sites d'exploration aléatoire (wikipedia, wikisource) |
| `threads` | cœurs CPU utilisés (0 = automatique, modèle externe) |
| `bourse_symbole` | paire affichée par la fenêtre bourse (BTCUSDT) |
| `bourse_intervalle` | secondes entre deux rafraîchissements des cours (5) |
| `bourse_source` | source des cours : `binance` ou `ctrader` |
| `bourse_unite` | unité de temps des chandeliers (M1) |
| `ctrader_client_id` / `ctrader_secret` | identifiants de ton application openapi.ctrader.com |

Le GGUF est remplaçable à tout moment : remplace le fichier ou change
la clé `modele`.

## La fenêtre bourse — cours en direct et chandeliers

```bash
python interface_bourse.py
```

Une fenêtre VOLINE : prix en grand, variation, plus haut/plus bas,
ligne OHLC de la bougie en cours et une **vraie grille de chandeliers
japonais** qui se forme en direct (la dernière bougie suit le prix
temps réel). Boutons M1/M5/M15/M30/H1 pour changer d'unité de temps.
Les prix arrivent en tâche de fond, la fenêtre ne se fige jamais.

**Deux sources** (config.json, clé `bourse_source`) :

- `binance` (par défaut) : API publique, sans clé ni inscription —
  parfaite pour le Bitcoin et les cryptos ;
- `ctrader` : l'API officielle cTrader (chandeliers + ticks en direct,
  or, forex, indices, NASDAQ). Première connexion, à faire une fois :

```bash
pip install ctrader-open-api
python connecter_ctrader.py
```

Le script guide pas à pas : tu crées ton application sur
[openapi.ctrader.com](https://openapi.ctrader.com) (même login que ton
compte cTrader), tu autorises VOLINE dans le navigateur, tu recopies le
code, tu choisis ton compte (démo conseillé pour commencer) — puis tu
mets `"bourse_source": "ctrader"` dans config.json. Le jeton reste sur
ton PC. Lecture seule : VOLINE consulte les prix, elle ne passe aucun
ordre.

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
├── sauvegarde.py          sauvegardes locales versionnées, dédupliquées, restaurables
├── apprentissage/
│   ├── collecte_web.py    lecture du web libre (Wikipédia FR, tempo, attribution)
│   └── etudes.py          sessions d'études : collecte → entraînement → export GGUF
├── neuronal/
│   ├── texte.py           vectorisation du français (n-grammes hachés, from scratch)
│   ├── reseau.py          réseau multicouche numpy : init aléatoire, rétropropagation,
│   │                      Adam — aucun poids pré-entraîné n'est jamais chargé
│   └── classifieur.py     classifieur d'intentions appris, sauvegardé dans data/neurone/
├── entrainement/
│   ├── semences.py        exemples fondateurs (inclus à chaque entraînement)
│   ├── collecte.py        semences + conversations auto-étiquetées (prudent)
│   └── entrainer.py       entraînement hors utilisation, validation, sauvegarde
├── generatif/
│   ├── tokeniseur.py      BPE entraîné sur corpus/ (rien de pré-entraîné)
│   ├── modele.py          transformeur from scratch (attention causale, GELU)
│   ├── donnees.py         corpus → blocs de tokens
│   ├── entrainer.py       boucle d'entraînement, points de contrôle, reprise
│   └── exporter.py        export GGUF direct (bibliothèque gguf) + copie GPT2 de contrôle
├── core/
│   ├── cerveau.py         cœur neuronal : mémoire + prompt + génération
│   ├── cerveau_regles.py  cœur à règles historique (repli sans modèle, tests)
│   └── personnalite.py    personnalité historique + formulations variées
├── moteur/
│   ├── neuronal.py        chargement GGUF externe (llama-cpp-python) + génération
│   ├── proprietaire.py    moteur maison de VOLINE : lecture GGUF + transformeur numpy
│   ├── prompt.py          prompt système (personnalité) + contexte mémoire
│   └── (miseajour.py)     mise à jour git OPTIONNELLE (désactivée par défaut)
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
tests/                     144 tests (moteur, mémoire, conversations, compréhension, neurone, génératif, moteur maison, sauvegardes, apprentissage auto, bourse, cTrader)
corpus/                    corpus d'entraînement de VOLINE (ajoute tes .txt ici)
data/modeles/              ← GGUF : téléchargé ou fabriqué par exporter_gguf.py (non versionné)
data/generatif/            points de contrôle du modèle génératif (non versionné)
data/neurone/              poids du classifieur entraîné (non versionné)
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
- `tester_comprehension.py` : normalisation, intentions, connaissances ;
- `tester_neurone.py` : vectorisation, apprentissage réel du réseau,
  persistance des poids, généralisation sur phrases jamais vues,
  intégration au cerveau ;
- `tester_generatif.py` : tokeniseur BPE, transformeur (perte qui
  baisse, génération), export format GPT2.

## Feuille de route

1. ✅ Architecture + cœur conversationnel
2. ✅ Compréhension du français (normalisation, intentions, entités)
3. ✅ Mémoire persistante (profil, corrections, connaissances)
4. ✅ Moteur neuronal GGUF intégré (100 % local, moteur maison pour le GGUF de VOLINE)
5. ✅ Conversation naturelle générée par le modèle
6. ✅ Apprentissage hors utilisation (réseau from scratch + collecte)
7. ✅ Chaîne générative complète : tokeniseur + transformeur + entraînement + export GGUF maison
8. ◐ Grossir le corpus et la taille du modèle (études automatiques au démarrage, corpus extensible)
9. ⬜ Réglage de la personnalité sur de longues conversations
10. ⬜ Interface graphique

## Règles du projet

- Fonctionnement 100 % local, aucun service ni API d'IA externe.
- Pas d'Ollama, pas de llama.cpp à installer : le GGUF de VOLINE est
  écrit, relu et fait parler par le projet lui-même.
- Le réseau entraîné par `entrainer.py` est construit de toutes pièces :
  initialisation aléatoire, rétropropagation et Adam écrits à la main
  (numpy fait les calculs, il ne pense pas).
- Idem pour le modèle génératif : transformeur écrit à la main,
  initialisation aléatoire, entraîné sur le corpus du projet. L'export
  GGUF et le moteur qui la fait parler sont écrits dans le projet.
- Le fichier GGUF est remplaçable en une ligne de config.
- Les fonctionnalités validées ne sont jamais cassées par les suivantes.
- Priorité à la conversation naturelle avant toute spécialisation.
