# Étape 9 · Exécuter

Mouvement : Conduire.
Porte : P6 Preuve, fermée par un script.

## Entrée

Les cartes prêtes.

## Ce qu'elle doit trancher

1. À chaque reprise, la prise de poste : lire la carte, le carnet de marche et les registres, puis agir.
2. Une seule chose à la fois, en incréments courts vérifiés un par un.
3. Tout changement de périmètre s'écrit et repasse par l'orchestrateur.
4. « Impossible, voici pourquoi » vaut mieux qu'une règle tordue en silence.
5. L'assemblage : l'ensemble marche-t-il contre les contrats d'interface, sans faille aux jointures ?

## Sortie : les livrables et leurs preuves

Fichier conseillé : `preuves.md`. Gabarit : `templates/etape-09-executer.yaml`.

| Champ | Type | Valeurs permises | Obligatoire | Aide |
| --- | --- | --- | --- | --- |
| `etape` | entier | de 1 à 12 | oui | le numéro de l'étape |
| `niveau` | choix | eclair \| quete \| operation \| campagne | oui | le niveau fixé au classement |
| `sources` | sources |   | oui | les pièces sur lesquelles la sortie s'appuie, au moins une ; un chemin (avec un / ou une extension, relatif au dossier de la sortie) doit exister ; une URL garde son schéma |
| `livrables` | liste |   | oui |   |
| `livrables[].nom` | texte |   | oui |   |
| `livrables[].chemin` | chemin |   | oui | un chemin absolu doit exister |
| `preuves` | liste |   | oui |   |
| `preuves[].nature` | choix | commande \| sortie \| source \| capture | oui |   |
| `preuves[].reference` | texte |   | oui |   |
| `preuves[].vue_rouge` | texte |   | non |   |
| `preuves[].vue_verte` | texte |   | non |   |
| `estimation_courante` | texte |   | oui |   |
| `estimation` | objet |   | non | exigée à l'étape 9 aux niveaux de patron.fin.niveaux : l'estimation courante lisible par machine ; estimation_courante reste le texte que lisent les briefings |
| `estimation.conclusions` | liste |   | oui | en tête : ce qu'on conclut |
| `estimation.recommandations` | liste |   | oui | en tête : ce qu'on recommande |
| `estimation.faits` | liste |   | oui, vide permis | un fait porte sa preuve, sinon il reste une hypothèse |
| `estimation.faits[].enonce` | texte |   | oui |   |
| `estimation.faits[].preuve` | texte |   | oui |   |
| `estimation.hypotheses` | liste |   | oui, vide permis |   |
| `estimation.hypotheses[].enonce` | texte |   | oui |   |
| `estimation.hypotheses[].proprietaire` | texte |   | oui |   |
| `estimation.hypotheses[].expire_le` | date AAAA-MM-JJ |   | oui |   |
| `estimation.hypotheses[].origine` | texte |   | oui |   |
| `estimation.etat_reference` | objet |   | oui |   |
| `estimation.etat_reference.reference` | texte |   | oui | ce contre quoi on se compare |
| `estimation.etat_reference.ecart` | choix | en_avance \| conforme \| en_retard \| hors_tolerance | oui |   |
| `estimation.etat_reference.detail` | texte |   | oui |   |
| `estimation.risques` | liste |   | oui, vide permis |   |
| `estimation.mise_a_jour` | objet |   | oui |   |
| `estimation.mise_a_jour.le` | date AAAA-MM-JJ |   | oui |   |
| `estimation.mise_a_jour.motif` | choix | heure_fixe \| porte \| surprise \| seuil | oui |   |
| `passation` | objet |   | non | exigé aux étapes de patron.fin.etapes, quand le niveau est dans patron.fin.niveaux : de quoi reprendre la carte sans la relire |
| `passation.etat` | choix | termine \| budget \| bloque | oui | termine ; budget, le budget est atteint ; bloque. L'impossible prend la forme impossible: {raison, preuve} |
| `passation.resume` | texte |   | oui | ce qui a changé |
| `passation.fichiers_changes` | liste |   | oui, vide permis | les fichiers changés |
| `passation.verification` | texte |   | oui | comment c'est vérifié |
| `passation.dependances` | liste |   | oui, vide permis |   |
| `passation.notes_reprise` | texte |   | oui | comment reprendre |
| `passation.risque_residuel` | texte |   | oui | quel risque reste ouvert |
| `passation.raison_blocage` | texte |   | non | exigée si etat = bloque |
| `passation.budget_atteint` | texte |   | non | exigé si etat = budget |
| `changements_perimetre` | liste |   | oui, vide permis |   |
| `carte_assemblage` | true ou false |   | non |   |
| `assemblage` | objet |   | non |   |
| `assemblage.scenario` | texte |   | oui | le scénario de bout en bout joué |
| `assemblage.tests_integration` | texte |   | oui |   |
| `assemblage.relecture_croisee` | texte |   | oui |   |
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

