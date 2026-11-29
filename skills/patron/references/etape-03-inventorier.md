# Étape 3 · Inventorier

Mouvement : Comprendre.
Porte : aucune ; ce qui manque va à l'étape suivante qui arbitre.

## Entrée

L'ordre de mission.

## Ce qu'elle doit trancher

1. Qu'a-t-on déjà : savoir, documents, accès, outils, agents, temps, argent ; et dans quel état ?
2. Chaque besoin de l'ordre a-t-il une ressource en face ? Sinon, une ligne « manque ».
3. Pour une reprise, la prise de poste d'abord : lire le journal et les registres, vérifier l'état.

## Sortie : l'état des ressources

Fichier conseillé : `ressources.md`. Gabarit : `templates/etape-03-inventorier.yaml`.

| Champ | Type | Valeurs permises | Obligatoire | Aide |
| --- | --- | --- | --- | --- |
| `etape` | entier | de 1 à 12 | oui | le numéro de l'étape |
| `niveau` | choix | eclair \| quete \| operation \| campagne | oui | le niveau fixé au classement |
| `sources` | sources |   | oui | les pièces sur lesquelles la sortie s'appuie, au moins une ; un chemin (avec un / ou une extension, relatif au dossier de la sortie) doit exister ; une URL garde son schéma |
| `ressources` | liste |   | oui, vide permis |   |
| `ressources[].nom` | texte |   | oui |   |
| `ressources[].categorie` | choix | savoir \| documents \| acces \| outils \| agents \| temps \| argent | oui |   |
| `ressources[].etat` | texte |   | oui |   |
| `besoins` | liste |   | oui |   |
| `besoins[].besoin` | texte |   | oui |   |
| `besoins[].couverture` | texte |   | oui | le nom d'une ressource, ou « manque » |
| `palier` | choix | D0 \| D1 \| D2 \| D3 \| aucun | non | le palier, s'il s'agit d'un choix |
| `regimes` | liste |   | non, vide permis | les régimes en jeu |
| `regimes[]` | choix | routine \| decision \| recherche \| crise \| long_cours \| vie | oui |   |
| `declencheurs` | liste |   | non, vide permis | les déclencheurs actifs |
| `declencheurs[]` | choix | reprise \| ecart \| jalon \| revue \| changement_doctrine \| panne_connue \| livrable_versionne | oui |   |
| `mode_crise` | entier | de 0 à 4 | non | le mode de crise déclaré |
| `intensite_controle` | entier | de 0 à 3 | non | l'intensité de contrôle fixée au classement |
| `tour` | entier | au moins 1 | non | le tour de la boucle de retour à cette porte, 1 au premier passage ; exigé quand le niveau exige la porte de l'étape |
| `carte` | texte |   | non | l'identifiant de la carte qui porte l'étape |
| `outils` | outil: trace |   | non | chaque outil obligatoire au contexte, avec sa trace |

## Conditions et règles

- `besoins[].couverture` désigne un élément de `ressources[].nom`, ou : manque.

## Test de sortie

Chaque besoin de l'ordre a une ressource en face, ou une ligne « manque ».

## À lire à la demande

- `references/decision-cadre-et-options.md` : quand une décision repose sur quelques sources clés : la qualité de l'information.

## Outils de l'étape

Chaque outil obligatoire au contexte se déclare sous `outils:` avec sa trace.

| Outil | Nom | Obligatoire dès | Où |
| --- | --- | --- | --- |
| `etat_ressources` | L'état des ressources | quete | III |
| `prise_de_poste` | La prise de poste : lire avant d'agir | toute_reprise | XVII |

