"""`python -m empire_harnais.marechale` : lance `main` ; son code est celui du processus."""

import sys

from empire_harnais.marechale.commande import main

sys.exit(main(sys.argv[1:]))
