# empire cartes : lire les cartes closes, former les corps des cartes, relier une fiche de décision (J2, B1, M3 ; J3, C9)

> **In English.** `empire cartes` reads what Hermes wrote on a closed card and builds the bodies of the cards to create. Its `p3` action judges gate P3 of a decision record, and its `squelette` and `relier` actions link a decision record to its generators. It starts nothing: no subprocess, no network, no model call. The detailed note below is in French; its codes, such as package or requirement numbers, refer to the private project that built the harness. Read in English: [Modules](reference/modules.md) and the [documentation index](index.md).

Le module `src/empire_harnais/cartes/` sert le bloc de B1. Il lit ce que Hermes a écrit sur une carte close, et forme le corps des cartes que le bloc crée par `hermes kanban create --body-file`. Il ne lance rien : ni sous-processus, ni réseau, ni import de `hermes_cli`, ni appel de modèle. Le bloc tire lui-même ses entrées : une copie de la base (`cp -a`), ou la sortie de `hermes kanban show <id> --json` dans un fichier.

Sert R30, R66, R68, R69 et R70 (`[source privée]` de la campagne). L'action `p3` (M9) juge en plus la porte P3 d'une fiche de décision. Les actions `squelette` et `relier` (J3, C9 ; R03, R67) portent le lien d'une fiche de décision à ses générateurs : il se tire des fichiers par un script, avant la proposante, et se repose sur sa fiche par un script, après elle (`src/empire_harnais/decision/squelette.py`).

## Les règles communes

- Chaque action prend `--config <empire.yaml>`. Sans lui, l'ordre de `config.charger` : `$EMPIRE_CONFIG`, `./empire.yaml`, `~/.config/empire/empire.yaml`.
- Les codes : 0 accepté, 1 refusé, 2 erreur d'usage (une option manque, un fichier est absent ou illisible, des réglages refusés). `p3` a ses propres codes, dits à sa section.
- Au code 0, la sortie standard est un seul document JSON. Un refus (code 1) écrit `{"refus": …}` sur la sortie standard ; une erreur (code 2), `{"erreur": …}` sur la sortie d'erreur.
- Toute sortie et toute erreur passent le masque de `secrets.motifs`. Un message nomme un champ, une option ou un chemin, jamais une valeur lue dans une carte.
- Un fichier écrit va à un chemin neuf, en 0600. S'il existe avec les mêmes octets, rien n'est récrit ; avec d'autres octets, il est refusé (code 1) et reste tel quel. Aucun fichier n'est écrit sous `chemins.hermes`.

## La règle de la copie

`verdicts-banc` et `historique-revues` lisent une base kanban par `--db`. Ce doit être une copie :

- un chemin sous `chemins.hermes` est refusé, code 2, rien d'écrit. Il se juge sur le volume réel (`chemins.sous`) : un lien symbolique qui y mène est refusé aussi ;
- la copie s'ouvre par une URI `file:…?mode=ro`. Son SHA-256 reste le même ;
- rien n'est écrit dans le dossier de la copie : une `--sortie` qui y mène est refusée, code 2.

Une base de Hermes tourne en WAL (`hermes_cli/kanban_db_connect.py:208-243`, Hermes v0.22.5). Mesuré le 12/11 avec le Python du harnais (3.14.8, SQLite 3.54.0), sur une base d'essai en WAL : même en `mode=ro`, SQLite crée le fichier `-shm` s'il manque et le récrit s'il est périmé ; une `.db` copiée sans son `-wal` se lit vide. Une copie `cp -a` d'une base vivante a souvent un `-shm` périmé. La commande n'ouvre donc jamais la copie sur place : elle recopie la base et son `-wal` (ou son `-journal`) dans un dossier temporaire privé, sans le `-shm`, que SQLite rebâtit du `-wal`, l'ouvre là en `mode=ro`, puis efface ce dossier. Le bloc copie la base avec son fichier `-wal` ; le `-shm` n'est pas lu.

## L'ordre de recherche d'un verdict

La grille du Contrôleur dit « Rends ce verdict en fin de carte » sans nommer le champ (`profils/controleur/skills/empire/grille-controleur/SKILL.md`). `kanban_complete` prend `summary`, `result` et `metadata` : `result` va dans `tasks.result`, `summary` et `metadata` vont sur l'exécution qui ferme la carte, dans `task_runs` (`outcome = 'completed'`). Les trois sont donc lus, dans cet ordre (arbitrage AB7) :

1. `metadata` de la dernière exécution `completed` de la carte (ordre `started_at`, puis `id`) ;
2. `tasks.result` (dans un fichier `show` : `task.result`) ;
3. `summary` de cette exécution (dans un fichier `show` : `latest_summary`).

