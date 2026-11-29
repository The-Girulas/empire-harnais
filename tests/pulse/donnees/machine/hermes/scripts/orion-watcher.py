# extrait enregistré par tests/pulse/enregistrer.py : appels et citations seulement
# ruff: noqa
appel = ['hermes', 'kanban', 'create', titre, '--body', str(j.get('body') or ('Demande née dans Orion à ' + str(j.get('ts')))), '--idempotency-key', 'orion-' + str(j.get('mission_id') or j.get('ts', '').replace(':', '')), '--json']
