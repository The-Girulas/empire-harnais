# Pulse : le recensement des déclencheurs de l'Empire

> **In English.** Pulse lists everything that triggers the Empire, then compares this catalogue with a raw reading of the startup services, the crontab, the Hermes routines, webhooks and boards; an unexplained gap returns 1. Its five actions (recenser, releve, ecarts, chiffrer, couts) write only to the folder given by `--sortie`, and to the event stream with `--flux`; `couts --envoyer` starts the creation of one card per overspend. The detailed note below is in French; its codes, such as package or requirement numbers, refer to the private project that built the harness. Read in English: [Modules](reference/modules.md) and the [documentation index](index.md).

Pulse dit tout ce qui déclenche l'Empire (R49, EX-015). Trois commandes, en lecture seule :

- `empire pulse recenser --sortie <dossier> [--base <inventaire J0 ou catalogue.json>] [--explications <yaml>]` écrit `catalogue.json` et `catalogue.md`.
- `empire pulse releve --sortie <dossier>` enregistre un relevé brut par les outils (`launchctl list`, `crontab -l`, `hermes … cron list --all`, `webhook list`, `kanban boards list`). C'est du harnais : pour une preuve indépendante, le relevé se fait par les commandes elles-mêmes (voir « Le relevé indépendant »).
- `empire pulse ecarts --catalogue <json> --releve <dossier> [--explications <yaml>]` compare l'un à l'autre. Un écart non expliqué fait rendre 1.

Hors du bac, par l'environnement d'un export figé et `--config` en clair (`[source privée]`, « Le code lancé hors du bac », point 4). Sous le bac, `crontab -l` et `launchctl list` échouent : leurs captures comptent comme `releve_incomplet`.

## Les sources recensées

Toutes réglées par `pulse.sources`. Chaque déclencheur porte : identifiant, catégorie, profil, cadence, ce qu'il lance, s'il appelle un modèle, état, preuve.

| Catégorie | Lu dans | Module |
| --- | --- | --- |
| `launchagents` | les plists de `chemins.services_demarrage` | `src_launchd.py` |
| `crontab` | `crontab -l` | `src_cron.py` |
| `cron_hermes` | `cron/jobs.json` de chaque profil | `src_cron.py` |
| `scripts` | les commandes des trois sources ci-dessus | `src_scripts.py` |
| `webhooks` | `platforms.webhook` et `webhook_subscriptions.json` de chaque profil | `src_hermes.py` |
| `kanban` | `kanban.*` de la config racine, boards | `src_hermes.py` |
| `passerelle` | le code installé de la passerelle, le Ticker du Desktop, `gateway_state.json`, **les plugins activés** | `src_passerelle.py`, `src_desktop.py`, `src_plugins.py` |

## La source neuve : les plugins activés (X49)

`src_plugins.py` recense, pour chaque profil (la racine comprise), ce que portent les plugins que Hermes charge. Ils tournent dans la passerelle : leurs entrées vont sous `passerelle`, sans clé de réglage neuve. La source passe donc par la valeur `passerelle` de `pulse.sources`, une énumération fermée du schéma, sans valeur neuve : `recenser.py` (`_collecter`) l'appelle dans la branche `passerelle`, et retirer `passerelle` de `pulse.sources` la retire aussi. Sans `pulse.sources` dans `empire.yaml`, le défaut du module (`pulse/defauts.yaml`) porte `passerelle`.

**Ce qui est activé.** Lu dans le `config.yaml` du foyer, comme Hermes v0.22.5 le lit :
- `plugins.enabled`, moins `plugins.disabled` : un plugin général est opt-in (`hermes_cli/plugins_discovery.py:112-131`, `:278-279`, `:299-303`) ;
- `memory.provider` : un fournisseur de mémoire (`kind: exclusive`) ne passe pas par `plugins.enabled` (`plugins_discovery.py:281-285` ; `plugins/memory/__init__.py:497-504`).

Le plugin se cherche dans `<foyer>/plugins/<nom>`, ou le dossier dont le `plugin.yaml` porte ce nom (`plugins_discovery.py:209-211`, `:266` ; `plugins/memory/__init__.py:147-160`). Sans `plugin.yaml`, Hermes ne le charge pas (`hermes_cli/plugins.py:6-7`) : état `non_charge`. Dossier absent : `introuvable`.

**Ce qui déclenche.** Le code du plugin se lit sans l'importer. Chaque site est un déclencheur : `threading.Thread(`, `threading.Timer(`, `create_task(`, `ensure_future(`, `register_hook("<crochet>"`, `register_platform(`. Les dossiers de tests, `dist`, `node_modules` et les environnements sont sautés. La clé d'un site : `crochet:<nom>`, `plateforme`, ou `<fichier>:<fonction>`.

