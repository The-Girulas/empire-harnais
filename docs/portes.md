# Les portes de l'Empire (paquet B1)

> **In English.** The gates. The Hermes plugin `empire` enforces them with a `pre_tool_call` hook, so that no template card closes without the artifact of its step, by any agent path. The plugin code is thin; the logic lives in the harness. The detailed note below is in French; its codes, such as package or requirement numbers, refer to the private project that built the harness. Read in English: [Gates](concepts/gates.md) and the [documentation index](index.md).

Le plugin Hermes `empire` tient les portes par un crochet `pre_tool_call`. Son but : aucune carte du patron ne se clôt sans l'artefact de son étape, par aucune voie d'agent (R02). Le code du plugin est mince (`plugins/empire/`) ; la logique vit dans le harnais (`src/empire_harnais/portes/`).

Version de Hermes : v0.22.5 (`hermes --version` : « Hermes Agent v0.22.5 (2026.9.24) »). Chaque fait ci-dessous cite le code installé (`~/.hermes/hermes-agent`).

## Les quatre portes

| Porte | Outils (réglables) | Ce qui est refusé |
| --- | --- | --- |
| Clôture (P0 à P9, ou `patron`) | `kanban_complete`, `kanban_request_review` | une carte du patron sans l'artefact de son étape, ou dont le `tour` déclaré ment, ou au-delà de la borne de boucle |
| `garde` | `kanban_create`, `kanban_request_review`, `kanban_request_changes` | une carte d'un board de production vers un profil d'essai ou garé ; un board implicite (Q48, EX-269) ; sur tout board, une carte d'un appelant hors service vers un profil en service (« La garde des cartes d'essai », plus bas) |
| `tableau` | `terminal`, `execute_code`, `process_manage`, le navigateur, `read_file`, `search_files`, dans une séance de worker | toute commande ou tout code qui clôt, bloque, réassigne ou écrit le Tableau, par `hermes kanban`, sa base (hors des espaces de travail des cartes), l'API HTTP de la dorsale ou un script lancé ; toute commande que le shell calcule à l'exécution (`eval`, `… \| sh`) ; toute requête dont la cible se calcule à l'exécution, sauf un GET vers un hôte écrit hors de la boucle locale, `<(…)` et glob de curl compris ; toute lecture du dossier des verrous de la dorsale, où dort son jeton, `file_glob` compris, et toute lecture récursive qui y entre par les dossiers cachés depuis une racine que la commande même désigne, la maison ou plus haut (`grep -r`, `rg --hidden`, `find -exec`). Les voies du terminal qui échappent à ces lectures sont écrites plus bas (« Les limites écrites de J1 ») |
| `redacteur` | `write_file`, `patch` | l'écriture d'un registre par un autre que son rédacteur déclaré (A10) |

Une carte hors patron (sans en-tête `patron:`) ne bloque jamais la clôture. Un en-tête malformé est refusé, jamais lu comme hors patron (INTERFACES § 7).

### La clôture

L'étape et la sortie se lisent par l'API du patron : `entete_de_carte(corps)`, puis `verifier_passation(corps, arguments, reglages)` (INTERFACES § 7). La sortie est nommée dans les arguments de clôture : `metadata.patron.sortie`, sinon le premier `.md` de `artifacts`. Un chemin relatif part du dossier de la séance.

Une seule forme de clôture, celle du skill du patron et de `patron/passation.py` : `artifacts: [<chemin de la sortie>]` et `metadata: {patron: {etape: N, sortie: <chemin>}}`, au même chemin. La sortie jointe (HQ-1, R28) : Hermes efface l'espace de travail jetable (`scratch`) géré de la carte à la clôture, avant le crochet, et n'en garde que les fichiers déclarés dans `artifacts`, copiés parmi les pièces jointes de la carte (hermes_cli/kanban_db.py:2739-2742, 2917-2995 ; kanban_db_workspace.py:362-408). La porte lit donc l'espace de la carte (`tasks.workspace_kind`, `workspace_path`) et refuse `kanban_complete` et `kanban_request_review` quand la sortie nommée est sous cet espace sans figurer dans `artifacts` (l'argument ou `metadata.artifacts`, que Hermes fusionne, tools/kanban_tools.py:383-395) ; le refus nomme `artifacts` et le chemin. Un espace est géré s'il descend strictement de `<racine>/kanban/workspaces`, de `<racine>/kanban/boards/<slug>/workspaces` ou de `HERMES_KANBAN_WORKSPACES_ROOT`, la racine étant `HERMES_KANBAN_HOME` s'il est posé, et `chemins.hermes` (`_managed_scratch_path_info`, kanban_db_workspace.py:260-332). Un espace `dir` ou `worktree` ne change rien. La copie reste celle de Hermes, qui refuse lui-même la clôture si elle échoue (`ArtifactPreservationError`, kanban_db.py:2960-2970). Après la clôture, l'observateur, le branchement et le tableau des routines lisent la sortie dans sa copie jointe, sous son nom ou sous le nom `<nom>_<n><suffixe>` que Hermes lui donne quand il est déjà pris (`_unique_attachment_path`, kanban_db.py:3035-3044) ; un fichier disparu sans copie jointe reste introuvable, et la clôture est reprise.

Les fichiers cités se joignent aussi (HQ-11, HQ-12). Un fichier cité est un chemin que `controle-etape` lit d'après la sortie : un chemin de `sources` (ou d'un champ de type `sources`), un champ de type `chemin`, `carte_brouillard`, `generateurs[].sortie`, `passes[].sortie`. Chaque lecteur le résout par `patron/jointes.py`, qui le relève pour la porte. Sous l'espace jetable géré, la porte refuse un fichier cité qui ne figure pas dans `artifacts` ; elle refuse aussi un fichier à joindre (la sortie et ses fichiers cités sous cet espace) dont le nom se confond avec celui d'un autre fichier déclaré ou à joindre (le même nom, ou `<nom>_<n><suffixe>`), car Hermes les copie à plat et leurs copies ne se distingueraient plus. Le refus nomme `artifacts` et le chemin. Un espace `dir` ou `worktree` ne change rien. Après la clôture, l'observateur garde la sortie à son chemin d'origine, d'où partent ses chemins relatifs ; chaque fichier, la sortie ou un fichier cité, qui manque à son chemin se lit dans sa copie jointe, par la même résolution, et une empreinte (`generateurs[].empreinte`, `passes[].empreinte`) se vérifie sur la copie. Un fichier cité manquant sans copie jointe reste un manque : la clôture est reprise.

Le corps de la carte se lit dans `kanban.db`, en lecture seule (`mode=ro`). La carte visée est `args["task_id"]`, sinon celle du worker (`HERMES_KANBAN_TASK`, tools/kanban_tools.py:189-207). La base est celle que l'outil résoudra : `kanban_db.kanban_db_path(board)`, où le board d'un worker reste épinglé (hermes_cli/kanban_db.py:525-565).

### Le tour réel (EX-058)

Tour réel = 1 + les `changes_requested` de la carte (hermes_cli/kanban_db.py:3459-3469) + les refus de la porte elle-même. Un refus du crochet ne laisse aucun événement qui le marque comme tel : il se tient au flux et se relit depuis la naissance de la carte (`tasks.created_at`). Chaque refus compte un tour. Une sortie dont `tour` diffère du tour réel est refusée, et le message dit le tour à déclarer au passage suivant. Au-delà de `patron.boucle_max_tours` (`patron.p4_tours_max` à P4), la porte refuse et dit de remonter à l'orchestrateur.

### Comment le crochet sait qu'il tourne pour un worker

En v0.22.5, l'agent d'une carte ne tourne pas dans le processus lancé par le dispatcher : ce processus soumet la prise au profil qui la sert (hermes_cli/kanban_worker_client.py:1). Le processus qui joue la carte appelle `bind_worker_context`, qui pose `HERMES_KANBAN_TASK`, `HERMES_KANBAN_BOARD`, `HERMES_KANBAN_DB`, `HERMES_KANBAN_RUN_ID` et `HERMES_PROFILE` par `os.environ.update`, puis se place dans le dossier de la carte (gateway/session_kanban.py:155-202), avant de charger les outils et les plugins. C'est le signe que lit Hermes lui-même (agent/delegation_context.py:83-104). Le crochet le lit de même : `HERMES_KANBAN_TASK` posée, c'est une séance de worker, et c'est sa carte.

### La porte du Tableau

Cinq lectures, l'une suffit à refuser.

1. La commande Bash passe par l'analyseur du garde (A4) : écriture d'un board par `hermes kanban` ou un alias de profil, écriture de `kanban.db` ou de ce qui est sous `<racine>/kanban/`, `sqlite3` sur une base illisible. Sauf l'espace de travail d'une carte (W1b, `portes/espace.py`) : un descendant strict de `<racine>/kanban/workspaces` (board `default`) ou de `<racine>/kanban/boards/<slug>/workspaces`, les racines que Hermes donne aux espaces jetables (hermes_cli/kanban_db.py:568-571 ; kanban_db_workspace.py:801-802) et qu'il met lui-même hors de sa base (`_is_managed_scratch_path`, kanban_db_workspace.py:346-358). Le worker y écrit librement. Restent refusés : `current`, `board.json`, la racine des espaces elle-même, `kanban.db` partout, un chemin qui y mène par un lien ou un `..` (comparé résolu), un fichier à plusieurs liens durs, et `ln`, `link` ou `cp -l|-s` dont un opérande désigne la base. Un chemin relatif se juge depuis le dossier de la séance, ou depuis un `cd` écrit dans la même commande : un `cd` fait dans un appel précédent n'est pas vu (limite 1, plus bas).
2. Le texte, de `terminal` comme de `execute_code`, est relu : un marqueur de la base (`portes.tableau.marqueurs`), ou `kanban` suivi d'une action qui écrit.
3. Une commande `terminal` que le shell calcule à l'exécution est refusée, faute de pouvoir la lire (`src/empire_harnais/portes/calcul.py`, sur le découpage du garde) :
   - `eval`, et `source` ou `.` sans fichier (`source <(…)`) ;
   - un programme calculé : son nom garde une substitution ou une variable inconnue de la séance (`$X …`, `` `…` ``, `"$(printf …)" …`) ;
   - un shell qui exécute son entrée (`… | sh`, `sh <(…)`, `sh < <(…)`, `bash -s` sur un tube), ou dont le script `-c`, une chaîne `<<<` ou un document en ligne contiennent l'un de ces cas (`bash -c "$(…)"`) ;
   - un interpréteur (`python3`, `perl`, `ruby`, `node`, `php`, `osascript`) dont le code est calculé par le shell (`python3 -c "$(…)"`) ou lu sur un tube (`… | python3`) ;
   - `hermes` ou un alias de profil dont un argument est calculé, ou lancé par `xargs` ; un shell ou un interpréteur lancé par `xargs` dont le code vient des arguments (`xargs sh -c '{}'`, `xargs python3 -c`).

   Une variable connue de la séance (`$HERMES_KANBAN_TASK`, `$HOME`) est développée : ce n'est pas un calcul. Restent permis : `bash -c '…'` lisible, `bash f.sh`, `bash < f.sh`, `python3 - <<'FIN' … FIN`, une substitution en argument (`git commit -m "$(cat msg)"`), `… | xargs python3 -m py_compile`.
