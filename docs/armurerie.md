# L'Armurerie

> **In English.** The Armoury (`empire armurerie`) lists by script everything the Empire has, per Hermes profile: skills, tools, MCP servers, plugins, scripts, local models and routines. It compares this catalogue with the initial inventory and checks that each addition is logged in the additions registry. It never writes under the Hermes home: it writes only under its output folder. The detailed note below is in French; its codes, such as package or requirement numbers, refer to the private project that built the harness. Read in English: [Modules](reference/modules.md) and the [documentation index](index.md).

J3, paquet C3. Lignes de recette : R43 (le catalogue et son onglet) et R44 (chaque ajout tracé). Spécification : `[source privée]`, critères C3-1 à C3-18.

L'Armurerie recense par script tout ce dont l'Empire dispose : skills, outils, serveurs MCP, plugins, scripts, modèles locaux et routines, par profil de Hermes. Elle compare ce catalogue à l'inventaire de J0, et juge que chaque ajout est tracé au registre des ajouts.

Le module vit dans `src/empire_harnais/armurerie/`. Il lit en lecture seule sous `chemins.hermes`, n'écrit que sous `--sortie`, ne lance aucun sous-processus, n'ouvre aucune connexion, ne lit aucune base SQLite et n'importe pas `hermes_cli`.

## Les quatre actions

`empire armurerie <action> [--config <empire.yaml>] [--json]`. Codes : 0 accepté, 1 refusé, 2 erreur d'usage (un `--config` nommé qui n'existe pas rend 2). Avec `--json`, la sortie standard porte un seul document JSON. Sortie et erreur passent le masque de `secrets.motifs`.

| Action | Options | Ce qu'elle rend |
| --- | --- | --- |
| `recenser` | `--sortie <dossier>`, `[--modeles <fichier>]` | écrit `<sortie>/catalogue.json`, et `<sortie>/onglet/` si `extensions.armurerie.onglet` vaut `true` ; 0, ou 1 si une source est illisible (le catalogue est écrit quand même, chaque source nommée sur l'erreur et sous `anomalies`) ; 2 pour une déclaration des modèles fautive ou une sortie sous `chemins.hermes` |
| `ecarts` | `--catalogue <catalogue.json>`, `--base <inventaire-armurerie.md>`, `[--explications <fichier>]` | 0 si chaque écart avec J0 est expliqué, 1 sinon ; 2 pour une explication sans `raison` ou sans `type` |
| `controle-ajouts` | `--registre <fichier>` | 0 si chaque entrée du registre passe, 1 sinon, une ligne par manque ; 2 pour un fichier sans en-tête de registre |
| `audit` | `--avant <catalogue.json>`, `--apres <catalogue.json>`, `--registre <fichier>` | 0 si chaque ajout est tracé, 1 sinon (« ajout non tracé : <id> » et les manques de son entrée) ; les retraits sont listés, jamais refusés |

L'enregistrement de la commande dans `MODULES` de `src/empire_harnais/cli.py`, et la ligne du module dans `docs/INTERFACES.md`, § 1, se font à l'intégration, par le pilote.

## La clé `extensions.armurerie`

Le module ne pose aucun `defauts.yaml` et aucune clé neuve. Il lit quatre clés, toutes par `config.valeur` :

| Clé | Lue par | Effet | Sans la clé |
| --- | --- | --- | --- |
| `extensions.armurerie.onglet` | `recenser` | `true` : l'onglet est écrit sous `<sortie>/onglet/` ; `false` : aucun dossier `onglet/` (un onglet de l'Armurerie laissé par un passage précédent est retiré), et le même `catalogue.json` | `true`, comme l'exemple |
| `extensions.armurerie.regle` | `controle-ajouts`, `audit` | les étapes de la règle « utiliser, sinon chercher, sinon créer », dans leur ordre ; une entrée doit justifier chaque étape jusqu'à son `issue` | `[utiliser, chercher, creer]`, comme l'exemple |
| `chemins.hermes` | `recenser` | l'instance recensée, en lecture seule | le socle |
| `secrets.motifs` | toutes | le masque de tout ce qui est écrit ou affiché | le socle |

