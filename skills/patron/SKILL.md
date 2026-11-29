---
name: patron
description: "Le patron : 12 étapes, 10 portes, contrats et gabarits."
version: "1.0.0"
metadata:
  hermes:
    tags: [methode, patron, portes, controle]
    category: empire
---

# Le patron

Un seul patron pour tout travail : 12 étapes en 5 mouvements, 10 portes, 5 activités qui courent tout du long. Une étape change de contenu selon le domaine, jamais de nature. La fiche d'arme d'un général l'adapte sans le modifier.

Ce skill est généré depuis `contrats.yaml` (version 1.0.0) par `empire patron generer-skill`. Il est identique sur tous les profils. On ne le retouche pas à la main : on change `contrats.yaml`, puis on régénère.

## Quand l'utiliser

- Avant de jouer une carte qui porte une étape du patron.
- Pour savoir quelle sortie rendre, quel gabarit remplir, quelle porte suit et qui la ferme.
- Pour savoir combien du patron jouer, selon le niveau.

## Le patron en un tableau

| Mouvement | Étape | Sortie | Porte | Qui la ferme |
| --- | --- | --- | --- | --- |
| Comprendre | 1 · Classer | la fiche de classement | P0 Aiguillage | l'orchestrateur |
| Comprendre | 2 · Cadrer | l'ordre de mission | P1 Mission comprise | l'orchestrateur ; le Monarque, en campagne |
| Comprendre | 3 · Inventorier | l'état des ressources | aucune |   |
| Comprendre | 4 · Reconnaître | la carte du brouillard et les fiches sourcées | aucune |   |
| Décider | 5 · Arbitrer | le registre des manques | P2 Besoins arbitrés | l'orchestrateur ; le Monarque, si cela engage de l'argent ou ouvre un accès sensible |
| Décider | 6 · Choisir | la fiche de décision et sa ligne au registre | P3 Option retenue | l'orchestrateur ; le Monarque, en campagne et pour tout ce qui est sans retour |
| Organiser | 7 · Planifier | le plan et ses cartes en brouillon | P4 Plan vérifié | le Contrôleur |
| Organiser | 8 · Préparer | la liste de lancement | P5 Prêt | le général pilote ; l'orchestrateur, qui vérifie la liste |
| Conduire | 9 · Exécuter | les livrables et leurs preuves | P6 Preuve | un script |
| Conduire | 10 · Vérifier | le verdict | P7 Revue | le Contrôleur, sur une autre famille de modèles |
| Conclure | 11 · Livrer | le procès-verbal de livraison | P8 Acceptation | le Monarque |
| Conclure | 12 · Clore | le débrief et les leçons gravées | P9 Clôture | l'orchestrateur |

On descend Comprendre et Décider, on remonte Organiser, Conduire et Conclure ; la porte P9 ramène au classement de la quête suivante.

## Procédure

1. Lire la carte. Son étape et son niveau sont en tête du corps :

   ```yaml
   ---
   patron:
     etape: 4
     niveau: operation
   ---
   ```

2. Ouvrir la référence de l'étape, par exemple `references/etape-04-reconnaitre.md`.
3. Copier le gabarit `templates/etape-NN-nom.yaml` en frontmatter d'un fichier Markdown ; remplir chaque champ.
4. Joindre les sources : au moins une ; un chemin (avec un `/` ou une extension, relatif au dossier de la sortie) doit exister ; une URL garde son schéma (`https://`).
5. Déclarer sous `outils:` chaque outil obligatoire au contexte, avec sa trace (`references/outils.md`).
6. Lancer `empire patron controle-etape <fichier>` ; corriger chaque manque nommé, puis relancer.
7. Clore avec `kanban_complete` ou `kanban_request_review`, sous une seule forme : `artifacts: [<chemin de la sortie>]` et `metadata: {patron: {etape: N, sortie: <chemin>}}`, au même chemin. Hermes efface l'espace de travail jetable à la clôture et n'en garde que ce que nomme `artifacts`, copié à plat sous son seul nom : la porte refuse une sortie laissée là sans y figurer. Les fichiers que la sortie cite sous cet espace (sources, chemins, carte du brouillard, sorties des générateurs et des passes) se joignent aussi dans `artifacts`, chacun sous un nom distinct.

## Les niveaux

| Niveau | Étapes jouées | En une ligne | Portes | Moyens |
| --- | --- | --- | --- | --- |
| Éclair | 9, 10, 12 | 12 | P6 | un général, sans carte racine |
| Quête | 1, 2, 4, 9, 10, 11, 12 | 3, 5 | P1, P6, P7, P8 | un général et le Contrôleur |
| Opération | toutes | aucune | toutes | un ou deux généraux, des soldats |
| Campagne | toutes | aucune | toutes | plusieurs généraux, une carte racine, un dossier complet |

Une étape jouée en une ligne rend `etape`, `niveau`, `sources` et `une_ligne:` au lieu des champs de l'étape. Détail : `references/niveaux.md`.

## Les portes

