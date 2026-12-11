"""Point d'entrée principal de VOLINE AI.

Lancement :
    python main.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from voline.interface.cli import boucle

if __name__ == "__main__":
    boucle()