Le premier objet JSON qui porte la clé cherchée l'emporte : `statut` pour un verdict, `jugements` pour le départage.

## Les neuf actions

### verdicts-banc

`empire cartes verdicts-banc --db <copie> --version <dossier de doctrine> --sortie <fichier>`

- Lit les cartes dont `idempotency_key` vaut `<cas>:<empreinte>` (la clé de `empire banc plan`). L'empreinte de la version est `banc.cas.empreinte_dossier(<version>)`.
- Une carte close (`status = 'done'`) de la version donne son verdict ; sa valeur vient de `controle.verdict.lot_du_verdict` : `passe` donne `accepte`, `ecarts` donne `refuse`.
- Comptes : `lues` (les cartes à clé du banc), `verdicts`, `sans_verdict` (`humain_requis`, ou aucun verdict trouvé), `illisibles` (un verdict que la grille refuse, une sévérité hors de `revue.severites` par exemple), `autres_versions` (une autre empreinte), `ouvertes` (une carte non close de la version). Un cas laissé hors du fichier compte échoué au rejeu.
- Deux cartes closes du même cas et de la même version : code 1, rien d'écrit.
- Le fichier de sortie : un objet JSON, un cas vers `accepte` ou `refuse`, clés triées. C'est l'entrée de `empire banc rejouer --verdicts`.
- La sortie standard : les six comptes, `sortie` (le chemin tel que donné) et `sha256`. Jamais un identifiant de cas, jamais un texte de carte.

### aveugle-corps

`empire cartes aveugle-corps --demande <fichier> --version <fichier> --version <fichier> [--source <fichier>]… --graine <n> --corps <fichier> --correspondance <fichier>`

- Deux `--version` exactement, sinon code 2, rien d'écrit.
- Le paquet est celui de `controle.aveugle.presenter`, chaque livrable étant le texte exact de son fichier.
- Le corps est le JSON (indentation 2, UTF-8, saut de ligne final) d'un objet aux clés exactes `demande`, `sources`, `versions` (`A`, `B`), `criteres` (la liste `controle.selection_aveugle`, dans l'ordre) et `reponse`, une consigne fixe : rendre par `kanban_complete`, dans `metadata`, la table `jugements`, `A`, `B` ou `égal` pour chaque critère.
- Le corps ne porte aucun chemin ni nom de fichier. La correspondance `{"A": chemin, "B": chemin, "graine": n}` va à son propre fichier.
- Le corps est consigné tel quel : ses octets sont ceux que recevra `--body-file`. La sortie standard donne `corps`, `sha256` (celui du corps) et `correspondance`.
- Une même graine donne les mêmes octets.
- Une valeur à forme de secret dans la demande, une source ou une version : code 1, le champ nommé, rien d'écrit.

### aveugle-departage

`empire cartes aveugle-departage --show <fichier> --correspondance <fichier>`

- La carte doit être `done`, sinon code 1.
- Les jugements suivent l'ordre de recherche ci-dessus ; `controle.aveugle.departager` rend `A`, `B` ou `égal` dans l'ordre fixe de `controle.selection_aveugle`.
- La sortie standard porte `gagnant`, `version` (le chemin de la correspondance, `null` pour `égal`), `ordre` et `jugements`.
- Aucun jugement, un critère sans jugement ou une valeur hors de `A`, `B`, `égal` : code 1, le critère nommé, la valeur masquée si elle a la forme d'un secret.

### plaidoyer-corps

`empire cartes plaidoyer-corps --fiche <fichier YAML ou JSON> --corps <fichier>`

- La demande est celle de `personnel.jugements.demande_plaidoyer` : la situation, les options, le penchant du Monarque et ses raisons.
- Le corps porte exactement `consigne` (un texte fixe : plaider contre le penchant du Monarque) et `champs` (`situation`, `options`, `penchant`, `raisons`). Aucun champ d'Amadeus (`avis`, `analyse`) n'y entre.
- La sortie standard donne `assignee` (`profils.controleur`), `corps` et `sha256`.
- Penchant non écrit, ou un signe de l'écran relevé : aucune demande, code 1, la raison nommée, rien d'écrit. Un secret dans un champ : code 1, le champ nommé, rien d'écrit.

### continuation

`empire cartes continuation --fiche <fichier> --p3 <fichier JSON {empreinte, heure}> --show <fichier>`

