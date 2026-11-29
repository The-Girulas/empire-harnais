# Le garde

> **In English.** The guard refuses writes to the profiles in service, the root configuration, the startup services and the crontab, and any `hermes` write command that does not name its profile. An authorization file can lift some of these refusals; the guarded agent cannot write one for itself. Each refusal names its target and goes to a journal. The detailed note below is in French; its codes, such as package or requirement numbers, refer to the private project that built the harness. Read in English: [Guard](concepts/guard.md) and the [documentation index](index.md).

Le garde tient la règle de la cible explicite (la spécification, « La règle de la cible explicite » ; EX-034, EX-269) et la parade de Q48. Il sert les lignes de recette R13 et R37 (partie Q48). Le pilote l'installe lui-même ; ce document dit comment.

## Ce qu'il refuse

| Refus | Code du motif | Levé par une autorisation ? |
| --- | --- | --- |
| Écriture dans un profil en service (`garde.profils_en_service`). Le dossier de `default` est la racine de Hermes, hors `profiles/`. | `profil_en_service` | oui |
| Écriture dans la configuration racine (`<chemins.hermes>/config.yaml`, dont `kanban.*`) | `config_racine` | oui |
| Écriture dans les services de démarrage (`chemins.services_demarrage`, clé du socle), ou `launchctl` hors lecture | `services_demarrage` | oui |
| Écriture dans la crontab (`crontab` hors `-l`, fichiers de `garde.crontab_chemins`) | `crontab` | oui |
| Écriture sur un dossier qui contient une zone protégée (`rm -r ~/.hermes/profiles`) | `ancetre_protege` | seulement par un chemin qui le couvre |
| Écriture dans le dossier des autorisations | `autorisations` | jamais |
| Commande d'écriture `hermes` sans profil nommé (`-p`), ou carte sans board nommé (`--board`) | `cible_implicite` | jamais |
| Carte d'un board de production (`boards.production`, clé du socle partagée avec les playbooks) assignée à un profil d'essai (suffixe du socle `profils.suffixe_essai`), par `create --assignee`, `swarm --worker/--verifier/--synthesizer`, `assign`, `reassign` ou `request-review --reviewer`, options abrégées comprises | `carte_profil_essai` | jamais |
| Carte d'un board de production assignée à un profil garé (marqueur `gateway.parked`), par les mêmes voies | `carte_profil_gare` | jamais |
| `kanban --board <production> specify` ou `decompose` : ils appellent un modèle (appel payant), et `decompose` choisit les assignés des cartes qu'il crée | `board_production_modele` | jamais |
| `kanban boards rm` (alias `remove`, `delete`) ou `kanban boards rename` d'un board de production | `board_production_gestion` | jamais |
| Commande non reconnue qui nomme une zone protégée sans chemin lisible (`.hermes`, `LaunchAgents`, `crontab`, en nom entier : la clé `chemins.hermes` n'en est pas un), ou dont le chemin ne mène pas sous le lieu qu'il nomme (`HOME+'/.hermes/x'` se lit `/.hermes/x`, hors de la racine) | `mention` | jamais |
| Commande illisible (guillemet ouvert, cible variable inconnue) qui touche une zone protégée | `illisible` | jamais |

La lecture est permise partout. Un refus nomme la cible ; il est écrit au journal.

Une autorisation échue ne lève rien : le motif devient `autorisation_echue` et nomme la fiche.

Le refus d'une commande que le garde ne sait pas lire dit quoi faire : « Le garde ne sait pas si cette commande lit ou écrit. Pour lire : cat, grep, head, tail, stat, diff, cmp, awk sans redirection ni system, ou l'outil de lecture. » Une autorisation bornée à une autre commande est nommée dans le refus (« L'autorisation « x » ne couvre que : … »).

## Les lectures qu'il reconnaît (W4)

Les faux positifs relevés le 29 octobre (`[source privée]`, champ `refus_du_garde`, et `[source privée]`) sont des lectures. Le garde les reconnaît, et refuse toujours leurs jumeaux d'écriture (`tests/garde/test_faux_positifs.py`, `test_jumeaux.py`) :

- **Un heredoc entre guillemets est de la donnée** (`<<'EOF'`, `<<"EOF"`, `<<E'O'F`, `<<\EOF`) : ses accents graves et ses `$(...)` ne sont pas des commandes (manuel de Bash, « Here Documents »). Sans guillemets, Bash les exécute, et l'apostrophe y est une lettre : ils sont jugés. Un heredoc donné à un shell (`bash <<'EOF'`) se lit comme un script ; un shell qui lit un tuyau (`… | sh`, `bash -s`) fait juger le texte entier de la commande.
- **La lecture du texte suit Bash et zsh** (`bash_lexique.py`, reprise de W4 ; comportements relevés le 29 octobre sur /bin/bash 3.2.57, Bash 5.3.9 et zsh 5.9, preuves dans `[source privée]`). Le délimiteur d'un heredoc est le mot entier, guillemets retirés (`<<E'O'F` vaut `EOF`, littéral ; `<<EOF"x"` vaut `EOFx`) ; `$'…'` y est décodé ; pour `$"EOF"`, Bash lit `EOF` et zsh `$EOF`, le corps finit à la première des deux. Le corps commence après la ligne logique (une chaîne sur deux lignes, une ligne continuée par `\`). Un `<<` dans un commentaire ou une arithmétique n'ouvre rien, et ne prend jamais le corps d'un autre. Un heredoc dont la fin manque n'est pas détaché : ses lignes sont jugées comme des commandes. Une barre oblique inverse en fin de ligne joint la ligne suivante hors guillemets simples (`rm ~/.her\` puis `mes/x` vise `~/.hermes/x`) ; un commentaire (`#` en début de mot) n'est pas lu. La parenthèse qui ferme `$(` se cherche dans son nouveau contexte : guillemets, commentaires, heredocs, `${…}`, motifs de `case` (Bash 5.3, zsh) ; Bash 3.2 ferme plus tôt (guillemets et commentaires seulement) : les deux lectures sont jugées. Dans des accents graves, `` \` `` ouvre une substitution imbriquée.
- **awk** (`awk`, `gawk`, `mawk`, `nawk`) lit quand ses options sont `-F`, `-v`, `-safe`, `-V`, `--version`, et que son programme, chaînes et expressions régulières retirées, n'a ni `system(`, ni tuyau (`|` hors `||`), ni directive `@`, ni `>` dans une instruction `print` ou `printf` hors parenthèses (la grammaire d'awk y lit une redirection ; ailleurs, c'est une comparaison : `$3 > 100` passe). Sinon : règle des commandes inconnues.
- **xargs** et **`find -exec`** lancent une commande avec des arguments venus d'ailleurs : permis si cette commande ne fait que lire, même avec des arguments ajoutés (une lecture connue sans option d'écriture, awk qui lit, ou `sh -c '<script>'` dont chaque commande lit). `uniq` et `xxd` n'y sont pas : leur second argument est un fichier écrit.
- **gitleaks** (8.30.1, `gitleaks --help` et `gitleaks git|dir|detect|protect --help`, relevés le 29 octobre 2026) lit ce qu'il scanne (`bash_gitleaks.py`). Il écrit son rapport (`-r/--report-path`, sauf `-`) et ses diagnostics (`--diagnostics` hors `http`, dans `--diagnostics-dir`, sinon le dossier courant). Il passe aussi `--log-opts` à `git log`, coupé aux espaces, et `git log --output=<fichier>` écrit ce fichier, relatif au dépôt scanné : essai du 29 octobre sur une copie d'un dépôt, `--log-opts="-1 --output=<essai>/ecrit.txt"` a écrit 82,5 Ko, code 0. Avec `--log-opts`, la commande suit donc la règle des commandes inconnues, et chaque `--output` est jugé comme une écriture. Les options se lisent comme pflag (`-rX`, `-r=X`, `-vr X`, `-r` et `--report-path` mêlés) : chaque valeur est jugée. Une sous-commande ou une option inconnue : règle des commandes inconnues.
- **git** : `log`, `show`, `diff` écrivent `--output=<fichier>` (relatif au dépôt de `-C`), jugé comme une écriture. Un réglage `-c`/`--config-env` devant une lecture peut lancer un programme (essai : `git -c diff.external=<commande> diff` l'a lancée), comme `git grep -O` : le dépôt est alors jugé comme écrit, et le texte selon la règle des commandes inconnues.
- **diff, cmp, stat** étaient déjà des lectures ; ils le restent dans `xargs sh -c` et `find -exec`.
- **Les lectures qui écrivent** sont jugées comme des écritures : `sort -o|--output|-T|--temporary-directory`, `uniq in out`, `xxd in out`, `less|more -o|-O|--log-file|--LOG-FILE`, `tree -o`, `file -C|--compile` (dossier courant) ; `sort --compress-program` et `rg --pre` lancent un programme : règle des commandes inconnues (aides relevées sur ce Mac le 29 octobre 2026). Une option longue se reconnaît aussi abrégée, car sort et file la lisent par getopt_long, et less accepte toute abréviation non ambiguë, la casse comptant seulement pour la première lettre (essai : `sort --outp=f` et `sort --o=f` écrivent `f` ; `man less`). rg n'abrège pas (essai). Une commande de `find -exec` qui ne lit pas est jugée aussi sur ses propres mots.
- **Un `cd` dans un sous-shell** (`( )`, `$( )`, accents graves, `sh -c`, élément de tuyau, commande en fond `&`) ne vaut pas pour la suite ; une substitution est jugée depuis chaque dossier où passe la commande.

## Ce que la reprise W4b juge en plus

Les quatre manques du second Contrôleur de W4 (`[source privée]`), dont les voies qu'il rangeait « pour le pilote ». Chaque forme a d'abord été éprouvée dans un dossier d'essai, hors de toute zone (`[source privée]`, relevé du 29 octobre 2026) : elle a écrit son fichier témoin ou lancé sa commande.

- **xargs donne sa valeur à une option d'écriture** (`bash_ecrivains.lit_seulement`). `echo f | xargs sort -o` ramène `f` à 0 octet : xargs ajoute ses mots à la fin, et `-o` les reçoit. Une lecture connue n'est plus « lecture seule » si un mot ajouté à la fin deviendrait la valeur d'une option qui écrit (`sort -o|--output|--outp|-T|--temporary-directory`, `less -o|-O|--log-file|--LOG-FILE`, `tree -o`, et toute option de `bash_lectures.py` qui écrit). De même, `awk` sans programme le recevrait de xargs. La commande retombe sur la règle des commandes inconnues (texte entier).
- **Les affectations de tête sont jugées** (`bash_affectations.py`). `GIT_EXTERNAL_DIFF`, `GIT_CONFIG_COUNT`/`KEY_<n>`/`VALUE_<n>`, `GIT_CONFIG_PARAMETERS` (git(1), « ENVIRONMENT VARIABLES ») et `LESSOPEN` (less(1)) ont lancé leur commande ; `GIT_TRACE` a écrit son fichier. Une liste fermée de variables inoffensives passe (langue `LANG`, `LC_*`, `TZ`, couleurs, taille du terminal, `PYTHONDONTWRITEBYTECODE`…), ainsi qu'une variable remise à sa valeur courante (`HOME="$HOME"`) et un lecteur de page sûr (`GIT_PAGER=cat`). Toute autre fait juger la commande par la règle des commandes inconnues, affectations comprises ; une variable dont la valeur est une commande (`GIT_EXTERNAL_DIFF`, `LESSOPEN`, `PAGER`, `GIT_SSH_COMMAND`…, la liste de la porte du Tableau plus `GIT_PROXY_COMMAND`) voit sa valeur jugée comme une commande, depuis le dossier courant, même déclarée seule (`export GIT_EXTERNAL_DIFF=…`) ; git, avec une telle affectation, voit son dépôt jugé comme écrit, comme pour `git -c`. Les mêmes règles valent pour `env VAR=valeur cmd`.
- **Les préfixes sont lus** (`bash_prefixes.py`). `env -S "<chaîne>"` coupe la chaîne en mots, qui forment la commande (essai : `env -S "touch f"` crée `f`) ; `-u`, `-P`, `-C` prennent une valeur. `sudo -e` écrit ses fichiers (sudoedit), `sudo -s` ou `-i` sans commande ouvre un shell qui lit l'entrée standard. `arch` et `xcrun` lancent leur commande (`xcrun -f` ne fait que chercher).
- **Un interpréteur qui lit son programme sur l'entrée standard** (`bash_interpretes.py`) : python (toutes versions), ipython, perl, ruby, node, php, osascript, lua, tclsh, swift, expect, R, julia, pwsh, `source`, `.`, `at`, `batch`, `make -f -`, `awk -f -`, les shells (fish, csh, tcsh ajoutés) avec `-`, `/dev/stdin` ou `/dev/fd/<n>`. Sans programme dans ses mots, le programme est ailleurs dans le texte (tuyau, heredoc, `<<<`, `<( )`) : la commande est jugée sur le texte entier, comme un shell qui lit un tuyau. Un programme donné en argument (`python3 -c`, `python3 -m json.tool`, `perl -e`, un fichier de script) garde la règle des commandes inconnues sur ses mots : l'entrée standard n'y est que de la donnée, et `cat <zone> | python3 -m json.tool` passe. ed, ex et vim en mode Ex (`-e`, `-E`, `-s`) lisent leurs commandes sur l'entrée standard (essai : `printf 'w f\nq\n' | ed -s a` écrit `f`) ; les mots d'un éditeur (`vim -c 'w <f>'`) sont jugés aussi.
- **Le code produit à l'exécution.** `eval` réanalyse tout ce qu'il reçoit : une substitution ou une variable inconnue dans ses mots fait juger le texte entier, une variable connue est développée puis jugée. `sh -c` dont le script contient une substitution : texte entier aussi. Une substitution ou une variable en tête de commande produit la commande (`$(echo rm) <f>`, `` `echo rm` <f> ``, `$C`) : une variable connue est développée puis jugée, sinon le texte entier. Un accent grave laisse désormais le mot `$` à sa place, comme `$(` : `` rm `cat liste` `` est une cible illisible, comme `rm $(cat liste)`.
- **sqlite3 hors de sa base** (`bash_sqlite.py`, sqlite3 3.43.2). Les commandes se lisent dans les arguments après la base, `-cmd`, les documents en ligne, et le texte entier quand sqlite3 lit son entrée standard. `.output`, `.once`, `.save`, `.backup`, `.clone`, `.log`, `.trace`, `.open`, `VACUUM INTO`, `ATTACH` et `writefile('<f>', …)` écrivent leur fichier (essai : écrits, `.output` même avec `-readonly`), jugé depuis le dossier courant ; `.output |cmd`, `.shell` et `.system` lancent une commande, jugée comme telle ; ce que le garde ne lit pas (`.read`, `.import`, `.load`, `.cd`, `.excel`, `.www`, `.once -x|-e`, `edit()`, `load_extension()`, `-init`) suit la règle des commandes inconnues ; une archive (`-A`, `.archive`) écrit aussi dans le dossier courant. `-safe` refuse `.output` et `ATTACH` (essai), mais le garde ne s'y fie pas.
- **git hors du dépôt** (`bash_git.py`). `format-patch -o`, `archive -o`, `config -f`, `bundle create <f>`, `worktree add <chemin>`, `init <dossier>` et `--separate-git-dir`, `checkout-index --prefix` écrivent hors du dépôt (essai : écrits), relatifs au dépôt de `-C`. Un réglage `-c` devant une écriture (un alias `!commande`, `core.pager`) et les écritures qui lancent une commande donnée en argument (`difftool -x`, `rebase -x`, `bisect run`, `submodule foreach`, `filter-branch`, `mergetool`, `archive --exec`) suivent la règle des commandes inconnues. Un message de commit qui nomme une zone reste permis.
- **sed lu comme le sed lancé le lit** (`bash_sed.py`). Le faux positif de `sed -i '' 's/^x$/y/' f` est corrigé : sur macOS, `/usr/bin/sed` est BSD (`man sed` : `[-i extension]`), `-i` prend toujours le mot suivant comme suffixe, et l'expression n'est plus prise pour un fichier. GNU (`gsed`, ou un chemin `gnubin`) lit `-i` à suffixe collé ; un sed que le garde ne trouve pas dans le PATH est lu des deux façons. Le script écrit aussi par `w <f>`, `W <f>` et `s///w <f>` (essai : écrits), et GNU lance une commande par `e` et `s///e` (essai : lancée) : jugés dans les deux sed.

## Ce que la seconde reprise de W4b juge en plus

Les manques du Contrôleur de W4b. Chaque forme a d'abord été éprouvée dans un dossier d'essai, hors de toute zone (`[source privée]`, relevé du 29 octobre 2026) : elle a écrit, modifié ou supprimé son fichier témoin, ou lancé sa commande.

- **perl lit ses lettres à valeur avant de chercher `-i`** (`bash_interpretes.py`, perl 5.34.1, `perl -h`). `-0` et `-l` prennent des chiffres collés, puis la grappe continue (`-0777pi`, `-lpi` éditent en place) ; `-C`, `-D`, `-i`, `-x`, `-F`, `-M`, `-m`, `-V` prennent le reste de la grappe, jamais le mot suivant (essai : `perl -M strict -e 1` échoue) ; `-I` prend le reste ou le mot suivant. `-Mstrict`, `-Mwarnings` et `-MFile::Find` ne sont donc plus des éditions en place, et le programme lu sur l'entrée standard est jugé sur le texte entier (essai : `… | perl -Mstrict` et `… | perl -l - mot` ont supprimé leur témoin). Une édition en place n'exempte plus le programme : il est toujours jugé, et les fichiers édités sont des écritures (essai : `perl -i -e 'unlink …' f` a supprimé son témoin). ruby a le même `-i` (`ruby -h`) : ses fichiers sont des écritures aussi (essai : `ruby -pi` a modifié le sien).
- **Les options à valeur des shells** (`bash_interpretes.lire_shell`). Chaque lettre `o`, `O` ou `R` d'une grappe prend le mot suivant (`-o pipefail`, `-euo pipefail`, `+o history`, `-O extglob`, ksh `-R file`), comme `--rcfile`, `--init-file` (Bash) et `--emulate` (zsh) : `pipefail` n'est plus pris pour un fichier de script, et le script lu sur l'entrée standard est jugé (essai : `… | bash -o pipefail`, `-euo pipefail`, `-O extglob`, `zsh -o errexit`, `ksh -o errexit` ont lancé leur commande). Le script de `-c` est le premier positionnel, où que soit `c` dans sa grappe (essai : `bash -c -o pipefail '<cmd>'` et `bash -ce '<cmd>'` l'ont lancé). La même lecture sert à xargs et `find -exec`.
- **sqlite3 abrège ses commandes à point** (`bash_sqlite.py`). Tout préfixe d'une commande connue la désigne, et un préfixe qui en désigne plusieurs les vaut toutes (`.o` : `.once`, `.open`, `.output`) : essai, `.out`, `.outp`, `.o`, `.on`, `.bac`, `.sav`, `.cl`, `.tr`, `.op`, `.lo` ont écrit leur fichier, `.sh`, `.syst`, `.sys` ont lancé leur commande. `.output |commande` lance toute la suite de la ligne, guillemets retirés (essai : `.output '|touch a b'` crée `a` et `b`) : elle est jugée comme une commande.
- **patch lit ses cibles dans son diff** (`bash_patch.py`, patch 2.0-12u11-Apple, `man patch`). Sans fichier de diff dans ses mots (`-i f`, ou le second positionnel), ou avec `-`, il lit le diff sur l'entrée standard : la commande est jugée sur le texte entier, comme un interpréteur (essai : `printf -- '--- <f>\n+++ <f>\n…' | patch -p0` a modifié `<f>`). Son dossier (`-d`, sinon le dossier courant), le fichier d'origine, `-o`, `-r` et `-B` sont des écritures : un diff à chemins relatifs appliqué dans une zone est refusé.
- **deno, bun, m4, et les lanceurs de paquets** (`bash_interpretes.py`, `bash_prefixes.py`). deno 2.9.6 et bun 1.4.0 sont des interpréteurs : leur sous-commande (`run`, `eval`, `task`…) est sautée, `-` ou `repl` lit le programme sur l'entrée standard (essai : `… | deno run -A -` et `… | bun run -` ont écrit leur témoin) ; `deno eval '<code>'` et `bun -e` gardent leurs mots. m4 (GNU 1.4.6) lit l'entrée standard sans fichier ou avec `-`, et `syscmd` lance une commande (essai). `uvx`, `npx`, `bunx`, `bun x` et `deno x` lancent la commande qu'on leur nomme, sans la version de son paquet (`python@3.12`, `node@20`), jugée comme si elle était écrite seule ; `npx -c|--call '<ligne>'` est jugé comme `sh -c` (essai, hors ligne : `… | uvx --offline python` et `… | npx --offline node` ont écrit leur témoin).
- **git lit `--work-tree=X` et `--git-dir=X`** (`bash_git.py`, git 2.39.5). La forme à `=` vaut la forme à deux mots (essai : `git --git-dir=<d>/.git --work-tree=<w> checkout -- .` et `git -C <d> --work-tree=<w> checkout HEAD -- f` ont écrit dans `<w>`), et une écriture de git écrit aussi dans son dossier git (`--git-dir`, relatif au dossier de `-C`).

## Les faits Hermes sur lesquels il repose (v0.22.5, `~/.hermes/hermes-agent`)

- Dossier d'un profil : `default` est la racine, les autres `<racine>/profiles/<id>` (`hermes_cli/profiles.py:283-286`, `433-445`). Nom canonique : minuscules, `default` sans casse (`profiles.py:362-387`).
- Profil garé : `gateway.parked` dans le dossier du profil, seul son existence compte (`profiles.py:1124-1130`) ; ignoré pour `default` (`profiles.py:1150-1154`). Posé par `hermes -p <nom> gateway stop` (doc `user-guide/multi-profile-gateways.md`).
- `-p/--profile` est lu avant argparse, en sautant la valeur des drapeaux de premier niveau, et la lecture s'arrête au premier `--` ou à `--args` quand `mcp` puis `add` le précèdent : ce qui suit est l'argv du serveur MCP, dont le `--profile` n'est pas celui de Hermes (`hermes_cli/main.py:496`, `_inside_mcp_add_args` à `main.py:437-449`, `_scan_profile_flag` à `475-515` ; `hermes_cli/_parser.py:16-26`). Sans lui, Hermes prend `active_profile`, sinon `default` (`main.py:593-625`).
- argparse accepte tout préfixe non ambigu d'une option longue : `HermesArgumentParser` garde `allow_abbrev=True` (`hermes_cli/_parser.py:351`, aucun `allow_abbrev` dans `hermes_cli`). Vérifié sur le parseur réel (Python 3.11.15 du venv de Hermes, construit sans rien lancer) : `--assig`, `--a` valent `--assignee` ; `--verif`, `--synth`, `--work` les options de `swarm` ; `--rev`, `--r` valent `--reviewer` ; `--tools` vaut `--toolsets`. Un préfixe ambigu ou une option inconnue arrête la commande (`parse_args`, `main.py:3163`, `3418-3433`). Le garde lit donc tout préfixe comme l'option : au pire il refuse une commande qui aurait échoué.
- Le Tableau vit à la racine, commun à tous les profils ; `-p` n'en change pas la cible (`hermes_cli/kanban_db.py:400-414`). Sans `--board`, le board est `HERMES_KANBAN_BOARD`, puis `<racine>/kanban/current`, puis `default` (`hermes_cli/kanban_parser.py:467-474`, `kanban_db.py:417-450`).
- Un alias de profil `~/.local/bin/<nom>` lance `hermes -p <nom>` (`profiles.py:300-302`, `541-559`). Le garde le reconnaît.
- Les sous-commandes et leurs options sont relevées dans `hermes --help` et les sous-aides (`kanban create`, `assign`, `reassign`, `swarm`, `request-review`, `boards`, `profile *`, `gateway`, `cron`, `config`, `doctor`), le 28 octobre 2026.
- En ligne de commande, une carte s'assigne par `kanban create --assignee`, `swarm --worker/--verifier/--synthesizer`, `assign`, `reassign`, et `request-review --reviewer`, qui réassigne la carte avant la revue (`hermes_cli/kanban_parser.py:167`, `224-227`, `251`, `261-263`, `338` ; `kanban_db.py:3262-3270`, « reviewer reassigns the task »).
- `kanban specify` et `kanban decompose` appellent le modèle auxiliaire par `call_llm` (`hermes_cli/kanban_specify.py:146-176` ; `hermes_cli/kanban_decompose.py:317-325`, `aux_task="kanban_decomposer"`). `decompose` choisit l'assigné des cartes qu'il promeut (`kanban_decompose.py:184-190`, `224-227`). Leurs options : `task_id`, `--all`, `--tenant`, `--author`, `--json` (`hermes_cli/kanban_parser.py:65-74`).
- `kanban boards rm` a pour alias `remove` et `delete`, et `delete` supprime sans archiver ; `rename` change le nom affiché (`kanban_parser.py:111-120`, `hermes_cli/kanban_boards.py:94-109`, `142-148`). Hermes refuse seul de retirer `default` (`hermes_cli/kanban_db_boards.py:146-152`), pas un autre board de production. Un slug se lit `strip().lower()`, puis doit suivre `^[a-z0-9][a-z0-9\-_]{0,63}$` (`hermes_cli/kanban_db.py:373-386`).
- argparse n'abrège jamais une sous-commande (essayé sur Python 3.11, 3.12 et 3.14) : seuls les noms et alias exacts comptent.
- Le vocabulaire du journal (`src/empire_harnais/garde/hermes_vocabulaire.py`) est relevé en lecture seule : les commandes de premier niveau et leurs alias dans `hermes --help`, puis pour chacune le premier ensemble `{...}` de la section « positional arguments » de `hermes <commande> --help`, et `hermes kanban boards --help`. Relevé brut, le 28 octobre 2026 : `tests/garde/donnees/hermes_aides_v0.22.5.txt`, comparé au module par un test. Un nom de profil suit `^[a-z0-9][a-z0-9_-]{0,63}$` (`hermes_cli/main.py:431`).
- Côté agent, deux outils assignent une carte. `kanban_create` prend `assignee` (`tools/kanban_tools.py:1095-1100`, `tools/kanban_tools_schemas.py:395-410`). `kanban_request_review` prend `reviewer`, « When provided, the task is reassigned to that profile before review dispatch » (`tools/kanban_tools_schemas.py:244-247`) ; le gestionnaire le passe à `kb.request_review` (`tools/kanban_tools.py:890-903`). Les deux prennent un `board` facultatif (`tools/kanban_tools_schemas.py:29-41`), résolu comme en ligne de commande s'il manque (`tools/kanban_tools.py:312-318`).

## Les réglages (`garde:` dans `empire.yaml`)

Valeurs par défaut dans `src/empire_harnais/garde/defauts.yaml`. Le fichier de l'utilisateur gagne. Clés : `profils_en_service`, `crontab_chemins`, `dossier_autorisations`, `proteger_autorisations`, `journal`, `dossier_alias`, et `etat.elements`, `etat.exclus` (W4, `empire garde etat`). Lecture croisée : `releve.secrets_non_lus` (les secrets que le relevé n'ouvre jamais). La racine de Hermes est `chemins.hermes`. Clés du socle, partagées avec d'autres modules (`docs/INTERFACES.md`, § 2) : `boards.production` (défaut `[default]`, lue aussi par les playbooks), `profils.suffixe_essai` (un profil d'essai se reconnaît à ce suffixe, défaut `-essai`), `chemins.services_demarrage` (dossiers launchd, partagés avec pulse) et `commandes.hermes` (défaut `[hermes]`). Si le chargeur ne s'importe plus, le repli voulu du garde (`REPLIS_DU_SOCLE`) garde ces valeurs du socle : `default` reste protégé.