4. La voie HTTP (W1, `src/empire_harnais/portes/dorsale.py`). L'API du Tableau de la dorsale (`PATCH /api/plugins/kanban/tasks/<id>` appelle `complete_task(force=True)`, plugins/kanban/dashboard/plugin_api.py:594-596, 692-702) est refusée en worker, quel que soit l'outil :
   - le chemin de l'API, décodé (`%xx`, `\/`, barres doublées, segments `.` et `..`, casse), cherché dans le texte brut, dans le texte privé de ses `"`, `'` et `\`, dans chaque mot tel que bash le rend (`portes/rendu.py` : guillemets collés, barre inverse, `$'…'`, accolades, variables posées dans la même commande, sortie connue d'un `printf`, d'un `echo` ou d'un `$((…))`, mots d'un `bash -c`), et dans les chaînes d'un code (jointes par `ast` pour Python) ;
   - un mot que le shell calcule à l'exécution (substitution, variable inconnue) collé à un morceau du chemin (`"http://h$(cat x)/kanban/…"`) ;
   - le port de la dorsale et son jeton (reconnu par l'empreinte publiée), tirés à chaque jugement des relevés `host-*.json` ; le fichier du jeton n'est jamais lu par la porte ;
   - les noms du relevé et du jeton (`portes.tableau.api.marqueurs`), et tout chemin, glob compris, qui désigne le dossier des verrous ou un dossier qui le contient sous la maison (`portes/verrous.py`, glob déployé sur le vrai disque, comparaison sur le volume réel) ;
   - un client réseau (`portes.tableau.api.clients` : curl, wget, http, xh, nc, socat...) dont la cible garde une partie calculée à l'exécution (W1b, `portes/reseau.py`). Le second Contrôleur de W1 a fait passer `curl -X PATCH "http://127.0.0.1:$(echo <port inversé> | rev)$(echo <chemin inversé> | rev)"` et `curl -X PATCH "$(echo <URL en base64> | base64 -d)"`, de même par `tr`, `xxd -r`, `openssl base64 -d`, `sed`. Le doute refuse : toujours si la méthode n'est pas établie GET ou HEAD ; en GET, si l'hôte est calculé ou désigne la boucle locale (`GET /` de la dorsale sert son jeton). Un GET vers un hôte écrit hors de la boucle locale passe (`curl "https://pypi.org/simple/$P/"`) ; une valeur d'en-tête, de corps ou de sortie calculée ne compte pas. Refusés aussi : `xargs` qui lance un client, une redirection `/dev/tcp/` vers la boucle locale ou un hôte calculé, et un interpréteur dont le code fait des requêtes (`urllib`, `requests`, `socket`, `fetch`...) quand la commande calcule des données à l'exécution ou lui passe un tuyau ;
   - **seconde reprise de W1b**, deux voies du même ordre. La substitution de processus : bash rend `<(…)` en un chemin `/dev/fd/N` que le client lit à l'exécution (`curl -s -K <(echo "url = $(echo <URL en base64> | base64 -d)") -X PATCH`, `wget -i <(…) --method=PATCH` ont passé dans un vrai worker). Le découpage du garde coupait la commande à `<(` et le client perdait sa cible ; `portes/rendu.py` masque désormais `<(…)` et `>(…)` comme `$(…)`, le mot est calculé et les commandes du dedans sont rendues. L'URL que curl calcule lui-même : son globbing (`[47900-47999]`, `kanba[n-n]`, `{a,b}`, sauf `-g`/`--globoff` ; une adresse IPv6 entre crochets n'en est pas un) et un `--expand-url "{{v}}"` dont la variable est lue dans un fichier. Une telle URL de la ligne de commande, ou d'un fichier lu par `-K`, compte comme calculée (refus vers la boucle locale et hors GET), et tout glob de curl est déployé (4096 adresses au plus par texte) avant de chercher le chemin et le port (`portes/globs_curl.py`). Preuves par curl 8.7.1 sur des URL `file://` : `[source privée]`, et par bash 3.2 : `[source privée]` ;
   - `read_file` et `search_files` sur ce dossier (`portes.lectures`), et `search_files` qui l'atteint par son `file_glob` (W1b, `verrous.fouille`). **Corrigé à la reprise W1b** : la première passe disait que `search_files` sur la maison entière ne livrait pas le jeton. C'est faux. rg saute les dossiers cachés (tools/file_operations_search.py:614), mais Hermes lui passe `file_glob` en `--glob` (1066-1067), et un glob qui désigne un dossier caché l'y fait entrer : `{"pattern": "^[0-9a-f]{64}$", "path": "~", "file_glob": "*"}` a rendu le jeton dans un vrai worker. La porte refuse donc, depuis la maison ou plus haut, un `file_glob` qui désigne chaque dossier caché du chemin des verrous et l'un de leurs fichiers (jeton ou relevé), et toute recherche quand aucun dossier caché ne les sépare de la racine fouillée. Joué contre le vrai rg 15.2.0 (celui que Hermes embarque) sur 18 globs : la porte refuse exactement ceux qui font lire un fichier des verrous (`[source privée]`). Un `path` qui n'existe pas est jugé morceau par morceau (Hermes le coupe aux virgules ou aux blancs, `_try_multi_path_search`, 548-596), et `~utilisateur` est développé (tools/file_operations.py:524-533). La recherche de noms (`target: files`) ne rend que des chemins : elle passe.
   - **le terminal, depuis la seconde reprise de W1b** (`portes/fouilles.py`). La phrase des passes précédentes, « ses dossiers cachés ne sont lus que nommés », était fausse pour le terminal : `grep -rhoE '^[0-9a-f]{64}$' ~` a rendu le jeton dans un vrai worker. Joué par les vrais outils sur une fausse maison (`[source privée]`) : grep entre dans les dossiers cachés avec `-r`, `-R`, `--recursive`, `-d recurse` ; rg les saute, sauf `--hidden`, `-.`, `-uu` ou un `--glob` qui les désigne (`-u` seul ne suffit pas) ; find y entre toujours. La porte refuse, en worker, une telle lecture dont une racine (`~`, `/`, `$HOME`, `.` après un `cd ~` écrit dans la même commande, un glob déployé) contient le dossier des verrous et l'atteint : grep récursif (sauf un `--include` qui ne désigne aucun de ses fichiers), rg qui entre dans les dossiers cachés (chacun de ses globs jugé seul comme un `file_glob`, `RIPGREP_CONFIG_PATH` lu ou, posé dans la commande, compté comme inconnu), find avec `-exec`, `-execdir`, `-ok`, `-okdir`, ou dont la liste part vers un lecteur (`| xargs`, `| while read`, `$(find …)`, `<(find …)`), sauf `-maxdepth` trop court ou des `-name` qui n'en désignent aucun fichier. Une racine calculée à l'exécution (`"$(cat d.txt)"`, les arguments d'un `xargs`) est refusée par le doute. Restent permis : `grep -r x .` dans l'espace de la carte, `rg x ~`, `find ~ -name '*.py'` (des noms à l'écran).
   Hermes dit que lire ce jeton est un indice, et non une preuve, d'être le même utilisateur du système (« evidence of, not proof of, same-OS-user authority », gateway/host_rendezvous.py:441-448) : un worker le lit, d'où le refus.