Les deux essais de R39 : `onglet` à `true` puis `false` sur le même arbre (`tests/armurerie/test_acceptation_onglet.py`, `test_c3_8_l_onglet_coupe`) ; `regle` à trois puis deux étapes sur le même registre (`tests/armurerie/test_acceptation_ajouts.py`, `test_c3_15_la_regle_a_deux_valeurs`).

## Le catalogue

`catalogue.json` porte :

- `format` : 1 ;
- `racine` : `chemins.hermes`, écrit `~/...` ;
- `profils` : la liste triée des profils lus. `default` est la racine de `chemins.hermes` ; chaque `profiles/<nom>/` non caché qui porte un `config.yaml` est un profil ;
- `resume` : pour chaque type, le compte de ses armes par profil ;
- `armes` : rangées par `id`. Chaque arme porte `id` (`<type>:<profil>:<nom>`), `type`, `profil`, `nom`, `etat` et `preuve`, le fichier lu, écrit `~/...` sous le dossier personnel. Pour toute arme hors de l'état `absent`, la preuve existe ;
- `anomalies` : les sources illisibles, nommées par leur fichier, jamais par leur contenu.

Rien n'y dépend de l'heure ni des réglages de l'onglet : deux passages sur le même arbre écrivent les mêmes octets. L'historique git du catalogue ne montre donc que des changements réels (R44).

Les sources, type par type, telles que Hermes installé les lit (`~/.hermes/hermes-agent`) :

| Type | Source | Nom | État |
| --- | --- | --- | --- |
| `skill` | chaque `SKILL.md` sous `<profil>/skills/`, par le parcours de Hermes : il suit les liens et saute `.archive`, `.hub`, `.git`, les dossiers d'environnement et les dossiers de soutien d'une skill (`agent/skill_utils.py:24-32`, `:859-868`) | le `name` de l'en-tête, lu comme Hermes le lit (`agent/skill_utils.py:67-87`), sinon le nom du dossier | `installe` |
| `outil` | chaque ensemble de `toolsets` et de `platform_toolsets.<plateforme>` ; chaque outil de `provides_tools` du `plugin.yaml` d'un plugin du profil | le nom de l'ensemble ou de l'outil ; `origines` dit d'où il vient | `actif` ; pour un outil de plugin, l'état du plugin, et `declare` : le manifeste déclare, il ne décide pas de ce qui se charge |
| `mcp` | chaque clé de `mcp_servers` | la clé | `desactive` si `enabled` est faux, lu comme Hermes (`tools/mcp_tool_common.py:124-144`), sinon `actif` ; `transport` vaut `http` avec `url`, `stdio` avec `command` |
| `plugin` | chaque dossier non caché de `<profil>/plugins/` | le `name` de son `plugin.yaml`, sinon le nom du dossier | `desactive` s'il est dans `plugins.disabled`, `actif` s'il est dans `plugins.enabled`, `inactif` sinon ; le nom du manifeste et celui du dossier valent tous deux (`hermes_cli/plugins_discovery.py:262-299`) |
| `script` | chaque fichier non caché sous `<profil>/scripts/`, à toute profondeur, hors `__pycache__` | son chemin relatif à `scripts/` | `installe` |
| `routine` | chaque routine de `<profil>/cron/jobs.json` | son `name`, sinon son `id` | celui de `empire_harnais.pulse.src_cron.etat_job` : `actif`, `en_pause`, `desactive`, `termine` |
| `modele` | la déclaration des modèles locaux (ci-dessous) ; profil `commun` | son `nom` | `present` si le chemin sondé existe, `absent` sinon |

Un lien cassé reste une arme, à l'état `absent`. Deux armes de même `id` n'en font qu'une, la première du parcours ; les preuves des autres vont sous `doublons`. Un plugin choisi par `memory.provider` porte `fournisseur_memoire` ; un plugin qui a son propre onglet porte `onglet`.

