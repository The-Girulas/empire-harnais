# Le Contrôleur (`empire_harnais.controle`)

> **In English.** The controller module holds what Hermes lacks: the intensity of a card, the probation rules of each general and their history, the sample draw, the review plan, the packet sent to the controller and the grid of its verdict. The `controleur` profile judges; it produces nothing. The detailed note below is in French; its codes, such as package or requirement numbers, refer to the private project that built the harness. Read in English: [Review](concepts/review.md) and the [documentation index](index.md).

Paquet A3, vague A de J2. Le module tient ce que Hermes n'a pas : l'intensité d'une carte, les
règles de passage d'un général et leur historique, le tirage de l'échantillon, le plan de revue,
le paquet transmis au Contrôleur et la grille de son verdict. Le profil `controleur` juge ; il ne
produit rien. Sources : `[source privée]` de la campagne, `[source privée]` lignes R11, R16, R30,
R39, R68 et R90.

En J3 : le paquet C10 fait lire au tirage l'intensité de chaque général, écrit chaque tirage à
l'historique et livre la simulation de R68 (« L'historique d'intensité et la simulation ») ; le
paquet C7 ajoute la commande `empire generaux`, les contrôles de R17, R19, R75 et R76
(« Les contrôles des généraux »).

## En bref

```sh
python profils/default/scripts/controle/echantillonner.py \
  --config empire.yaml --db <kanban.db> --board <slug> \
  --curseur <curseur.json> --historique <historique.jsonl> --consignes <dossier> \
  [--graine <n>] [--executer] [--verdict <verdict.json>]
```

- **À blanc par défaut.** Sans `--executer`, le script rend son plan en JSON (graine, cartes
  tirées, paquets, commandes) et n'écrit rien : ni curseur, ni consigne, ni historique. Le plan
  porte sous `historique` les lignes de tirage que `--executer` écrirait (C10).
- **`--executer`.** Il consigne chaque paquet sous `--consignes`, lance pour chaque carte tirée
  `hermes kanban --board <slug> create "Revue de <id>" --body-file <paquet consigné>
  --assignee <profils.controleur> --skill grille-controleur [--skill <profils.controleur_skills>]
  --idempotency-key revue-<id>`, ajoute ses lignes de tirage à `--historique` (C10), puis
  avance le curseur. Un second passage sur la même base ne tire rien de plus et ne lance rien.
  Le curseur s'arrête avant la première commande ratée.
- **`--verdict <fichier>`.** Il lit un verdict (la grille, plus bas) et ajoute son lot à
  l'historique d'intensité, une seule fois par carte de revue. À blanc, il dit seulement ce
  qu'il ajouterait.
- **Codes.** 0 accepté ; 1 refusé ou commande ratée ; 2 erreur d'usage.
- **Lecture seule.** La `kanban.db` s'ouvre en `mode=ro`. D'une carte, le script ne lit que
  `id`, `assignee`, `status`, `body` et `completed_at`. Une carte finie a le statut `done`.
- **Celui qui fait ne juge pas.** Une carte tenue par `profils.controleur` ne lui est jamais
  confiée : le plan la nomme sous `ecartees`.

Pourquoi une carte neuve, et non `request-review` : `request_review` ne fait passer en revue
qu'une carte `running` ou `ready` (`hermes_cli/kanban_db.py:3267` installé). Une carte finie n'y
entre pas.

## La convention `controle:`

La fiche de contrôle vit dans l'en-tête YAML de tête du corps de la carte, à côté de `patron:`.
Amadeus l'écrit à la création de la carte (A1).

```yaml
---
patron: {etape: 7, niveau: Quete}
controle:
  categorie: livrable          # une clé de controle.intensite_defaut
  intensite: 2                 # facultatif ; fixée au classement, elle prime sur la table
  phase: passage               # pour une routine : creation ou passage (controle.routine)
  zone_dangereuse: false
  genre: code                  # facultatif : code ou livrable_client
  criteres:                    # un texte non vide par nom de controle.criteres_intensite
    impact: une erreur se voit et se corrige
    reversibilite: réversible par git
    volume: une page
    nouveaute: déjà faite trois fois
    historique_general: aucun écart au dernier lot
---
```