5. Les scripts lancés (W1, `portes/scripts.py`, `portes/lecture.py`) : lus avant de partir et jugés par ces mêmes lectures, comme une commande ou un code, jusqu'à `portes.tableau.scripts.profondeur_max` imbriqués. Y compris le script lu sur l'entrée (`python3 - < f.py`), ce que les lanceurs de tâches exécutent sans que la commande le nomme (`portes/lanceurs.py`, `lanceur_make.py`, `lanceur_git.py` : `conftest.py` et fichiers de test de pytest, recettes du Makefile, scripts de `package.json`, alias `!`, clés de commande et crochets de git, `system()` et tubes d'awk, `watch`, `curl -K` et `.curlrc`, `wget -i`), les variables qui font lancer un fichier (`BASH_ENV`, `ENV`, `GIT_PAGER`, `PAGER`, `EDITOR`, `NODE_OPTIONS`..., `portes/variables.py`), et, dans un code Python (`portes/executions.py`), le fichier passé à `exec`, `compile`, `runpy.run_path` ou à un chargeur, ou ouvert par `open` ou `Path` dans un code qui appelle `exec`, lu comme du Python quelle que soit son extension (`exec(open('charge.txt').read())`), et la commande de `os.system` ou `subprocess`, rendue au juge. Un code qui lit seulement un fichier de données ne le fait pas lire.

Les appels de `terminal`, `write_file` et `patch` faits depuis `execute_code` repassent par ce crochet (tools/code_execution_rpc.py:30).

**Limite exacte** (seconde reprise W1b, 29/10). Une lecture statique ne voit pas ce qu'un programme calcule lui-même. Passent donc encore, en worker :

- le calcul fait dans le code d'un interpréteur : chaînes concaténées ou décodées (`'kan'+'ban'`, base64, `chr`), `subprocess.run(['her'+'mes', …])`, le port trouvé en sondant la boucle locale et le jeton tiré de `GET /` de la dorsale, un chemin des verrous bâti morceau par morceau, une URL qu'un code lit dans un fichier (`execute_code`, ou un `python3 -c` sans donnée calculée par le shell ni tuyau) ;
- un client réseau absent de `portes.tableau.api.clients`, ou copié sous un autre nom (`cp /usr/bin/curl ./c`) ; un GET calculé vers un nom d'hôte écrit qui mène à la boucle locale (un GET ne change pas le Tableau) ; un client lancé par `find -exec`, `parallel` et les autres lanceurs d'arguments que `xargs` ; un lien vers la base posé par le code d'un interpréteur (`os.symlink`) ; pour curl, le `.curlrc` et un `config = …` imbriqué dans un fichier `-K` ne passent pas par la porte réseau : le `.curlrc` que désigne `CURL_HOME`, `XDG_CONFIG_HOME` ou `HOME` dans l'environnement de la séance est lu comme un texte, son glob déployé jusqu'à 4096 adresses, mais pas celui que désigne une variable posée dans la commande même (limite 4, plus bas) ; ni une URL globbée de plus de 4096 adresses écrite dans un code ;
- les lectures récursives que `portes/fouilles.py` ne connaît pas : une copie de la maison puis une lecture ailleurs (`cp -R ~ x`, `rsync -a ~ x`, `tar c ~`, `zip -r`, `ditto`), `ag -u`, `ack`, `fd -H -x`, `git grep --no-index`, un code qui parcourt la maison (`os.walk`), une liste de `find -fprint` relue plus tard. Faux positifs assumés au nom du doute : `grep -r x "$(pwd)"` (racine calculée), `find ~ -exec ls {} +`, `rg --files --hidden ~` (des noms seulement) ;
- les lanceurs non lus : `just`, `task`, `rake`, `invoke`, `nox`, `tox`, `poe`, les scripts de `pyproject.toml` (`pdm run`, `hatch run`), `npx`, `cargo`, `go run`, `deno task`, gradle ; les dépendances installées (`node_modules` et leurs scripts d'installation) ; `include.path` de git et `GIT_CONFIG_*` ; `PYTHONPATH`, `PERL5OPT`, `RUBYOPT`, `LD_PRELOAD` ;
- un module importé hors du dossier, un `require` de JavaScript, un programme compilé ;
- un script changé par un processus de fond entre le jugement et le lancement.

### Les limites écrites de J1 (paquet L, 29/10)

Le dernier Contrôleur de W1b (`[source privée]`) a fait passer quatre voies du terminal. La course aux voies du shell est arrêtée (fiche `[source privée]`, choix A du Monarque) : ces voies s'écrivent ici, avec ce qui les tient. Chacune est rejouée sur l'arbre de travail du 29/10 : la porte la laisse passer, et le même geste écrit en une seule commande est refusé (`[source privée]`). Ce que font les vrais outils de ce Mac est relevé sur une fausse maison (`[source privée]` : bash 3.2.57, rg 15.2.0, curl 8.7.1).

1. **Le dossier de la séance, d'un appel à l'autre.** La porte juge un chemin relatif depuis le dossier de la séance, `ctx.session_cwd()` (`portes/hermes.py:51-56`, `portes/appel.py:85-92`). Ce dossier est celui que la séance déclare, et un `cd` ne le change pas (hermes_cli/plugin_session.py:33-40 ; agent/runtime_cwd.py:47-54). Hermes, lui, enregistre après chaque commande le dossier où elle a fini (tools/terminal_tool_result.py:220-224). Il lance la commande suivante dans ce dossier (tools/terminal_tool.py:983-1010, 1030), et ses outils de fichiers y ancrent un chemin relatif (tools/file_tools_paths.py:131-144, 264-278). La porte ne garde rien d'un appel à l'autre. Passent donc `cd ~ && pwd`, puis, à l'appel suivant, `grep -rhoE '^[0-9a-f]{64}$' .`, `cat .local/state/hermes/*/*.token`, ou `read_file` sur `.local/state/hermes/gateway-locks/host-desktop-serve.token`. De même `cd <racine>/kanban && pwd`, puis `echo chantier > current`, qui écrit la base. En une seule commande, ces gestes sont refusés.
2. **`cd` sans argument, `cd -`, des `cd` qui se suivent.** La porte ne retient un `cd` que s'il a un argument, pris comme un chemin (`portes/rendu.py:280-281`) : `cd -` devient un dossier nommé `-`. Elle joint chaque argument au dossier de la séance, sans les composer (`portes/dorsale.py:238-243`). Or bash mène `cd` seul à `$HOME` et `cd -` au dossier d'avant, et il compose `cd ~/projets && cd ..` en `~` (essai). Passent donc `cd && grep -r <motif> .`, `cd && rg --hidden <motif>`, `cd; find . -name '*.token' -exec cat {} +`, `cd - && grep -r <motif> .` et `cd ~/projets && cd .. && grep -r <motif> .`. Avec `cd ~`, les mêmes sont refusés.
3. **rg à plusieurs globs.** La porte juge chaque `-g`, `--glob` ou `--iglob` à part (`portes/fouilles.py:238`). rg les applique ensemble : l'un fait entrer dans le dossier caché, l'autre retient le fichier. Sur la fausse maison, `rg -g '.*' -g '*.token'`, `rg -g '.local' -g 'host-*'` et `rg -g '{.local,*.token}'` ont rendu le jeton ; `-g '*.token'` seul et `-g '.local'` seul n'ont rien rendu. Au terminal, ces trois formes passent la porte, guillemets simples, doubles ou `--glob=`. Le motif `{.local,*.token}` donné en `file_glob` à `search_files` est refusé, comme `rg -g '*'`.
4. **La configuration de curl désignée dans la commande même.** La porte lit le `.curlrc` du premier de `CURL_HOME`, `XDG_CONFIG_HOME` et `HOME` qui en a un, pris dans l'environnement de la séance (`portes/lanceurs.py:282-293`). Une variable posée dans la commande n'y est pas. Passent donc, avec un `./.curlrc` qui nomme l'URL de l'API : `CURL_HOME=. curl -s -X PATCH -d x`, `export CURL_HOME=$PWD; curl …`, `XDG_CONFIG_HOME=. curl …`. curl les lit (man curl, `-K, --config` : « The default config file is checked for in the following places » ; essai : chacun de ces `./.curlrc` a été lu). Le même fichier dans `~/.curlrc`, ou désigné par la `CURL_HOME` ou la `XDG_CONFIG_HOME` de la séance, est refusé. Fait relevé par l'essai : curl 8.7.1 de ce Mac lit `$XDG_CONFIG_HOME/.curlrc`, et non le `curlrc` sans point que nomme son manuel.
5. **`write_file` et `patch` à chemin relatif sont refusés par prudence.** Hermes ancre un tel chemin sur le dossier que le terminal a enregistré (point 1), lu avec le `task_id` de l'appel (`get_session_cwd(task_id)`, tools/file_tools_paths.py:131-144). Le crochet reçoit ce `task_id` (hermes_cli/plugins.py:1941-1961 ; model_tools.py:651-653, 776-781). Mais `Portes.pre_tool_call` le laisse dans la charge (`portes/crochet.py:108-126`), et `Appel` n'a pas de champ pour lui (`portes/appel.py:47-53`). La base de Hermes n'est donc jamais lue (`portes/fichiers.py:179-184` ; `registres/resolution.py:109-115, 130-132`). Tout chemin relatif est refusé, en worker ou non, et le message dit d'écrire le chemin absolu (`portes/fichiers.py:61-65, 292-293` ; `tests/portes/test_fichiers_relatifs.py`). C'est voulu tant que le `task_id` n'est pas branché : sans lui, un `cd` fait au terminal déplacerait l'écriture hors du regard de la porte, comme au point 1. Le brancher touche `portes/appel.py` et `portes/crochet.py` : c'est au pilote de le confier.

**Ce qui les tient en J1 : pas de terminal ni d'`execute_code` pour un worker sous les portes, dans l'installation de production, sauf une carte.** Le 30/10, de 9 h 19 min 12 s à 9 h 19 min 55 s, `poste-essai` a porté `[file, terminal]` sous les portes, pour la carte de R64 de la seconde démonstration (point 3 de la liste ci-dessous). Dans les Hermes isolés des essais, des workers sous les portes ont eu un terminal à dessein, pour éprouver ses refus (`[source privée]`). Écrit le 30/10 (X02), sur le relevé de la recette rejouée (`[source privée]`, R02, manque 2).

- Les outils d'une carte valent `platform_toolsets.cli` plus `kanban` (gateway/session_kanban.py:69 ; hermes_cli/tools_config.py:578-588). Le seul profil de production mis sous les portes en J1, `poste-essai` (démonstrations du 29/10, `[source privée]`), reçoit `[file]` avant toute carte (`[source privée]`, `[source privée]`) : `read_file`, `write_file`, `patch`, `search_files` (toolsets.py:122-126). `terminal` et `process_manage` forment le jeu `terminal`, `execute_code` le jeu `code_execution` (toolsets.py:102, 155).
- Sans terminal, rien ne déplace le dossier enregistré de la séance : seul le terminal l'écrit après une commande (tools/terminal_tool_result.py:220-224), et les outils de fichiers ne le remplissent que s'il manque (tools/file_tools.py:345-349). Les voies 1 à 4 passent toutes par le terminal. La voie 5 refuse les chemins relatifs de `write_file` et `patch`. Ceux de `read_file` et `search_files` se jugent depuis le dossier de la séance : sans terminal, c'est aussi la base où Hermes les ancre (tools/file_tools_paths.py:131-144 ; gateway/session_policy.py:467-468).
- **L'exception, jouée le 30/10** : la carte de R64 de la seconde démonstration (`t_a639788c`, board `chantier`), sous les plugins `[empire, empire-observateur]` (`[source privée]`). `poste-essai` a reçu `[file, terminal]` à 9 h 19 min 12 s (`[source privée]`) ; la carte a tourné de 9 h 19 min 14 s à 9 h 19 min 36 s (`[source privée]`) ; la carte suivante a remis `[file]` à 9 h 19 min 55 s (`[source privée]`). Le terminal est donc resté ouvert 43 secondes, dont 22 de carte.
  - Ce qui tenait : la carte, hors patron, était bornée (`--max-runtime 5m --max-retries 1`, `[source privée]`) ; sa consigne ne lançait que `echo`, et les approbations du profil restaient à `deny`, sans liste blanche, selon la procédure (`[source privée]`) ; le crochet de l'irréversible a bloqué le `terminal` (`irreversible bloque terminal`, `[source privée]`) ; les relevés du pilote pendant la carte n'ont fait que lire, sans modèle (`[source privée]`). Le worker, lui, tournait sur un modèle (`--model`, `[source privée]`).
  - Ce qui ne tenait pas : pendant ces 43 secondes, les voies 1 à 4 étaient ouvertes à un worker qui se serait écarté de sa consigne. Aucune preuve ne dit qu'il l'a fait, ni qu'il ne l'a pas fait, au-delà du flux et du relevé de la carte (`[source privée]`).
- Au 29/10 au soir, aucun profil de production ne porte `empire` : ni `~/.hermes/plugins/` (`default`), ni les dossiers `plugins` de `chasseur`, `juriste` et `poste` (relevé en lecture).

**Au jalon qui donnera un terminal à un worker** (la relève, J3) : la dorsale Docker de Hermes. La doc l'annonce ainsi :

- terminal, fichiers et `execute_code` passent par `docker exec` dans un conteneur (website/docs/user-guide/configuration.md:362-366, « Docker Backend » ; website/docs/user-guide/features/tools.md:117-127) ;
- un dossier de l'hôte n'y entre que monté : `docker_volumes`, et `docker_mount_cwd_to_workspace`, faux par défaut (configuration.md:379, 387, 650-656, 736-753) ;
- `docker_network: false` coupe le réseau (`--network=none`, configuration.md:393).

Non établi, à éprouver à ce jalon : la liste des montages que Hermes pose lui-même (configuration.md:427, 647), et si la dorsale du Desktop, à l'écoute sur la boucle locale de l'hôte, se joint depuis un conteneur au réseau ouvert.

**La parade pour une carte comme celle de R64** (X02, 30/10 ; décrite, pas jouée). Deux voies :

- **Une carte de R64 sans terminal.** La preuve de R64 n'a pas besoin du terminal : il lui faut un outil natif que la table de l'irréversible classe, et le crochet qui le bloque avant qu'il parte (`pre_tool_call`, voie de veto, plus bas). Par exemple `message_agent`, de la classe `message_agent`, approbateur le Monarque (`src/empire_harnais/irreversible/defauts.yaml:18-22` à `08f33f1`). Le worker garde alors `[file]` et ce seul outil.
- **La dorsale Docker de Hermes**, décrite ci-dessus, pour une carte qui a vraiment besoin d'un terminal.

Docker est présent sur ce Mac : `command -v docker` rend `/usr/local/bin/docker` (30/10 vers 18 h 18 ; non lancé). L'essai isolé de la parade : en J2 (le détail de l'option « Proportionner », fiche `[source privée]`, « La recommandation du pilote », point 2 ; un texte du pilote, pas une parole du Monarque).

**Le filet, depuis W2 (`85e96df`, conforme).** Une clôture hors de l'outil d'une carte prise par un worker est rattrapée par l'observateur : le vrai gestionnaire du PATCH du tableau de bord (`force=True`) clôt deux cartes prises par un vrai `dispatch_once`, et l'observateur écrit une fiche et une carte fille (`tests/observateur/test_hors_outil.py:78-86`, scénario `tests/observateur/scenarios.py:254-270`). Seule une clôture sans worker en cours compte comme humaine. Un blocage, une réassignation ou un commentaire faits par une voie que la porte ne lit pas ne sont rattrapés par rien en J1.

**6. La clôture hors séance de worker** (X02, 30/10 ; relevé entier, sources comprises : `[source privée]`). Un agent qui n'est pas le worker de la carte (l'orchestrateur, une routine) peut la clore. La porte du Tableau ne juge qu'en séance de worker (`portes/crochet.py:53-54`, `portes/tableau.py:1-4`). Hermes n'écrit en base ni la séance ni le profil de qui clôt : la ligne `completed` de `task_events` porte la carte, le run et un résumé (hermes_cli/kanban_db.py:1845-1853, 2837-2859) ; une carte sans run actif reçoit un run fabriqué, au nom de son assigné (kanban_db.py:1938-1972). L'observateur classe donc « humaine », sans fiche ni carte fille, toute clôture d'une carte prête, bloquée ou en relecture (le blocage et la relecture closent le run, kanban_db.py:3205, 3370-3374 ; `observateur/cloture.py:56-64`). Voie par voie :

