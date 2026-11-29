"""`python -m empire_harnais.crise <sous-commande>`."""

from __future__ import annotations

import sys

from empire_harnais.crise.cli import principal

if __name__ == "__main__":
    raise SystemExit(principal(sys.argv[1:]))
