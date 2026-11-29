# Étape 10 · Vérifier

Mouvement : Conduire.
Porte : P7 Revue, fermée par le Contrôleur, sur une autre famille de modèles.

## Entrée

Le livrable assemblé.

## Ce qu'elle doit trancher

1. Est-ce conforme au contrat ? Les preuves sont-elles rejouées, et non crues ?
2. Les cas limites et adverses ont-ils été essayés ?
3. A-t-on répondu à la bonne question ? Le gabarit ou l'outil fourni a-t-il réellement servi ?

## Sortie : le verdict

Fichier conseillé : `verdict.md`. Gabarit : `templates/etape-10-verifier.yaml`.

| Champ | Type | Valeurs permises | Obligatoire | Aide |
| --- | --- | --- | --- | --- |
| `etape` | entier | de 1 à 12 | oui | le numéro de l'étape |
| `niveau` | choix | eclair \| quete \| operation \| campagne | oui | le niveau fixé au classement |
| `sources` | sources |   | oui | les pièces sur lesquelles la sortie s'appuie, au moins une ; un chemin (avec un / ou une extension, relatif au dossier de la sortie) doit exister ; une URL garde son schéma |
| `auteur` | texte |   | oui |   |
| `verificateur` | texte |   | oui | un autre que l'auteur |
| `verdict` | choix | accepte \| refuse \| bloque | oui | bloque : la vérification ne peut pas tourner |
| `raison_blocage` | texte |   | non | exigée si verdict = bloque : pourquoi la vérification ne peut pas tourner |
| `intensite_controle` | entier | de 0 à 3 | oui |   |
| `intensite_appliquee` | entier | de 0 à 3 | oui |   |
| `preuves_rejouees` | liste |   | oui |   |
| `rejeux` | liste |   | non | ce que le Contrôleur a rejoué, en lecture seule : la commande, son entier de retour et sa sortie ; la porte P7 les juge pour un verdict accepte ou refuse, et un rejeu sans commande, ou sans entier de retour, ne tient pas lieu de preuve |
| `rejeux[].commande` | texte |   | non |   |
| `rejeux[].sortie` | texte |   | non |   |
| `cas_limites` | liste |   | oui |   |
| `bonne_question` | texte |   | oui | la question posée, et pourquoi la réponse y répond |
| `constats` | liste |   | oui, vide permis |   |
| `constats[].constat` | texte |   | oui |   |
| `constats[].gravite` | choix | bloquant \| majeur \| mineur | oui |   |
| `constats[].preuve` | texte |   | oui |   |
| `palier` | choix | D0 \| D1 \| D2 \| D3 \| aucun | non | le palier, s'il s'agit d'un choix |
| `regimes` | liste |   | non, vide permis | les régimes en jeu |
| `regimes[]` | choix | routine \| decision \| recherche \| crise \| long_cours \| vie | oui |   |
| `declencheurs` | liste |   | non, vide permis | les déclencheurs actifs |
| `declencheurs[]` | choix | reprise \| ecart \| jalon \| revue \| changement_doctrine \| panne_connue \| livrable_versionne | oui |   |
| `mode_crise` | entier | de 0 à 4 | non | le mode de crise déclaré |
| `tour` | entier | au moins 1 | non | le tour de la boucle de retour à cette porte, 1 au premier passage ; exigé quand le niveau exige la porte de l'étape |
| `carte` | texte |   | non | l'identifiant de la carte qui porte l'étape |
| `outils` | outil: trace |   | non | chaque outil obligatoire au contexte, avec sa trace |

## Conditions et règles

- Si `verdict` = bloque : `raison_blocage` exigé.
- `auteur` et `verificateur` diffèrent.
- `verificateur` diffère du nom du réglage `profils.orchestrateur`, quand il est posé.
- `intensite_appliquee` au moins égal à `intensite_controle`.
- Si `verdict` = accepte : aucun `constats[].gravite` = bloquant.

## Test de sortie

Un verdict rendu par un autre que l'auteur, à l'intensité fixée au classement au moins ; preuves rejouées, cas limites, bonne question vérifiée ; aucun constat bloquant dans un verdict accepté.

## Outils de l'étape

Chaque outil obligatoire au contexte se déclare sous `outils:` avec sa trace.

| Outil | Nom | Obligatoire dès | Où |
| --- | --- | --- | --- |
| `intensites_zone_dangereuse` | Les intensités 0 à 3 et la zone dangereuse | eclair | XIII |
| `couches_epreuve` | Les cinq couches d'épreuve | selon_intensite | XIII |
| `grille_constats` | La grille de constats | toute_revue | XVII |
| `contre_expertise` | La contre-expertise par une instance neuve | au_besoin | XIII |
| `revue_intention_froid` | La revue d'intention à froid | chaque_jalon | XVIII |
| `boucle_decouverte` | La boucle de découverte, l'archive, l'échelle d'essais, les portes de budget | variante_recherche | VI |