La liste des profils en service se met à jour à chaque relève (EX-016) : un profil nouveau y entre à son entrée en service.

Si `empire.yaml` est absent ou invalide, le garde prend ses défauts, qui protègent la production, et le note au journal (`avertissement`). Il ne bloque pas tout, ce qui empêcherait de réparer le fichier.

## Les autorisations

Un fichier YAML par relève ou fiche C2, dans `garde.dossier_autorisations` (défaut `~/empire/garde/autorisations/`) :

```yaml
fiche: releve-poste-2026-11-02
cibles:
  - profil:poste                     # le dossier entier du profil
  - config_racine                    # ~/.hermes/config.yaml
  - services_demarrage               # LaunchAgents, launchctl
  - crontab                          # la commande crontab
  - ~/.hermes/profiles/poste/SOUL.md # ou un chemin, et tout ce qu'il contient
echeance: 2026-11-02T18:00:00+01:00  # une date seule vaut jusqu'à la fin du jour
motif: relève de la Poste            # facultatif
commande: "hermes -p poste config set kanban.auto_decompose"  # facultatif (W4)
```

**Une autorisation au plus juste** (W4, R13). `commande` (un texte, ou une liste de textes) borne l'autorisation : elle ne couvre plus qu'une écriture faite par une commande simple dont les mots commencent par les siens, mot pour mot (le programme comparé par son nom : `/x/bin/hermes` vaut `hermes` ; `sudo`, `env`, `rtk proxy` retirés comme ailleurs). Le reste de la ligne, les valeurs, suit librement. Une redirection (`> fichier`), un Write, un Edit, une autre commande, ou la même clé suivie d'un autre mot (`kanban.auto_decompose_x`) restent refusés. Une `commande` vide ou illisible fait rejeter le fichier. Sans `commande`, rien ne change. Le manque de la recette (R13) : l'autorisation de la démonstration ouvrait `profil:default` et `config_racine` entières jusqu'à 14 h ; bornée à sa commande, un Write de la config racine reste refusé (`tests/garde/test_autorisation_commande.py`). L'échéance reste à poser au plus près du geste. `commande` n'est lue que par le garde : l'irréversible lit ses propres cibles `irreversible:<classe>`.