D'un serveur MCP, le catalogue garde le nom, l'état et le transport : jamais `env`, `headers`, `args` ni l'adresse. Une valeur qui répond à `secrets.motifs` n'apparaît dans aucun fichier écrit, ni sur la sortie, ni sur l'erreur ; le catalogue est écrit quand même.

### Les modèles locaux

La déclaration du module est `src/empire_harnais/armurerie/modeles.yaml` : Chandra, Docling et Apple Vision, puis Surya, Tesseract, le modèle de llama.cpp, les voix Pocket et OmniVoice, et faster-whisper, aux lieux de l'inventaire de J0 (§ 7). `--modeles <fichier>` la remplace. La forme :

```yaml
modeles:
  - nom: chandra                              # exigé
    preuve: ~/.cache/cerveau-ocr/chandra-ocr-2  # exigé : le chemin sondé
    description: Chandra OCR 2
    profils: [juriste]
```

Un chemin relatif se lit depuis le dossier de la déclaration. Une entrée sans `nom` ou sans `preuve`, ou un `nom` en double, rend le code 2 et se nomme.

### Hors du catalogue

Les armes hors de `chemins.hermes` et hors des modèles déclarés n'y sont pas : les scripts d'`Officine`, les outils de `~/Dossiers/outils`, les plugins livrés avec Hermes. Une source de plus se propose au pilote, avec sa ligne de J0.

## L'onglet

Avec `extensions.armurerie.onglet: true`, `recenser` écrit `<sortie>/onglet/`, un plugin de tableau de bord de Hermes (`website/docs/user-guide/features/extending-the-dashboard.md`, lignes 364, 427 à 485) :

- `onglet/dashboard/manifest.json` : `name` vaut `armurerie`, `label` vaut `Armurerie`, `tab.path` vaut `/armurerie`, `entry` vaut `dist/index.js` ; aucune clé `api`, donc aucun code côté serveur ;
- `onglet/dashboard/dist/index.js` : une IIFE qui prend React au SDK du tableau de bord (`window.__HERMES_PLUGIN_SDK__`) et appelle `window.__HERMES_PLUGINS__.register("armurerie", ...)`. Le paquet porte le catalogue entier : le résumé par type et par profil, puis la liste des armes, filtrable par type et par texte. Aucun appel réseau.

### Le lieu de l'onglet

Le dossier `onglet/` s'installe en `~/.hermes/plugins/armurerie/`, ce qui place le manifeste en `~/.hermes/plugins/armurerie/dashboard/manifest.json`. C'est l'onglet « Armurerie » du tableau de bord de Hermes : le moyen natif passe avant un module ajouté. L'installation est un geste de classe 1, dans un bloc, hors du paquet ; le catalogue final se tire après les relèves.

Ce que dit le code installé, à vérifier au moment de l'installation : le tableau de bord découvre chaque `~/.hermes/plugins/<nom>/dashboard/manifest.json` sans regarder `plugins.enabled` (`hermes_cli/web_server_dashboard.py:565-596`) ; seules les routes `api` d'un plugin de l'utilisateur exigent `plugins.enabled` (`hermes_cli/web_server_dashboard.py:798-810`). La doc dit qu'un tableau de bord servant plusieurs profils filtre par les `plugins.enabled` et `plugins.disabled` du profil demandé (`extending-the-dashboard.md:827-832`). L'onglet n'a pas de clé `api` : l'activation par `plugins.enabled` est donc à éprouver sur le tableau de bord, pas supposée.

## L'écart avec J0

`ecarts` lit dans l'inventaire de J0 (`[source privée]`, dépôt de la campagne) :

- le tableau du § 1, d'en-tête `| Catégorie | default | chasseur | juriste | poste | Source |` : le premier entier de chaque cellule de cinq lignes. « Skills installées (actives) » pour `skill`, « Plugins hors livrés (activés) » pour `plugin`, « Serveurs MCP » pour `mcp`, « Routines (actives) » pour `routine`, « Scripts de profil » pour `script` ;
- le premier tableau d'en-tête `| Nom | Profil | Transport | État | Usage | Source |` (§ 4) : les serveurs MCP nommés, par profil.

