# La relève d'un profil existant (`empire releve`)

> **In English.** Relief: the in-place upgrade of an existing profile, written as data and played by one command in six steps. Dry by default. Every write is judged by the guard, then judged again just before it happens. A git commit is the rollback point, and rollback ends with a byte-for-byte comparison. A secret only ever enters as a `${VAR}` reference. The detailed note below is in French; its codes, such as package or requirement numbers, refer to the private project that built the harness. Read in English: [Relief](concepts/relief.md) and the [documentation index](index.md).

Paquet B3, vague 2 de J1. La procédure de `[source privée]`, J1, § 2, « La relève d'un profil existant,
sur place », écrite comme données (`src/empire_harnais/releve/liste.yaml`) et jouée par une
commande. Elle sert la recette R08 : le retour arrière d'une relève fonctionne.

## En bref

```sh
empire releve preparer  <profil> --source profils/<profil>/   # contrôle, puis --executer pose le plan
empire releve appliquer <profil>                              # étapes 1 à 4 ; --executer pour agir
empire releve defaire   <profil>                              # étape 5 ; --executer pour agir
empire releve cloturer  <profil>                              # étape 6, après l'observation
empire releve liste     <profil>                              # la liste cochée de la relève
empire releve bloc      poste chasseur juriste                # plusieurs relèves préparées, un bloc (J3)
```

- **À blanc par défaut.** Sans `--executer`, rien n'est écrit, ni dans Hermes ni dans le dossier
  de la relève. La commande dit chaque opération et ce que le garde en pense.
- **Le garde d'abord.** Chaque écriture (fichier du profil, dossier créé ou retiré dans le
  profil, commande `hermes`, dossier de la relève) est jugée par le garde (A4) avant tout, puis
  rejugée juste avant d'être faite. Sans autorisation en cours de validité, la commande refuse et
  ne touche à rien. Chaque refus va au journal du garde (`garde.journal`), sans contenu : le genre
  de l'écriture et ses motifs. Chaque écriture faite dans le profil y laisse aussi son verdict.
- **Jamais une valeur secrète.** Un réglage à forme de secret n'entre que sous la forme d'une
  référence `${VAR}` ; sa valeur n'est écrite ni au titre, ni au journal, ni dans un message
  (voir « Les secrets »). Aucun lien symbolique de la source n'est suivi ni lu.
- **Codes.** 0 accepté, 1 refusé, 2 erreur d'usage. `--json` rend la même chose en JSON.
- **Témoin.** `--sans-redemarrage` écrit `hermes -p <profil> gateway restart` au journal sans le
  jouer. Il sert dans un Hermes isolé, où la passerelle est interdite (règle 11).

## Les six étapes et ce que fait la commande

| Étape | Commande | Ce que fait le harnais | Gestes du pilote |
| --- | --- | --- | --- |
| 1. Conditions | `appliquer` | vérifie l'autorisation (fiche C3), les preuves d'examen et de démonstration, l'existence du profil d'essai | |
| 2. Point de retour | `appliquer` | `hermes backup -o <relève>/sauvegarde --keep 0` ; relevé des routines ; commit git de l'état d'avant ; empreinte du profil | |
| 3. Mise à jour | `appliquer` | pose les fichiers (SOUL, skills, fiche d'arme) ; `hermes -p <p> config set` par réglage ; `hermes profile describe <p> --text` ; une commande `hermes cron` par décision de routine ; contrôle que la mémoire n'a pas bougé ; commit de l'état d'après | retraits de mémoire (accord du Monarque) ; rebranchement des scripts et tableaux de bord |
| 4. Reprise | `appliquer` | `hermes -p <p> gateway restart` (ou témoin) ; reprise des routines ajoutées marquées `reprendre` | essayer chaque routine une fois (`cron run`, la commande les liste) ; observation |
| 5. Retour arrière | `defaire` | fichiers suivis remis aux octets du commit d'avant, ajouts retirés ; routines remises comme avant ; redémarrage (ou témoin) ; comparaison octet pour octet | |
| 6. Profil d'essai | `cloturer` | après `controle.observation.apres_releve.duree` (48 h) depuis la reprise : `hermes profile delete <p>-essai -y` | |

Chaque opération est chronométrée dans `journal.jsonl` ; la sortie donne la durée de chaque étape.

## La mise à jour préparée : `profils/<nom>/releve.yaml`

```yaml
profil: poste
conditions:                         # étape 1 : les preuves, relatives à la source
  examen_entree: preuves/examen.md
  demonstration: preuves/demo.md
fichiers:                           # copiés de la source vers le profil, même chemin
  - SOUL.md
  - skills/empire/fiche-arme-poste/ # un dossier : fichier par fichier, le reste du profil reste
reglages:                           # hermes -p poste config set <clé> <valeur>
  plugins.enabled: [empire]
description: "La Poste : ..."       # hermes profile describe poste --text
routines:                           # une décision par routine existante, aucune oubliée
  - {id: 3ba4961ec142, decision: garder}
  - {id: f4bda007eef7, decision: modifier, changements: {schedule: "0 10 * * *"}}
  - {id: e448b6fa742b, decision: pause}
  - {decision: ajouter, nom: x, schedule: "every 2h", prompt: "...", deliver: local, reprendre: true}
memoire: {retraits: []}             # gestes du pilote, avec l'accord du Monarque (EX-294)
rebranchements: ["mail_watch.py vise -p poste"]
```

Ce que le manifeste refuse, avec son motif :

- un chemin absolu, `~` ou `..` ; un fichier absent de la source ; un secret, même au fond
  d'un dossier de `fichiers` (il serait posé dans le profil, hors du point de retour git) ;
- `memories/` (la mémoire est gardée), `cron/` (les routines passent par leurs décisions),
  `config.yaml` (les réglages passent par `config set`), `profile.yaml` (la description passe
  par `profile describe`) ;
- un réglage sans point, en toute casse : Hermes range une telle clé selon sa forme. Il l'envoie
  au `.env` si elle a la forme d'un identifiant (`*_api_key`, `*_token`, `*_secret`,
  `terminal_ssh*`, noms de `_ENV_CONFIG_KEYS` ; `hermes_cli/config.py:858-881`, `3416-3424`), si
  elle a la forme d'une variable (`UPPER_SNAKE`) ou si c'est un nom enregistré tapé en minuscules
  (`discord_home_channel` ; `hermes_cli/config_env_routing.py:36-41`, `config.py:3429-3436`) ;
  sinon à la racine de `config.yaml`. L'essai isolé l'a vu : `config set discord_home_channel`
  écrit `DISCORD_HOME_CHANNEL` dans le `.env` ;
- un réglage sous `terminal.` (Hermes le recopierait dans le `.env`, `hermes_cli/config.py:3510-3513`) ;
- une clé en majuscules sous un point (`Agent.Max_Turns`) : illisible. Une clé qui porte un blanc
  ou un caractère de contrôle aussi (`"model.api_key\n"`) : la forme se juge d'un bout à l'autre
  (`re.fullmatch`), et le motif la nomme entre guillemets, échappée.
  Le point de retour ne suit pas le `.env` : le retour arrière ne le restaurerait pas, et
  `defaire` rendrait 0 avec un simple écart « hors_releve ». D'où le refus, à la préparation ;
