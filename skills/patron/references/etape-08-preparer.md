# Étape 8 · Préparer

Mouvement : Organiser.
Porte : P5 Prêt, fermée par le général pilote ; l'orchestrateur, qui vérifie la liste.

## Entrée

Le plan vérifié.

## Ce qu'elle doit trancher

1. Les ressources sont-elles en place et les accès testés ?
2. Les tests sont-ils écrits d'avance et vus échouer ?
3. La répétition sur un brouillon est-elle faite ? Le point de restauration est-il prévu ?
4. Chaque action est-elle rangée dans sa classe (lire, réversible, irréversible, externe), avec qui l'approuve ?

## Sortie : la liste de lancement

Fichier conseillé : `lancement.md`. Gabarit : `templates/etape-08-preparer.yaml`.

| Champ | Type | Valeurs permises | Obligatoire | Aide |
| --- | --- | --- | --- | --- |
| `etape` | entier | de 1 à 12 | oui | le numéro de l'étape |
| `niveau` | choix | eclair \| quete \| operation \| campagne | oui | le niveau fixé au classement |
| `sources` | sources |   | oui | les pièces sur lesquelles la sortie s'appuie, au moins une ; un chemin (avec un / ou une extension, relatif au dossier de la sortie) doit exister ; une URL garde son schéma |
| `lignes` | liste |   | oui |   |
| `lignes[].nature` | choix | ressources \| acces \| tests \| repetition \| restauration \| hypotheses \| autre | oui |   |
| `lignes[].controle` | texte |   | oui |   |
| `lignes[].statut` | choix | coche | oui |   |
| `lignes[].preuve` | texte |   | oui |   |
| `point_restauration` | texte |   | oui |   |
| `decision` | choix | go | oui |   |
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

- `lignes[].nature` couvre : ressources, acces, tests, repetition.

## Test de sortie

Chaque ligne cochée avec sa preuve ; ressources, accès, tests et répétition couverts ; décision go.

## À lire à la demande

- `references/decision-pieges-et-mythes.md` : à l'étape 8, après une revue adverse qui n'a pas convaincu : être en désaccord et s'engager.

## Outils de l'étape

Chaque outil obligatoire au contexte se déclare sous `outils:` avec sa trace.

| Outil | Nom | Obligatoire dès | Où |
| --- | --- | --- | --- |
| `go_no_go` | La liste de lancement et la répétition à blanc | operation | V |
| `tests_avant` | Les tests écrits avant, vus échouer | quete | V |
| `gel_critere` | Le gel du critère et la réponse « impossible, voici pourquoi » | operation | XVII |
| `classes_action` | Les classes d'action : lire, réversible, irréversible, externe | operation | XVII |
| `liste_urgence` | La liste d'urgence préparée à froid | par_panne_connue | VIII |
| `boucle_decouverte` | La boucle de découverte, l'archive, l'échelle d'essais, les portes de budget | variante_recherche | VI |