`outil` et `modele` n'ont pas de base en J0 : ils vont sous `sans_base`, jamais en écart.

Un écart porte `type`, `profil`, `cle`, `j0`, `catalogue`, `explique` et `raison` :

- un compte qui diffère : `cle` vaut `compte`, `j0` et `catalogue` sont les deux entiers ;
- un serveur MCP nommé d'un seul côté : `cle` est son `id` (`mcp:<profil>:<nom>`), `j0` et `catalogue` sont des booléens ;
- un profil d'un seul côté : `type` et `cle` valent `profil`, `j0` et `catalogue` sont des booléens ; ses comptes ne sont pas comparés.

Les explications, un fichier YAML :

```yaml
explications:
  - type: skill            # exigé
    profil: poste          # absent : vaut pour tous
    cle: compte            # absent : vaut pour toutes
    raison: Skill archivée par le curateur.   # exigé
```

La première explication qui répond à un écart l'explique : l'écart porte `explique: true` et sa `raison`. `--json` rend `{"ecarts": [...], "non_expliques": <entier>, "sans_base": [...]}`.

## Le registre des ajouts

Un registre Markdown du vault, au format des registres (`docs/INTERFACES.md`, § 5 ; `src/empire_harnais/registres/entrees.py`) : un en-tête qui porte au moins `registre` et `redacteur`, puis une entrée par ajout, un titre `## <id> · <titre>` suivi d'un bloc YAML. Chaque champ est exigé :

````markdown
---
registre: armurerie
redacteur: default
relecture: hebdomadaire
lecteurs: [tous]
---

## A-2026-11-17-01 · La skill de lecture intégrale du juriste

```yaml
id: A-2026-11-17-01
date: 2026-11-17
arme: skill:juriste:nouvelle          # <type>:<profil>:<nom>, le type parmi les sept
justification:                        # l'entrée du registre des manques ou des problèmes
  registre: manques
  entree: M-2026-11-12-03
  motif: Le juriste ne relit pas chaque pièce en entier.
issue: creer                          # une étape de extensions.armurerie.regle
regle:                                # chaque étape jusqu'à issue comprise, un texte
  utiliser: lecture-integrale existe chez default, mais diverge de la doctrine.
  chercher: Index du hub et catalogue des plugins, aucun résultat.
  creer: Écrite d'après la fiche d'arme du juriste.
examen:
  source: profils/juriste/skills/nouvelle/SKILL.md
  licence: MIT
  acces: Lecture des pièces ; aucune écriture ; aucun réseau.
essai:
  mode: banc                          # ombre ou banc
  preuve: [source privée]
statut: en_essai                      # en_service, en_essai, en_ombre, a_retirer, retiree
```
````

`controle-ajouts` nomme chaque manque par l'entrée et le chemin pointé du champ : `date`, `arme`, `justification.entree`, `issue`, `regle.chercher`, `examen.licence`, `essai.mode`, `essai.preuve`, `statut`. Un identifiant en double est un manque de la seconde entrée. `--json` rend `{"entrees": <entier>, "manques": [{"entree", "champ", "detail"}]}`.

`audit` tient pour ajout chaque arme de `--apres` absente de `--avant`. Un ajout est tracé si une entrée du registre le nomme dans `arme` et passe le contrôle. `--json` rend `{"ajouts": [...], "retraits": [...], "non_traces": [...], "manques": [...]}`.

## La preuve de R43 et de R44

- R43 : `empire armurerie recenser` sur l'instance, après les relèves ; `empire armurerie ecarts` contre l'inventaire de J0, chaque écart expliqué ; une capture de l'onglet installé.
- R44 : le catalogue sous git dans le vault, son historique ; un ajout de la campagne, son entrée au registre, `controle-ajouts` et `audit` au vert.