**Le jugement.** `src_plugins_juges.py` tient, par plugin et par clé, la cadence, ce que le site lance et s'il appelle un modèle, chaque fois avec la ligne du code installé. Un site absent de cette table sort « inconnu » et compte comme écart `non_qualifie` dans `pulse ecarts` : un plugin qui change ou un plugin nouveau ne passe pas inaperçu. Un plugin activé sans site sort une ligne « aucun déclencheur », avec sa raison.

**Le sommeil de mnemosyne.** Deux fils (`~/.hermes/plugins/mnemosyne/__init__.py:1405` et `:2609`) :
- `sommeil-auto` : tous les 10 tours d'une session (`:1319-1320`), si les souvenirs de travail passent le seuil `memory.mnemosyne.sleep_threshold` (défaut 50, `:569`, `:710-715`) et qu'un au moins, non consolidé, a plus de la moitié de `MNEMOSYNE_WM_TTL_HOURS` (défaut 168 h, paquet `mnemosyne`, `core/beam.py:277` ; `:1393-1396`). Son interrupteur, dans cet ordre (`:695-707`) : les arguments de Hermes, puis `memory.mnemosyne.auto_sleep` du `config.yaml` du foyer, puis la variable `MNEMOSYNE_AUTO_SLEEP_ENABLED` de l'environnement de la passerelle, puis vrai (`:570`). Pulse lit la clé : fausse, état `desactive` ; absente, état `actif` (voir « Les limites »).
- `sommeil-fin-de-session` : à chaque fin de session (`:2583`), sans interrupteur, sauf le budget de réflexion (`:2592-2595`).

La clé `auto_sleep_enabled` de `~/.hermes/mnemosyne/config.yaml` ne règle aucun des deux : le plugin ne la lit pas (`/usr/bin/grep -rnE "(^|[^_A-Za-z])auto_sleep_enabled"` sur `~/.hermes/plugins/mnemosyne/` : aucune ligne ; son attribut `_auto_sleep_enabled` vient de `:570` et `:706`) ; dans le paquet, elle n'apparaît que dans la table des réglages (`core/config.py:146`, `:276`) et les gabarits de profils (`core/profiles.py`), et rien ne la recopie dans l'environnement (les seules écritures de `os.environ` du paquet sont `cli.py:1130` et `mcp_server.py:329`, hors du chemin du plugin).

Les deux fils appellent `beam.sleep` (`core/beam.py:8264` ; `sleep_all_sessions` y passe aussi, `:8660`). Il appelle `summarize_memories` si `llm_available()` (`:8426`, `:8439`), puis la proposition de mise à jour du modèle de l'utilisateur (`:8474-8484` ; `core/model_refresh.py:175`, active par défaut, `:40`). Un modèle n'est appelé que par trois voies : le modèle auxiliaire de Hermes, si `MNEMOSYNE_LLM_ENABLED` (défaut vrai, `core/local_llm.py:23`) et `MNEMOSYNE_HOST_LLM_ENABLED` (défaut faux, `:54`) valent vrai et qu'un backend est enregistré (`:291-295`, `:320`) ; une API distante, si `MNEMOSYNE_LLM_BASE_URL` est posée (`:36`, `:559-560`, `:622`) ; un modèle local GGUF (`:629`), mais ni `llama_cpp` ni `ctransformers` n'est installé dans l'environnement de la passerelle (`find`, 30/10). Sinon, un repli sans modèle (AAAK, `core/beam.py:8463`). Ces variables se lisent dans l'environnement, à l'import (`local_llm.py:23`, `36`, `54`), pas dans `~/.hermes/mnemosyne/config.yaml`. Pulse ne lit pas cet environnement, et le `.env` ne se lit pas (règle commune 3). D'où `appel_modele: non_etabli` (« non établi »).

## Le changement depuis J0

`--base` prend l'inventaire de J0 (`[source privée]`) ou un `catalogue.json` antérieur. Avec un catalogue, la clé est l'identifiant. Avec J0 :