- La signature est le dernier commentaire de la carte dont le corps se lit comme un objet JSON qui porte `choix` et `criteres` (une liste de `{critere, verdict}`). Un commentaire en texte simple, ou un objet sans ces deux clés, n'en est pas une.
- Le signataire est l'auteur du commentaire (`author`, que pose `hermes kanban comment --author`). La date est son `created_at`, rendu en ISO 8601 UTC, suffixe `Z`. Une clé `signataire` ou `date` écrite dans le corps ne compte pas.
- `decision.suivi.juger_continuation(fiche, p3, signature)` rend le verdict.
- La sortie standard porte `verdict`, `motifs`, `signataire` et `date`, aux codes 0 (acceptée) et 1 (refusée). Aucune signature : code 2.

### historique-revues

`empire cartes historique-revues --db <copie> --sortie <fichier> [--revue <revue-id>]`

- Lit les cartes closes de `profils.controleur` qui sont des cartes de revue d'A3-4 : clé `revue-<id>`, et pour corps le paquet de revue consigné, dont `revue.id` est cette clé et `carte.id` la carte jugée. Une carte ouverte, ou d'un autre profil, est exclue.
- Le général est l'assigné de la carte jugée, lu dans la même copie : le paquet ne le nomme pas.
- Le verdict suit l'ordre de recherche ci-dessus et doit passer `controle.verdict.lot_du_verdict`.
- Le fichier rendu est l'objet que lit `echantillonner.py --verdict` (`controle.routine.compter_verdict`) : `revue`, `carte`, `general`, `statut`, `constats`. Un fichier par revue : avec plusieurs revues closes, `--revue <revue-id>` en choisit une ; sans lui, code 1, les clés nommées.
- La sortie standard : les comptes (`lues`, `non_conformes`, `sans_general`, `sans_verdict`, `illisibles`, `retenues`), `revue`, `sortie` et `sha256`.

### p3

`empire cartes p3 --fiche <fichier> [--config <empire.yaml>] [--maintenant <date ISO>]` (M9)

- `--fiche` est exigée : la fiche de décision, lue en JSON pour un suffixe `.json`, en YAML (`yaml.safe_load`) sinon. Elle doit être une table. Elle n'est jamais écrite, et rien n'est écrit dans son dossier.
- `--config` : les réglages, comme pour les autres actions (sinon l'ordre de `config.charger`, `$EMPIRE_CONFIG` d'abord).
- `--maintenant` : l'heure du jugement, en ISO 8601 à fuseau, par exemple `2026-11-12T10:00:00Z`. Sans elle, l'heure courante en UTC.
- La commande appelle `decision.juger_p3(fiche, reglages, horloge=..., base=...)`, l'horloge fixée à cette heure, `base` le dossier de la fiche : les sorties de générateurs et de passes qu'elle cite relativement en partent (HQ-7, `docs/decision.md`). Aux codes 0, 1 et 3, la sortie standard est un seul document JSON, le retour entier de `juger_p3` : `verdict`, `manquants`, `motifs`, et en plus `empreinte` (le SHA-256 de la fiche) et `heure` quand la porte est ouverte.
- La sortie et l'erreur passent le masque de `secrets.motifs` : un palier à forme de secret donne « fermée », la valeur masquée.

Les codes de `p3` :

- code 0 : « ouverte » ;
- code 1 : « fermée » ;
- code 3 : « non jugée sous D2 » (paliers D0 et D1) ;
- code 2 : erreur d'usage (sans `--fiche`, un `--maintenant` qui n'est pas une date à fuseau) ou fiche illisible (absente, YAML ou JSON illisible, pas une table), nommée par `--fiche` et son chemin, sur la sortie d'erreur.

### squelette

`empire cartes squelette --generateur NOM SORTIE RAPPORT [--generateur NOM SORTIE RAPPORT]… --sortie <fichier> [--config <empire.yaml>]` (J3, C9)

- `--generateur` se donne une fois par générateur, au moins une fois. `SORTIE` est sa sortie brute, la sortie standard d'un appel `hermes -z` ; `RAPPORT`, son rapport `--usage-file`, dont trois champs comptent : `model`, `completed` et `failed` (`hermes_cli/oneshot.py:31-35` et `:215-235`, Hermes v0.22.5).
- La forme d'une sortie : un texte UTF-8 qui porte exactement un bloc ouvert par une ligne `` ```yaml `` et fermé par la première ligne `` ``` `` qui suit, blancs de fin permis. Le bloc est une table dont `passes` est une liste non vide. Chaque passe porte `origine`, un texte non vide, et `options`, une liste, vide permise. Chaque option porte `nom`, un texte non vide, et peut porter `description`, `risques`, `archetype` et `consequences`. Toute autre clé est ignorée.
- Le squelette est un YAML (un JSON pour une `--sortie` en `.json`) aux trois clés exactes :
  - `generateurs` : un élément par `--generateur`, dans l'ordre de la commande : `nom` ; `modele`, le `model` du rapport ; `famille`, la part de `model` avant sa première barre oblique ; `sortie`, le chemin absolu de la sortie brute, liens résolus ; `empreinte`, le SHA-256 hexadécimal de ses octets ;
  - `passes` : générateur par générateur, puis dans l'ordre de son bloc. Chacune porte `origine`, `apport` (le nombre d'options qui lui sont attribuées), `generateur`, et la `sortie` et l'`empreinte` de son générateur ;
  - `options` : dans le même ordre, chaque option dont le nom est neuf pour son générateur, comparé sans égard à la casse ni aux blancs répétés. Elle porte `nom`, sans blancs de bord ; `generateur` ; `passe`, le rang de sa passe chez son générateur, à partir de 1 ; et chacune de `description`, `risques`, `archetype` et `consequences` que le bloc lui donne, recopiée. Une option répétée n'entre pas.