Un critère sans texte rend la fiche « intensité non justifiée ». Une catégorie absente de la
table est refusée, nommée. Pour un profil non relevé, une intensité au-dessus de
`controle.intensite_max_bot_non_releve` est refusée (EX-138).

## Le tirage

- intensité 0 hors zone dangereuse : jamais tirée ;
- intensité 1 hors zone : `controle.echantillon` cartes par général ; nul, toutes, et le plan
  dit « controle.echantillon non chiffré » ;
- zone dangereuse, intensité 0 ou 1 : `ceil(controle.zone_dangereuse × n)` parmi les n ;
- intensité 2 ou 3 : non tirée, comptée sous `porte_p7` ; sa revue passe par la porte P7 (A6) ;
- fiche illisible, absente ou « intensité non justifiée » : tirée, et nommée sous `nommees`.

Une même graine rend le même tirage ; sans `--graine`, elle vient du système et le plan la porte.

L'intensité du général règle le tirage (C10, R68). `tirer(cartes, reglages, *, graine=None,
etats=None)` : `etats` donne l'état de chaque général, son `assignee`. La routine et la
simulation lui passent les états rejoués de l'historique.

- `normal` et `reduit` : la règle ci-dessus, inchangée. De même sans `etats`, pour un général
  absent de `etats`, ou pour une carte sans assigné ;
- `renforce` : toute carte d'intensité 1 du général et toute carte de zone dangereuse du
  général sont tirées, quels que soient `controle.echantillon` et `controle.zone_dangereuse` ;
- `arret` : toute carte d'intensité 0 ou 1 du général est tirée, hors zone comprise ;
- quel que soit l'état : une carte d'intensité 2 ou 3 n'est pas tirée et va à `porte_p7` ; une
  fiche illisible, absente ou non justifiée est tirée et nommée ;
- un état hors des quatre est refusé.

La sortie porte `raisons` : chaque carte lue vers un texte qui nomme la règle qui a décidé de
son sort. Porte P7 : `P7`. Intensité 0 non tirée : `intensité 0`. Zone dangereuse :
`controle.zone_dangereuse`. Intensité 1 : `controle.echantillon`. Fiche nommée : le texte du
refus. Un général en renforcé : l'état `renforce` à côté de sa règle. Un général à l'arrêt :
`controle.passage.arret`.

## Le passage et l'historique

Quatre états : `normal`, `renforce`, `reduit`, `arret`. Un général neuf part de
`controle.intensite_initiale_general`. Les seuils sont ceux de `controle.passage`. L'arrêt ne se
quitte par aucune séquence de lots. L'historique est un JSONL, jamais récrit. Un lot y ajoute
une ligne (`type: lot`, horodatage UTC, général, carte, résultat, état d'avant, état d'après,
règle) ; un tirage y ajoute ses lignes de tirage (C10, section suivante). L'état se relit en
rejouant les lots du général depuis sa première ligne.

L'historique est mêlé depuis C10 :

- une ligne de tirage (`type: tirage`) ne compte jamais comme un lot ;
- une ligne sans `type` qui porte `resultat` est un lot : les historiques d'avant C10 se lisent
  tels quels ;
- le départ d'un général est sa première ligne : l'état d'avant d'un lot, ou l'intensité d'un
  tirage, même si `controle.intensite_initiale_general` a changé depuis ; sans ligne, la clé ;
- une ligne sans `general`, un tirage sans `intensite`, une ligne qui n'est ni un tirage ni un
  lot : refusés, le numéro de la ligne nommé ;
- `lire_historique`, `etat`, `ajouter_lot` et `--verdict` gardent leur interface.

## L'historique d'intensité et la simulation

Paquet C10 de J3 (R68). Sources : `src/empire_harnais/controle/historique.py`,
`src/empire_harnais/controle/simulation.py`, `src/empire_harnais/controle/sequences/r68.yaml`.

### La ligne de tirage

Chaque tirage ajoute une ligne JSON par général dont une carte est lue, rangées par général,
celle du général `null` (les cartes sans assigné) en dernier. Ses champs exacts :

- `horodatage` : ISO 8601 UTC, suffixe `Z` ;
- `type` : `tirage` ;
- `general` : l'assigné, ou `null` ;
- `intensite` : l'état du général avant le tirage, rejoué de l'historique (A3-2) ;
- `raison` : d'où vient cette intensité. Sans aucune ligne du général : « général nouveau »,
  et la clé `controle.intensite_initiale_general`. Après une transition : la règle (`regle`
  du lot, par exemple `controle.passage.vers_normal`) et la carte de la dernière transition.
  Sinon : son départ, posé par `controle.intensite_initiale_general`. La ligne du général
  `null` porte `normal` et la raison « aucun assigné », la règle d'A3-3 ;
- `graine` : la graine du tirage ;
- `cartes` : chaque carte du général, dans l'ordre de lecture, aux champs exacts `carte`,
  `niveau` (0 à 3, ou `null` pour une fiche nommée), `tiree` et `raison` (le texte de
  `raisons`).

Dans la routine, une carte tenue par `profils.controleur` est à `tiree: false`, sa raison
nomme `profils.controleur` ; une carte dont le paquet est refusé reste à `tiree: true`, sa
raison nomme `secrets.motifs`. Aucune ligne ne porte le corps d'une carte. Un texte qui répond
à `secrets.motifs` y est masqué, comme sur les sorties de la routine et de la simulation.

### Quand la routine écrit

- Avec `--executer`, et sans argument par le lanceur (`docs/lanceurs.md`), qui agit : les
  lignes du tirage s'ajoutent à `--historique`, et le plan les porte sous `historique`.
- À blanc : rien n'est écrit, et le plan porte sous `historique` les lignes que `--executer`
  écrirait.
- Aucune carte lue : aucune ligne, et `historique` vaut `[]`.
- Une commande `kanban create` ratée : les lignes ne portent que les cartes que le curseur
  dépasse. L'historique s'écrit avant le curseur, et une carte qu'une ligne de tirage porte
  déjà n'est jamais écrite deux fois.
- Les octets d'avant restent en tête : une ligne écrite n'est jamais récrite.

### La simulation

```sh
python -m empire_harnais.controle.simulation --config <empire.yaml> \
  --sequence <fichier> --historique <fichier neuf> [--graine <n>]