| Voie | Ce qui la juge, ou pourquoi rien |
| --- | --- |
| H1. L'outil `kanban_complete` d'une séance hors worker (profil qui porte le jeu `kanban`, tools/kanban_tools.py:84-102) | La porte de clôture, en worker ou non (`portes/crochet.py:45-54`, `portes/cloture.py:52-75`), sur un profil qui porte `empire`. Hermes refuse lui-même la carte d'un worker vivant (`LiveClaimError`, tools/kanban_tools.py:764-768) |
| H2. `hermes kanban complete` au terminal de cette séance | Rien : pas de porte hors worker. `--force` clôt aussi la carte d'un worker vivant (hermes_cli/kanban.py:922-929) ; l'observateur ne rattrape que la carte dont le run était pris (« hors_outil ») |
| H3. `execute_code` de cette séance (sous-processus, appel Python, HTTP) | Rien, comme H2. Que le processus du code lance le crochet de fin de carte : non établi |
| H4. Une routine d'agent (`cron`) | Comme H1 à H3 selon l'outil : elle tourne hors contexte de worker (cron/scheduler.py:2403, 2417 ; agent/delegation_context.py:59-69) |
| H5. Une routine sans agent (`no_agent`) | Rien : un script, sans `pre_tool_call` (cron/scheduler.py:1522-1548, 2270-2271) ; rattrapage comme H2 |
| H6. Un script lancé hors de Hermes | Rien, comme H5 |
| H7. L'API HTTP de la dorsale (`PATCH …/tasks/<id>`, `force=True`, plugins/kanban/dashboard/plugin_api.py:593-596) | Refusée en worker (lecture 4). Hors worker, rien ; l'observateur rattrape la carte dont le run était pris (« Le filet », ci-dessus) |
| H8. Une écriture SQL directe dans `kanban.db` | Rien : sans `complete_task`, aucune ligne `task_events` ; ni porte ni rattrapage ne la voient |

**Rien de cela n'est tenu en production** : aucun profil en service ne porte `empire` (plus haut), et l'observateur n'y tourne pas seul. **Quand ce sera tenu.** L'essai isolé de la porte hors worker et du rattrapage par l'observateur : en J2 (le détail de l'option « Proportionner », fiche `[source privée]`, « La recommandation du pilote », point 2 ; un texte du pilote). La part en production, les refus par la ligne de commande et par l'API avec le plugin `empire` en service : en J3. Question A posée au Monarque le 30/10 : « Question A du planificateur. La part en production de R02 : les refus de la porte du Tableau par la ligne de commande et par l'API n'ont été vus qu'en essai isolé. En production, ils supposent le plugin empire en service. Où la place-t-on ? » Sa réponse : « En J3, avec R37 (Recommandé) » (`[source privée]`, « Les questions au Monarque »). La porte hors worker de H2, H3, H5 à H8 n'existe pas à `08f33f1`, et J1 ne la construit pas.

## Le tableau des portes

Le tableau de P0 à P9 est rendu dans le skill, `skills/patron/references/portes.md`, depuis `src/empire_harnais/patron/contrats.yaml` (`empire patron generer-skill skills/patron`). Sous chaque porte de P1 à P9, deux lignes de J2 :

- « Tenue par » : le crochet `pre_tool_call` du plugin `empire` ; pour P4 et P7, aussi le second avis du Contrôleur (son routage et son verdict sont au paquet A3) ;
- « Le test du crochet » : `tests/portes/test_j2_tableau_portes.py::test_porte_bute_par_le_crochet[Px]`, qui fait buter la porte par `Portes.pre_tool_call` sur le Tableau d'essai.

Le juge du goal mode n'est compté pour aucune porte : il laisse passer la clôture quand il est injoignable (website/docs/user-guide/features/kanban.md:730 du Hermes installé). Il reste en appui. `contrats.incoherences` refuse une porte de P1 à P9 tenue au barreau `consigne` ou `juge`, quelle que soit `patron.barreau_minimal` : ce réglage ne baisse jamais le plancher sous `crochet`.

Les gardiens (R94). La table vient de `patron.gardiens`. Le crochet juge `kanban_complete` d'une carte du patron (`src/empire_harnais/portes/gardiens.py`) :

| Porte | Gardien | `kanban_complete` refusé |
| --- | --- | --- |
| P4 (étape 7) | `controleur` | par tout profil autre que celui du Contrôleur (`profils.controleur`, sinon `controleur`) |
| P7 (étape 10) | `controleur` | de même |
| P8 (étape 11) | `monarque` | toujours : un appel d'outil vient d'un agent, jamais du Monarque |

Le refus nomme la porte, le gardien attendu et le profil qui appelle, celui de l'adaptateur (`hermes.profil()`). Il s'inscrit sur la carte et va au flux sous la porte `gardien` : il ne compte pas au tour réel de la porte d'étape. `kanban_request_review` n'est pas jugé par les gardiens : c'est la voie de P4 et P7 vers le Contrôleur. Les autres gardiens (l'orchestrateur, le général pilote, un script) ne sont pas jugés en J2. Limite : la fermeture de P8 par le Monarque, le Monarque, passe hors des outils d'agent ; la façon dont Hermes nomme son auteur s'établit dans B1.

