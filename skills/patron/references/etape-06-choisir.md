# Étape 6 · Choisir

Mouvement : Décider.
Porte : P3 Option retenue, fermée par l'orchestrateur ; le Monarque, en campagne et pour tout ce qui est sans retour.

## Entrée

La carte, les manques arbitrés.

## Ce qu'elle doit trancher

1. Le palier, le décideur, l'échéance ; une version réversible de la décision a-t-elle été cherchée ?
2. Quelles options, issues du protocole de couverture ? Deux réelles au moins, trois dès D1.
3. Quels risques pour chacune ? Pré-mortem, cas limites, variables poussées à bout.
4. Quel choix, pourquoi, et qu'est-ce qui ferait changer d'avis ?

## Sortie : la fiche de décision et sa ligne au registre

Fichier conseillé : `decision.md`. Gabarit : `templates/etape-06-choisir.yaml`.

| Champ | Type | Valeurs permises | Obligatoire | Aide |
| --- | --- | --- | --- | --- |
| `etape` | entier | de 1 à 12 | oui | le numéro de l'étape |
| `niveau` | choix | eclair \| quete \| operation \| campagne | oui | le niveau fixé au classement |
| `sources` | sources |   | oui | les pièces sur lesquelles la sortie s'appuie, au moins une ; un chemin (avec un / ou une extension, relatif au dossier de la sortie) doit exister ; une URL garde son schéma |
| `palier` | choix | D0 \| D1 \| D2 \| D3 | oui |   |
| `decideur` | texte |   | oui |   |
| `echeance` | date AAAA-MM-JJ |   | oui |   |
| `options` | liste |   | oui |   |
| `options[].nom` | texte |   | oui |   |
| `options[].description` | texte |   | oui |   |
| `options[].risques` | liste |   | oui |   |
| `options[].archetype` | texte |   | non | l'archétype dont l'option vient, une valeur de decision.archetypes |
| `options[].generateur` | texte |   | non | le nom du générateur qui l'a produite ; exigé dès qu'un palier exige un minimum de générateurs |
| `options[].passe` | entier | au moins 1 | non | le rang, à partir de 1, de la passe de son générateur qui l'a produite ; exigé avec generateur |
| `choix` | texte |   | oui | le nom de l'option retenue |
| `raison` | texte |   | oui |   |
| `conditions_bascule` | liste |   | oui | ce qui ferait changer d'avis |
| `registre` | texte |   | oui | la ligne au registre des décisions, ou son chemin |
| `generateurs` | liste |   | oui | qui a produit les options, et de quelle famille de modèles |
| `generateurs[].nom` | texte |   | oui |   |
| `generateurs[].famille` | texte |   | oui | la famille de modèles du générateur |
| `generateurs[].sortie` | texte |   | non | le chemin de sa sortie brute, relatif au dossier de la fiche ou absolu ; exigé dès qu'un palier exige un minimum de générateurs |
| `generateurs[].empreinte` | texte |   | non | le SHA-256 hexadécimal de ce fichier ; exigé avec sortie |
| `passes` | liste |   | non | les passes de génération, dans l'ordre ; exigées dès qu'un palier exige un minimum de générateurs |
| `passes[].origine` | texte |   | non | le stimulus de la passe |
| `passes[].apport` | entier | au moins 0 | non | le nombre d'options apportées, égal au nombre d'options attribuées à cette passe |
| `passes[].generateur` | texte |   | non | le nom du générateur qui l'a jouée |
| `passes[].sortie` | texte |   | non | le chemin de la sortie brute de la passe, relatif au dossier de la fiche ou absolu |
| `passes[].empreinte` | texte |   | non | le SHA-256 hexadécimal de ce fichier |
| `finalistes` | liste |   | non | les options retenues pour la table des conséquences |
| `finalistes[].nom` | texte |   | non |   |
| `finalistes[].generateur` | texte |   | non | le nom du générateur qui l'a produite ; exigé dès qu'un palier exige un minimum de générateurs |
| `archetypes_ecartes` | liste |   | oui, vide permis | chaque archétype qui ne donne aucune option, avec sa raison |
| `archetypes_ecartes[].archetype` | texte |   | oui |   |
| `archetypes_ecartes[].raison` | texte |   | oui |   |
| `ponderation` | objet |   | non | la méthode de pondération des critères, jamais une importance de 1 à 10 |
| `ponderation.methode` | choix | echanges_equivalents \| poids_amplitude | oui |   |
| `premortem` | objet |   | non | exigé quand l'outil premortem l'est |
| `premortem.soldats` | liste |   | oui | une réponse par soldat, chacun sans voir les autres |
| `version_reversible` | objet |   | oui | la version réversible de la décision, cherchée avant de choisir |
| `version_reversible.cherchee` | texte |   | oui | la version réversible cherchée, ou pourquoi il n'y en a pas |
| `version_reversible.retenue` | true ou false |   | oui | vrai si la version réversible est celle qu'on retient |
| `version_reversible.palier_initial` | choix | D0 \| D1 \| D2 \| D3 | non | le palier avant la descente, exigé si retenue est vrai |
| `arret` | objet |   | oui | la règle qui dit quand cesser de chercher, et ce qui montre qu'elle est atteinte |
| `arret.regle` | choix | valeur_information \| cout_au_dela \| saturation \| temps_ecoule | oui |   |
| `arret.constat` | texte |   | oui | ce qui montre que la règle d'arrêt est atteinte |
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

