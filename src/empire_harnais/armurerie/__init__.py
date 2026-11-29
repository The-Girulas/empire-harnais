"""L'Armurerie (J3, paquet C3 ; R43 et R44) : le catalogue de tout ce dont l'Empire dispose.

Quatre actions, sous `empire armurerie` (docs/armurerie.md) :
- `recenser` écrit le catalogue des armes de chaque profil de Hermes, et l'onglet du tableau de
  bord de Hermes quand `extensions.armurerie.onglet` le demande ;
- `ecarts` compare un catalogue à l'inventaire de J0 ;
- `controle-ajouts` juge le registre des ajouts ;
- `audit` juge que chaque ajout entre deux catalogues est tracé au registre.

Lecture seule sous `chemins.hermes` ; aucune écriture hors de `--sortie` ; ni sous-processus, ni
réseau, ni SQLite, ni import de `hermes_cli`.
"""
