# Les portes

Une porte est une condition vérifiable, avec quelqu'un ou quelque chose qui la ferme. L'étape suivante ne s'ouvre pas tant qu'elle n'est pas passée.

## P0 · Aiguillage

- Étape : 1.
- Ce qui doit être vrai : Niveau, terrain, propriétaire, playbook éventuel et réversibilité sont écrits dans la carte racine.
- Qui la ferme : l'orchestrateur.
- Mécanisme : Un crochet pre_tool_call refuse une carte racine sans fiche de classement (controle-etape, étape 1).
- Barreau : crochet.
- Le test qui la fait buter : `test_porte_bute[P0]`.

## P1 · Mission comprise

- Étape : 2.
- Ce qui doit être vrai : L'exécutant a redit l'intention, les critères et le hors périmètre ; l'écart est corrigé avant d'agir.
- Qui la ferme : l'orchestrateur ; le Monarque, en campagne.
- Mécanisme : La suite a pour parent la carte de cadrage ; un crochet refuse sa clôture sans ordre de mission complet (controle-etape, étape 2).
- Barreau : crochet.
- Le test qui la fait buter : `test_porte_bute[P1]`.
- Tenue par : crochet (`pre_tool_call` du plugin `empire`).
- Le test du crochet : `tests/portes/test_j2_tableau_portes.py::test_porte_bute_par_le_crochet[P1]`.

## P2 · Besoins arbitrés

- Étape : 5.
- Ce qui doit être vrai : Le contrôle de complétude de la carte du brouillard passe ; chaque manque a un sort : obtenu, demandé à quelqu'un de nommé, ou risque accepté.
- Qui la ferme : l'orchestrateur ; le Monarque, si cela engage de l'argent ou ouvre un accès sensible.
- Mécanisme : controle-carte et controle-etape (étape 5) doivent passer ; la carte reste en needs_input tant que la liste n'est pas tranchée.
- Barreau : crochet.
- Le test qui la fait buter : `test_porte_bute[P2]`.
- Tenue par : crochet (`pre_tool_call` du plugin `empire`).
- Le test du crochet : `tests/portes/test_j2_tableau_portes.py::test_porte_bute_par_le_crochet[P2]`.

## P3 · Option retenue

- Étape : 6.
- Ce qui doit être vrai : Au moins deux options comparées et éprouvées ; le choix et sa raison au registre des décisions.
- Qui la ferme : l'orchestrateur ; le Monarque, en campagne et pour tout ce qui est sans retour.
- Mécanisme : La carte de plan a pour parent la carte d'options ; un crochet refuse une fiche de décision incomplète (controle-etape, étape 6).
- Barreau : crochet.
- Le test qui la fait buter : `test_porte_bute[P3]`.
- Tenue par : crochet (`pre_tool_call` du plugin `empire`).
- Le test du crochet : `tests/portes/test_j2_tableau_portes.py::test_porte_bute_par_le_crochet[P3]`.

## P4 · Plan vérifié

- Étape : 7.
- Ce qui doit être vrai : Règle des 100 % ; contrats d'interface écrits ; chaque carte a un propriétaire, des critères, sa commande de vérification ; tolérances fixées ; aucune mention « à préciser ».
- Qui la ferme : le Contrôleur.
- Mécanisme : kanban_request_review(reviewer=controleur), trois tours au plus, puis escalade ; controle-etape (étape 7) et controle-carte doivent passer.
- Barreau : second_avis.
- Le test qui la fait buter : `test_porte_bute[P4]`.
- Tenue par : crochet (`pre_tool_call` du plugin `empire`) ; second avis du Contrôleur.
- Le test du crochet : `tests/portes/test_j2_tableau_portes.py::test_porte_bute_par_le_crochet[P4]`.

## P5 · Prêt

- Étape : 8.
- Ce qui doit être vrai : Ressources en place, accès testés, tests écrits et vus rouges, répétition faite.
- Qui la ferme : le général pilote ; l'orchestrateur, qui vérifie la liste.
- Mécanisme : Les cartes d'exécution ont pour parent la carte de préparation ; un crochet refuse une liste de lancement incomplète (controle-etape, étape 8).
- Barreau : crochet.
- Le test qui la fait buter : `test_porte_bute[P5]`.
- Tenue par : crochet (`pre_tool_call` du plugin `empire`).
- Le test du crochet : `tests/portes/test_j2_tableau_portes.py::test_porte_bute_par_le_crochet[P5]`.

## P6 · Preuve

- Étape : 9.
- Ce qui doit être vrai : La preuve est jointe : commande vue rouge puis verte, sortie, source, capture ; sur la carte d'assemblage, la preuve d'ensemble.
- Qui la ferme : un script.
- Mécanisme : Un crochet refuse la clôture sans artefact (controle-etape, étape 9) ; pre_verify et le goal mode en appui.
- Barreau : crochet.
- Le test qui la fait buter : `test_porte_bute[P6]`.
- Tenue par : crochet (`pre_tool_call` du plugin `empire`).
- Le test du crochet : `tests/portes/test_j2_tableau_portes.py::test_porte_bute_par_le_crochet[P6]`.

## P7 · Revue

- Étape : 10.
- Ce qui doit être vrai : Conforme au contrat, preuves rejouées, cas limites, et la bonne question a reçu sa réponse.
- Qui la ferme : le Contrôleur, sur une autre famille de modèles.
- Mécanisme : Seul le Contrôleur clôt une carte en revue ; un crochet refuse la clôture sans verdict (controle-etape, étape 10).
- Barreau : second_avis.
- Le test qui la fait buter : `test_porte_bute[P7]`.
- Tenue par : crochet (`pre_tool_call` du plugin `empire`) ; second avis du Contrôleur.
- Le test du crochet : `tests/portes/test_j2_tableau_portes.py::test_porte_bute_par_le_crochet[P7]`.

## P8 · Acceptation

- Étape : 11.
- Ce qui doit être vrai : Le Monarque a accepté le livrable ; celui qui l'entretient est désigné.
- Qui la ferme : le Monarque.
- Mécanisme : La carte de livraison reste en needs_input jusqu'à son accord ; un crochet refuse un procès-verbal sans son accord (controle-etape, étape 11).
- Barreau : monarque.
- Le test qui la fait buter : `test_porte_bute[P8]`.
- Tenue par : crochet (`pre_tool_call` du plugin `empire`).
- Le test du crochet : `tests/portes/test_j2_tableau_portes.py::test_porte_bute_par_le_crochet[P8]`.

## P9 · Clôture

- Étape : 12.
- Ce qui doit être vrai : Accès révoqués, cartes closes, dossier archivé, débrief fait, leçons gravées, problèmes ouverts transférés.
- Qui la ferme : l'orchestrateur.
- Mécanisme : La racine ne se ferme qu'après la carte de clôture ; un crochet refuse un débrief incomplet (controle-etape, étape 12).
- Barreau : crochet.
- Le test qui la fait buter : `test_porte_bute[P9]`.
- Tenue par : crochet (`pre_tool_call` du plugin `empire`).
- Le test du crochet : `tests/portes/test_j2_tableau_portes.py::test_porte_bute_par_le_crochet[P9]`.

## Forcer un passage

Du plus faible au plus fort : consigne, juge, crochet, second_avis, monarque.
Chaque porte de P1 à P9 tient au moins au barreau `crochet`.
Hermes n'a aucun réglage qui interdit de clore une carte sans revue : il faut le crochet.
Le juge du goal mode reste en appui et n'est compté pour aucune porte : il laisse passer la clôture quand il est injoignable.
