"""Fait étudier VOLINE, hors utilisation.

Équivalent à : python -m voline.entrainement.entrainer

Lancement :
    python entrainer.py
    python entrainer.py --epoques 60
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from voline.entrainement.entrainer import main

if __name__ == "__main__":
    sys.exit(main())