```

`principal(argv) -> int` de `controle/simulation.py` porte la même commande. Elle se lance par
`python -m`, sans passer par `empire`.

- **La séquence** : un YAML de forme fermée, une table aux clés `pas` (une liste, exigée) et
  `description` (un texte, facultatif). Chaque pas est une table à une seule clé, `tirage` ou
  `lots`, qui porte une liste. Une carte de tirage : `carte`, `general`, `categorie` (textes
  non vides, exigés), `phase` (texte), `intensite` (entier de 0 à 3), `zone_dangereuse`
  (booléen) ; un identifiant de carte une seule fois dans toute la séquence. Un lot :
  `general`, `carte` (textes non vides) et `resultat` (`accepte` ou `refuse`). Un identifiant
  de carte ou un général à forme de secret (`secrets.motifs`) est hors de la forme.
- **Le jeu** : un pas `tirage` bâtit chaque carte avec une fiche `controle:` complète (un texte
  pour chaque critère de `controle.criteres_intensite`), puis tire et écrit comme la routine,
  par le même chemin (`routine.tirer_le_passage`, `routine.lignes_du_passage`). Pour les mêmes
  cartes, les mêmes lots d'avant, la même graine et les mêmes réglages, ses lignes de tirage
  sont celles de la routine, horodatage excepté. Un pas `lots` ajoute chaque lot dans l'ordre,
  comme `ajouter_lot`. Une même graine vaut pour chaque pas ; sans `--graine`, une graine du
  système, que la sortie porte.
- **Sans modèle** : aucun processus, aucune connexion, aucun appel de `hermes`. La simulation
  n'écrit que son `--historique`, toujours neuf : jamais celui de la routine.
- **La sortie standard** : un objet JSON, `historique` (le chemin), `graine`, `lignes` (le
  nombre de lignes écrites) et `etats` (l'état final de chaque général de la séquence).
- **Les codes** : 0 joué ; 1 un refus des règles pendant le jeu ; 2 une erreur d'usage, avant
  toute écriture : une séquence illisible, absente ou hors de sa forme (l'erreur nomme la clé
  ou l'identifiant fautif), un `--config` nommé absent, un `--historique` qui existe déjà
  (laissé tel quel).

### Les séquences de R68

`src/empire_harnais/controle/sequences/r68.yaml`, livrée avec le harnais, se joue avec
l'exemple `empire.yaml` :

```sh
python -m empire_harnais.controle.simulation --config empire.yaml \
  --sequence src/empire_harnais/controle/sequences/r68.yaml \
  --historique <fichier neuf> --graine 7