- une routine existante sans décision, une décision pour une routine absente, une routine
  décidée deux fois ; une routine ajoutée naît toujours en pause (`cron create --paused`) ;
- un réglage à forme de secret dont la valeur n'est pas une référence `${VAR}` (voir « Les
  secrets »), la valeur jugée ouverte comme Hermes l'ouvre ; le motif nomme la clé, jamais la
  valeur ;
- une chaîne de forme structurée que YAML ne lit pas (Hermes la refuserait), ou une table trop
  profonde (plus de 20 niveaux) ou trop grande (plus de 10 000 nœuds, une table à alias qui se
  nomme elle-même) ;
- tout lien symbolique de la source, qu'il en sorte ou non (voir « Les liens de la source ») ;
- un `releve.yaml` illisible : le motif ne garde que le numéro de ligne (PyYAML recopie la ligne
  fautive, qui pourrait porter une valeur).

## Les secrets : jamais une valeur, nulle part

Reprise de B3 (vague 2 bis, B3b), manques 1 et 2 du second Contrôleur.

- **La règle est celle de Hermes**, portée telle quelle dans `releve/secrets_reglages.py` :
  `_is_secret_config_key` (`hermes_cli/config.py:2965-2971`). Pour une clé pointée, le dernier
  segment, en minuscules, « - » lu « _ », est un nom de `_SECRET_CONFIG_KEYS` ou finit par un
  suffixe de `_SECRET_CONFIG_KEY_SUFFIXES` (`config.py:2952-2958`) : `model.api_key`,
  `auxiliary.x.api_key`, `platforms.discord.token`. Une clé d'une table imbriquée
  (`mcp_servers.gh: {env: {GITHUB_TOKEN: …}}`) est jugée par son chemin et par son nom nu, comme
  Hermes le fait à l'affichage (`redact_config_value`, `config.py:2974-2990`, avec la branche du
  `.env`, `config.py:858-881`). La règle n'est pas un réglage : un `empire.yaml` ne peut pas
  l'affaiblir. Un test la relit dans le code installé (`test_secrets_reglages.py`).
- **La seule valeur admise** est une référence `${VAR}`, entière (`_ENV_PLACEHOLDER_RE`,
  `config.py:2962`), que Hermes résout au chargement depuis le `.env` du profil. Une valeur en
  clair, un nombre, un booléen, une table ou une référence entourée d'autre chose sont refusés à
  la préparation. Poser la valeur dans le `.env` est un geste du pilote.
- **La valeur est jugée ouverte, comme Hermes l'écrit** (reprise de B3b). Une chaîne passée à
  `config set`, Hermes l'ouvre en table ou en liste quand elle en a la forme
  (`_looks_structured_value`, `hermes_cli/config.py:3158-3176` : début `[` ou `{`, ou bloc
  multiligne `clé: valeur` ou `- `), par `yaml.safe_load` (`config.py:3226-3241`). Ainsi
  `mcp_servers.gh: '{env: {GITHUB_TOKEN: ghp_x}}'` (flux YAML, JSON ou bloc) écrit la table, jeton
  compris, dans `config.yaml`. La relève juge donc la table ouverte (`secrets_reglages.ouvrir`),
  et le motif nomme `mcp_servers.gh.env.GITHUB_TOKEN`. Elle ouvre plus souvent que Hermes, par
  prudence : toute chaîne que YAML lit en table ou en liste, même sur une ligne, même au fond
  d'une table, même sous une clé dont Hermes garde le texte tel quel. Une chaîne qui ne porte
  aucune clé à forme de secret passe, et Hermes la reçoit telle qu'écrite au manifeste. La règle
  `forme_structuree` est comparée, par un test, à la fonction du code installé.