- Si `carte_assemblage` = true : `assemblage` exigé.
- Si `preuves[].nature` = commande : `preuves[].vue_rouge`, `preuves[].vue_verte` exigés.
- Si `passation.etat` = bloque : `passation.raison_blocage` exigé.
- Si `passation.etat` = budget : `passation.budget_atteint` exigé.
- `passation` est exigé quand le niveau est dans `patron.fin.niveaux` et l'étape 9 dans `patron.fin.etapes`.
- `estimation` est exigé quand le niveau est dans `patron.fin.niveaux`.
- Une hypothèse dont `expire_le` précède `mise_a_jour.le` est refusée.

## Test de sortie

Les livrables et leurs preuves jointes ; toute commande vue rouge puis verte ; sur la carte d'assemblage, la preuve d'ensemble ; au niveau réglé, la passation et l'estimation lisible par machine, chaque fait avec sa preuve.

## À retenir

- Un brief de soldat suit `templates/brief-soldat.yaml` : le format de sortie est un schéma JSON d'objet, que Hermes vérifie ; chaque soldat d'un travail en parallèle a son brouillon isolé et son angle propre.
- L'état de fin se dit dans `passation.etat` : `termine`, `budget` ou `bloque`. Dire `termine` sans action exécutée est refusé ; l'impossible prend la forme `impossible: {raison, preuve}`.

## À lire à la demande

- `references/decision-pieges-et-mythes.md` : à l'écriture d'un brief de soldat : le débiaisage des consignes et les mythes à ne pas encoder.
- `templates/brief-soldat.yaml` : pour confier un travail à un soldat : le gabarit du brief (objectif, format de sortie, outils, limites, angle, brouillon).

## Outils de l'étape

Chaque outil obligatoire au contexte se déclare sous `outils:` avec sa trace.

| Outil | Nom | Obligatoire dès | Où |
| --- | --- | --- | --- |
| `prise_de_poste` | La prise de poste : lire avant d'agir | toute_reprise | XVII |
| `tests_avant` | Les tests écrits avant, vus échouer | quete | V |
| `gel_critere` | Le gel du critère et la réponse « impossible, voici pourquoi » | operation | XVII |
| `carnet_de_marche` | Le carnet de marche | au_dela_eclair | XVII |
| `diagnostic_ecriture` | Le diagnostic à chaque écriture | par_domaine | XVII |
| `ecriture_ancree` | L'écriture ancrée : toute modification cite sa version | livrables_versionnes | XVII |
| `enlisement_budgets_releve` | Le détecteur d'enlisement, les budgets, la relève | operation | XVII |
| `socle_vert` | Le socle vert, revérifié à chaque jalon et avant toute clôture | operation | XVIII |
| `assemblage` | La carte d'assemblage | operation | II |
| `registre_dette` | Le registre de dette | long_cours | XVIII |
| `documents_crise` | La main courante, le tableau de situation, le journal des décisions, le suivi des actions | mode_2 | VIII |
| `cycle_huit_temps` | Le cycle de période en huit temps | mode_3 | VIII |
| `dix_secondes` | Dix secondes pour dix minutes ; les gestes protégeants réversibles | tout_incident | VIII |
| `boucle_decouverte` | La boucle de découverte, l'archive, l'échelle d'essais, les portes de budget | variante_recherche | VI |

