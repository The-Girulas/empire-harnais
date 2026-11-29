"""`python -m empire_harnais.organisation` : lance `main` ; son code est celui du processus."""

import sys

from empire_harnais.organisation.cli import main

sys.exit(main(sys.argv[1:]))
