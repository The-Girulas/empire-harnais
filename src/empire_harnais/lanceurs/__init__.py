"""Les lanceurs de routine sans argument (J2, B1, M2) : `docs/lanceurs.md`.

Hermes lance un script de routine par `[interpréteur, script]`, sans argument
(cron/scheduler_script.py:400-429 de Hermes v0.22.5). Les scripts de
`profils/default/scripts/controle/echantillonner.py` et de
`profils/default/scripts/decision/suivre-signaux.py` tirent donc tout le reste de leur chemin
et de `empire.yaml` :

- `commun` : le foyer, son profil, les réglages, le dossier d'état, le board de campagne, la
  garde des cartes d'essai et l'assigné de la carte du signal ;
- `echantillonnage` : l'échantillonnage du Contrôleur (R68), sur la logique d'A3 ;
- `signaux` : le suivi des signaux des fiches de décision (R69), sur la logique d'A5.
"""
