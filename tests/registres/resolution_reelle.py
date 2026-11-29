"""Les chemins tels que Hermes v0.22.5 les résout : exécuté par l'interpréteur de la passerelle,
jamais par pytest (test_resolution.py le lance sous sandbox-exec).

Usage : python -I -B resolution_reelle.py <racine hermes-agent> <chemins en JSON>
Imprime une ligne JSON : {chemin: [plein, entrée]}, par les fonctions mêmes que write_file et
patch appellent (tools/file_tools.py:762-767) : `_resolve_path_for_task` (plein,
tools/file_tools_paths.py:307-314) et `_resolve_entry_for_task` (entrée, 317-324). HERMES_HOME
est un dossier temporaire : terminal local, chemins de l'hôte (file_tools_paths.py:157-173).
"""

from __future__ import annotations

import json
import sys

sys.path.insert(0, sys.argv[1])
from tools.file_tools_paths import (  # noqa: E402
    _resolve_entry_for_task,
    _resolve_path_for_task,
)

chemins = json.loads(sys.argv[2])
print(
    json.dumps(
        {
            c: [
                str(_resolve_path_for_task(c, "w3b")),
                str(_resolve_entry_for_task(c, "w3b")),
            ]
            for c in chemins
        },
        ensure_ascii=False,
    )
)
