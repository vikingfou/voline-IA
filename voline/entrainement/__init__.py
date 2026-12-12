"""Entraînement de VOLINE hors utilisation.

Pendant les conversations, tout est consigné dans la mémoire durable.
Cette phase, lancée à la main (`python entrainer.py`), fait « étudier »
VOLINE : ses paramètres neuronaux sont réellement modifiés à partir de

1. les semences — les exemples fondateurs de sa personnalité et de sa
   lecture du français, présents à chaque entraînement (garde-fou contre
   l'oubli catastrophique) ;
2. les conversations réelles — auto-étiquetées avec prudence (seules les
   intentions reconnues avec confiance par l'analyseur deviennent des
   exemples), plafonnées pour ne pas écraser les bases.
"""
