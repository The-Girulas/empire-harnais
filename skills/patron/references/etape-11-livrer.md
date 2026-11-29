# Étape 11 · Livrer

Mouvement : Conclure.
Porte : P8 Acceptation, fermée par le Monarque.

## Entrée

Un verdict favorable.

## Ce qu'elle doit trancher

1. La remise est-elle faite, et acceptée contre le registre de recette ?
2. La mise en service est-elle faite ? Qui entretient ensuite ?
3. Chaque problème encore ouvert est-il transféré à un responsable nommé ?

## Sortie : le procès-verbal de livraison

Fichier conseillé : `livraison.md`. Gabarit : `templates/etape-11-livrer.yaml`.

| Champ | Type | Valeurs permises | Obligatoire | Aide |
| --- | --- | --- | --- | --- |
| `etape` | entier | de 1 à 12 | oui | le numéro de l'étape |
| `niveau` | choix | eclair \| quete \| operation \| campagne | oui | le niveau fixé au classement |
| `sources` | sources |   | oui | les pièces sur lesquelles la sortie s'appuie, au moins une ; un chemin (avec un / ou une extension, relatif au dossier de la sortie) doit exister ; une URL garde son schéma |
| `remise` | texte |   | oui |   |
| `acceptation` | objet |   | oui |   |
| `acceptation.par` | texte |   | oui | le Monarque |
| `acceptation.date` | date AAAA-MM-JJ |   | oui |   |
| `acceptation.contre` | texte |   | oui | le registre de recette ou les critères de réussite |
| `mise_en_service` | texte |   | oui |   |
| `responsable_entretien` | texte |   | oui |   |
| `problemes_transferes` | liste |   | oui, vide permis |   |
| `problemes_transferes[].probleme` | texte |   | oui |   |
| `problemes_transferes[].responsable` | texte |   | oui |   |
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

- `acceptation.par` est le nom du réglage `monarque`.

## Test de sortie

L'accord écrit du Monarque ; un responsable de l'entretien nommé ; chaque problème ouvert transféré à un responsable nommé.

## Outils de l'étape

Chaque outil obligatoire au contexte se déclare sous `outils:` avec sa trace.

| Outil | Nom | Obligatoire dès | Où |
| --- | --- | --- | --- |
| `registre_recette` | Le registre de recette : chaque exigence part « en échec » | long_cours ou operation | XVIII |
| `script_recette_c4` | Le script de recette guidé, C4 | long_cours | XVIII |