## Le gel du critère

L'en-tête `patron:` d'une carte nomme ses critères gelés par deux clés, l'une avec l'autre :

```yaml
---
patron:
  etape: 9
  niveau: operation
  criteres: /chemin/absolu/des/criteres.md
  criteres_empreinte: <le SHA-256 des octets du fichier, 64 caractères hexadécimaux>
---
```

Le fichier des critères est écrit par un autre que l'exécutant. Aucun outil du Tableau ne réécrit le corps d'une carte (tools/kanban_tools.py:1295-1310) : la porte garde donc ce fichier. Trois comportements (`src/empire_harnais/portes/gel.py`) :

1. L'une sans l'autre, un chemin relatif, ou une empreinte d'une autre forme : `entete_de_carte` lève `EnteteInvalide`, et la clôture est refusée comme pour tout en-tête malformé.
2. En séance de worker de cette carte (`HERMES_KANBAN_TASK` est son identifiant), `write_file` et `patch` (chaque opération V4A, `Move` et `Delete` compris) qui touchent le fichier des critères, sous les formes que juge `portes/fichiers.py`, sont refusés par la porte `gel`. Le refus nomme le chemin, s'inscrit sur la carte et va au flux. Le même appel hors séance de worker, ou par le worker d'une carte qui ne nomme pas ce fichier, n'est pas jugé par cette porte. Une base du Tableau illisible, ou un en-tête malformé de la carte du worker, ferme la porte.
3. `kanban_complete` et `kanban_request_review` de cette carte sont refusés si le fichier manque ou si son SHA-256 diffère de `criteres_empreinte`, et le refus le dit. Égal, cette porte ne refuse rien.

## La sortie impossible

Une sortie d'étape peut dire « impossible, voici pourquoi » :

```yaml
---
etape: 9
niveau: operation
sources: [la pièce qui le montre]
impossible:
  raison: pourquoi l'étape ne peut pas rendre sa sortie
  preuve: le fichier cité, ou la commande qui reproduit
---
```

`empire patron controle-etape` l'accepte à toute étape de 1 à 12, sans les champs de l'étape ni ses outils. `raison` et `preuve` sont deux textes non vides ; sinon, le manque nomme le champ. Les mentions interdites restent refusées. Les portes `gel`, `garde`, `tableau`, `redacteur` et les gardiens jugent comme pour toute clôture.

Sans pénalité, devant trois juges, pourvu qu'elle soit jointe comme toute sortie (la forme unique, plus haut) :

1. la porte de clôture ne refuse rien pour cette sortie, et le tour n'est pas jugé (absent, faux, ou au-delà de la borne) : ni ligne `bloque` au flux, ni commentaire ;
2. l'observateur, après la clôture, la lit dans sa copie jointe et rend « conforme » : aucune fiche au registre, aucune ligne `sans_artefact` au flux ;
3. la reprise ne part donc pas : aucune carte fille, aucun worker relancé.

Une sortie absente, illisible ou non jointe, ou à `raison` ou `preuve` vide, reste refusée par la porte ; une clôture passée hors de la porte est reprise par l'observateur (fiche et carte fille).

## Les limites écrites de J2

1. Une écriture du fichier des critères par une voie que la porte `gel` ne voit pas (le terminal, `execute_code`, une séance hors worker) n'est vue qu'à la clôture, par l'empreinte.
2. Une carte jamais présentée à la clôture ne montre sa porte que par l'étape de son en-tête et le tableau des portes. Qu'un crochet inscrive sa porte sur une carte dès sa création n'est pas établi en v0.22.5 : quand `kanban_create` est jugé, la carte n'existe pas encore.
3. La porte hors séance de worker (voies H2, H3, H5 à H8, plus haut) n'existe pas en J2. Le Monarque l'a placée en J3, avec R37, à la question 6 de J2 (`[source privée]`).

## La voie choisie : `pre_tool_call`

C'est la voie de veto native (hermes_cli/plugins.py:143). Un rappel qui lève ou dépasse son délai y est bloqué (hermes_cli/plugins_dispatch.py:276-293), et un veto l'emporte sur toute autre directive (plugins.py:1946-1951). Les intergiciels (`register_middleware`, kinds `tool_request` et `tool_execution`) sont écartés : un intergiciel qui lève est sauté et l'appel continue (hermes_cli/middleware.py:200-210 ; model_tools.py:753-762). Une porte y serait ouverte par sa propre panne. Un plugin peut enregistrer plusieurs rappels du même crochet (plugins.py:943-965) : l'irréversible (B5) aura le sien, branché par I2.

Le crochet est appelé sur toutes les voies d'outil de l'agent, serveur MCP de Hermes compris (agent/transports/hermes_tools_mcp_server.py:106 ; model_tools.py:776-790).

## La pile visible et le flux

À chaque refus :

1. le message de blocage devient le résultat de l'outil : la porte, la carte, la liste de ce qui manque ;
2. la porte s'inscrit sur la carte par un commentaire natif (`kanban_db.add_comment`, hermes_cli/kanban_db.py:1670-1685), d'auteur `empire-portes`. Il reste visible (`hermes kanban show`), entre dans le contexte du prochain worker (`build_worker_context`, 3899-3903) et dans la séance en cours (tools/kanban_tools.py:617-660) ;
3. une ligne va au flux : `type: porte`, `statut: bloque`, `source: pre_tool_call`, avec la porte, la carte, l'étape, le board, l'outil et le profil. Jamais ce qui manque.

Un flux ou une inscription en échec ne rouvre jamais la porte : le message le dit.

## La panne ferme la porte

Une panne ferme la porte, sauf pour la clôture d'une carte hors patron, qui ne bloque jamais. Ce qui passe en panne, exactement :

- **Harnais introuvable au chargement** (`plugins/empire/__init__.py`, `Panne`). Le plugin enregistre quand même son crochet. Pour `kanban_complete` et `kanban_request_review`, il lit d'abord la carte visée (`task_id`, sinon `HERMES_KANBAN_TASK`) par Hermes seul : `kanban_db_connect.connect_closing(board=…)` puis `kanban_db.get_task`, la voie de l'outil (tools/kanban_tools.py:312-332). Le `board=` reste épinglé en worker (hermes_cli/kanban_db.py:553). La carte passe si elle est lue et qu'aucune ligne de son corps ne porte `patron:` (citée ou non, indentée ou non : le motif `CLE_EGAREE` du patron). Illisible, inconnue, ou portant `patron:`, elle est refusée. Tout autre outil gardé est refusé en nommant la cause : `kanban_request_changes`, `kanban_create`, `write_file`, `patch`, et `terminal`, `execute_code` en séance de worker.
- **Réglages illisibles** (`Portes._panne_reglages`). Même règle, avec le harnais : la carte est lue sans réglages (`lire_carte`, puis `entete_de_carte`). Lue et hors patron, elle passe. Illisible, inconnue ou d'en-tête malformé, elle est refusée. Les autres outils gardés, d'après les défauts du module, sont refusés.
- **Base illisible ou erreur du harnais en jugeant** : l'appel gardé est refusé, la panne dite, une ligne `porte: panne` va au flux.
- Un outil hors des portes n'est jamais bloqué, même en panne.

Le prix de cette règle : en panne, `kanban_request_review` d'une carte hors patron passe sans le contrôle du garde sur le relecteur (Q48). La seconde couche de la parade (`kanban.dispatch_profiles`, plus bas) reste alors le seul filet contre un relecteur garé.

## Q48 : un plugin peut-il empêcher le dispatcher de réclamer la carte d'un profil garé ?

**Impossible, voici pourquoi.**

- `kanban_task_claimed` part après l'écriture de la prise (`claim_task`, hermes_cli/kanban_db.py:2170-2202, crochet en 2201), et sa valeur de retour est ignorée : `_fire_kanban_lifecycle_hook` avale tout (kanban_db.py:153-162 ; plugins.py:157-161, « returns ignored »).
- Aucun intergiciel ne couvre la prise : les seuls sont `tool_request`, `tool_execution`, `llm_request`, `llm_execution` (hermes_cli/middleware.py:19-26).
- Le dispatcher ne regarde pas le marqueur `gateway.parked` : il lance toute carte dont le profil existe (`_profile_exists_fn`, hermes_cli/kanban_db_dispatch.py:1695-1720, appliqué en 2077-2079).

Éprouvé dans le Hermes isolé (`[source privée]`) : profil `gare` garé, carte assignée à lui sur `default`. Un tic à blanc la lance. Un plugin qui rend un veto sur `kanban_task_claimed` est bien appelé, et la carte passe pourtant `running`.

**La parade retenue**, en deux couches :

1. Les portes refusent toute assignation d'agent d'une carte de production vers un profil d'essai ou garé (`kanban_create`, `kanban_request_review` y compris sans `reviewer`, `kanban_request_changes`).
2. Pour les assignations hors agent (le Monarque, la ligne de commande, le tableau de bord) : l'allowlist native `kanban.dispatch_profiles` du `config.yaml` du profil qui dispatche (kanban_db_dispatch.py:1723-1760 ; website/docs/user-guide/features/kanban.md:1015). Fermée par défaut dès qu'elle est posée, elle ne liste que les profils en service. Une carte d'un autre profil reste `ready` et reçoit un `skipped_nonspawnable`. Éprouvé dans le Hermes isolé : avec l'allowlist, la même carte n'est plus lancée.

Garer un profil, c'est donc aussi le retirer de cette liste. Poser la liste en production touche la configuration racine : c'est un geste du pilote, à une relève. Rien n'est appliqué ici.

## La garde des cartes d'essai (B1, M1)

Q48 garde la production des profils d'essai. Cette règle garde l'inverse : une carte qu'un profil hors service pose sur un profil en service (B1-4, risque K4). Le code : `src/empire_harnais/portes/assignation.py` et `src/empire_harnais/garde/regles.py` (`verifier_carte(..., appelant=...)`).