- La sortie standard : `squelette` (le chemin écrit), `sha256` (celui du fichier écrit) et `generateurs`, une liste de `{nom, famille, options}`, `options` étant le nombre d'options attribuées à ce générateur.
- Code 1, rien d'écrit, chaque générateur fautif nommé : une sortie qui n'est pas un texte UTF-8, sans bloc `yaml`, avec plus d'un, ou dont le bloc n'est jamais fermé ; un bloc illisible, ou sans liste `passes` non vide ; une passe sans `origine` ou dont `options` n'est pas une liste ; une option sans `nom` ; un générateur sans aucune option attribuée (un refus ne compte pas comme générateur) ; le nom d'une option neuve absent du texte brut, au sens de `decision.generateurs.figure` ; un rapport dont `model` n'a pas la forme `<famille>/<nom>`, les deux parts non vides, dont `failed` vaut `true` ou dont `completed` ne vaut pas `true` ; deux générateurs dont les sorties ont la même empreinte.
- Code 2 : aucun `--generateur`, un `NOM` vide ou donné deux fois, une sortie ou un rapport introuvable ou illisible, un rapport qui n'est pas une table JSON.

### relier

`empire cartes relier --fiche <fichier> --squelette <fichier> --sortie <fichier> [--config <empire.yaml>]` (J3, C9)

- `--fiche` est la fiche écrite par la proposante, lue en JSON pour un suffixe `.json`, en YAML sinon ; `--squelette`, le squelette de `empire cartes squelette`. Ni l'une ni l'autre n'est jamais écrite : une `--sortie` qui nomme l'une d'elles est refusée, code 2.
- La fiche reliée est la fiche lue dont `generateurs`, `passes` et `options` sont remplacées par celles du squelette, telles quelles ; toute autre clé est gardée telle quelle. Chaque finaliste qui porte un `nom` prend pour `generateur` celui de l'option du squelette de même nom, sans égard à la casse ni aux blancs répétés. Si ce nom vient de plusieurs générateurs, le `generateur` du finaliste est gardé s'il est l'un d'eux.
- La fiche reliée s'écrit en JSON pour une `--sortie` en `.json` (indentation 2, UTF-8, saut de ligne final), en YAML sinon, dans l'ordre des clés lues.
- La sortie standard : `fiche` (le chemin écrit), `sha256`, `remplaces` (celles des trois clés que la fiche portait avec une autre valeur, dans l'ordre `generateurs`, `passes`, `options`) et `corriges` (les noms des finalistes dont le `generateur` manquait ou différait).
- Code 1, rien d'écrit : un finaliste dont le nom n'est celui d'aucune option du squelette ; un finaliste dont le nom vient de plusieurs générateurs sans qu'il nomme l'un d'eux. Code 2 : un squelette sans liste non vide à l'une des trois clés ; une fiche ou un squelette absent, illisible, ou qui n'est pas une table.
- L'ordre d'un bloc : les appels `hermes -z` des générateurs, `squelette`, la fiche de la proposante, `relier`, puis `controle-etape` et `p3` sur la fiche reliée. P3 juge la saturation sur les deux dernières entrées de `passes` (`decision/p3.py`) : ici, les deux dernières passes du dernier générateur.

## Les limites

- Le texte de la signature vit dans `task_comments`, pas dans `task_events` : l'événement `commented` ne garde que l'auteur et la longueur (`hermes_cli/kanban_db.py:1670-1685`, Hermes v0.22.5). `continuation` lit donc les commentaires du fichier `show`, jamais les événements.
- Le champ que le Contrôleur emploie vraiment (`metadata`, `result` ou `summary`) se voit aux premières cartes de B1. L'ordre de recherche couvre les trois.
- `hermes kanban show --json` ne donne pas `idempotency_key` : `verdicts-banc` et `historique-revues` lisent donc une copie de la base, pas un fichier `show`.
