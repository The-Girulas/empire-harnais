# extrait enregistré par tests/pulse/enregistrer.py : appels et citations seulement
# ruff: noqa
appel = [UV, "run", "hermes", "-p", "poste", "chat", "--in", str(Path.home()), "-c", f"Sentinelle Mails {date_tag}", "--create-if-missing", "-Q", "--query-file", str(QUERY_TMP)]
cite = '(texte) hermes -p juriste chat'