```

Elle rend 0, et son historique montre : la première ligne de chaque général, un tirage en
`renforce`, raison « général nouveau » ; la Poste qui passe par
`controle.passage.vers_normal`, puis `controle.passage.vers_renforce`, puis
`controle.passage.arret`, dans cet ordre, et qui tire en `renforce`, en `normal` et en `arret` ;
quelle que soit la graine, chaque carte de zone dangereuse d'intensité 0 ou 1 tirée, et en
`normal` une carte de zone d'intensité 0 tirée quand une carte d'intensité 0 hors zone ne
l'est pas ; après l'arrêt, cinq acceptations qui la laissent à l'arrêt. Le Juriste reste en
renforcé après quatre acceptations.

### Les limites de C10

- **Les verdicts des cartes de revue.** Aucun lanceur ne les verse à l'historique :
  `empire cartes historique-revues`, puis `--verdict`, un par revue (`docs/cartes.md`). Sans
  eux, l'historique de la routine ne porte que des tirages, et les passages se prouvent par la
  simulation.
- **L'observation après relève (R86).** `controle.observation.apres_releve.intensite` n'est lue
  par aucun code : la brancher demande l'heure de reprise de la relève, tenue par la relève.
- **L'effet de `reduit`** n'est chiffré nulle part (`vers_reduit: null`) : il garde la règle
  normale. Avec `controle.echantillon: null`, renforcé ne change rien à l'intensité 1 : la
  différence se voit sur la zone à moins de 100 % et sur l'arrêt.

## Le paquet et le verdict

Le paquet n'a que `revue`, `carte` (id, titre, corps), `artefact`, `preuves` et `grille`. Le
raisonnement de l'auteur n'y entre jamais (EX-149). Un fichier texte y entre par son contenu ;
un autre fichier, par son chemin et son SHA-256. Les octets consignés sont ceux que reçoit
`--body-file`, et le plan porte leur SHA-256. Un paquet dont une valeur répond à
`secrets.motifs` n'est ni consigné ni envoyé : le refus nomme le champ, jamais la valeur.

Le verdict : `{revue, carte, general, statut, constats}`. Le statut est dans `revue.statuts`
(`passe`, `ecarts`, `humain_requis`). Chaque constat porte `severite` (`revue.severites`, P0 à
P3), `constat`, `preuve` et `cause`. « Aucun constat » est valide. `passe` donne un lot accepté,
`ecarts` un lot refusé, `humain_requis` aucun lot. `vers_etape_10` rend la forme de la sortie de
l'étape 10 du patron (arbitrage C10).

## Hors du bac et hors du paquet

Au contrat de B1 :

- **Le profil controleur.** B1 le crée neuf, sans jeton ni routine active, plugins et mémoire
  externe coupés, et pose `profils/controleur/reglages.yaml` par `config set`. Les outils qu'un
  worker reçoit vraiment se relèvent sur le profil ; la liste des autres ensembles qui écrivent
  (mémoire, skills, routines, délégation) se relève avant tout essai.
- **Le modèle d'essai.** Muse Ember en effort maximal (`model.default: meta/muse-ember`,
  `model.provider: openrouter`, `agent.reasoning_effort: max`) se pose au contrat de B1. Aucune
  pièce d'A3 ne porte de modèle.
- **R16, le contenu exact transmis.** Le paquet consigné prouve ce que le harnais envoie, pas
  ce que reçoit le modèle. Seul le corps réellement envoyé (`request.body`, par un observateur
  `pre_api_request`) le prouve.
- **R68, la routine jouée.** Par `cron run` d'une routine en pause, sur `default-essai`, board
  `chantier`. Hermes lance un script de routine sans argument (`cron/scheduler_script.py:400-429`
  installé) et sous son propre Python : que le script trouve `empire_harnais` et ses arguments
  dans l'environnement du cron n'est pas établi. Le champ `interpreter` d'une routine n'est pas
  dans les champs d'ajout de la relève.
- **Le chemin du verdict.** Sans outil de fichier, le Contrôleur rend son verdict par
  `kanban_complete` ; où il se lit dans `kanban.db` n'est pas établi. Sous le bac, il entre par
  `--verdict`.
- **L'artefact d'une vraie carte.** Les pièces d'une passation vivent dans le dossier des pièces
  jointes de la carte (`kanban_db.py:3275-3282` installé). Leur lecture par la routine se joue
  dans B1 ; aujourd'hui le paquet de la routine porte `artefact` et `preuves` vides.
- **R30.** Les deux versions du playbook de l'étape 12, départagées sur Muse Ember.
- **L'épingle de la grille.** `hermes -p controleur curator pin grille-controleur`.
- **Les familles réelles des exécutants.** Lues dans la clé `model` de chaque profil ; le module
  ne voit que `modeles.executants`.
- **Le test frère.** L'argv de `kanban create` analysé par le `kanban_parser` de Hermes
  installé, hors du bac.

Après B1 :

- **B2.** Le Contrôleur entre en service, son modèle posé. Le choix du modèle est reporté : le
  modèle en service reste à poser par le pilote à la fiche C3.
- **L'étape 17.** Le Contrôleur de l'Empire juge la recette de J2, sur la carte qu'Amadeus crée
  à la demande du Monarque, avec le paquet de recette d'A3-7 (`paquet_recette`).
- **La part de J3 de R68.** R68 se tient en J2, puis en J3 : la part de J3 n'est pas à ce
  paquet.

Hors du paquet :

- **A6.** Le tableau des portes et les tests qui font buter P4 et P7 ; le refus d'une clôture en
  revue sans verdict ; le refus d'un `kanban_request_review` sans relecteur nommé aux portes P4
  et P7. Sans `reviewer`, l'assigné ne change pas et le même profil relit avec `sdlc-review` :
  l'auteur jugerait son propre travail.
- **A1.** Amadeus écrit l'en-tête `controle:` des cartes. Sans lui, le tirage prend toute carte.
- **A4.** Le banc du Contrôleur à verdict connu.
- **A5.** Le plaidoyer contraire du module personnel.
- **A7.** La routine nommée dans `profils/default/releve.yaml`, et les skills rendus et épinglés
  sur default.
- **A8, part 2.** La ligne de `docs/INTERFACES.md`, `MODULES` de `cli.py`, et les valeurs neuves
  d'`empire.yaml`, dont `controle.echantillon` et `modeles.controleur`.

Impossible avec Hermes v0.22.5 : borner `write_file` et `patch` par un réglage du profil (seule
`HERMES_WRITE_SAFE_ROOT`, lue dans l'environnement, le fait ; d'où la coupure de `file`) ;
passer en revue une carte finie par `request-review` ; l'échantillonnage de revue par Hermes.

## Les contrôles des généraux (`empire generaux`)

Paquet C7 de J3 (R17, R19, R75, R76). Code : `src/empire_harnais/controle/generaux_cli.py`, qui
porte `register(subparsers)`, et les modules `generaux_*.py` à côté. `generaux` n'est pas un
module : c'est une commande du module `controle`, posée par `COMMANDES` de
`src/empire_harnais/cli.py` (`docs/INTERFACES.md`, § 3). Aucun `defauts.yaml`, aucune clé
neuve. Clés lues : `chemins.hermes`, `organisation.contexte_soul_pages`,
`organisation.outils_permanents_max`, `organisation.outils_noyau`, `secrets.motifs`.

```sh
empire generaux soul [--profil <nom>]... [--config <empire.yaml>] [--json]
empire generaux outils --releve <dossier> [--correspondance <fichier>] [--profil <nom>]... \
  [--config <empire.yaml>] [--json]