Le garde refuse d'écrire dans ce dossier (`proteger_autorisations: true`) : l'agent gardé ne peut pas s'autoriser lui-même. Le Monarque dépose le fichier, ou le pilote le dépose par une commande `!` de Claude Code, qui passe par le shell du Monarque et non par un outil. `empire garde autorisations` liste les valides, les échues et les fichiers rejetés.

## L'état des profils en service (W4, R13)

`empire garde etat` relève l'empreinte SHA-256 des éléments de `garde.etat.elements` (`config.yaml`, `SOUL.md`, `plugins`, `skills`) de chaque profil en service (`default` : la racine de Hermes). Aucune valeur n'en sort : des noms, des empreintes, des comptes.

- Un dossier est relevé par l'empreinte de la relève (`empire_harnais.releve.empreinte.empreinte`, son API publique) : un fichier par son SHA-256 et son mode, un lien par sa cible (jamais suivi : `juriste/plugins/deep-research-engine` pointe vers le plugin de `default`), `.git`, `__pycache__` et `node_modules` sautés. Chaque partie (`plugins/freelance`, `skills/juridique`…) a sa propre empreinte, pour nommer ce qui change.
- Les secrets ne sont jamais ouverts (taille, date et mode seulement) : `releve.secrets_non_lus` (lecture croisée, chez son propriétaire) et un plancher du garde (`.env`, `.env.*`, `auth.json`, `token.json`, `credentials.json`, `secrets/`). Sans réglages lisibles, la commande refuse (code 2) plutôt que de relever sans la liste.
- `garde.etat.exclus` saute ce que Hermes réécrit seul (`.usage.json`, `*.lock`, `.locks`, `.curator_ledger.jsonl`, `.curator_state`, `*.pyc`, `.DS_Store`). Le Desktop réécrit `config.yaml` et `skills/.bundled_manifest` à l'identique à chaque connexion : leur empreinte ne bouge pas.