**La règle.** La porte `garde` juge `kanban_create`, `kanban_request_review` et `kanban_request_changes`. Le profil visé est celui que calcule déjà la porte d'assignation. Pour une création, c'est `assignee` (tools/kanban_tools.py:1099-1101, 1134). Pour une demande de revue, c'est `reviewer`, sinon le relecteur du dernier `changes_requested`, que Hermes reprend (hermes_cli/kanban_db.py:3317-3325, 3391-3404). Pour une demande de changements, c'est l'exécutant du dernier `review_requested` (tools/kanban_tools.py:919-929 ; kanban_db.py:3438-3459). Quand le profil visé est dans `garde.profils_en_service` et que le profil appelant n'y est pas, l'appel est refusé, quel que soit le board : de production, `chantier`, `banc-b1` ou implicite. Les noms se comparent par `normaliser_profil` (`src/empire_harnais/garde/reglages.py`), comme le garde : ` Default ` est `default`.

**Le refus.** Il est de la porte `garde`, comme ceux de Q48. Son message nomme le profil appelant, le profil visé et `garde.profils_en_service`. Il va au flux comme les autres refus (`type: porte`, `porte: garde`, `statut: bloque`, l'outil, le profil appelant). Il s'inscrit sur la carte du worker pour une création, sur la carte visée sinon. Le journal du garde porte une ligne `verdict: refuse` au motif `carte_essai_vers_service`, avec des noms seulement. Un appel que Q48 refuse aussi porte les deux motifs, sur la même ligne. Sur un board implicite, le motif s'ajoute à celui de la cible implicite.

**Ce qui passe.** Un appelant en service n'est jamais refusé par cette règle ; Q48 juge comme avant. Un profil visé hors de la liste (`controleur`, `default-essai`, un nom qui n'est pas un profil) passe. Une demande de revue sans relecteur ni précédent n'assigne personne : elle passe. `verifier_carte(board, assigne, reglages)` sans appelant (le garde en ligne de commande, l'observateur, leurs tests) rend le verdict de Q48 seul.

**Les trois sources du profil appelant.** L'adaptateur natif le lit par `hermes_cli.profiles.current_profile_name` (hermes_cli/profiles.py:2053-2071). Dans l'ordre : le foyer surchargé d'une passerelle multiplexée (un tic de cron, un tour routé) ; sinon l'épingle `HERMES_PROFILE_NAME` ou `HERMES_PROFILE`, que le dispatcher pose sur ses workers (hermes_cli/kanban_db_dispatch.py:2853-2855) ; sinon le nom tiré du `HERMES_HOME` du processus (profiles.py:2036-2050).

**Une lecture impossible ferme la garde.** Sur sa voie d'échec, Hermes rend l'argument de défaut (profiles.py:2068-2071). L'adaptateur passe `None` et lève `ProfilIllisible` : il ne remplace jamais un échec par `default`, qui est un profil en service. La porte d'assignation prend l'exception elle-même, hors de la voie de panne. Une lecture qui lève, ou qui rend un texte vide, `None` ou autre chose qu'un texte, compte hors de la liste : une carte vers un profil en service est refusée, le message dit « profil appelant illisible » et nomme le profil visé ; une carte vers un autre profil passe. Les autres portes qui lisent le profil se ferment aussi : une lecture qui lève passe par la voie de panne (« La panne ferme la porte ») ; une lecture qui ne rend pas un nom n'est ni le rédacteur déclaré d'un registre, ni le gardien d'une porte.

**Les limites écrites.**

1. Une création ou une réassignation par la ligne de commande (`hermes kanban create`, `assign`, `reassign` : hermes_cli/kanban.py:335, 576, 612), un script, l'API ou le tableau de bord n'est pas un appel d'outil : aucun crochet ne la voit. Un crochet `pre_tool_call` ne reçoit que les appels d'outil d'un agent (hermes_cli/plugins.py:1941-1961), et la doc nomme la ligne de commande comme la voie des scripts et du cron (website/docs/user-guide/features/kanban.md:34, 939). Ce qui reste : la garde propre aux lanceurs de routine (M2) et la sentinelle de B1.
2. La règle n'agit que sur un profil dont `plugins.enabled` porte `empire` : elle vit dans ce plugin. Un profil sans lui n'est pas gardé. Pour que la garde couvre `controleur`, le contrat de B1 y active `empire`, et lui seul (arbitrage AB1 de la vague A bis, lecture du pilote).
3. `kanban_unblock` et `kanban_link` n'assignent personne (tools/kanban_tools.py:1260-1288) : ils ne sont pas jugés. Aucun outil d'agent n'appelle `assign_task` ni `reassign_task`. Le décomposeur du triage, natif, choisit des assignés sans outil d'agent : il est coupé en production (`kanban.auto_decompose: false`).

## Chaque appel de hermes garde son profil (B1, M10)

Source : le bloquant B1 de la porte P4 de B1 et ses cas semblables. Le code : `src/empire_harnais/garde/profil_hermes.py`.

**La raison.** Hermes lit `-p <profil>` (ou `--profile`) avant tout et pose `HERMES_HOME` par `resolve_profile_env` (hermes_cli/main.py:593-662, v0.22.5). Sur une exception imprévue, il écrit « Warning: profile override failed (...), using default » et rend sans toucher `HERMES_HOME` (main.py:652-655). Un profil collant disparu donne « Error: Saved profile '...' no longer exists » (main.py:645). L'appel garde alors le `HERMES_HOME` qu'il a reçu. Avant M10, la relève le posait sur la racine et les sept autres lanceurs héritaient de celui de l'appelant : un appel qui nomme `-p default-essai` pouvait écrire dans `default`, sans bruit, et souvent avec un code 0.

**La garde.** `profil_hermes` donne deux fonctions, et chaque appel de hermes du harnais passe par elles.
- `environnement(argv, racine, base)` rend une copie de `base` sans aucune variable `HERMES_*` héritée. Elle pose `HERMES_HOME` sur le foyer du profil que nomme `argv` : `<racine>/profiles/<profil>` pour `-p <profil>`, `--profile <profil>` ou `--profile=<profil>`, la racine pour `default` ou sans profil nommé. Le nom se lit comme Hermes le lit (main.py:475-515). Le repli de Hermes retombe donc sur le profil nommé.
- `verifier(profil, sortie, erreur)` lève `ProfilIncertain` quand la sortie ou l'erreur porte « profile override failed » ou « Saved profile », quel que soit le code de retour. Son message nomme la marque et le profil, jamais l'argv ni le reste de la ligne.

**Les huit lanceurs.** La racine est `chemins.hermes`.
1. `releve/operations.py` : `lancer_hermes` ; un appel marqué lève `Echec`.
2. `controle/routine.py` : la routine d'A3 ; un appel marqué est un échec, code 1, et le curseur s'arrête avant la carte.
3. `lanceurs/signaux.py` : le signal de R69 ; code 1, la clé n'entre pas dans `posees.json`.
4. `lanceurs/echantillonnage.py` : il lance par la routine d'A3, qui le garde ; code 1, le curseur n'avance pas.
5. `observateur/actions.py` : un appel marqué lève `ErreurHermes`. `HERMES_KANBAN_HOME` reste posé sur `chemins.hermes`.
6. `playbooks/executer.py` : un appel marqué lève `ErreurExecution`.
7. `pulse/releve.py` : un appel marqué devient une commande en échec (`defaut_de_capture` la dit illisible).
8. `routines/relais.py` : le relais ne lance pas hermes. Il lance le script d'origine, qui peut le faire. L'origine tourne avec `HERMES_HOME` sur son foyer (`<foyer>/scripts/<script>`), comme Hermes le donne à un script de routine. Une origine dont la sortie porte une marque fait sortir le relais en échec, code 1.

**Les limites écrites.**
1. Sans profil nommé, `HERMES_HOME` est la racine, et Hermes y suit le profil collant `active_profile` (main.py:610-623). Ce sont les appels de l'observateur, des listes de Pulse (`profile list`, `kanban boards list`) et de la relève sans `-p`.
2. La vérification lit les deux sous-chaînes exactes de Hermes v0.22.5. Une mise à jour qui change ces lignes la rend aveugle : à relire à chaque fiche C2.
3. Une variable `HERMES_*` que posait l'appelant n'atteint plus hermes. Un test hors du bac qui comptait sur un `HERMES_HOME` ou un `HERMES_KANBAN_HOME` hérité doit nommer sa racine par `chemins.hermes`.

## La porte de lecture

J3, paquet C12. R20, mot pour mot : « Le registre personnel et la partie cachée du banc ne sont pas lisibles par les généraux ». Hermes n'a aucun refus de lecture réglable par dossier : sa liste est figée (`agent/file_safety.py:343-415`, les magasins de clés de Hermes et `.env`) et sa propre doc la dit « not a security boundary » (`file_safety.py:340`). Un profil ne cloisonne pas l'agent. Le terminal Docker est impossible dans B3 (`[source privée]`, K4) : R20 tient par cette porte du plugin `empire`, au `pre_tool_call`, le septième crochet (`docs/INTERFACES.md`, § 8). Code : `src/empire_harnais/portes/zones.py`, classe `Crochet`.

**Qui est un général.** Tout profil sauf `profils.orchestrateur` et `profils.controleur`, lus dans les réglages par leur nom exact. Le doute vaut dedans : un clone d'essai (`default-essai`, `controleur-essai`), un nom inconnu des réglages et un profil que rien ne nomme sont des généraux. Le profil se lit comme le crochet d'écriture le lit (`irreversible.ecriture.profil_de_l_appel` : Hermes, puis `HERMES_HOME`, `HERMES_PROFILE_NAME`, `HERMES_PROFILE`, puis le contexte du plugin). L'orchestratrice et le Contrôleur passent la porte sans jugement.

**Les zones.** `chemins.personnel` (« le registre personnel ») et `chemins.banc_cache` (« la partie cachée du banc », ce que le module banc nomme caché, `banc/cli.py:71`), `~` développé, présentes ou non sur le disque. Les réglages se relisent à chaque appel.

**Les outils à chemin**, ceux de Hermes v0.22.5 (`tools/`) :

