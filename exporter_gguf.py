"""Fabrique le GGUF de VOLINE à partir de son cerveau entraîné.

Lancement :
    python exporter_gguf.py
    (nécessite le dépôt llama.cpp pour la conversion : voir docstring
     de voline/generatif/exporter.py)
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from voline.generatif.exporter import main

if __name__ == "__main__":
    sys.exit(main())
