# Étape 1 · Classer

Mouvement : Comprendre.
Porte : P0 Aiguillage, fermée par l'orchestrateur.

## Entrée

Une demande.

## Ce qu'elle doit trancher

1. Un dommage est-il en cours ou imminent ? Si oui, contenir d'abord, classer ensuite.
2. Un playbook couvre-t-il ce cas ?
3. Quel terrain : clair, compliqué, complexe ou chaotique ?
4. Qu'est-ce qui ne se rattrape pas ? Chaque acte sans retour devient une porte du Monarque.
5. Quelle ampleur : Éclair, Quête, Opération ou Campagne ; et pour un choix, quel palier, de D0 à D3 ?
6. Qui possède le résultat ? Un seul nom.
7. Quelles tolérances (délai, appétit, périmètre, qualité) et quelle intensité de contrôle, de 0 à 3 ?
8. Quelle échéance ?

## Sortie : la fiche de classement

Fichier conseillé : `classement.md`. Gabarit : `templates/etape-01-classer.yaml`.

| Champ | Type | Valeurs permises | Obligatoire | Aide |
| --- | --- | --- | --- | --- |
| `etape` | entier | de 1 à 12 | oui | le numéro de l'étape |
| `niveau` | choix | eclair \| quete \| operation \| campagne | oui | le niveau fixé au classement |
| `sources` | sources |   | oui | les pièces sur lesquelles la sortie s'appuie, au moins une ; un chemin (avec un / ou une extension, relatif au dossier de la sortie) doit exister ; une URL garde son schéma |
| `titre` | texte |   | oui |   |
| `urgence` | true ou false |   | oui | vrai si un dommage est en cours ou imminent |
| `playbook` | texte |   | oui | son nom, ou « aucun » |
| `terrain` | choix | clair \| complique \| complexe \| chaotique | oui |   |
| `proprietaire` | texte |   | oui | un seul nom |
| `contributeurs` | liste |   | oui, vide permis |   |
| `irreversibles` | liste |   | oui, vide permis | chaque acte sans retour |
| `tolerances` | objet |   | oui |   |
| `tolerances.delai` | texte |   | oui |   |
| `tolerances.appetit` | texte |   | oui |   |
| `tolerances.perimetre` | texte |   | oui |   |
| `tolerances.qualite` | texte |   | oui |   |
| `intensite_controle` | entier | de 0 à 3 | oui |   |
| `echeance` | date AAAA-MM-JJ |   | oui |   |
| `confiance` | nombre | de 0 à 1 | oui |   |
| `tranche_par` | texte |   | non | qui a tranché si la confiance est sous le seuil, ou s'il n'y a pas encore de seuil mesuré |
| `forme` | choix | parallele \| sequentielle | oui | la forme du travail : des soldats en parallèle sur des brouillons isolés, ou l'un après l'autre |
| `moteur` | choix | playbook \| expert \| essais \| stabiliser | oui | ce qui conduit le travail selon le terrain |
| `portes` | liste |   | oui | les portes du chemin, chacune que le niveau exige au moins |
| `portes[]` | choix | P0 \| P1 \| P2 \| P3 \| P4 \| P5 \| P6 \| P7 \| P8 \| P9 | oui |   |
| `roles_decision` | objet |   | oui | qui recommande, qui consent, qui décide, dès le classement |
| `roles_decision.recommande` | texte |   | oui | qui recommande |
| `roles_decision.consent` | liste |   | oui, vide permis | qui doit consentir, vide s'il n'y a personne |
| `roles_decision.decide` | texte |   | oui | qui décide |
| `confinement` | objet |   | non | exigé quand l'urgence est vraie : la mesure qui contient le dommage et l'alerte levée |
| `confinement.mesure` | texte |   | oui | la mesure de confinement prise |
| `confinement.alerte` | choix | N1 \| N2 | oui |   |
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

- Si `urgence` = true : `confinement` exigé.
- Sous le seuil `patron.classement.seuil_confiance`, `tranche_par` est exigé, et toujours tant que ce seuil vaut null (non mesuré).
- `portes` contient chaque porte que le niveau de la fiche exige.

## Test de sortie

Tous les champs remplis, la confiance notée ; sous le seuil de confiance, ou tant qu'aucun seuil n'est mesuré, l'orchestrateur a tranché (champ tranche_par) ; la forme, le moteur, les portes du niveau et les rôles de décision écrits ; en urgence, le confinement et son alerte.

## À lire à la demande

- `references/decision-cadre-et-options.md` : à l'étape 1 de toute carte qui ouvre un projet : le réflexe en dix questions et les modificateurs du palier.

## Outils de l'étape

Chaque outil obligatoire au contexte se déclare sous `outils:` avec sa trace.

| Outil | Nom | Obligatoire dès | Où |
| --- | --- | --- | --- |
| `classement` | La procédure de classement en huit questions | eclair | III |
| `cynefin` | Cynefin : le terrain choisit le moteur | eclair | III |
| `paliers_decision` | Les paliers D0 à D3 : enjeu et réversibilité | toute_decision | VII |
| `regle_descente` | La règle de descente : la version réversible d'abord | toute_decision | VII |
| `modes_crise` | Les modes 0 à 4 ; déclarer tôt | tout_incident | VIII |
| `chaleur_sure` | La règle de chaleur et le test SURE | decision_personnelle | VII |