- **Le titre et le journal.** `hermes -p <p> config set <clé> <valeur>` s'écrit
  `… config set model.api_key '***'` partout où la relève écrit : sortie, `journal.jsonl`, plan,
  messages d'échec. La valeur est masquée quand la clé a la forme d'un secret, quand la valeur
  ouverte (voir plus haut) porte une clé à forme de secret, quand elle ne s'ouvre pas, ou quand
  la clé porte un blanc ou un caractère de contrôle (Hermes la refuse, `config.py:3409-3410`,
  mais le titre s'écrit avant). Hermes redit à son écho la table ouverte en clair
  (`✓ Set mcp_servers.gh = {...}`, `config.py:3520-3526` : il ne masque que si la clé passée a
  elle-même la forme d'un secret) : dès que l'argument est masqué, sa sortie l'est aussi. Hermes masque la valeur à son écho en gardant quatre caractères de chaque bout
  (`config.py:3520-3526`, `agent/redact.py:646-654`) : la relève n'en garde aucun, et remplace
  la sortie de Hermes par « sortie de Hermes masquée ». Un délai dépassé ne dit que sa durée
  (`subprocess.TimeoutExpired` recopie l'argv entier). Le journal du garde n'a jamais porté
  d'argument : un résumé de mots connus et une empreinte SHA-256 tronquée de la commande.
- **Ce qui garde la référence** : `config.yaml` du profil (c'est le but) et donc le commit
  d'après du point de retour local. Une référence n'est pas un secret.

## Les liens de la source

Reprise de B3 (vague 2 bis, B3b), manque 3. Un lien posé sous un dossier de `fichiers` et pointé
vers un magasin (le `.env` d'un profil) serait lu, posé dans le profil, puis commité au point de
retour. La relève refuse donc tout lien de la source (`releve/source.py`), qu'il en sorte ou non :
un fichier se pose par lui-même. Le parcours ne suit aucun lien (`os.walk(followlinks=False)`,
`os.lstat`) ; l'empreinte de la source prend la cible écrite d'un lien, jamais son contenu ; la
pose vérifie chaque élément du chemin, puis lit avec `O_NOFOLLOW`. Un lien glissé après la
préparation change l'empreinte de la source et fait refuser `appliquer`. La racine de la source
peut être atteinte par un lien (sous macOS, `/tmp` en est un) : seul l'intérieur compte.

## L'autorisation de la relève

`preparer --executer` écrit `autorisation-modele.yaml` dans le dossier de la relève, avec les
cibles que le garde exigera. Le Monarque la dépose lui-même, échéance fixée, dans
`garde.dossier_autorisations` (le garde refuse qu'un agent y écrive). Pour la Poste :

- `profil:poste` : les écritures dans son dossier ;
- `profil:default` : `hermes backup` écrit à la racine (`.backup.lock`), et le garde range
  `backup` parmi les commandes d'installation ;
- `services_demarrage` : le garde range `gateway restart` parmi les services de démarrage.

Pour `default`, s'ajoute `config_racine` (sa configuration est la configuration racine).

## Le dossier de la relève

`<releve.dossier>/<profil>/`, droits 700, hors de `~/.hermes` et de tout dossier synchronisé
(la commande refuse un dossier sous `chemins.hermes`, et le garde juge le dossier lui-même) :
`plan.json`, `etat.json` (phase et points cochés), `journal.jsonl`, `autorisation-modele.yaml`,
`sauvegarde/` (l'archive de `hermes backup`, qui porte les secrets), `jobs-avant.json`,
`depot.git/`, `empreinte-avant.json`, `comparaison.json`. Une relève finie (défaite, clôturée)
est rangée sous `archives/` à la préparation suivante.

## Une panne en cours de relève

Le premier point d'écriture dans le profil est l'étape 3. Avant elle, la relève n'écrit que
dans son propre dossier, et `hermes backup` pose son verrou à la racine. Le dernier geste de
l'étape 2 note le commit d'avant sur le disque (`etat.json`), puis écrit `empreinte-avant.json`.
D'où deux cas :

- **Arrêt avant l'étape 3** (échec de `hermes backup`, du dossier de sauvegarde, du commit git
  ou de l'empreinte) : il n'y a pas d'`empreinte-avant.json`, donc rien n'a été écrit dans le
  profil. `appliquer` le dit ; `defaire --executer` ne fait qu'un constat d'empreinte
  (`constat.json`, avec l'écart au commit d'avant s'il existe), sans écriture ni redémarrage, et
  marque la relève « defaite ». `preparer` peut alors repartir.
- **Arrêt pendant ou après l'étape 3**, même tuée net : le commit d'avant est déjà sur le disque,
  `defaire --executer` remet le profil octet pour octet.

## Le point de retour git

C'est l'équivalent, appelé `git` et nommé comme tel, du dépôt de configuration du paquet B2, qui
n'était pas livré quand B3 a été écrit. `git --git-dir=<relève>/depot.git --work-tree=<profil>` :
aucun `.git` n'est écrit dans le profil, et le commit d'avant ne change aucun de ses fichiers. Il
suit une liste blanche (`releve.suivis`, plus les fichiers de la mise à jour), écrite dans
`info/exclude` : une base ou une session hors de ces chemins n'y entrent pas. Mais `skills/` y
entre en entier, et git n'applique pas les exclusions des distributions de Hermes
(`profile-distributions.md:93-95`) : chaque motif de `releve.secrets_non_lus` est donc ajouté en
fin d'`info/exclude`, à toute profondeur (`.envrc`, `.ssh`, `**/.config/gh`…), où il l'emporte
sur la liste blanche. Un `.envrc` ou un `.ssh/` logé dans un skill n'entre pas au dépôt, et le
retour arrière n'y touche jamais. Les entrées cachées de premier niveau d'un dossier suivi
(comptabilité de Hermes sous `skills/`) ne sont pas suivies.
Au retour arrière, chaque écriture du profil passe par le garde juste avant d'être faite : chaque
fichier repris ou retiré, chaque dossier recréé (`mkdir`) et chaque dossier vide retiré (`rmdir`)
(`PointDeRetour.restaurer` et `retirer_dossiers_neufs` reçoivent le juge et n'écrivent rien
sans lui ; manque 4 du second Contrôleur). Le tout est jugé d'abord, d'un coup : un seul refus,
et rien n'est écrit. À la pose de l'étape 3, chaque dossier créé est jugé de même.
Un dépôt imbriqué est exclu et signalé : c'est le cas de `~/.hermes/skills/.git` en production,
donc les skills de `default` ne sont pas sous ce point de retour (voir « Limites »). Aucune
configuration git de la machine n'est lue (`GIT_CONFIG_GLOBAL=/dev/null`, crochets coupés).

## Les routines : relevées, remises comme avant, jamais deux fois

Hermes sépare les champs écrits par l'auteur d'une routine (`JOB_DEFINITION_FIELDS`,
`cron/job_definition.py:13-18`) de l'état que le planificateur fait avancer (`last_run_at`,
`next_run_at`, `repeat.completed`). Une occurrence passée est rejouée au tic suivant
(`cron/jobs.py:937-956`). Au retour arrière :

- une routine qui n'a ni tourné ni été tirée depuis la relève reprend son enregistrement
  d'avant ; si aucune ne l'a été, `jobs.json` reprend ses octets d'avant ;
- une routine qui a tourné, ou qui tourne encore, reprend sa définition et sa pause d'avant, mais
  garde son avancement et ses réclamations. Au tir, Hermes pose `last_dispatch`
  (`cron/jobs.py:3280-3296`), avance `next_run_at` (`cron/scheduler_tick.py:62-73`), puis pose
  `fire_claim` (`cron/jobs.py:2716-2781`), avant d'exécuter ; une routine unique porte
  `run_claim` (`cron/jobs.py:3264-3275`), `cron run` pose `manual_run_at`. À la fin, il jette la
  complétion si `fire_claim` a changé de propriétaire (`cron/jobs.py:2463-2468`). Chacune de ces
  traces compte donc comme un passage, et aussi un `next_run_at` changé sous le même horaire (la
  relève ne le change qu'en changeant l'horaire, `cron/jobs.py:2055-2065`). Remettre l'ancien
  `next_run_at`, déjà passé, et effacer la réclamation ferait tourner la routine deux fois ;
- une routine terminée (`completed`, `error`) ne redevient pas active ;
- une routine ajoutée par la relève part.

La lecture des routines présentes, la fusion et l'écriture se font sous un seul verrou, celui de
Hermes (`flock` sur `cron/.jobs.lock`, `cron/jobs.py:290-341`), comme Hermes le fait lui-même :
aucun tir ne passe entre la lecture et l'écriture. Format de Hermes (`cron/jobs.py:1531-1538`),
remplacement atomique, mode du fichier gardé. L'essai isolé l'a éprouvé : `defaire` lancé
pendant qu'une routine script tournait (30 s) a gardé sa réclamation ; Hermes a ensuite noté la
fin normalement (`completed: 1`, réclamation effacée), sans complétion jetée, et le tic suivant
ne l'a pas rejouée.

## La comparaison octet pour octet

L'empreinte d'un profil : le SHA-256 et le mode de chaque fichier, la cible de chaque lien, la
liste des dossiers. Un secret n'est jamais ouvert : taille, date et mode seulement (un dossier
secret est parcouru, ses fichiers ne sont pas lus). Les motifs (`releve.secrets_non_lus`) sont
tirés du code installé : `PROFILE_CREDENTIAL_PATHS` (`hermes_cli/profiles.py:154-183`, dont
`home` et `backups`), `_OS_CREDENTIAL_STORES` (`profiles.py:149` : `.ssh`, `.aws`, `.gnupg`,
`.kube`, `.docker`, `.azure`, `.config/gh`, `.config/gcloud` d'`agent/file_safety.py:210`, et
`.envrc`), que l'export de Hermes retire à toute profondeur (`profiles.py:2160-2173`), et les
copies de `_STORE_COPY_RE` (`profiles.py:190-193`). Ils valent à toute profondeur, casse repliée
comme chez Hermes (`profiles.py:200-206`). Un test relit ces listes dans le code installé et
échoue si un magasin n'est pas couvert. Pour
`default`, l'empreinte saute les autres profils, le code et les environnements de Hermes et le
Tableau. Après le retour, tout écart hors de `releve.reecrits_par_hermes` est écrit dans
`comparaison.json`. Un écart dans un chemin suivi fait échouer `defaire` ; un écart ailleurs (la
vie du profil depuis la relève, par exemple sa mémoire) est signalé, jamais défait.

Les fichiers que Hermes réécrit seul (`releve.reecrits_par_hermes`) : l'état d'exécution que la
doc range hors de toute distribution (`profile-distributions.md`, « Create a .gitignore »), plus
ce que l'essai isolé du 28 octobre a relevé : les copies de `config.yaml` que Hermes fait à chaque
écriture et dont il ne garde que les cinq dernières (`backups/config/`,
`hermes_cli/config_backups.py:44-71`), la base des exécutions de routines (`cron/executions.db*`),
les verrous et sorties de routines (`cron/.*`, `cron/output/`), `cache/`, `logs/`.

## Faits Hermes sur lesquels la procédure repose (v0.22.5)

- `hermes backup -o <dossier> --keep 0` : archive de toute la racine (`hermes_cli/subcommands/backup.py:23-35`,
  `hermes_cli/backup.py:550-568`) ; sans `-o`, l'archive irait dans le dossier personnel.
- `hermes -p <p> config set <a.b> <v>` écrit `config.yaml`, convertit la valeur
  (`hermes_cli/config.py:3207-3241`) et garde une copie de `config.yaml`
  (`hermes_cli/config_backups.py`). Une clé sans point part au `.env` selon sa forme (voir plus
  haut, `config.py:871-881`, `3416-3436` ; `config_env_routing.py:36-41`).
- La conversion ouvre une chaîne de forme structurée en table ou en liste par `yaml.safe_load`
  (`_looks_structured_value`, `config.py:3158-3176` ; `_coerce_config_set_value`, `3207-3241`),
  sauf sous une clé dont le défaut est un texte (`3215-3217`) ; une telle chaîne que YAML ne lit
  pas est refusée, rien n'est écrit (`3230-3237`). L'écho `✓ Set <clé> = <valeur>` ne masque que si
  la clé passée a la forme d'un secret et la valeur est un texte (`3520-3526`). Une clé entourée de
  blancs est refusée (`3409-3410`).
- `hermes profile describe <p> --text` écrit `profile.yaml` (`hermes_cli/profiles.py:959-972`).
- `hermes -p <p> cron create … --paused` crée une routine en pause d'une seule écriture ; `edit`,
  `pause`, `resume`, `run` (`hermes_cli/subcommands/cron.py:23-172`).
- `hermes -p <p> gateway restart` relit la configuration d'un profil servi par le multiplexeur
  (`website/docs/user-guide/multi-profile-gateways.md:192-216`). Pour `default`, il redémarre la
  passerelle hôte, donc les quatre bots ; il refuse s'il reste du travail en cours, sauf
  `--interrupt` (la spécification, corrections de J0, Q31).
- `hermes profile create <p>-essai --clone-from <p>` ne copie pas les routines
  (`website/docs/user-guide/profiles.md:83`, `:102`) : le clone ne double aucune routine.
- `hermes cron tick` en mode sans passerelle saute les routines à agent (`hermes_cli/cron.py:313-337`).

**Pourquoi pas la distribution de profil** (`hermes profile install --force` ou `update`), la voie
native de mise à jour d'un profil : elle refuse `default` (`hermes_cli/profile_distribution.py:327-331`),
`update` refuse un profil qui n'a pas été installé comme distribution (`:617-631`), et
`install --force` remplace `config.yaml` en entier et écrit `distribution.yaml` dans le profil
(`:584-603`). La relève reprend en revanche sa règle pour `cron/jobs.json` (définitions de
l'auteur, état du planificateur gardé, nouvelles routines en pause).

## L'essai du 28 octobre 2026 (Hermes isolé)

`poste` reconstitué (forme relevée sur l'inventaire, sans secret ni mémoire réelle), cloné en
`poste-essai`. Preuves : `[source privée]`. Durées mesurées : `appliquer` 7,0 s
(étape 2 : 1,3 s, dont `hermes backup` 1,0 s ; étape 3 : 4,9 s, environ 0,6 s par commande
`hermes`), `defaire` 0,4 s (étape 5 : 165 ms), `cloturer` 0,7 s. En production, la sauvegarde
de toute la racine durera plus longtemps : à mesurer à la première relève jouée à blanc.

## L'essai de la reprise (28 octobre 2026, Hermes isolé)

Rejoué après le refus du Contrôleur, sur un `poste` reconstitué (mêmes scripts), avec en plus de
faux secrets sous un skill et sous `home/` et une routine script lente. Preuves :
`[source privée]`. Vu sur le vrai Hermes :

- `preparer` refuse `discord_home_channel` et `openrouter_api_key` ; Hermes, lui, les écrit dans
  le `.env` (sa sortie le dit, le `.env` n'est pas lu) ;
- une panne de la sauvegarde avant le commit d'avant : `appliquer` rend 1 et dit que rien n'a
  été écrit ; `defaire` rend 0, phase « defaite », profil inchangé (diff indépendant vide) ;
- sans autorisation : 12 refus consignés au journal du garde ;
- le commit d'avant ne porte aucun secret (`.envrc`, `.ssh/` du skill exclus) ; l'empreinte
  d'avant n'a, pour chaque magasin, que taille, date et mode ;
- la reprise de la routine ajoutée journalise `hermes -p poste cron resume <son vrai id>` ;
- `defaire` pendant le passage de la routine lente : voir « Les routines » ; comparaison sans
  écart, `jobs.json` expliqué par l'avancement de cette routine.

Durées : `appliquer` 6,3 s (étape 2 : 1,0 s, dont `hermes backup` 0,7 s ; étape 3 : 4,6 s ;
étape 4 : 0,5 s), `defaire` 0,4 s (étape 5 : 177 ms), `defaire` après une panne 0,2 s.

## L'essai de la vague 2 bis (28 octobre 2026, Hermes isolé, B3b)

L'essai de B3 rejoué une fois, sur un `poste` reconstitué (mêmes formes, un faux `.envrc` sous un
skill), dans `/private/tmp/empire-essai-b3b`, supprimé ensuite. Preuves :
`[source privée]`. Vu sur le vrai Hermes :

- `preparer` refuse `model.api_key` en clair (code 1, la clé nommée, la valeur nulle part) et un
  lien vers le `.env` du profil sous un dossier de `fichiers` (code 1) ; profil inchangé, aucun
  dossier de relève ;
- `model.api_key: ${OPENROUTER_API_KEY}` passe : `config.yaml` porte la référence, le titre dit
  `config set model.api_key '***'`, le journal aussi ; aucune trace de la référence ni de la valeur
  dans les dossiers de relève, les journaux du garde et les sorties ;
- au journal du garde : 4 écritures pour `appliquer` (2 fichiers, 2 dossiers créés), 7 pour
  `defaire` (3 fichiers repris, 1 retiré, 2 `rmdir`, `jobs.json`) ;
- après le retour : comparaison sans écart ; le diff indépendant ne montre que la rotation des
  copies de `config.yaml` que Hermes garde (`backups/config/`, réécrits par Hermes) ; routines
  identiques ; le `.envrc` du skill hors du commit d'avant et intact.

Durées : `preparer` 0,18 s ; un refus 0,16 à 0,18 s ; `appliquer` 6,9 s (étape 2 : 1,3 s, dont
`hermes backup` 0,9 s ; étape 3 : 4,9 s, environ 0,6 s par commande `hermes` ; étape 4 : 0,6 s) ;
`defaire` 0,35 s (étape 5 : 149 ms). Le test `test_essai_hermes_isole.py` a tourné sur ce même
Hermes isolé : vert.

## L'essai de la reprise de B3b (28 octobre 2026, Hermes isolé)

Le même essai, rejoué une fois après le refus du Contrôleur, dans `/private/tmp/empire-essai-b3b`,
supprimé ensuite. Preuves : `[source privée]` (scripts et sorties). Valeurs
fausses. Vu sur le vrai Hermes :

- **le trou, à la source** (profil `temoin` à part, jamais relevé, `sorties/40-…`) : `config set
  mcp_servers.gh '{env: {GITHUB_TOKEN: …}}'`, comme la forme bloc, rend 0 ; Hermes écrit la table,
  jeton compris, dans `config.yaml` et dans sa copie `backups/config/config.yaml.good.*`, et la redit
  en clair à son écho (`✓ Set mcp_servers.gh = {'env': {'GITHUB_TOKEN': '…'}}`). La clé
  `'model.api_key\n'` est refusée par Hermes (`✗ Invalid config key`, code 1) ;
- `preparer` refuse les trois formes (flux YAML, JSON, bloc) en nommant
  `mcp_servers.gh.env.GITHUB_TOKEN`, et la clé à fin de ligne en la nommant `'model.api_key\n'`
  (code 1 chaque fois, profil inchangé, aucun dossier de relève) ; les refus de B3b tiennent
  toujours (`model.api_key` en clair, lien vers le `.env`) ;
- **le masque, sur le vrai Hermes** (`sorties/41-…`) : la chaîne forcée dans le contexte, comme si
  le contrôle manquait, est jouée par `lancer_hermes` puis `jouer` sur le témoin. Hermes écrit la
  table ; le titre dit `config set mcp_servers.essai_flux '***'`, la sortie est « sortie de Hermes
  masquée », `journal.jsonl` aussi ;
- relève de `poste` appliquée puis défaite : comparaison sans écart, routines identiques, diff
  indépendant limité à la rotation de `backups/config/` ; ni la valeur en clair ni le jeton dans
  l'historique entier des deux dépôts du point de retour, dans `config.yaml` ou les copies de
  Hermes du profil, les dossiers de relève, les journaux du garde ou les sorties
  (`sorties/18-…`, `42-…`).

Durées : un refus de `preparer` 0,15 à 0,29 s ; `preparer` 0,17 s ; `appliquer` 6,5 s (étape 2 :
1,1 s, dont `hermes backup` 0,8 s ; étape 3 : 4,8 s ; étape 4 : 0,5 s) ; `defaire` 0,35 s
(étape 5 : 151 ms). `pytest tests/releve` avec `EMPIRE_RELEVE_ESSAI` sur ce Hermes isolé :
220 tests verts.

## Les ajouts de J2 (paquet A7)

Critères : `[source privée]` de la campagne. Tests :
`tests/releve/test_j2_*.py`, sur les données de `tests/releve/donnees_j2/`.

- **Le relevé neuf** (A7-1). `releve_neuf.relever(dossier, profil)` rend, en lecture seule, les
  routines (`id`, `name`, état, skills cités, plateforme de livraison sans sa cible), les
  `SKILL.md` actifs et les skills archivés, les réglages à plat sans aucune clé à forme de
  secret, les noms des clés en clair (jamais la valeur), les copies de la config (par leur nom,
  jamais ouvertes) et les dépôts imbriqués. Le `.env` n'est jamais ouvert. En production, elle
  ne tourne que dans les blocs du Monarque ; le relevé du 11/11 a été fait par `grep`, `ls`, `find`
  et `jq`, une clé nommée à la fois.
- **Le manifeste refusé s'il diffère du relevé** (A7-2). `releve_sha256` porte l'empreinte du
  relevé dont le manifeste est tiré ; `preparer --releve <fichier>` l'exige, relève le profil de
  nouveau et refuse, une ligne par différence (routine en plus ou en moins, état changé,
  `SKILL.md`, réglage du relevé, copie, dépôt imbriqué).
- **Les clés neuves du manifeste**, facultatives : `description_fichier` (la description lue dans
  un fichier de la source), `routines_dossiers` (un fichier par entrée, une décision par routine en
  tout), `outils_par_plateforme` (la sélection par plateforme tirée du relevé), `gestes` (gestes
  du pilote propres à la mise à jour), `conditions.releve_a_blanc`. Une décision neuve,
  `supprimer`, joue `hermes -p <p> cron remove <id>`. `command_allowlist` est la seule clé sans
  point admise : Hermes la range à la racine de `config.yaml` (un test le relit dans le code
  installé). `discord_home_channel` et `openrouter_api_key` restent refusées.
- **Deux règles unies pour les secrets** (A7-7 (b), `releve/secrets_unis.py`) : celle de Hermes
  et le relevé des secrets du dépôt (`depot.releve.cles`, `depot.releve.suffixes`). Une valeur en
  clair sous `dashboard.basic_auth.password_hash` est donc refusée.
- **Les skills rendus et épinglés** (A7-4) : ceux que cite l'index de la SOUL (« - `nom` :
  rôle ») ou une routine gardée ou ajoutée, et qui sont archivés au relevé, sont rendus par
  `curator restore` ; chaque skill de l'Empire posé (`skills/empire/*`, `skills/patron/`) est
  épinglé par `curator pin`. Le reste demeure archivé. `skills/patron/` de la source doit égaler
  celui du harnais, fichier par fichier.
- **Les clés d'empire.yaml** (A7-10, A7-11, `releve/cles_hermes.py`). Les feuilles non nulles de
  `hermes.agent`, `hermes.checkpoints`, `hermes.delegation`, `hermes.goals`, `hermes.plugins` et
  `hermes.tool_loop_guardrails` deviennent des réglages ; `hermes.kanban` et
  `organisation.plafond_agents` (vers `kanban.max_in_progress`) pour default seulement ;
  `hermes.orchestrateur` pour le profil `profils.orchestrateur` seulement ; `modeles.soldats`
  (vers `delegation.model`) pour chaque profil que nomme `generaux`, hors `profils.controleur`
  et `profils.orchestrateur` (choix 6 du 16/11, H6). Le plan dit, pour
  chaque feuille, « inchangée » ou de quoi à quoi. `hermes.version_verifiee` se compare à
  `hermes --version`, `hermes.constats` au code installé, `hermes.terminal` non nul est refusé,
  `hermes.environnement` devient un geste du pilote. `hermes.cartes` n'est pas lue à la relève :
  elle règle `hermes kanban create`, carte par carte, et aucune clé de `config.yaml` ne la porte.
- **La relève à blanc** (A7-8). `--essai` joue la relève de `<profil>` sur `<profil>-essai`, dans
  le dossier de relève de l'essai, avec la même source : ni preuve d'examen ni de démonstration,
  les décisions sur les routines « sans objet » (un clone n'en reçoit aucune, F-B3), les ajouts
  en pause et jamais repris, chaque commande sur `-p <profil>-essai`. Le relevé se compare au
  profil relevé, lu seulement. `defaire --essai` finit par l'étape 6 : l'essai est supprimé sans
  attendre l'observation. La relève réelle passe sans l'essai si `conditions.releve_a_blanc` joint
  le `journal.jsonl` de cette relève à blanc, et son étape 6 ne supprime plus rien (réponse 3 de
  le Monarque, « retiré à la fin du bloc »).

## L'interpréteur et le dossier des routines (B1, M8)

Critères : `[source privée]` de la campagne, section M8. Code :
`src/empire_harnais/releve/interpreteur.py`. Tests : `tests/releve/test_j2_interpreteur.py`.
Sans interpréteur, Hermes lance un script `.py` sous son propre Python, qui ne charge pas le
harnais (`cron/scheduler_script.py:400-407`) : le script retombe alors sur l'arbre de travail et
lit l'instance de production (K15 du contrat de B1).

```sh
empire releve preparer default --source profils/default/ --releve <relevé> \
  --interpreteur-routines /home/exemple/Empire/exports/harnais-<C>/.venv/bin/python \
  --dossier-routines /home/exemple/Essais/j2-b1a/instance
```

- **Le champ `interpreter`.** Une entrée « ajouter » et les `changements` d'un « modifier »
  l'admettent, à côté de `workdir` ; il donne `--interpreter` à `cron create` et à `cron edit`
  (`hermes_cli/subcommands/cron.py:80-83`, `151-153`). Une clé inconnue reste refusée :
  `interpreteur`, mal écrit, est nommé dans le motif.
- **Les deux options**, à `preparer` seul : `--interpreteur-routines <chemin>` et
  `--dossier-routines <chemin>`. `appliquer` et `defaire` ne les prennent pas (erreur d'usage,
  code 2) : `appliquer` rejoue les valeurs du plan, sur l'essai aussi.
- **Leurs contrôles**, avant toute écriture. L'interpréteur : un chemin absolu (ni relatif ni
  `~`), un fichier ordinaire exécutable, dont le nom et celui de sa cible ont la forme de Hermes
  (`python`, `python3`, `python3.14`), jamais `pythonw` (`cron/scheduler_script.py:369-397`,
  `cron/lifecycle_guard.py:76`). Le dossier : un chemin absolu, un dossier existant, qui porte un
  `empire.yaml` (le dossier de l'instance ; `cron/jobs.py:1633-1652`). Une valeur refusée rend 1,
  l'option nommée ; rien n'est écrit, ni le dossier de la relève ni le journal du garde.
- **Leur place au plan.** Acceptées, les deux valeurs restent telles que données (un lien n'est
  pas résolu : `.venv/bin/python` reste `.venv/bin/python`). Elles entrent dans `plan.json`
  (`interpreteur_routines`, `dossier_routines`), dans les `donnees` de `--json`, et au plan en
  texte, sur une ligne « Routines à script .py » et dans chaque commande.
- **Les commandes.** Chaque « ajouter » dont `script` finit par `.py` reçoit
  `--interpreter <interpréteur>` et `--workdir <dossier>` sur `cron create`. Chaque « modifier »
  dont les `changements` posent un script `.py` les reçoit sur `cron edit <id>` : les deux relais
  d'A2-6. Une entrée à `prompt` sans script, ou à script `.sh`, ne reçoit rien.
- **La valeur propre d'une entrée** l'emporte, champ par champ : une entrée qui porte
  `interpreter` le garde et reçoit seulement `workdir` de la commande, et l'inverse.
- **La ligne d'absence.** Sans les options, chaque argv est celui d'avant M8, octet pour octet.
  Le plan écrit seulement, pour chaque routine à script `.py`, une ligne « sans interpréteur : le
  Python de Hermes, qui ne charge pas le harnais », avec son nom (son identifiant, pour un relais).
  Sur l'essai, un « modifier » est sans objet : il n'a pas de ligne.
- **Le retour arrière.** Hermes écrit `interpreter` au magasin (`cron/jobs.py:1754`, `1911`) sans
  le ranger dans sa définition (`cron/job_definition.py:13-18`). Une routine modifiée qui a tourné
  reprend donc aussi son `interpreter` d'avant (`routines.CHAMPS_RETOUR`).
- **D5 tombe.** Le `cron edit --interpreter --workdir` que la décision D5 du contrat de B1 jouait
  après la relève n'est plus à jouer : les deux valeurs viennent de la préparation (a22).
- **Le manifeste de default** nomme les pièces du signal de M2 : `scripts/decision/` dans
  `fichiers`, `routines/decision/` dans `routines_dossiers`. Elles entrent au même commit du
  harnais que M8 (arbitrage AB6) ; sans elles, `preparer` rend 1 et nomme le chemin absent.
- **Une limite.** Hermes juge l'interpréteur au passage seulement (`cron/scheduler_script.py:369-371`) :
  la relève le juge à la préparation, mais un interpréteur retiré entre la préparation et le
  passage ne se voit qu'au passage.

## Les ajouts de J3 (paquet C1)

Critères : `[source privée]` de la campagne, C1-1 à C1-7. Tests :
`tests/releve/test_c1_*.py`, sur la fabrique de `tests/releve/donnees_c1/`. Code :
`releve/juge_goal.py`, `releve/livraisons.py`, `appliquer_bloc` de `releve/procedure.py`.

- **Les trois manifestes** des bots : `profils/poste/releve.yaml`, `profils/chasseur/releve.yaml`
  et `profils/juriste/releve.yaml`, à la forme de celui de default. Leur `releve_sha256` vaut des
  zéros jusqu'au relevé du jour, fait au bloc B3 : la préparation réelle les refuse d'ici là. Un
  skill cité par une routine sous son chemin à catégorie (« freelance/freelance-pipeline ») est
  actif s'il est sous `skills/` (`preparation.noms_actifs`).

### Le bloc : `empire releve bloc`

```sh
empire releve bloc <profil>... [--config <empire.yaml>] [--executer] [--sans-redemarrage] [--json]
```

Plusieurs relèves dans un même bloc du Monarque (`[source privée]` de la campagne). Chaque profil
est d'abord préparé (`preparer <profil> --executer`) : le bloc joue `appliquer` pour chacun.

- **Une erreur d'usage** : une liste vide, un nom vide ou un profil nommé deux fois. Code 2, rien
  n'est écrit.
- **Tout est jugé avant la première écriture.** Chaque relève passe d'abord `appliquer` à blanc :
  préparée, source inchangée depuis la préparation, garde, refus du juge et des livraisons
  rejoués. Un seul refus, et rien n'est écrit pour aucun profil ; code 1, une ligne nomme le
  profil refusé.
- **Une à une, dans l'ordre des arguments** : aucune commande Hermes d'un profil avant la fin du
  précédent. Pour J3 : la Poste, le Chasseur, le Juriste.
- **Au premier échec, arrêt.** Le profil en échec est défait comme par `defaire --executer`, avec
  le même redémarrage ou le même témoin (`--sans-redemarrage`) ; refusé avant d'écrire dans son
  profil, il n'a rien à défaire. Les profils déjà relevés le restent (phase `appliquee`), les
  suivants ne sont pas touchés (phase `preparee`). Code 1 ; une ligne nomme le profil en échec.
- **Sans échec**, code 0, et chaque phase vaut `appliquee`. À blanc, sans `--executer`, aucune
  commande Hermes et aucune phase ne change.
- **`--json`** : `donnees.profils` porte une entrée par profil, dans l'ordre du bloc, avec
  `profil` et `phase` ; `donnees.echec` nomme le profil en échec.

### Le juge du goal mode (R15)

Hermes v0.22.5 route le juge du goal mode par la tâche auxiliaire `goal_judge` : deux clés,
`auxiliary.goal_judge.model` et `auxiliary.goal_judge.provider`
(`website/docs/user-guide/features/goals.md:242-245`). Le juge vient de `modeles.juge_goal`
d'empire.yaml : `controleur` vaut `modeles.controleur`, toute autre valeur est l'identifiant d'un
modèle. Sa famille est le préfixe avant la première barre oblique (`controle/revue.py:35-39`).

- **Ce qui est posé.** Le juge résolu se pose au plan comme une feuille poussée par empire.yaml,
  avec un fournisseur : celui que pose le manifeste (`auxiliary.goal_judge.provider`), sinon
  `model.provider` du profil, au manifeste ou au relevé. Jamais vide ni `auto`. Le plan l'écrit
  sur une ligne « Juge du goal mode (R15) ».
- **Ce qui est refusé**, code 1, à la préparation et de nouveau à `appliquer`, une ligne qui nomme
  `auxiliary.goal_judge` : un juge de la famille d'un exécutant (`modeles.executants`) ou de celle
  du modèle du profil (`model.default`, au relevé et au manifeste s'il le change) ; un
  `modeles.juge_goal` qui ne se résout pas, pour tout profil autre que `profils.orchestrateur`
  (sur l'orchestrateur, rien n'est posé) ; un manifeste qui pose `auxiliary.goal_judge.model` à
  une autre valeur que le juge ; un fournisseur vide, absent ou `auto`.
- **Sans `modeles.juge_goal`**, rien n'est posé ni refusé : les relèves d'avant ne changent pas.
- **Une limite.** Le fournisseur tiré du profil ne vaut que s'il sert aussi le modèle du juge :
  c'est le cas des trois bots (`openrouter`). Sur un autre profil, le manifeste pose
  `auxiliary.goal_judge.provider`.

### La plateforme coupée et ses routines (Q32)

Le manifeste coupe une plateforme par `platforms.<p>.enabled: false` : les trois bots coupent
Telegram. Hermes n'active pas une plateforme coupée ainsi, même avec un jeton dans
l'environnement (`gateway/config_env.py:84-109`). `config.yaml` est sous le point de retour
(`releve.suivis`) : `defaire` remet la plateforme. Aucun `.env` n'est lu ni écrit, le jeton y
reste.

Une routine qui livrerait encore sur une plateforme coupée est refusée, code 1, à la préparation
et de nouveau à `appliquer`, avec une ligne qui nomme la routine et la plateforme :

- une routine gardée, modifiée (après ses `changements`) ou ajoutée, dont `deliver` ou
  `failure_deliver` nomme la plateforme. Une livraison est une liste de jetons séparés par des
  virgules, chacun `plateforme` ou `plateforme:cible`
  (`website/docs/user-guide/features/cron.md:583-604`) ;
- une routine gardée ou modifiée qui livre à `origin`, quand son `origin` nomme la plateforme
  coupée : Hermes envoie `origin` vers la plateforme d'origine de la routine
  (`cron/scheduler_delivery.py:610-617`), le défaut d'une routine créée sur une messagerie.

Une routine mise en pause ou supprimée passe. `local` ne nomme aucune plateforme. Ne sont pas
jugés : `all` (chaque plateforme qui a un canal d'accueil) et `origin` sans origine (le repli sur
un canal d'accueil, `cron/scheduler_delivery.py:618-627`). Pour J3, la routine du Juriste,
livrée sur Telegram, passe à une livraison locale ; son alerte d'échec vers le Monarque est un
rebranchement du manifeste (R19).

## La relève de default : le retour arrière

Pour chaque opération d'`appliquer` (le point de la liste cochée), son contraire dans `defaire`,
ou « non défait », avec sa raison. Tableau tiré du plan de la relève de default (A7-9 (a)).

| Point d'`appliquer` | Ce qu'il fait pour default | Son contraire dans `defaire` |
| --- | --- | --- |
| `autorisation` | juge chaque écriture | rien à défaire : une vérification |
| `examen_entree` | vérifie la preuve d'examen | rien à défaire : une vérification |
| `demonstration` | vérifie la preuve de démonstration | rien à défaire : une vérification |
| `profil_essai` | vérifie `default-essai`, ou la preuve de sa relève à blanc | rien à défaire : une vérification |
| `sauvegarde` | `hermes backup` vers le dossier de la relève | non défait : l'archive reste hors de `~/.hermes`, recours ultime |
| `routines_avant` | relevé de `cron/jobs.json` ; `hermes -p default cron list` (sortie : `cron-list-avant.txt`) | `routines_comme_avant` s'en sert |
| `commit_avant` | commit git de l'état d'avant | `restaurer_commit` y revient |
| `empreinte_avant` | empreinte du profil | `identite` s'y compare |
| `fichiers` | pose des pièces ; `curator restore` de chaque skill rendu ; `curator pin` de chaque skill de l'Empire | `curator unpin` de chaque épingle, `curator archive` de chaque skill rendu, puis `restaurer_commit` retire les fichiers posés |
| `reglages` | `config set` de chaque réglage (manifeste, plateformes, empire.yaml) ; retrait des copies de la config | `restaurer_commit` remet `config.yaml` ; les copies : non défait |
| `description` | `hermes profile describe default --text` | `restaurer_commit` remet `profile.yaml` |
| `routines` | `cron remove` des deux supprimées, `cron edit` des deux modifiées, `cron create --paused` des ajouts | `routines_comme_avant` : les supprimées et les modifiées reviennent telles qu'au relevé d'avant, les ajoutées partent |
| `memoire` | contrôle que la mémoire n'a pas bougé | rien à défaire : une vérification |
| `commit_apres` | commit git de l'état d'après | rien : le dépôt du point de retour garde l'historique |
| `redemarrage` | `hermes -p default gateway restart` (ou témoin) | `redemarrage_retour` |
| `routines_reprises` | `cron resume` des ajouts, heure notée ; `hermes -p default cron list` (sortie : `cron-list-apres.txt`) | `routines_comme_avant` retire les ajouts |

Non défait, avec la raison :

- **Les copies de la config racine** (`backups/config/config.yaml.good.*`, `config.yaml.bak.*`),
  retirées après le dernier `config set` (A7-7 (c)). Elles portent les valeurs en clair ; la
  sauvegarde de l'étape 2 les garde, hors git et hors synchronisation. La comparaison les range
  parmi les écarts expliqués.
- **Les variables posées dans le `.env` par le Monarque** (les deux références d'A7-7 (a), et
  `hermes.environnement`) : la relève ne lit ni n'écrit le `.env`, et le point de retour ne le
  suit pas. Une référence `${VAR}` sans sa variable laisse le réglage vide.
- **La connexion OAuth du MCP d'Artificial Analysis** : ses jetons vivent dans `mcp-tokens/`, un
  magasin que la relève n'ouvre jamais.
- **Le retrait de Telegram** : un geste de B2, par la voie établie à son contrat ; son retour est
  celui de cette voie.

L'ordre de `defaire` : étape 5, `curator unpin` puis `curator archive`, le retour git
(`restaurer_commit`), les routines remises comme avant (et un `cron/` né de la relève retiré),
le redémarrage (ou son témoin), la comparaison octet pour octet (`identite`) ; étape 6, sur
l'essai seulement, `hermes profile delete default-essai -y`. Les durées : chaque opération est
chronométrée au `journal.jsonl` (`duree_ms`) ; celles de la relève à blanc sur `default-essai`,
mesurées dans B1, s'écrivent ici après B1. Avant B1, elles sont non mesurées.

## Limites connues

- La relève de `default` : `~/.hermes/skills` est un dépôt git à lui ; le point de retour l'exclut
  (il en ferait un sous-module vide). Une mise à jour qui écrit dans les skills de `default` est
  refusée à la préparation tant que B2 n'a pas tranché comment versionner ce dossier. Le
  manifeste de J2 pose `skills/empire/*` et `skills/patron/` : il est donc refusé en production
  tant que ce blocage n'est pas tranché, au contrat de B1, avec le Monarque s'il le faut (arbitrage A7).
  Le relevé du 11/11 compte aussi sept plugins à dépôt propre (`plugins/<nom>/.git`) ; aucun
  n'est sous les plugins que la relève pose.
- Le point de retour est un dépôt local par relève, jamais envoyé. Il copie `config.yaml` tel
  qu'il est : si des secrets y sont en clair (`[source privée]`), ils passent dans ce dépôt
  local (droits 700). Le relevé des secrets de B2 et leur passage en `${VAR}` doivent précéder la
  relève d'un profil concerné. Pour `default` en J2 : le commit d'avant du point de retour porte
  les deux valeurs en clair du relevé du 11/11, puisque la relève même les passe en `${VAR}`. Ce
  blocage se tranche au contrat de B1 (arbitrage A7) ; la relève ne le contourne pas.
- La commande ne joue pas les gestes du pilote : essayer une routine à agent appelle un modèle.
- Deux commandes `empire releve` lancées en même temps sur le même profil ne sont pas exclues
  l'une par l'autre.
- Au retour arrière, toute routine absente du relevé d'avant part, y compris une routine créée
  pendant l'observation par un autre que la relève.
- La règle des secrets est celle de Hermes, sans exception : `voice.record_key` (un raccourci
  clavier, `hermes_cli/config_defaults.py:1242`) a la forme d'un secret, et Hermes le masque aussi.
  La relève ne le pose donc qu'en `${VAR}` ; sinon, c'est un geste du pilote. Le relevé des
  secrets de B2 (`depot.releve.exceptions`) l'excepte : les deux listes sont à unir par le pilote.
- La relève ouvre une chaîne plus souvent que Hermes (voir « Les secrets ») : un texte dont une
  ligne se lit `token: …` ou `api_key: …` est refusé, même sous une clé dont Hermes garde le texte
  tel quel (`_coerce_config_set_value`, `hermes_cli/config.py:3207-3215`). Un tel réglage est
  alors un geste du pilote. Une chaîne sans clé à forme de secret n'est refusée pour sa forme que
  si YAML ne la lit pas.

## Le terminal d'un général (paquet I, R20)

`generaux.<profil>.terminal` (`empire.yaml`) est une table de clés du terminal de Hermes (`backend`, `docker_image`, `docker_volumes`, etc.). La relève l'écrit elle-même sous `terminal:` du `config.yaml` du profil, à l'étape 3, par une écriture que le garde juge. Elle ne passe jamais par `config set` : Hermes recopierait `terminal.*` dans le `.env` (`hermes_cli/config.py:3510-3513`), que le retour arrière ne restaure pas. Elle n'ouvre jamais de `.env`. La politique du terminal d'un profil se bâtit du défaut, du `.env`, puis de `config.yaml`, qui l'emporte (`tools/terminal_scope.py:114-179`) : l'écriture dans `config.yaml` suffit.

Les autres clés de `config.yaml` restent, et une clé de `terminal:` déjà là que la table ne nomme pas reste aussi. Le retour arrière restaure `config.yaml` avec le reste. Sur un profil d'essai, la table lue est celle du profil relevé. Sans la clé, rien n'est posé. `reglages:` du manifeste refuse toujours `terminal.*`, avec un motif qui renvoie à cette voie.

`preparer` refuse (code 1, rien d'écrit) et nomme `generaux.<profil>.terminal` pour : une table qui n'en est pas une ; une clé inconnue de Hermes ; une valeur à forme de secret (la clé est nommée, jamais la valeur ; une référence `${VAR}` passe) ; tout montage Docker dont l'hôte est `chemins.personnel`, `chemins.banc_cache` ou `chemins.hermes` (la racine de Hermes, en lecture comme en écriture), un chemin dessous ou un ancêtre (la maison, `/`), liens symboliques résolus, un lien pendant compris. Les voies jugées sont celles que Hermes honore : `docker_volumes` ; `docker_extra_args`, lus comme la CLI de Docker les lit (`-vVALEUR`, `-v=VALEUR`, `-tvVALEUR`, `-v VALEUR`, `--volume`, `--mount` en CSV avec `source`, `src` et `volume-opt=device=`, `--volumes-from`) ; `cwd` avec `docker_mount_cwd_to_workspace` ; `sandbox_dir` ; `docker_shared_container_key`. Le doute refuse : une variable, un chemin relatif, une option courte inconnue de `docker run`, `docker_mount_cwd_to_workspace` sans `cwd` relayé (Hermes monterait le dossier du processus), une clé de conteneur partagé (il garde les montages de son premier créateur), une valeur qui n'a pas la forme attendue. Le refus se rejoue à `appliquer`.

Pour le profil de `profils.controleur` et son essai, tout montage de l'hôte en écriture est refusé (volume ou `-v` sans `ro`, `--mount` sans `readonly`, volume nommé, `cwd` monté sur `/workspace`, `container_persistent` non posé faux) : le Contrôleur rejoue les preuves dans son conteneur, les pièces montées en lecture seule (décision du 18/11, arbitrage 4). La création (`creation/pose.py`) juge la table par les mêmes refus (`terminal.refus_table`) et la pose dans le `config.yaml` d'une recrue ou d'un clone d'essai par la même opération (arbitrage 3). Le réseau reste coupé, sauf pour le Juriste (`generaux.juriste.terminal.docker_network: true`, arbitrage 1).

## Le plafond de tours et `approvals.deny` (intégration de la vague 2)

`generaux.<profil>.max_turns` (PI-2, arbitrage 19) est poussé par la relève en `agent.max_turns`, au-dessus de `hermes.agent.max_turns` ; un manifeste qui pose `agent.max_turns` à une autre valeur est refusé (`cles_hermes.conflits`). La création le pose en `config set agent.max_turns`. L'exemple pose 40 pour la Poste, 60 pour le Chasseur et le Juriste ; null : rien n'est poussé de cette clé.

`releve/approbations.py` (arbitrage 7) : une opération d'étape 3, après le terminal, fusionne `approvals.deny` dans le `config.yaml` de chaque profil de `gardes_forge.profils` (`gardes_forge.deny_fusionne` : rien n'est retiré, l'ordre reste, aucun doublon sans égard à la casse), jamais par `config set`. Le programme des motifs est le nom de base du premier mot de `commandes.hermes` qui n'est ni un `env` de tête ni un mot `NOM=valeur` (H6) : `[/usr/bin/env, A=1, /chemin/hermes]` donne `hermes config`. Pour le profil de `profils.orchestrateur` et son essai, elle y ajoute `gardes_forge.catastrophiques` (arbitrage 6) : les commandes catastrophiques d'un Mac que le plancher de Hermes ne couvre pas (`tools/approval_detection.py:108-140`). Le retour arrière restaure `config.yaml`.