| Porte | Étape | Ce qui doit être vrai | Qui la ferme | Barreau |
| --- | --- | --- | --- | --- |
| P0 Aiguillage | 1 | Niveau, terrain, propriétaire, playbook éventuel et réversibilité sont écrits dans la carte racine. | l'orchestrateur | crochet |
| P1 Mission comprise | 2 | L'exécutant a redit l'intention, les critères et le hors périmètre ; l'écart est corrigé avant d'agir. | l'orchestrateur ; le Monarque, en campagne | crochet |
| P2 Besoins arbitrés | 5 | Le contrôle de complétude de la carte du brouillard passe ; chaque manque a un sort : obtenu, demandé à quelqu'un de nommé, ou risque accepté. | l'orchestrateur ; le Monarque, si cela engage de l'argent ou ouvre un accès sensible | crochet |
| P3 Option retenue | 6 | Au moins deux options comparées et éprouvées ; le choix et sa raison au registre des décisions. | l'orchestrateur ; le Monarque, en campagne et pour tout ce qui est sans retour | crochet |
| P4 Plan vérifié | 7 | Règle des 100 % ; contrats d'interface écrits ; chaque carte a un propriétaire, des critères, sa commande de vérification ; tolérances fixées ; aucune mention « à préciser ». | le Contrôleur | second_avis |
| P5 Prêt | 8 | Ressources en place, accès testés, tests écrits et vus rouges, répétition faite. | le général pilote ; l'orchestrateur, qui vérifie la liste | crochet |
| P6 Preuve | 9 | La preuve est jointe : commande vue rouge puis verte, sortie, source, capture ; sur la carte d'assemblage, la preuve d'ensemble. | un script | crochet |
| P7 Revue | 10 | Conforme au contrat, preuves rejouées, cas limites, et la bonne question a reçu sa réponse. | le Contrôleur, sur une autre famille de modèles | second_avis |
| P8 Acceptation | 11 | Le Monarque a accepté le livrable ; celui qui l'entretient est désigné. | le Monarque | monarque |
| P9 Clôture | 12 | Accès révoqués, cartes closes, dossier archivé, débrief fait, leçons gravées, problèmes ouverts transférés. | l'orchestrateur | crochet |

L'échelle de forçage, du plus faible au plus fort : consigne, juge, crochet, second_avis, monarque. Chaque porte de P1 à P9 tient au moins au barreau `crochet`. Une porte tenue seulement par une consigne n'est pas une porte. Mécanismes : `references/portes.md`.

## Les références lues à la demande

- `references/decision-cadre-et-options.md` : cadrer et voir large, aux étapes 1 à 4.
- `references/decision-pieges-et-mythes.md` : les pièges des outils et les mythes, aux étapes 6, 8, 9 et 12.
- `templates/brief-soldat.yaml` : le gabarit du brief d'un soldat.

## Les cinq activités continues

- **Suivre.** Chaque exécutant tient son estimation courante ; l'orchestrateur la lit à heure fixe sans la redemander.
- **Tenir les registres.** Questions, manques, risques, décisions, changements, problèmes, leçons ; un seul rédacteur par registre.
- **Gérer les changements.** Toute demande qui touche le périmètre est notée, puis tranchée. Rien ne change en passant.
- **Escalader par exception.** Chacun travaille dans ses tolérances et ne remonte que ce qui va en sortir, par les alertes N1 à N5.
- **Remonter à la source.** Chaque écart ouvre une fiche de problème, close seulement à la cause traitée.

## Pièges

- Rendre une sortie sans la contrôler. `controle-etape` juge la forme ; le goal mode et le Contrôleur jugent le fond. Il faut les deux.
- Tourner en rond. Une boucle de retour s'arrête après 3 tours (3 à P4), puis remonte à l'orchestrateur. Une sortie d'étape à porte déclare son `tour`, 1 au premier passage.
- Laisser une mention « à préciser » ou « [NEEDS CLARIFICATION] » : elle bloque toute sortie.
- Laisser un nœud ouvert sans propriétaire dans la carte du brouillard : P2 et P4 refusent.
- Plier une règle en silence. « Impossible, voici pourquoi » vaut mieux : la sortie porte `etape`, `niveau`, `sources` et `impossible: {raison, preuve}`, sans les champs de l'étape ; jointe comme toute sortie, ni la porte de clôture, ni l'observateur, ni la reprise ne la pénalisent.
- Finir sans passation. Aux étapes de `patron.fin.etapes` (défaut 9, 12) et aux niveaux de `patron.fin.niveaux` (défaut quete, operation, campagne), la sortie porte `passation`, même à une étape dont le gabarit ne la montre pas ; sa forme est celle du gabarit de l'étape 12.

## Vérification

- `empire patron controle-etape <fichier>` rend 0 si la sortie est acceptée, 1 si elle est refusée (un manque par ligne), 2 sur une erreur d'usage. Le détail va au journal.
- `empire patron controle-carte <carte>` fait de même pour la carte du brouillard.
- `empire patron generer-skill <dossier> --verifier` rend 0 si ce skill est identique à sa génération.
