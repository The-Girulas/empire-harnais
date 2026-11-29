# L'irréversible : la carte née du classement et son branchement (X64, R64b)

> **In English.** Irreversible acts. A `pre_tool_call` hook refuses an irreversible action without a go. Each act without return found at step 1 of the template becomes a blocked card for the human principal, who lifts or archives it; no agent lifts it. This note covers that card and how it plugs into Hermes. The detailed note below is in French; its codes, such as package or requirement numbers, refer to the private project that built the harness. Read in English: [Guard](concepts/guard.md) and the [documentation index](index.md).

Le module `src/empire_harnais/irreversible/` tient deux choses. Le crochet `pre_tool_call`, qui refuse une action irréversible sans go : il se lit dans `crochets.py`, `table.py` et `docs/INTERFACES.md`, § 8. Et la carte née du classement : chaque acte sans retour relevé à l'étape 1 du patron devient une carte pour le Monarque. Ce document dit la seconde, et son branchement dans Hermes.

Version de Hermes : v0.22.5. Chaque fait de Hermes cite le code installé (`~/.hermes/hermes-agent`).

## Ce que fait le branchement

À la fin d'une carte qui porte l'étape 1 du patron, chaque acte du champ `irreversibles` de sa fiche de classement a sa carte : née bloquée, de type `needs_input`, sans assigné. Aucun agent ne la lève. Le Monarque la lève (oui) ou l'archive (non).

Le chemin, de Hermes à la carte :

1. Hermes clôt une carte, puis émet `kanban_task_completed`, après son écriture et hors de son verrou (`hermes_cli/kanban_db.py:153-170`, `:2742`).
2. Le plugin `empire` a enregistré un seul rappel sous ce crochet : `FinDeCarte.kanban_task_completed` (`plugins/empire/__init__.py`). Il appelle l'observateur, inchangé, puis le branchement. Hermes compte toujours trois crochets pour ce plugin.
3. Le branchement est `empire_harnais.irreversible.branchement.kanban_task_completed`. Il lit comme l'observateur, en lecture seule : la carte close et son run de clôture, dans la base du board qui porte la carte (`observateur/kanban.py`).
4. L'étape est l'en-tête `patron: {etape: N}` du corps de la carte (`patron.passation.entete_de_carte`). Une carte sans en-tête, ou d'une autre étape : rien n'est posé, rien n'est dit.
5. La fiche de classement est le fichier que nomme la clôture : `metadata.patron.sortie`, sinon le premier `.md` de `metadata.artifacts` (`observateur.cloture.arguments_de_cloture`, puis `patron.passation.chemin_sortie`).
6. Les actes deviennent des cartes par `classement.cartes_du_fichier`, puis `classement.poser`. La voie d'écriture est celle de Hermes : `create_task` avec `initial_status="blocked"`, puis `block_task(kind="needs_input")` (`classement.py`, en tête). La connexion vient de `hermes_cli.kanban_db_connect.connect_closing(board=<le board de la carte>)` : Hermes résout lui-même la base (`kanban_db.py:539-565`, `kanban_db_connect.py:716-801`).

Une fiche sans irréversible (`irreversibles: []`) ne pose rien, et Hermes n'est pas appelé.

## Une seule fois

La clé d'idempotence d'un acte est faite de son origine et de son texte, blancs réduits (`classement.cle`). L'origine est la carte close : `kanban:<board>/<carte>`. `classement.poser` relit toutes les cartes du board, archivées comprises, avant de créer. Un second passage sur la même carte ne crée donc rien : ni après un crochet émis deux fois, ni après le oui du Monarque, ni après son non.

## Ce que dit le journal

Le branchement ne lève jamais : rien ne remonte dans Hermes. Il écrit au journal `empire_harnais.irreversible.branchement`.

| Cas | Niveau | Ce qui est fait |
| --- | --- | --- |
| Des cartes posées, ou déjà là | INFO | le compte des cartes et des actes |
| Fiche non nommée à la clôture | WARNING, la carte nommée | aucune carte |
| Fiche introuvable, sans frontmatter, YAML invalide, `irreversibles` absent ou qui n'est pas une liste de textes | WARNING, la carte nommée | aucune carte |
| En-tête de carte invalide, carte introuvable, base absente, réglages en panne | WARNING, la carte nommée | aucune carte |
| Une carte née dont le type `needs_input` n'a pas pris | WARNING, la carte née nommée | la carte reste née bloquée, sans assigné |
| Toute autre panne | ERROR, avec la trace | ce qui était déjà posé reste |

Les lignes du branchement portent des identifiants, un chemin de fiche et un motif. Il n'y écrit pas le texte d'un acte. Le `summary` de la clôture n'est jamais lu.

## Les réglages

Aucune clé neuve. Le branchement lit les réglages et la table du crochet de l'irréversible, rangés par foyer (`irreversible/reglages.py`, `lire`) : le plugin les règle par `crochets.configurer(empire_config)`. Il lit aussi, par les fonctions de l'observateur, des clés que celui-ci lisait déjà : `chemins.hermes` (la base du board), `bases.attente_verrou_ms` (l'attente de lecture) et `flux.kanban.boards` (les autres boards, si la carte n'est pas sur le board annoncé). Un foyer jamais réglé, ou des réglages illisibles : aucune carte, et le journal le dit.

## Les limites

1. **Le plugin `empire` n'est en service sur aucun profil avant les relèves.** Relevé du 9/11 : `plugins.enabled` de la racine et des profils `chasseur`, `juriste` et `poste` ne nomme pas `empire` (`[source privée]`, lignes 12 à 40). D'ici là, aucune clôture de production ne pose de carte : le branchement ne tourne que dans les essais.
2. **Aucun rattrapage.** Le crochet ne part pas d'un worker géré en mode sûr (`hermes_cli/lifecycle.py:32-35`, `hermes_cli/plugins_dispatch.py:265-268`), ni d'un processus où le plugin n'est pas activé. `empire observateur relire` rattrape la revérification de la clôture, pas la pose des cartes du classement.
3. **Le plugin en panne.** Si le harnais ne se charge pas ou si un réglage est refusé, le seul rappel de fin de carte est `PanneObservateur`, comme avant : aucune carte ne naît du classement. Si le branchement seul ne se charge pas, `PanneClassement` le dit au journal à chaque clôture.
4. **La reprise est une autre origine.** Une carte fille ouverte par l'observateur pour reprendre une étape 1 a ses propres clés : si la mère et la fille nomment chacune une fiche lisible avec le même acte, le Monarque voit deux cartes pour cet acte.
5. **Dans un worker, Hermes garde la base épinglée.** `connect_closing(board=...)` y ouvre la base du worker (`kanban_db.py:521-536`). C'est la base de la carte qu'il clôt, sauf pour un appel direct de `complete_task` sur un autre board.
6. **Le go et l'acte.** Relier le oui du Monarque à l'acte d'un worker demande de lui confier la carte. Ce module n'assigne jamais ; l'essai isolé est en J2 (`classement.py`, en tête).

## Les tests

- Sous le bac : `tests/irreversible/test_branchement_classement.py`, 15 cas sur un faux Hermes. Ils passent par `register()` du plugin et par chaque rappel enregistré.
- Hors du bac : `tests/irreversible/test_hermes_reel.py::test_le_branchement_du_classement_dans_le_vrai_hermes`, avec `hermes_reel_branchement.py`. Le plugin est chargé par le vrai chargeur, la carte close par le vrai `complete_task`. Ce test tourne dans un bloc du Monarque, sur l'export figé du commit.
- La carte née elle-même : `tests/irreversible/test_classement.py`, `test_scenario_needs_input.py`.
