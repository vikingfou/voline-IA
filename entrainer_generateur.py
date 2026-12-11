"""Entraîne le cerveau génératif de VOLINE (elle apprend à écrire).

Lancement :
    python entrainer_generateur.py            # config démo, CPU ok
    python entrainer_generateur.py --reprendre --epoques 5
    python entrainer_generateur.py --grand    # config sérieuse (GPU conseillé)
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from voline.generatif.entrainer import main

if __name__ == "__main__":
    sys.exit(main())
