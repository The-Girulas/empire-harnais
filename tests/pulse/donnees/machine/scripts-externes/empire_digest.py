# extrait enregistré par tests/pulse/enregistrer.py : appels et citations seulement
# ruff: noqa
cite = '(texte) hermes -p <profil> chat'
appel = [UV, "run", "--project", str(HERMES_DIR), "hermes", "-p", profile, "chat", "--in", str(Path.home()), "-c", "Bot Chat", "--create-if-missing", "-Q", "--query-file", q]