- `read_file` (`path`), `search_files` (`path`, `.` par défaut), `write_file` (`path`), `patch` (`path`, et chaque en-tête V4A : Update, Add, Delete, Move source et cible) ;
- `vision_analyze` (`image_url`), `video_analyze` (`video_url`), `image_generate` et `video_generate` (`image_url`, `reference_image_urls`) ; un préfixe `file://`, en toute casse, est un chemin local, une URL `http`, `https` ou `data:` n'en est pas un ;
- `text_to_speech` (`output_path`), `yb_send_dm` (`media_files[].path`), `desktop_project` (`path`), `cronjob_manage` (`workdir`) ;
- tout autre outil (un plugin, un serveur MCP) : chaque chaîne de ses arguments, à toute profondeur, qui commence par `/`, `~` ou `file://`. Un texte qui nomme une zone au milieu d'une phrase n'est pas un chemin : `kanban_create`, `memory` ou `web_search` passent.

**La résolution.** Le chemin se juge tel que Hermes le lira, sous chaque forme : `~` développé par la maison du processus et par celle du profil ; liens et `..` résolus, même à travers un dossier absent ; l'entrée d'un lien en dernier nom jugée là où est le lien (un lien posé dans une zone vers dehors est refusé) ; casse et normalisation comparées comme le volume (`empire_harnais.chemins`, le doute refuse). Un chemin relatif s'ancre sur la base de la séance par les fonctions de Hermes (`registres.resolution.Resolveur`, `tools/file_tools_paths.py:264-278`, `:307-324`) ; les médias le lisent aussi depuis le dossier du processus, forme jugée en plus. Si la base ne se lit pas (fonctions de Hermes absentes, hôte des plugins), le chemin relatif est refusé au général par prudence. Une recherche (`search_files`) dont la racine englobe une zone (son parent, la maison, `/`) est refusée : elle la parcourrait. Un autre outil qui nomme un ancêtre d'une zone (le `workdir` du terminal à la maison, par exemple) n'est pas refusé pour autant.

**Le refus.** Il nomme l'outil, la zone par son nom et le chemin tel que l'agent l'a écrit. Il ne recopie aucun contenu et ne nomme pas la cible d'un lien. La porte n'ouvre aucun fichier d'une zone. Un chemin illisible (pas une chaîne, vide, un octet nul, des arguments qui ne sont pas une table) d'un outil à chemin est refusé au général et laissé à l'orchestratrice. Un outil sans chemin n'est jamais refusé. La porte ne lève jamais.

**La panne.** Harnais introuvable, réglage refusé, `ctx.get_config` qui lève, module `zones` qui ne s'importe pas, `Crochet` qui lève à sa construction : le septième crochet est `PanneZones` (classe du plugin, `plugins/empire/__init__.py`), et lui seul change. Il tient les défauts du socle, fermés : zones `~/empire/Prive` et `~/empire/Banc-secret`, seule exemptée l'orchestratrice du socle (`default`). Le socle ne nomme pas de Contrôleur : il y est refusé comme un général. Réglages illisibles à l'appel, la porte saine juge de même. La panne d'un autre crochet ne touche pas la porte, et la sienne n'en touche aucun autre.

**Hors de la porte.** Le terminal et `execute_code` : le terminal local du Juriste reste une voie ouverte jusqu'à B4 (K4) ; R20 ne se dira tenue qu'après B4. Le navigateur (`browser_navigate` vers `file://`) est retiré aux trois bots par K4. `skill_view` et `skill_manage` : leur `file_path` vit sous le dossier d'un skill. Les tests : `tests/portes/test_c12_porte.py`, `test_c12_contournements.py`, `test_c12_panne.py`, `test_c12_docs.py` ; la preuve dans le vrai Hermes se rejoue hors du bac (`test_branchement.py`, `test_hermes_reel.py`, `test_multi_profil.py`).

## Les réglages

Dans `empire.yaml`, sous `portes:` (déclarés au schéma, défauts dans `src/empire_harnais/portes/defauts.yaml`) :

| Clé | Défaut | Rôle |
| --- | --- | --- |
| `cloture` | `[kanban_complete, kanban_request_review]` | outils jugés par le patron |
| `assignation` | `[kanban_create, kanban_request_review, kanban_request_changes]` | outils jugés par le garde |
| `commandes` | `[terminal, execute_code, process_manage]` | outils jugés en séance de worker |
| `navigateur` | `[browser_navigate, browser_console, browser_cdp, browser_exec]` | outils du navigateur jugés en worker par la voie HTTP |
| `lectures` | `[read_file, search_files]` | lectures jugées en worker sur le dossier des verrous (chemin, morceaux du chemin, `file_glob`) |
| `fichiers` | `[write_file, patch]` | outils jugés contre le rédacteur d'un registre |
| `tableau.marqueurs` | `[kanban.db, HERMES_KANBAN_DB, kanban_db]` | textes qui nomment la base du Tableau |
| `tableau.distance_verbe` | `4` | mots lus après `kanban` pour y trouver une action qui écrit |
| `tableau.api.chemins` | `[/api/plugins/kanban]` | chemins de l'API du Tableau |
| `tableau.api.marqueurs` | relevé, jeton, en-têtes, `HERMES_GATEWAY_LOCK_DIR` | textes qui nomment le relevé ou le jeton de la dorsale |
| `tableau.api.releve` | `true` | lire les relevés pour refuser le port et le jeton |
| `tableau.api.clients` | curl, wget, http, https, xh, xhs, httpie, nc, ncat, netcat, socat, telnet, websocat, openssl, aria2c, lynx, w3m, links, elinks | clients réseau dont une cible calculée à l'exécution est refusée (W1b) |
| `tableau.scripts.lire` | `true` | lire les scripts lancés |
| `tableau.scripts.octets_max` | `262144` | taille au-delà de laquelle un script est refusé |
| `tableau.scripts.profondeur_max` | `3` | scripts imbriqués lus au plus |
| `tableau.scripts.fichiers_max` | `400` | fichiers qu'un lanceur recueille lui-même (pytest), lus au plus |
| `tableau.scripts.extensions` | `.sh`, `.py`, `.js`... | extensions d'un script nommé dans un code |
| `carte.inscrire` | `true` | inscrire la porte sur la carte |
| `carte.auteur` | `empire-portes` | auteur du commentaire |
| `carte.lignes_max` | `20` | manques inscrits au plus sur la carte |

Les portes lisent aussi `patron.boucle_max_tours`, `patron.p4_tours_max`, `patron.gardiens`, `profils.controleur`, `boards.production`, `garde.*`, `chemins.*` et la clé du socle `bases.attente_verrou_ms` (attente sur une base verrouillée). Le fichier est relu dès qu'il change, sans redémarrer la passerelle.

## Les réglages du plugin

Dans le `config.yaml` du profil, sous `plugins.entries.empire.settings` et `plugins.entries.empire-observateur.settings` (hermes_cli/plugins.py:265-275). Les deux plugins les lisent dans `register()`, c'est-à-dire au moment où l'activation les charge.

| Réglage | Valeur | S'il manque |
| --- | --- | --- |
| `empire_config` | un chemin absolu (ou `~/…`) vers `empire.yaml` | l'instance, `~/.config/empire/empire.yaml` |
| `harnais_src` | le dossier `src` du dépôt, ou d'une copie | le paquet installé, sinon `EMPIRE_HARNAIS_SRC`, sinon `~/src/empire-harnais/src` |

Jamais `./empire.yaml` du répertoire courant : celui de la passerelle est `Officine`, celui d'un worker est le dossier de sa carte, où l'agent écrit. `$EMPIRE_CONFIG` n'est pas lu non plus : dans une passerelle, l'environnement est celui de tout le processus, pas celui d'un profil. Un `empire_config` relatif, vide ou d'un autre type est refusé : le plugin pose ses crochets de panne, et chaque refus nomme le réglage. Le harnais reçoit toujours un fichier nommé. S'il manque (l'instance n'est pas encore écrite), les portes et l'irréversible se ferment, l'observateur et le flux n'écrivent rien. Ils ne tiennent jamais les défauts du harnais, qui visent le vrai vault.

`harnais_src` se pose quand le paquet n'est pas installé dans l'environnement de la passerelle. Posé, il doit être l'origine du harnais déjà chargé dans le processus (voir la section suivante).

## Une passerelle partagée

La passerelle multiplexée sert tous les profils dans un seul processus. Ce que Hermes v0.22.5 isole, et ce qu'il n'isole pas :

- Un gestionnaire de plugins par foyer (hermes_cli/plugins.py:1551-1555, 1663-1682). La passerelle pose la portée du profil à chaque tour routé (gateway/run.py:1802-1835) ; un crochet borné tourne dans un fil qui en copie le contexte (hermes_cli/plugins_dispatch.py:356-378). Les crochets d'un plugin activé sur `poste-essai` ne jugent donc jamais un appel de `default`.
- Le module du plugin a un nom propre à chaque foyer, mais `sys.path`, `sys.modules` et le paquet `empire_harnais` sont communs au processus (hermes_cli/plugins_loader.py:700-709, 156-170).

Ce que le harnais en fait (V1) :

- **Aucun réglage global au processus.** Les portes et le flux tiennent leurs réglages dans une instance créée par chaque `register()`, donc par profil. L'irréversible et l'observateur de fin de carte rangent les leurs par foyer : `configurer()` range le fichier sous le foyer du chargement, le crochet le reprend sous le foyer de l'appel (`empire_harnais.irreversible.reglages.foyer()`, `get_hermes_home()` lu au moment de l'appel, résolu comme la clé des gestionnaires de Hermes, plugins.py:1569-1575). Deux profils du même processus jugent chacun avec leur `empire.yaml`, quel que soit l'ordre de chargement (`tests/portes/test_multi_profil.py`).
- **Un foyer jamais réglé** (dans un processus Hermes) ne lit pas `./empire.yaml` : l'irréversible ferme la porte sur tout outil inconnu (`foyer non réglé`), l'observateur n'écrit rien et le dit au journal.
- **Un seul harnais par processus.** Le premier `harnais_src` chargé sert tous les profils. Un profil dont `harnais_src` nomme un autre dossier reçoit les crochets de panne, avec la cause (« harnais déjà chargé dans ce processus depuis … »), au lieu de tourner en silence sur le harnais du voisin. Pour changer de harnais : le même `harnais_src` partout, et un redémarrage de l'hôte, geste du pilote.
- **Les pannes de `register()`.** Rien n'y précède le `try`. Une erreur de `ctx.get_config`, un réglage refusé ou un harnais introuvable posent les crochets de panne : `Panne`, `PanneIrreversible`, `PanneObservateur` pour `empire` (fermés, voir plus haut) ; `PanneFlux` pour `empire-observateur`, qui ne bloque rien, n'écrit rien au flux et dit la panne au journal, une fois par crochet.