empire generaux echanges --flux <fichier>... [--kanban <kanban.db>]... [--registre <fichier>]... \
  [--delai-s <n>] [--config <empire.yaml>] [--json]
empire generaux scripts [--crontab <fichier>] [--racine <dossier>]... [--explications <fichier>] \
  [--config <empire.yaml>] [--json]
```

Les règles communes :

- **Lecture seule.** Aucune action n'écrit sous `chemins.hermes` ni dans les fichiers donnés ;
  aucune ne lance de sous-processus ni n'ouvre de connexion.
- **Les codes.** 0 si tout tient ; 1 sinon ; 2 pour une erreur d'usage, écrite sur l'erreur
  standard : un `--config` nommé absent, une clé exigée absente, un fichier introuvable ou mal
  formé, nommé.
- **La sortie.** `--json` rend le rapport entier. Sans lui, une ligne par entrée non tenue
  (`soul`, `outils`), par échange sans trace (`echanges`), par fichier `direct`, `exception`,
  `explique` ou non lu (`scripts`), chacune nommant le profil ou le chemin ; puis une ligne de
  résumé.
- **Rien ne fuit.** Sortie et erreur passent le masque de `secrets.motifs`. Le texte d'un
  commentaire, d'un message, d'une ligne de crontab ou d'un script n'est jamais recopié, hors du
  motif trouvé, masqué.

### soul (R17)

La SOUL de chaque profil tient en une page ; le reste est en skills.

- Les profils : `default`, la racine `chemins.hermes` elle-même, et chaque `profiles/<nom>/`
  qui porte un `config.yaml`. La SOUL d'un profil est `<dossier du profil>/SOUL.md`.
- La page : un mot est une suite que sépare `str.split()`, sur la SOUL entière, comme pour la
  Maréchale (`marechale.soul`). `borne_mots` vaut `MOTS_PAR_PAGE` (500) fois
  `organisation.contexte_soul_pages`. Tout juste égal, la page tient. Au-delà : motif
  `page : <mots> mots, au-delà de <borne>`. Une SOUL absente : motif `absente`.
- Le reste en skills : la section `## L'index de mes skills`, ses entrées
  `` - `<nom>` : <texte> ``. Sans elle : `index` nul, motif `index : section absente`. Chaque
  nom doit être une skill installée du profil : un `SKILL.md` sous `<profil>/skills/`, hors de
  `.archive`, de `.hub` et des autres dossiers que Hermes ne parcourt pas, dont le `name` de
  l'en-tête YAML ou le nom du dossier vaut ce nom (la double clé de Hermes). Sinon : motif
  `skill : « <nom> » absente du profil`.