- Si `version_reversible.retenue` = true : `version_reversible.palier_initial` exigé.
- Quand `version_reversible.retenue` est vrai, `palier` est un cran sous `version_reversible.palier_initial` (D0 reste D0).
- `choix` désigne un élément de `options[].nom`.
- Au moins N `options` dès un palier : D1 : 3, D2 : 5 (réglage `decision.options_min`).
- Au moins N `generateurs` dès un palier (réglage `decision.options_min`, clé `generateurs`) ; un palier sans minimum n'exige rien.
- Dès qu'un palier exige un minimum de générateurs (réglage `decision.options_min`, clé `generateurs`), la fiche se relie aux sorties de ses générateurs : chaque `generateurs[]` porte `sortie` (relatif au dossier de la fiche, ou absolu) et `empreinte` (le SHA-256 du fichier) ; chaque `options[]` et `finalistes[]` porte `generateur` ; chaque `passes[]` porte `generateur`, `sortie` et `empreinte` ; chaque `options[]` porte `passe`, le rang d'une passe de son générateur. Sont refusés : un fichier absent ou d'une autre empreinte ; un générateur sans option attribuée ; une option ou un finaliste dont le nom n'est pas dans la sortie de son générateur (sans égard à la casse ni aux blancs répétés) ; une option dont le nom n'est pas dans la sortie de sa passe ; un `apport` qui diffère du nombre d'options attribuées à sa passe. Un palier sans minimum n'exige rien de neuf.
- Au moins N valeurs distinctes de `generateurs[].famille` dès un palier (réglage `modeles.generateurs_familles`) ; un palier sans minimum n'exige rien.
- `options[].archetype` prend une valeur de `decision.archetypes`. Quand l'outil `archetypes` est exigé, chacune de ces valeurs est un `options[].archetype`, ou un élément de `archetypes_ecartes` avec sa `raison`.
- `ponderation.methode` ne vaut jamais importance_1_10 : aucune importance de 1 à 10 (EX-122).
- Quand l'outil `premortem` est exigé, `premortem.soldats` compte au moins N éléments (réglage `patron.premortem_soldats`).

## Test de sortie

Deux options réelles au moins, trois dès D1, cinq dès D2 ; le choix est l'une d'elles ; sa raison et sa ligne au registre sont écrites. Les générateurs et leurs familles au minimum du palier ; à ce palier, chaque option, finaliste et passe relié à la sortie de son générateur, qui en porte au moins une ; chaque archétype porté par une option ou écarté avec sa raison ; jamais d'importance de 1 à 10.

## À lire à la demande

- `references/decision-pieges-et-mythes.md` : à l'étape 6, avant la porte P3 : les pièges de chaque outil, les cotes de preuve, les mythes.

## Outils de l'étape

Chaque outil obligatoire au contexte se déclare sous `outils:` avec sa trace.

| Outil | Nom | Obligatoire dès | Où |
| --- | --- | --- | --- |
| `regle_descente` | La règle de descente : la version réversible d'abord | toute_decision | VII |
| `vue_de_dehors` | La vue de dehors : taux de base, cas comparables | D1 | VII |
| `couverture` | Le protocole de couverture, jusqu'à saturation | D1 | VII |
| `ideal_d_abord` | L'idéal d'abord | D2 | VII |
| `archetypes` | Les archétypes d'options : statu quo, attendre, essai, A et B, se couvrir, abandonner, déléguer, l'inverse | D1 | VII |
| `table_consequences` | La table des conséquences, échelles fixées avant de noter | D1 | VII |
| `echanges_equivalents` | Les échanges équivalents | D2 | VII |
| `test_ruine` | Le test de ruine : le pire cas | toujours | VII |
| `scenarios_moindre_regret` | Les scénarios et le moindre regret, sans probabilités crédibles | D2 | VII |
| `premortem` | Le pré-mortem | operation ou D2 | V ; VII |
| `dissidence` | Le mémoire de dissidence, d'une autre famille de modèles | D2 | VII |
| `audit_douze_biais` | L'audit des douze biais | D2 | VII |
| `fiche_decision` | La fiche de décision, écrite avant le résultat | D1 | VII |
| `cellule_reflexion` | La cellule de réflexion et ses quatre questions | mode_3 | VIII |
| `boucle_decouverte` | La boucle de découverte, l'archive, l'échelle d'essais, les portes de budget | variante_recherche | VI |
| `distance_temoins` | La distance, les témoins, la défocalisation, le tri des émotions | decision_personnelle | VII |
| `chaleur_sure` | La règle de chaleur et le test SURE | decision_personnelle | VII |

