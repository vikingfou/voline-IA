# Cerveau VOLINE v3 — entraîné à distance, à prendre avec honnêteté

## Ce que c'est

Un cerveau GGUF **entraîné depuis zéro** (aucun modèle préentraîné, aucune
API) sur un serveur distant, en ~4 heures de calcul CPU (5 cœurs, sans GPU).

## Caractéristiques

| Élément | Valeur |
|---|---|
| Architecture | GPT-2 maison (transformeur, écrit dans le projet) |
| Paramètres | 16,6 millions |
| Vocabulaire (tokenizer BPE) | 6 000 jetons, entraîné sur le corpus |
| Contexte | 256 jetons |
| Fichier GGUF | `voline-v3.gguf` — **32,1 Mo** (F16, moteur maison numpy) |
| Corpus | 7,4 Mo : 155 textes (Wikipédia FR sujets généraux + finance, Wikisource, dialogues de VOLINE, manuel de bourse simple) |
| Entraînement | 6 époques, meilleur point par perte de validation |
| Perte de validation finale | **4,193** (contre 4,55 pour la version précédente) |

## Vérité oblige : il balbutie encore

Ce cerveau produit du français qui reste très bancale : des mots et des
tournures correctes se noient dans des suites incohérentes. La raison est
simple : **un modèle de 16 M de paramètres entraîné 4 h sur CPU ne peut pas
encore tenir une conversation**. Il lui faudrait des semaines de calcul ou
un GPU. Il est objectivement meilleur que le cerveau de 3 Mo actuel (plus
grand, 3,4 fois plus de données, perte plus basse), mais il ne sait pas
encore « parler proprement ».

La conversation de VOLINE reste donc assurée d'abord par le cerveau à
règles + mémoire (le système hybride du projet), avec ce GGUF en voix
générative d'appoint.

## Installation

1. Sur GitHub, ouvre ce fichier : bouton **download** (icône) sur
   `voline-v3.gguf`.
2. Sur ton PC : mets-le dans `data/modeles/` (remplace `voline.gguf`
   après avoir laissé VOLINE faire sa sauvegarde automatique, ou garde
   les deux et indique le chemin dans `config.json`, clé `modele`).
3. Relance VOLINE : le moteur maison numpy le lit directement
   (vérifié : `est_modele_voline` = vrai, génération testée).

## Pour continuer son entraînement chez toi

Le fichier `modele-v3-point-de-controle.pt` (66 Mo) permet de **reprendre
l'entraînement** sans repartir de zéro :

1. Copie-le dans `data/generatif/modele.pt`.
2. Ajoute du texte dans `corpus/` (ou laisse VOLINE étudier sur internet).
3. Lance `python entrainer_generateur.py --reprendre` puis
   `python exporter_gguf.py` : il continue d'apprendre à partir de ce
   niveau, et exporte un nouveau GGUF.

Plus il lit et s'entraîne (chez toi, chaque nuit si tu veux), plus il
s'améliore — c'est lent mais réel.

## Validation effectuée

- Perte mesurée sur 395 blocs de validation **indépendants** du corpus
  d'entraînement (5 % du corpus, jamais vus pendant l'entraînement).
- GGUF chargé et lu par le moteur maison numpy (`voline/moteur/proprietaire.py`).
- Génération testée : fonctionne, qualité encore insuffisante pour une
  conversation autonome (voir « Vérité oblige »).