- `--profil` (répétable) restreint le rapport ; un nom qui n'est pas un profil : motif
  `profil : absent de chemins.hermes`.
- Le rapport : `{borne_mots, profils, tenus, non_tenus}`. Chaque entrée porte `profil`, `soul`
  (écrit `~/...` sous le dossier personnel, nul si absente), `mots`, `index`,
  `skills_absentes`, `motifs` et `tient`. `organisation.contexte_soul_pages` absente : code 2.

### outils (R75)

Les outils permanents de chaque général sous le plafond, le noyau toujours visible. Le harnais
ne recalcule pas les outils d'un profil : il lit ce que Hermes rend.

- Le relevé (`--releve`) est un dossier : un sous-dossier par profil, à son nom ; dedans, un
  `*.json` par plateforme, chacun la sortie de
  `hermes -p <profil> prompt-size --platform <plateforme> --json`. La plateforme est le champ
  `platform` du fichier, jamais son nom. Un fichier qui n'est pas un objet JSON portant
  `platform` (texte) et `toolsets_breakdown` (une liste de groupes à `toolset` texte et
  `tool_count` entier) : code 2, le fichier nommé.
- Le plafond : chaque groupe du relevé compte pour un ensemble, `(unknown)` compris (la
  convention du harnais, `docs/marechale.md`). Au-delà de `organisation.outils_permanents_max` :
  motif `plafond : <n> ensembles, au-delà de <plafond>`. Égal, il tient.
- Le noyau : un élément de `organisation.outils_noyau` est visible si l'un des ensembles que lui
  donne la correspondance est au relevé ; sinon, motif `noyau : « <élément> » absent`. La
  correspondance du module : `demander: [clarify]`, `bloquer: [kanban]`, `escalader: [kanban]`,
  `alerter: [kanban]`. `--correspondance <fichier>`, un YAML `{<élément>: [<ensemble>, ...]}`,
  la remplace entière ; un élément qui n'y est pas : motif
  `noyau : « <élément> » sans correspondance`.
- `--profil` restreint ; un profil nommé sans fichier au relevé : motif `releve : absent`.
- Le rapport : `{plafond, noyau, correspondance, profils, tenus, non_tenus}`, une entrée par
  profil et plateforme (`profil`, `plateforme`, `releve`, `ensembles`, `nombre_ensembles`,
  `nombre_outils`, `noyau_absents`, `motifs`, `tient`). Une des deux clés absente : code 2.

