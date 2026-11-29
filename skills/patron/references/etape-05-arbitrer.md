# Étape 5 · Arbitrer

Mouvement : Décider.
Porte : P2 Besoins arbitrés, fermée par l'orchestrateur ; le Monarque, si cela engage de l'argent ou ouvre un accès sensible.

## Entrée

Les manques, les questions ouvertes.

## Ce qu'elle doit trancher

1. Pour chaque manque, un sort et un seul : obtenu ; demandé à quelqu'un de nommé, avec une date ; risque accepté, et par qui.
2. Une information vaut d'être obtenue seulement si elle peut changer le choix et coûte moins que l'erreur évitée.
3. Cela engage-t-il de l'argent ou ouvre-t-il un accès sensible ? Alors le Monarque tranche.

## Sortie : le registre des manques

Fichier conseillé : `manques.md`. Gabarit : `templates/etape-05-arbitrer.yaml`.

| Champ | Type | Valeurs permises | Obligatoire | Aide |
| --- | --- | --- | --- | --- |
| `etape` | entier | de 1 à 12 | oui | le numéro de l'étape |
| `niveau` | choix | eclair \| quete \| operation \| campagne | oui | le niveau fixé au classement |
| `sources` | sources |   | oui | les pièces sur lesquelles la sortie s'appuie, au moins une ; un chemin (avec un / ou une extension, relatif au dossier de la sortie) doit exister ; une URL garde son schéma |
| `manques` | liste |   | oui, vide permis |   |
| `manques[].manque` | texte |   | oui |   |
| `manques[].sort` | choix | obtenu \| demande \| risque_accepte | oui |   |
| `manques[].preuve` | texte |   | non |   |
| `manques[].a_qui` | texte |   | non |   |
| `manques[].date` | date AAAA-MM-JJ |   | non |   |
| `manques[].accepte_par` | texte |   | non |   |
| `manques[].engage_argent` | true ou false |   | non |   |
| `manques[].acces_sensible` | true ou false |   | non |   |
| `manques[].accord_monarque` | texte |   | non |   |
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
| `carte_brouillard` | chemin de la carte du brouillard |   | oui | controle-carte doit passer à la porte P2 |

## Conditions et règles

- Si `manques[].sort` = obtenu : `manques[].preuve` exigé.
- Si `manques[].sort` = demande : `manques[].a_qui`, `manques[].date` exigés.
- Si `manques[].sort` = risque_accepte : `manques[].accepte_par` exigé.
- Si `manques[].engage_argent` = true : `manques[].accord_monarque` exigé.
- Si `manques[].acces_sensible` = true : `manques[].accord_monarque` exigé.

## Test de sortie

Aucun manque sans sort ; l'accord du Monarque quand cela coûte ; controle-carte passe.

## Outils de l'étape

Chaque outil obligatoire au contexte se déclare sous `outils:` avec sa trace.

| Outil | Nom | Obligatoire dès | Où |
| --- | --- | --- | --- |
| `valeur_information` | La valeur de l'information : une réponse pourrait-elle changer le choix ? | eclair | VII |
| `registre_manques` | Le registre des manques : un sort par manque | quete | III |