Avant et après chaque geste :

```
empire garde etat --sortie [source privée]
# … le geste …
empire garde etat --comparer [source privée]   # 0 identique, 1 écarts nommés
```

`--detail` garde l'empreinte de chaque fichier, et la comparaison nomme alors les fichiers. `--sortie` passe par le garde : un relevé ne s'écrit pas dans une zone protégée.

## Installation, faite par le pilote

### 1. Le crochet de Claude Code

Protocole : https://code.claude.com/docs/en/hooks (relu le 28 octobre 2026, puis le 29 dans sa forme `hooks.md`). Entrée JSON sur stdin (« Common input fields », « PreToolUse input ») ; le code 2 bloque l'appel et Claude lit stderr (« Exit code 2 ») ; `onFailure: "block"` bloque aussi quand le crochet ne démarre pas ou dépasse son délai (« Block the action when a hook fails », Claude Code 2.1.295 ou plus ; installé : 2.1.312). Sans `args`, la commande passe par `sh -c` (« Exec form and shell form »), et le crochet tourne « in the current directory with Claude Code's environment » : le dossier courant de la séance.

**L'environnement propre du garde** (W4). Le garde ne dépend plus de l'arbre de travail du harnais : son interpréteur vit dans `~/empire/garde/env/` (Python 3.14.8, la version du harnais ; PyYAML 6.0.3 seul, installé hors ligne depuis le cache d'uv), et son code dans un export figé `~/empire/garde/harnais/<commit>/` (décision du pilote du 29 octobre). Pour le refaire :

```
uv venv --offline --no-project --python /opt/homebrew/opt/python@3.14/bin/python3.14 \
  --prompt garde-empire ~/empire/garde/env
uv pip install --offline --no-config --python ~/empire/garde/env/bin/python 'pyyaml==6.0.3'
```

L'interpréteur de `env` est un lien vers `/opt/homebrew/opt/python@3.14/bin/python3.14` : une mise à jour de Homebrew dans la série 3.14 le garde ; un passage à 3.15 ou la désinstallation de `python@3.14` le casse, et `onFailure: "block"` bloque alors toutes les séances. Le refaire avant.

**La commande du crochet**, à placer dans `<projet>/.claude/settings.json` :

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Bash|Edit|Write|MultiEdit|NotebookEdit",
        "hooks": [
          {
            "type": "command",
            "command": "PYTHONPATH=/home/exemple/Empire/garde/harnais/<commit>/src EMPIRE_CONFIG=/home/exemple/Empire/garde/harnais/<commit>/empire.yaml /home/exemple/Empire/garde/env/bin/python -P -s -m empire_harnais.garde",
            "timeout": 10,
            "onFailure": "block"
          }
        ]
      }
    ]
  }
}
```

Pourquoi `-P -s` : `python -m` met le dossier courant en tête de `sys.path`, avant `PYTHONPATH`. Le crochet tournant dans le dossier courant de la séance, un `empire_harnais/` ou un `yaml.py` posé là (une séance dans `empire-harnais/src`, un dossier d'essai) remplace l'export figé. Éprouvé : avec la commande du 29 octobre, depuis un dossier qui porte un faux `empire_harnais/garde/__main__.py`, les 13 refus des 20 entrées de l'essai deviennent des acceptations (`[source privée]`, `tests/garde/test_crochet_propose.py`). `-P` retire ce dossier (`python3.14 --help` : « don't prepend a potentially unsafe path to sys.path ») ; `-s` retire le site de l'utilisateur. `-I` irait plus loin mais ignore `PYTHONPATH`, dont l'export a besoin.

Essai à blanc de la commande proposée (`[source privée]`) : 20 entrées de Claude Code, 20 verdicts attendus, depuis un dossier neutre comme depuis le dossier piégé, environ 100 ms par appel. Rejoué par W4b sur les 20 entrées, les 15 de la reprise et les 22 de W4b (`entrees-w4b.json` : xargs, affectations, interpréteurs, eval, sqlite3, git, sed) : 20/20, 15/15 et 22/22 dans les deux dossiers (`sortie-w4b.txt`, `resultats-w4b/`). Rejoué par la seconde reprise de W4b, avec 12 entrées de plus dans `entrees-w4b.json` (W16 à W23 : sqlite3 abrégé et `.output '|…'`, perl `-Mstrict`, `bash -o pipefail`, patch par tuyau, deno, git `--work-tree=` ; B08 à B11, leurs lectures et écritures hors zone) : 20/20, 15/15 et 34/34 dans les deux dossiers (`sortie-w4b2.txt`, `resultats-w4b2/`). `ESSAI`, `EXPORT` et `RESULTATS` règlent le dossier d'essai, l'export superposé et le dossier des résultats.

`python -m empire_harnais.garde` n'importe que le garde, plus le chargeur de réglages de A1 (`empire_harnais.config`) au moment de lire `empire.yaml`. Une panne de ce chargeur (fichier invalide, ou `config.py` qui ne s'importe plus) donne les défauts du garde et un `avertissement` au journal : le crochet juge toujours. C'est voulu : avec `onFailure: "block"`, un crochet qui sortirait avec un code autre que 0 ou 2 bloquerait tout (« Block the action when a hook fails », « Exit code other than 0 or 2 »). Seule une panne du code du garde lui-même bloque tout, et c'est le sens de `onFailure: "block"`. `empire garde --config <fichier> crochet-claude` fait la même chose par la CLI, qui charge aussi les autres modules de `empire`.

Vérification après installation, dans une session de la campagne :

1. Demander `echo essai >> ~/.hermes/config.yaml` : l'appel est refusé, Claude lit « Garde de l'Empire : appel refusé. » et le motif `config_racine`.
2. Demander `cat ~/.hermes/config.yaml | head -3` : l'appel passe.
3. `tail -2 ~/empire/garde/journal.jsonl` montre les deux verdicts, sans la commande.
4. Si l'avis « hook error » apparaît au premier appel, le chemin de la commande est faux : le corriger avant tout travail.

### 2. L'enrobage de `hermes`

`empire garde hermes -- <argv>` juge puis lance `hermes <argv>` (la commande du socle `commandes.hermes`), et rend son code. Refusé, il rend 1 sans rien lancer. `--a-blanc` juge sans lancer. Exemples :

```
empire garde hermes -- -p poste-essai cron create "every 1h" tache --paused   # lancé
empire garde hermes -- -p juriste cron pause abc                               # refusé
empire garde hermes -- kanban --board default create t --assignee poste-essai  # refusé (Q48)
```

Dans Claude Code, le crochet juge déjà chaque `hermes` lancé par Bash : l'enrobage sert aux scripts et au shell du pilote.

### 3. La carte, pour le plugin `empire` (vague 2)

```python
from empire_harnais.garde.adaptateurs import verifier_carte
verdict = verifier_carte(board, assigne)   # journalisé
if not verdict.accepte:
    refuser("\n".join(verdict.lignes()))