### echanges (R76)

Chaque échange direct entre généraux laisse sa trace au Tableau ou au registre.

- Un échange est une ligne du flux (`--flux`, `docs/INTERFACES.md`, § 6) de type `outil`, dont
  l'outil est `message_agent`, au statut `ok`. Au statut `bloque`, `erreur` ou `annule`, rien
  n'est parti : la ligne va dans `non_partis`. Une ligne illisible, ou une ligne `message_agent`
  sans `ts` à fuseau ou sans `profil`, compte dans `illisibles`. Le flux ne porte ni le
  destinataire ni le contenu : le contrôle ne les invente pas.
- La trace au Tableau : un commentaire de `task_comments`, dans une base `--kanban`, sur la
  carte de l'échange, par le même profil, à `delai_s` secondes au plus de `ts`, avant ou après.
  `delai_s` vaut `--delai-s`, sinon 900 (un quart d'heure, le temps d'un tour d'agent).
- La trace au registre : une entrée d'un `--registre` du même profil, dont le `ts` tombe dans
  le même délai, avec ou sans carte.
- Une base ne s'ouvre jamais là où elle est : elle se copie, avec ses fichiers `-wal` et `-shm`,
  dans un dossier temporaire hors de `chemins.hermes`, s'ouvre en `mode=ro`, puis s'efface.
  Seules les colonnes `id`, `task_id`, `author` et `created_at` de `task_comments` sont lues,
  jamais `body`.
- Le rapport : `{delai_s, echanges, non_partis, illisibles, sans_trace}`. Code 0 si chaque
  échange a une trace, ou s'il n'y en a aucun ; 1 sinon.

### scripts (R19)

La recherche des scripts et des skills qui écrivent directement à un bot, sauf `watchdog.sh`.

- Ce qui est lu : sous `chemins.hermes`, les scripts (`scripts/`) et les skills (`skills/`) de
  la racine et de chaque profil, hors de `.archive` et `.hub` ; hors de `chemins.hermes`, chaque
  script nommé par le relevé de la crontab (`--crontab`) et chaque `--racine`. Tout fichier, à
  toute profondeur, sauf les fichiers et dossiers cachés, `__pycache__`, `node_modules` et les
  dossiers `venv*`. Un fichier atteint deux fois est lu une fois, son origine la première de
  l'ordre `scripts`, `skills`, `crontab`, `racine`.
- Les voies de commande, lues par `pulse.appels.detecter` : `hermes_chat` (`hermes … chat` ou
  `hermes … -z`) et `hermes_send` (`hermes [-p <profil>] send`, sauf `send --list`). Prises dans
  une commande, elles écrivent ; ailleurs, elles citent. La voie conforme, `carte`
  (`hermes … kanban … create`), est un branchement.
- Les voies d'adresse, cherchées dans le texte entier, chaque occurrence une écriture :
  `api_discord`, `api_telegram`, `relais_bot` (`bot_mode_dm`, `bot_relay`).
- Le statut d'un fichier : `exception` pour un `watchdog.sh` dont chaque écriture est
  `hermes_send` ; `explique` si chaque écriture répond à une entrée de `--explications`
  (un YAML `explications: [{chemin, voie, raison}]`, `chemin` un motif `fnmatch`) ; `direct`
  pour une écriture ni exceptée ni expliquée ; `conforme` sinon.
- Les déclencheurs : chaque tir de la crontab (`{ligne, etat, nom, scripts}`, jamais le texte
  de la commande) et chaque routine de `<profil>/cron/jobs.json` dont `script` ou
  `monitor_script` nomme un fichier. Un script nommé qui n'existe pas va dans `introuvables`,
  sans changer le code.
- Un fichier n'est jamais compté lu sans l'avoir été. Plus gros que la borne de `detecter`, ou
  illisible : `non_lus`, avec sa raison. Un fichier de secrets (`.env`, `credentials.json`,
  `token.json`, `auth.json`, ou sous un dossier `secrets`) n'est jamais ouvert : `non_lus`,
  raison `secret`.
- Le rapport : `{fichiers, non_lus, crontab, introuvables, resume}`, le résumé
  `{fichiers_lus, non_lus, directs, exceptions, expliques}`. Code 0 sans fichier `direct` ni
  non lu ; 1 sinon.

### Les limites de C7

- **Les relevés réels** sont des gestes du Monarque ou d'un bloc, hors du bac : la crontab,
  noms seuls ; `hermes -p <profil> prompt-size --platform <plateforme> --json` pour chaque
  général et chaque plateforme ; le flux et les bases du Tableau d'une période d'observation.
  Aucun test ne lit la machine.
- **Le relevé d'un worker de carte** (R75) : l'ensemble `kanban` n'entre que pour un worker
  lancé par le répartiteur (`HERMES_KANBAN_TASK`) ; un `prompt-size` lancé à la main ne le voit
  pas. À vérifier avant le relevé.
- **Le contexte permanent hors de la SOUL** (R17) : la mémoire (`MEMORY.md`, `USER.md`) et les
  fichiers de contexte ne sont pas mesurés.
- **« Aucun ordre »** (R76) est un jugement du Contrôleur sur l'échantillon que rend
  `echanges`, pas de ce code.
- **Le branchement neuf de chaque script** (R19) : les rebranchements des manifestes de relève
  et le retrait des lignes de crontab sont faits ailleurs (classe 1). La recherche montre les
  déclencheurs et les écritures ; la clé d'idempotence d'une carte et les webhooks ne sont pas
  jugés.
- **Les skills d'un dossier externe** (`skills.external_dirs`) ne sont ni mesurées ni
  cherchées.

### Le plafond et la correspondance réglables (paquet I, R75)

- `generaux.<profil>.outils_permanents_max` : le plafond d'un général. Posé, il remplace `organisation.outils_permanents_max` pour ce général ; un profil d'essai `<p><profils.suffixe_essai>` prend celui de `<p>`. Un entier d'au moins 1 (un booléen non plus) ; sinon `empire generaux outils` rend 2 et nomme la clé. Chaque entrée du rapport porte `plafond` et `source_plafond` (la clé qui l'a donné).
- `organisation.outils_noyau_correspondance` : la table `{élément: [ensemble, ...]}` du noyau. Posée, elle remplace celle du module dans le jugement et dans `rapport["correspondance"]` ; `--correspondance` l'emporte sur les deux. Sans la clé, la table du module reste.
- Le compte reste par ensemble de Hermes (`toolsets_breakdown`) : ni le nombre d'outils d'un ensemble, ni les skills, chargées à la demande, ne comptent.

