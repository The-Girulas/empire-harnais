"""`python -m empire_harnais.garde` : le crochet PreToolUse de Claude Code, sans la CLI globale.

Ce point d'entrée ne charge que le garde : une panne d'un autre module de `empire`
ne peut pas l'empêcher de juger (voir docs/garde.md).
"""

import sys

from empire_harnais.garde.adaptateurs import main_crochet

sys.exit(main_crochet())