Ce que Hermes n'isole pas, et que le plugin ne peut pas corriger : la boucle d'événements (le chargement d'un profil servi à chaud est synchrone, borné par `plugins.load_timeout_seconds`, 10 s par plugin par défaut, aucun délai à 0 : hermes_cli/plugins_loader.py:40-49, 66-90 ; gateway/run_adapters.py:1067-1101), le plafond de 8 chargeurs abandonnés pour tout le processus (plugins_loader.py:43-45, 92-103), et un plantage natif de l'interpréteur (hermes_cli/plugin_isolation.py:10-12). Ne jamais régler `plugins.load_timeout_seconds` à 0 sur un profil qui porte ces plugins.

## L'installation par profil (geste du pilote)

À faire d'abord sur un profil d'essai, puis profil par profil à sa relève. Le plugin s'active par profil (website/docs/user-guide/features/plugins.md:169-209). Il porte les portes (B1), l'irréversible (B5) et l'observateur (B4) : avant de l'activer, l'`empire.yaml` visé déclare `irreversible.classes_instance` (`[]` sans outil de plugin à garder), sinon tout outil de plugin hors `irreversible.outils_surs` est bloqué. `empire irreversible table --config <empire.yaml>` doit rendre 0 (docs/INTERFACES.md, § 8).

Quatre règles, chacune tirée du code installé :

1. **Le dossier du profil.** Hermes cherche les plugins d'un profil dans `<foyer>/plugins` (hermes_cli/plugins_discovery.py:209) : `~/.hermes/profiles/<profil>/plugins/`. `~/.hermes/plugins/` est le dossier de `default` seul ; y poser le plugin ne le donne pas aux autres profils, et l'exposerait à une activation par erreur sur `default`.
2. **La copie : `rsync`, ou `plugins install` depuis le commit.** `hermes plugins install` avec un chemin nu (`/home/exemple/Projets/…`) le lit comme un raccourci `owner/repo` de GitHub et clone `https://github.com/home/exemple.git` (hermes_cli/plugins_cmd.py:321-326). La forme `file:///home/exemple/src/empire-harnais#plugins/empire` est acceptée (`#` nomme le sous-dossier, plugins_cmd.py:291, 311-314) et clone le dernier commit, pas l'arbre de travail (`git clone --depth 1`, hermes_cli/plugins_cmd_git.py:218-248).
3. **Régler avant d'activer.** `plugins enable` charge aussitôt le plugin dans la passerelle (le verbe `reload-plugins`, sous la portée du profil seul : hermes_cli/plugins_activation.py:96-133 ; gateway/control_socket.py:546-554), et `register()` lit alors ses réglages. Un `config set` posé après ne recharge rien (hermes_cli/config.py:3398, aucun appel à la passerelle) : la copie chargée garderait la résolution par défaut.
4. **`-p <profil>` sur chaque commande.** Sans `-p`, la commande vise le profil collant (`~/.hermes/active_profile`), sinon `default` (hermes_cli/main.py:593-620).

```sh
P=<profil>                                   # jamais default hors d'une relève
DEPOT=~/src/empire-harnais
CONFIG=~/.config/empire/empire.yaml          # chemin absolu ; un empire.yaml d'essai pour un profil d'essai
# 0. L'instance est valide et déclare sa table.
uv run --project "$DEPOT" --no-sync empire config verifier "$CONFIG"
uv run --project "$DEPOT" --no-sync empire irreversible table --config "$CONFIG"
# 1. Les plugins dans le dossier du profil.
mkdir -p ~/.hermes/profiles/$P/plugins
rsync -a --delete --exclude __pycache__ "$DEPOT/plugins/empire" "$DEPOT/plugins/empire-observateur" \
  ~/.hermes/profiles/$P/plugins/
#    ou, depuis le dernier commit (jamais un chemin nu) :
#    hermes -p $P plugins install "file://$DEPOT#plugins/empire"
# 2. Les réglages, AVANT l'activation.
for PL in empire empire-observateur; do
  hermes -p $P config set plugins.entries.$PL.settings.harnais_src "$DEPOT/src"
  hermes -p $P config set plugins.entries.$PL.settings.empire_config "$CONFIG"
done
# 3. L'activation : chaque commande recharge les plugins de ce profil seul dans la passerelle.
hermes -p $P plugins enable empire
hermes -p $P plugins enable empire-observateur
# 4. La vérification.
hermes -p $P plugins list --plain --no-bundled   # attendu : enabled  user  empire, empire-observateur
```

**Aucun redémarrage de l'hôte.** `hermes gateway restart` et le bouton « Restart » du Desktop relancent le multiplexeur et reconnectent les bots de tous les profils (website/docs/user-guide/multi-profile-gateways.md:365-375). C'est inutile pour une carte du Tableau : chaque run est un processus `agent.managed_worker` neuf, qui relit les plugins du profil (gateway/session_managed_worker.py:36-53 ; agent/managed_worker.py:330-352). Et `hermes -p <profil> gateway restart` ne recharge pas les plugins : le gestionnaire du profil reste en cache, et une découverte non forcée sort aussitôt (hermes_cli/plugins.py:1251-1253). Seuls `plugins enable`, `disable` et `install` rechargent.

Pour éprouver une activation hors de la passerelle : un `kanban_complete` sans artefact sur une carte du patron d'un board d'essai. Attendus : le refus dans le résultat de l'outil, le commentaire `empire-portes` sur la carte, la ligne `porte` au flux.

**Ce qui reste chargé** après `plugins disable` ou la suppression du profil, jusqu'au redémarrage de chaque processus :

- dans la passerelle, `disable` recharge les plugins du profil et retire ses crochets, mais `empire_harnais` reste dans `sys.modules` et son dossier dans `sys.path` (seul l'espace de noms du plugin est purgé, hermes_cli/plugins_loader.py:156-170, 733) ;
- la dorsale du Desktop (`hermes serve`) charge le plugin à l'activation (`notify_serve_backend`, hermes_cli/plugins_activation.py:96-115, 209-230, 244-248) mais n'est pas prévenue d'un `disable` (hermes_cli/plugins_cmd.py:753-766) : ses crochets y survivent ;
- la suppression d'un profil le retire du service sans décharger aucun plugin, et le gestionnaire de son foyer n'est jamais évincé (hermes_cli/plugins.py:1551-1555) : un profil recréé sous le même nom retrouve ce gestionnaire, déjà marqué découvert.

**Un essai dans un Hermes isolé** (règle 11) doit isoler aussi `HERMES_GATEWAY_LOCK_DIR` (ou `XDG_STATE_HOME`). La dorsale du Desktop se trouve par un enregistrement rangé sous ce dossier, par utilisateur, pas sous `HERMES_HOME` (gateway/status.py:321-336 ; hermes_cli/plugins_activation.py:199-230). Sans cela, un `plugins enable` isolé demande à la dorsale du Desktop de production de charger le plugin du profil d'essai.

Le plugin n'a pas de dépendance Python propre : le harnais n'utilise que la bibliothèque standard et PyYAML, déjà présent chez Hermes. L'exemple `empire.yaml` déclare `empire` et `empire-observateur` sous `dependances.sources`, pour que `empire dependances verifier` suive leur import jusqu'au harnais.

## Les preuves

- `tests/portes/` : les portes sur un Tableau au schéma de Hermes, et `test_hermes_reel.py` : le plugin chargé par le vrai chargeur de Hermes, crochets appelés par son gestionnaire, sous `sandbox-exec`.
- `[source privée]` : l'essai dans un Hermes isolé (règle 11). On y voit le plugin activé sur `portes-essai` et la vraie voie de l'outil (`model_tools.handle_function_call`) : refus sans artefact, refus d'un tour qui ment, puis carte `done` avec l'artefact. S'y ajoutent le terminal refusé en worker, l'assignation de production refusée, le registre refusé, la porte inscrite sur la carte, le flux, la panne et Q48.
- `tests/portes/test_multi_profil.py` (V1) : les deux plugins dans un seul processus du vrai Hermes, deux profils chargés dans les deux ordres, chacun juge avec son `empire.yaml` ; `get_config` en panne, `empire_config` relatif, répertoire courant jamais lu, second harnais refusé. `tests/portes/test_reglages_du_plugin.py` : la résolution de `empire_config` et la forme de `register()`. `tests/irreversible/test_reglages_par_foyer.py` et `tests/observateur/test_crochet_par_foyer.py` : les réglages rangés par foyer.
- `[source privée]` : l'essai V1 dans un Hermes isolé (règle 11), plugins copiés, réglés puis activés par la ligne de commande, crochets appelés par le gestionnaire de plugins dans un seul processus ; et la mesure du temps d'import plus `register()` (`mesures.txt` : 88,7 ms pour les deux plugins sans cache de bytecode, 37,3 ms avec, médianes de 7 processus).
- `[source privée]` (paquet L) : les limites écrites de J1, rejouées sur l'arbre de travail du 29/10 par les montages de `tests/portes` (`sondes/`, `sondes-sortie.txt`) et par les vrais outils sur une fausse maison (`outils-reels.sh`, `outils-reels.txt`).
- `[source privée]` : la reprise après contrôle, dans un Hermes isolé neuf. En worker, `eval "$(… | base64 -d)"` et `… | sh` refusés ; `kanban_complete` avec un `board=` autre que l'épinglé refusé sur la carte épinglée ; en panne (harnais introuvable), une carte libre close par la vraie voie de l'outil, une carte du patron refusée.