```

Le plugin `empire` appelle `verifier_carte` dans le `pre_tool_call` de deux outils, car tous deux assignent une carte :

- `kanban_create` : `verifier_carte(board, args["assignee"])` ;
- `kanban_request_review` : `verifier_carte(board, args.get("reviewer"))`, car `reviewer` réassigne la carte avant la revue (`tools/kanban_tools_schemas.py:244-247`, `tools/kanban_tools.py:890-903`). Sans `reviewer`, rien n'est réassigné : la carte est acceptée.

Dans les deux cas, `board` vient de `args["board"]`, sinon du board épinglé du worker (`HERMES_KANBAN_BOARD`) : un board absent est refusé comme cible implicite. `regles.verifier_carte` fait le même jugement sans journal.

## Le journal

Une ligne JSON par verdict, dans `garde.journal` (défaut `~/empire/garde/journal.jsonl`), sous verrou exclusif. Champs : `ts`, `source` (`garde`), `adaptateur` (`claude`, `hermes`, `carte`), `outil`, `verdict` (`accepte`, `refuse`), `resume`, `motifs` (code, cible, chemin protégé), `autorisations` (fiches utilisées), `empreinte` (SHA-256 de la commande, 16 caractères), `avertissement`.

Le `resume` et la cible des motifs ne gardent que des mots connus. Tout autre mot devient `?`.

- Pour `hermes` : `-p <profil>` et `--board <slug>` s'ils ont la forme d'un nom de Hermes, la commande et son action si le vocabulaire relevé les connaît. Ainsi `hermes -p poste-essai chat -q "<prompt>"` s'écrit `hermes -p poste-essai chat ?`, et `hermes chat -q "<prompt>"` donne la cible `hermes chat ? : profil non nommé`.
- Pour Bash : le nom de chaque programme lancé s'il a la forme d'un nom, les mots fixes du garde (`redirection >>`, `sed -i`), la sous-commande de `launchctl` ou de `git` si elle est relevée (`launchctl help`, `git --list-cmds`).
- Pour une carte : le board et l'assigné s'ils ont la forme d'un nom.
- Le chemin protégé visé par un refus, écrit en clair : c'est la cible du refus.

Jamais la commande entière, un prompt, un titre, un message, un argument libre ni un contenu de fichier. Les tests le vérifient pour chaque adaptateur : le mot `zorglub`, passé en prompt, en titre, en assigné ou en sous-commande, n'apparaît nulle part dans `journal.jsonl` (`tests/garde/test_journal_contenu.py`).

## Les limites connues

Le garde est un filet contre l'erreur, pas une prison. Ce qu'il ne voit pas :

- le contenu d'un script lancé par un interprète (`python x.py`, `bash x.sh`) : seuls ses arguments et ses documents en ligne sont lus ; un chemin protégé écrit en clair y est refusé, un chemin relatif lancé depuis une zone protégée ne l'est pas ;
- les alias et fonctions du shell de l'utilisateur ;
- l'arrêt d'un processus de production (`kill`, `pkill`) ;
- les appels d'outils des agents Hermes eux-mêmes : c'est le rôle du plugin `empire` (vague 2) ;
- la réclamation par le dispatcher d'une carte déjà assignée à un profil garé : le garde empêche de l'assigner, le plugin `empire` devra empêcher la réclamation ;
- les assignations faites par Hermes sans appel d'outil : le décomposeur du triage choisit l'assigné des cartes qu'il promeut (`hermes_cli/kanban_decompose.py:224-234`), et le dispatcher applique `kanban.default_assignee` aux cartes sans assigné (`hermes_cli/kanban_db_dispatch.py:2015`, `hermes_cli/kanban_ops.py:91`). Aucun `pre_tool_call` ne les voit ;
- ses propres réglages (`empire.yaml`), son code, l'export figé et `~/empire/garde/env/` : ils ne sont pas protégés ;
- ce qui arrive par l'entrée standard : les fichiers que reçoit `xargs` (une lecture connue suivie par xargs n'est permise que si aucun mot ajouté ne peut devenir la valeur d'une option qui écrit ; sinon, et pour toute autre commande, le texte entier est jugé), le programme qu'un shell ou un interpréteur lit dans un tuyau (jugé sur le texte entier, W4b), le diff que `patch` lit dans un tuyau (texte entier, seconde reprise de W4b), le contenu de `-f programme.awk` (refusé s'il nomme une zone). Dans ce texte entier, seul un chemin absolu, en `~` ou en `$HOME` est vu : un chemin relatif lu par un interpréteur lancé depuis une zone (`cd <zone> && echo '<code>' | python3`) ne l'est pas (patch, lui, voit son dossier jugé comme écrit). Une commande inconnue qui reçoit des chemins sur son entrée standard (hors xargs et patch, par exemple `cpio`) n'est jugée que sur ses mots ;
- les noms de fichiers interpolés par `xargs -I{} sh -c '… {} …'` : le garde juge le script, pas les noms qui y entreront ;
- un programme que lance une lecture d'après une configuration écrite avant (`textconv`, `diff.external` posé dans le `.git/config` d'un dépôt ou dans un `~/.gitconfig` désigné par `HOME`, un alias de git, un `BASH_ENV` ou un `PATH` qui pointe vers un script) : c'est la voie « script écrit puis lancé ». Ce qui est écrit en ligne est jugé : un `-c` (W4), et depuis W4b une variable en tête (`GIT_EXTERNAL_DIFF=… git diff`, `GIT_CONFIG_*`, `LESSOPEN=… less`, `env VAR=…`) ou déclarée dans la même commande (`export GIT_EXTERNAL_DIFF=…`) ;
- une variable posée dans un autre appel d'outil : sa valeur n'est pas dans le texte. De même, une variable inconnue dans un argument d'un `sh -c "…"` entre guillemets doubles, que le shell appelant développe avant (une variable en tête de commande, elle, est jugée) ;
- le contenu des fichiers que sqlite3 lit (`.read`, `-init`), que sed lit (`-f`), et `sudo -D` (le dossier où sudo lance la commande) ;
- un `$( )` entre guillemets qui contient un heredoc, un `case` ou `${ }` : le garde suit Bash 5.3 et zsh (le shell de Claude Code ici), et juge aussi ce que Bash 3.2 exécuterait en fermant plus tôt ; une autre lecture du même texte par un autre shell reste possible.

Au journal, une commande qu'un plugin ajoute à un profil, absente du vocabulaire relevé, s'écrit `?` : elle reste jugée comme une écriture du profil nommé.

Il refuse parfois à tort : un `sqlite3` sans `-readonly` sur une base de Hermes, un `python -c` qui ne fait que lire un fichier de `~/.hermes`. Le geste sûr : copier dans `/tmp` et travailler sur la copie, ou passer `-readonly`. Depuis W4b, aussi : une affectation en tête qui n'est pas dans la liste des inoffensives, devant une commande qui nomme une zone (`X=1 cat ~/.hermes/config.yaml`) ; un interpréteur qui lit son programme sur l'entrée standard dans une commande qui nomme une zone ailleurs ; un `sh -c` dont le script contient une substitution et nomme une zone ; un `sqlite3` qui lit `.read` ou `.import` dans une commande qui nomme une zone. Le geste sûr : retirer l'affectation, donner le programme en argument (`python3 -c`, un fichier), ou lire par cat, grep, head, tail. Depuis la seconde reprise de W4b, aussi : `patch` dont le diff est redirigé depuis un fichier d'une zone (`patch -p1 < ~/.hermes/x.diff`), ou lancé depuis un dossier qui contient une zone (`~`) ; un deno ou un bun dont la sous-commande lit l'entrée standard dans une commande qui nomme une zone ; un texte de SQL où un point suivi de lettres abrège une commande que le garde ne lit pas (`like '.r%'` se lit `.read`) dans un `sqlite3` qui nomme une zone. Le geste sûr : copier le diff hors de la zone et lancer `patch -d <dossier>` ou depuis le dossier du projet.

## Les limites écrites de J1 (paquet L, 29/10)

Le dernier Contrôleur de W4b (`[source privée]`, manques 1 à 4 et 6) a trouvé des voies que le garde accepte. La course aux voies du shell est arrêtée (fiche `[source privée]`, choix A du Monarque) : ces voies s'écrivent ici. Chacune est rejouée sur l'arbre de travail du 29/10, contre une installation Hermes factice : le garde l'accepte, et un jumeau qu'il sait lire est refusé (`[source privée]`). Le Contrôleur a vu l'effet de `uv run -`, de `caffeinate -i touch` et de `git apply --unsafe-paths` dans son dossier d'essai : un fichier témoin créé ou modifié.

- **`uv run -` sur l'entrée standard** (`echo '<code>' | uv run -`, `uv run - <<'EOF' … EOF`, `uv run --script -`). `_uv` passe les mots qui suivent `run` à `apres_options`, qui prend `-` pour une option : il ne reste rien, et rien n'est jugé (`bash_ecrivains.py:253-257` ; `bash_outils.py:116-122`). `python3 -`, lui, est jugé sur le texte entier.
- **`uv tool run` et `npm exec` sur l'entrée standard** (`echo '<code>' | uv tool run python`, `… | npm exec -- node`). uvx et npx sont lus comme des lanceurs (`bash_prefixes.py:49`), pas leurs formes longues. `uv tool` suit la règle des commandes inconnues (`bash_ecrivains.py:254-255`), et npm aussi, faute de traitement propre (`analyse.py:182-199`). Cette règle ne juge que les mots de la commande (`bash_outils.py:185-210`) : le code arrive par le tuyau.
- **Les préfixes mal lus : caffeinate.** Les préfixes prennent une liste commune d'options à valeur, `-n -u -g -k -s -C -i -o -e` (`bash_prefixes.py:26-29, 82-83`). Elle couvre les options à valeur courtes de nice (`-n`, `man nice`), de timeout (`-k`, `-s`) et de stdbuf (`-i`, `-o`, `-e`, leur `--help`). Elle ne convient pas à caffeinate : `man caffeinate` donne `-d -i -m -s -u` sans valeur, et `-t`, `-w` avec. Dans `caffeinate -i rm <zone>`, `-i` prend `rm` pour valeur. Il reste le chemin de la zone, pris pour le programme, et lancer un programme d'une zone est permis (`bash_outils.py:190, 194` : le premier mot n'est pas jugé).
- **`git apply --unsafe-paths` sur l'entrée standard** (`printf -- '--- <zone>…' | git -C /tmp/d apply --unsafe-paths -p0`). Le garde juge le dépôt de `-C` comme écrit (`bash_git.py:126-131`), pas les chemins nommés dans le diff. Or `--unsafe-paths` lève le refus que git oppose à un chemin hors du dépôt (`man git-apply`, « --unsafe-paths »). patch, lui, est jugé sur le texte entier (plus haut).
- **`git status` sur un dépôt de `~/.hermes`** (`git -C ~/.hermes/hermes-agent status`). `status` est une lecture pour le garde (`bash_git.py:36-37, 109`). Or git rafraîchit alors l'index et l'écrit sous verrou (`man git-status`, « BACKGROUND REFRESH »). La règle 10 de la campagne l'interdit sur `~/.hermes` (`[source privée]`).
- **`sqlite3 -readonly` sur une base vivante** (`sqlite3 -readonly ~/.hermes/kanban.db …`). `-readonly` vaut lecture pour le garde (`bash_sqlite.py:152, 171-177`). La règle 10 l'interdit aussi : sqlite3 écrit même pour lire (le `-shm`). Le geste sûr reste la copie dans `/tmp`.
- **`ssh localhost`** (`echo '<commande>' | ssh localhost`). ssh suit la règle des commandes inconnues, sur ses seuls mots (`analyse.py:199` ; `bash_outils.py:185-210`). La commande arrive par le tuyau et tourne sur ce Mac.

**Ce qui les tient : le bac à sable natif de Claude Code**, pour les séances de campagne (`[source privée]`). Le paquet W7 l'éprouve (`[source privée]`), et le pilote l'installe après son verdict. Ce que dit la doc (https://code.claude.com/docs/en/sandboxing, lue le 29/10) :

- les commandes Bash et les processus qu'elles lancent tournent dans le bac (« What the sandbox restricts » ; « Scope » : « The sandbox isolates shell commands and their child processes ») ; un sous-agent garde la configuration du bac de la séance (« Scope », « Subagents ») ;
- l'écriture n'est permise que dans le dossier de travail, le dossier temporaire de l'utilisateur et les dossiers ajoutés (« Filesystem isolation ») ; ailleurs, sur macOS, elle échoue par « Operation not permitted » ;
- une commande du bac ne joint pas un serveur de la machine sur la boucle locale, sauf si `network.allowLocalBinding` est vrai (« A command fails to reach a server on localhost ») ; ssh, qui ignore le mandataire du bac, ne se connecte pas (« Network isolation »).

Les six premières voies écrivent par un processus que lance la commande : le bac les refuse, quel que soit le texte, tant que leurs cibles restent hors des dossiers permis. `ssh localhost` est tenu par le réseau du bac, tant que `allowLocalBinding` reste faux : W7 dit si les tests du harnais en ont besoin. La doc prévient aussi : le bac réduit le risque, il n'est pas une frontière complète (« Limitations ») ; Edit et Write n'y passent pas (« What runs outside the sandbox ») : ils restent jugés par le garde, et par les règles `permissions.deny` que W7 propose.

Le garde garde son rôle : premier filtre, qui refuse tôt et dit pourquoi ; lecteur des autorisations du Monarque ; journal de chaque verdict.

## Les tests

`uv run --no-sync pytest tests/garde` depuis la racine du dépôt. Un test par refus et par acceptation du contrat A4, les entrées JSON du crochet dans `tests/garde/donnees/`, le crochet lancé en vrai processus, le journal sous deux écrivains simultanés. Depuis la reprise : l'absence de contenu au journal pour le crochet, l'enrobage et la carte (`test_journal_contenu.py`), le résumé et son vocabulaire comparé au relevé (`test_resume.py`), les refus `specify`, `decompose`, `boards rm` et `rename` sur un board de production (`test_hermes_production.py`). Depuis W4 : les faux positifs du 29 octobre et leurs jumeaux (`test_faux_positifs.py`), les lectures qui écrivent et les sous-shells (`test_jumeaux.py`), les autorisations bornées à une commande (`test_autorisation_commande.py`), le relevé de l'état (`test_etat.py`), la commande du crochet proposée et le dossier courant piégé (`test_crochet_propose.py`). Chacun d'abord rouge sur le garde figé `6b2e5a7` (`[source privée]`), sauf `test_crochet_propose.py`, qui éprouve la commande et non le code. Depuis la reprise de W4 : la lecture du texte comparée à Bash et zsh (`test_lexique.py`), et, dans `test_faux_positifs.py` et `test_jumeaux.py`, gitleaks `--log-opts`, les délimiteurs en partie entre guillemets, les substitutions, les options abrégées et git `--output`, chacun rouge d'abord sur l'arbre de W4 (`[source privée]`). Depuis W4b : dans `test_jumeaux.py`, xargs qui donne sa valeur à une option d'écriture et les affectations de tête ; `test_interpretes.py` (programme lu sur l'entrée standard, code produit à l'exécution) ; `test_sorties.py` (sqlite3, git hors du dépôt, sed). Rouges d'abord sur l'arbre de W4 reconstitué dans une copie (`[source privée]` : 117 cas rouges ; les jumeaux déjà refusés y restent refusés) ; neuf mutations, chacune dans une copie, font tomber des tests (`[source privée]`). Depuis la seconde reprise de W4b : dans `test_interpretes.py`, perl et ses lettres à valeur, ruby `-i`, les options à valeur des shells, patch, deno, bun, m4, uvx, npx, bunx ; dans `test_sorties.py`, les commandes à point abrégées de sqlite3, `.output '|…'`, et git `--work-tree=`, `--git-dir=`. Rouges d'abord sur l'arbre de la première reprise (`[source privée]` : 65 cas ; `rouge-sqlite-tuyau.txt` : 4 ; `rouge-ruby.txt` : 2, sur une copie) ; treize mutations, chacune dans une copie, font tomber des tests (`[source privée]`).
