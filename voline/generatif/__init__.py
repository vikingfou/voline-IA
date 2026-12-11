"""Modèle génératif de VOLINE : son futur cerveau de phrase.

Ici, VOLINE apprend à ÉCRIRE du français. Tout est construit de toutes
pièces : le tokeniseur BPE est entraîné sur notre corpus, le
transformeur est écrit à la main (attention causale, MLP, LayerNorm)
et initialisé aléatoirement — aucun poids pré-entraîné n'est jamais
chargé. PyTorch ne sert qu'à faire les calculs et les gradients.

Chaîne complète :
1. `tokeniseur.py` : entraîne le BPE sur corpus/ ;
2. `modele.py` : le transformeur from scratch ;
3. `donnees.py` : découpe le corpus en blocs de tokens ;
4. `entrainer.py` : boucle d'entraînement (reprise possible) ;
5. `exporter.py` : export au format GPT2 puis conversion en GGUF
   (llama.cpp), pour discuter avec elle via `python main.py`.

Lancement :
    python entrainer_generateur.py            # entraîne (config démo)
    python entrainer_generateur.py --grand    # config sérieuse (GPU conseillé)
    python exporter_gguf.py                   # produit le GGUF de VOLINE
"""