| Catégorie | Clé de comparaison | Tirée de J0 | Pourquoi |
| --- | --- | --- | --- |
| `cron_hermes` | `cron_hermes:<profil>:<id>` | § 3 | J0 a l'identifiant |
| `crontab` | `crontab:<nom du script>` | § 4 | idem |
| `launchagents` | `launchagents:<libellé>` | § 5 | idem |
| `kanban` | l'identifiant (`kanban:dispatcher`, `kanban:decomposeur`) | § 6, ligne « Dispatcher Kanban » ; l'état du décomposeur par `auto_decompose: <valeur>` | J0 décrit les deux dans une ligne |
| `passerelle` | l'identifiant ; `passerelle:adaptateurs` pour les adaptateurs ; `passerelle:plugin:<dossier>` pour un plugin | § 6, une ligne par mécanisme (`base_j0.MECANISMES`) | J0 ne donne ni profil ni site |
| `scripts` | `scripts:<nom du fichier>` | § 3 (« Ce qu'il réveille »), § 4 (« Script »), § 5 | J0 ne donne que le nom |
| `webhooks` | `webhooks:plateforme`, active si un profil l'est | § 6, ligne « Webhooks » | J0 n'a qu'une ligne |

Ces quatre dernières ne se comparent que si la base porte le § 6 : un extrait sans lui les laisse « non comparées ». L'état du Ticker du Desktop n'est pas comparé : il dépend des backends ouverts à l'instant. Une tâche du code de la passerelle absente de J0 porte une note automatique : J0 ne nommait que ses mécanismes ; sa présence en J0 n'est établie que si la version de Hermes est la même.

## Le relevé indépendant

`pulse ecarts --releve <dossier>` lit les fichiers que nomme `pulse/releve.py` (`fichiers_attendus`) : `launchctl.txt`, `crontab.txt`, `profils.txt`, `cron-<profil>.txt`, `webhook-<profil>.txt`, `kanban-boards.txt`, selon `pulse.sources`. Pour une preuve indépendante du harnais, ces fichiers se font par les commandes elles-mêmes, hors du bac, valeurs masquées. Un fichier manquant, vide ou en échec est un écart `releve_incomplet`, qu'aucune règle n'explique (`pulse/ecarts.py`, `INEXPLICABLES`).

## Les explications

`--explications <yaml>` : des `regles` (`categorie`, `type`, `cle`, `raison`, `source`) qui expliquent un écart, et des `changements` (`cle`, `raison`, `source`) qui annotent le changement depuis la base. La `cle` est un motif `fnmatch`.

## Les limites

- Les plugins se lisent sans les importer : un fil lancé par une bibliothèque qu'un plugin appelle (le paquet `mnemosyne` lui-même, par exemple) n'est vu que si le plugin le lance dans son propre code.
- Le jugement d'un site est une table écrite à la main, citée ; elle se refait quand un plugin change. Un site nouveau sort « inconnu » et bloque `pulse ecarts`.
- Seuls les plugins des profils trouvés (la racine et `profiles/*/config.yaml`) sont lus. Les plugins livrés avec Hermes (`hermes-agent/plugins/`) et les paquets pip ne sont pas recensés : un plugin livré de genre `backend` se charge sans `plugins.enabled` (`plugins_discovery.py:292-294`). Besoin écrit pour J2.
- Le relevé brut ne voit pas les plugins : leur preuve est le code et la lecture par clé de `plugins.enabled`, pas un outil de Hermes.
- L'état `actif` du sommeil automatique ignore la variable `MNEMOSYNE_AUTO_SLEEP_ENABLED`, qui sert de défaut quand `memory.mnemosyne.auto_sleep` est absente (`~/.hermes/plugins/mnemosyne/__init__.py:570`, `:700-706`). Elle vit dans l'environnement de la passerelle (son `.env` ou le service qui la lance), que Pulse ne lit pas. Clé absente, `actif` est donc le défaut du plugin, pas un état établi. De même pour l'âge d'éligibilité, `MNEMOSYNE_WM_TTL_HOURS`.
- `appel_modele: non_etabli` pour le sommeil de mnemosyne : les variables qui en décident (`MNEMOSYNE_LLM_ENABLED`, `MNEMOSYNE_HOST_LLM_ENABLED`, `MNEMOSYNE_LLM_BASE_URL`, `MNEMOSYNE_SLEEP_MODEL_REFRESH_ENABLED`) vivent dans le même environnement. Les établir demande un essai isolé ou une lecture que les règles de J1 n'ouvrent pas : besoin écrit pour J2.
- Pour suivre le chargeur de Hermes, Pulse lit dans le `config.yaml` de chaque foyer `plugins.enabled`, `plugins.disabled`, `memory.provider` et `memory.mnemosyne.auto_sleep`. Il n'en écrit aucune valeur, seulement l'état qui en découle.

## Le coût par général (V2-3)

`empire pulse couts [--flux] [--cartes] [--envoyer]` (enregistrée par `pulse/cli.py`) relève la dépense de chaque profil depuis les sources de `pulse.cout.sources` (`session_model_usage`, `executions`, `usage_audit`, `auxiliaires`, `admissions`), juge les plafonds de `pulse.cout.plafonds` (par profil, `jour_usd` et `semaine_usd` ; `{}` : aucun), cite au plus `pulse.cout.preuve_sessions_max` sessions en preuve, et avec `--envoyer` crée la carte de dépassement sur `pulse.cout.board` (null : le board courant). Seule `--envoyer` lance un processus. Les retours de conversion se jugent sur `pulse.retours.minimum` et `pulse.retours.hausse_semaines`.

Les crochets `post_auxiliary_call` et `post_gateway_admission` du plugin `empire` (`pulse.crochets.Crochets`) écrivent `appel_auxiliaire` (`session`, `hors_session`, `erreur`) et `admission` (`admis`) au flux ; la commande écrit `cout` (`releve`, `depassement`). Le plafond du Contrôleur s'écrit dans `pulse.cout.plafonds`, sous le nom de son profil.