## Le compte rendu contre les traces (V2-4)

`controle.audit.commandes_test` (les expressions d'une commande de test), `controle.audit.outils_lecture` (l'outil de lecture et son argument de chemin, `{read_file: path}`) et `controle.audit.severite` (`P1`) règlent l'audit d'un compte rendu contre les traces de la session ; sans `controle.audit`, auditer lève `RefusControle`. Le Contrôleur rejoue désormais les preuves lui-même, en lecture seule, dans son terminal Docker (décision du 18/11, `generaux.controleur.terminal`).

### Les entrées de V2-4, branchées (finition, 19/11)

- **`--releves`.** L'entrée sans argument de la routine (`lanceurs/echantillonnage.passage`) passe `releve.dossier`, tilde développé : `controle.lire_releves` lit l'`etat.json` de chaque général relevé.
- **`trancher` à la porte P7.** La sortie de l'étape 10 porte `rejeux`, liste facultative de `{commande, code, sortie}` que le Contrôleur a rejoués. Pour un verdict `accepte` ou `refuse`, `patron.controle_etape.verifier_sortie` complète un paquet (les rejeux et `rapport_harnais`), traduit le verdict (`accepte` vers `passe`, `refuse` vers `ecarts`, `bloquant` vers `P0`, `majeur` vers `P1`, `mineur` vers `P2`) et appelle `trancher`. Un statut `humain_requis` ou un refus du Contrôleur devient un manque qui porte la raison. `bloque` n'est pas tranché. Les clés lues par `trancher` (`revue.statuts`, `revue.severites`, `revue.verdict_global`, `modeles.controleur`) ont un défaut au socle, aux valeurs d'`empire.yaml`.
- **Le rapport de rejeu du banc.** Le rapport de `banc.rejeu.rejouer`, rendu et écrit, porte `harnais` : `rapport_harnais`, soit `harnais_commit` et `modele_juge`.
