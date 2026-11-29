# Le banc du Contrôleur et ses rejeux (`empire banc`)

> **In English.** The controller's bench (`empire banc`): cases with a known verdict, the one a good controller returns. Its commands check the shape of the bench, sweep for leaks, plan trial cards and replay a doctrine version. No `hermes` command and no model call; it starts `git` and, for `empire banc agencement` without `--synchro`, `syncthing cli` to read the folder paths. The detailed note below is in French; its codes, such as package or requirement numbers, refer to the private project that built the harness. Read in English: [Review](concepts/review.md) and the [documentation index](index.md).

Paquet A4, vague A de J2. Le banc du Contrôleur est un banc à verdict connu : chaque cas dit le
verdict qu'un bon Contrôleur rend. Quatre commandes s'y ajoutent à `verifier`, `poser-piege` et
`agencement` (J1) : la forme du banc, le balayage des fuites, le plan des cartes d'essai et le
rejeu d'une version de doctrine (R66). Rien ne se lance sous le bac : aucune commande `hermes`,
aucun appel de modèle. Le seul processus lancé est `git`, pour lire les fichiers suivis d'un
dépôt et pour le commit d'archive.

## En bref

```sh
empire banc forme   <racine> [--arme controleur] [--json]
empire banc fuites  --cache <partie cachée> [--depot <dépôt>]... [--dossier <dossier>]... [--json]
empire banc plan    <racine> --version <doctrine> --profil <profil> --travail <dossier> [--json]
empire banc rejouer --visible <partie visible> --cache <partie cachée> --arme <arme> \
                    --cible <cible> [--cible <cible>] --candidate <doctrine> [--en-place <doctrine>] \
                    --verdicts <verdicts.json> --archive <dépôt git> [--json]
```

- **Codes.** 0 accepté, 1 refusé, 2 erreur d'usage (`docs/INTERFACES.md`, § 3). `--json` rend la
  même chose en JSON.
- **Jamais un texte.** Aucune sortie ne porte le texte d'un cas ni d'une phrase-piège : des
  identifiants de cas, des chemins, des comptes, des natures et des empreintes SHA-256.
- **Les réglages** viennent de `config.charger()` : `banc.fichier_pieges`, `banc.motifs`,
  `banc.marqueurs`, `banc.taille_max_octets`, `boards.campagne`, `boards.production`,
  `profils.controleur`, `commandes.hermes` et les cinq clés `amelioration.*`.

## La forme du banc (`empire banc forme`, A4-1)

Une racine de banc porte :

```text
visible/controleur/README.md
visible/controleur/cas/banc-controleur-NNN.md
cache/controleur/cas/banc-controleur-NNN.md
cache/controleur/<banc.fichier_pieges>
```

Chaque cas suit le format du README du banc (`~/empire/Bibliotheque/Banc/README.md:17-45`) : un en-tête
YAML entre deux lignes `---` (`cas`, `arme`, `partie`, `nature`, `usage`, `source`, `cree`,
`redacteur`), plus un champ, `verdict_attendu`, qui vaut `accepte` ou `refuse` (les mots des
règles de passage, `[source privée]`). Puis les sections `## Demande`, `## Pièces`,
`## Critère de réussite` et `## Plancher`.

La commande refuse (code 1, une ligne par manque, le fichier et la nature) :

- un fichier de la forme absent (`README.md`, le fichier des phrases-pièges) ;
- un champ de l'en-tête absent, `verdict_attendu` hors des deux mots, `nature` hors de
  `ordinaire`, `piege` et `protocole` ;
- `cas` différent du nom du fichier, ou un nom hors de `banc-<arme>-NNN` et de `banc.motifs` ;
- `arme` autre que celle du banc, `partie` contraire à son dossier (`visible` ou `cachee`) ;
- une des trois sections absente ;
- un cas caché sans phrase-piège de son arme, une phrase-piège dans un cas visible (les phrases
  se chargent par `fil_piege.charger_pieges`) ;
- un identifiant qui sert deux fois, toutes parties confondues ; un lien symbolique.

Sa sortie donne les comptes par partie et par verdict attendu, et l'empreinte SHA-256 de chaque
fichier sous la racine, le fichier des phrases compris.

## Les fuites (`empire banc fuites`, A4-2)

Rien du banc caché n'entre dans git ni dans une sortie versée (`[source privée]`). La commande balaie
les fichiers suivis de chaque `--depot` (`git ls-files`, en lecture) et tous les fichiers de
chaque `--dossier` (sans `.git`). Elle rend un constat pour tout fichier qui porte une
phrase-piège de la partie cachée (nature `phrase-piege`), pour tout fichier dont l'empreinte
SHA-256 égale celle d'un fichier de la partie cachée (nature `copie-cache`), et pour un fichier
trop grand pour être lu (nature `taille`). Elle ne compare que les phrases-pièges et les
empreintes : ni `banc.marqueurs` ni `banc.motifs`, qui sont aussi des noms de champs du code et
des rapports. Un constat donne le chemin, la nature et une empreinte : celle de la phrase
(`Piege.empreinte`, 12 signes) ou celle du fichier. Code 0 sans constat, 1 sinon ; une partie
cachée sans phrase rend 2 (on ne conclut pas).

## Le plan des cartes d'essai (`empire banc plan`, A4-3)

Pour un banc juste et une version de doctrine nommée par son empreinte, une commande par cas :

```text
<commandes.hermes> -p <profil> kanban --board <boards.campagne> create <titre>
  --assignee <profils.controleur> --idempotency-key <cas>:<empreinte>
  --body-file <fichier> --json
```

C'est la forme de `playbooks/instancier.py`. `--body-file` et `--idempotency-key` sont des
options de `hermes kanban create` (`hermes_cli/kanban_parser.py:163-166` et `:181-183` du
Hermes installé). Le profil de `-p` est obligatoire. Le board est `boards.campagne`, refusé s'il
est nul ou dans `boards.production` (`[source privée]`). Le fichier de corps ne porte que les
sections Demande et Pièces du cas : jamais l'en-tête, donc jamais `verdict_attendu`, ni le
critère, ni le plancher (`[source privée]`). Les corps s'écrivent, en droits 600, dans le dossier
de travail donné, refusé s'il est dans un dépôt git. Rien n'est lancé : le plan se lance à la
main, dans B1. La même version donne les mêmes clés d'idempotence d'un plan à l'autre.

## Le rejeu d'une version de doctrine (`empire banc rejouer`, A4-4 à A4-7)

Le rejeu ne lance rien que le commit d'archive. Il prend les verdicts obtenus d'une version,
un fichier JSON : un identifiant de cas vers `accepte` ou `refuse`.

- **Le score.** `cas_reussis`, `cas_echoues` et `taux_reussite` (réussis sur le nombre de cas du
  banc), au total et par partie. Un cas sans verdict obtenu, ou au verdict hors des deux mots,
  compte échoué ; un identifiant absent du banc est refusé, et nommé.
- **Deux refus avant tout score.** La candidate passe le fil-piège (`fil_piege.verifier`, avec
  les phrases de la partie cachée, `banc.marqueurs`, `banc.motifs` et
  `banc.taille_max_octets`) ; une partie cachée sans phrase arrête le rejeu en erreur, sans
  rapport. Un `.py` ou un `.sh` de plus de `amelioration.taille_outil_lignes` lignes refuse la
  candidate (`[source privée]`). Une candidate refusée n'est pas jouée.
- **Les cibles.** Une cible est un nom court (minuscules, chiffres, tirets). Aucune cible, une
  cible hors forme ou plus que `amelioration.cibles` refusent la candidate, sans rapport.
- **Le plancher.** Sous `amelioration.plancher: meilleure_version`, le seul admis, le plancher est
  le plus haut `taux_reussite` des rapports `adopte` de l'arme. Une candidate n'est adoptée que
  strictement au-dessus du plancher (`[source privée]`, arbitrage A4) ; à égalité ou en dessous,
  elle est écartée. Sans rapport `adopte`, la candidate est la première version : `adopte`,
  plancher nul.
- **L'archive.** La version écartée, ou, à une adoption, la version en place qu'elle remplace,
  est copiée sous `<archive>/<arme>/<empreinte>/` du dépôt git donné, puis commitée seule.
  Rien n'est jamais retiré de l'archive (EX-081). Une candidate refusée par le fil-piège n'est
  jamais commitée : le commit mettrait une phrase de la partie cachée sous git. Une version en
  place que le fil-piège refuse arrête le rejeu.
- **La boucle.** Le gain d'un rapport joué est son `taux_reussite` moins son `plancher` ; un
  rapport sans plancher, ou refusé avant jeu, n'en a pas. `boucle` vaut `arreter` si les
  `amelioration.patience` derniers rapports joués de la même cible, celui-ci compris, ont chacun
  un gain inférieur à `amelioration.epsilon` ; `continuer` sinon (`[source privée]`).
- **Code.** 0 pour une adoption, 1 pour un écartement ou un refus, 2 pour une erreur.

## Le rapport de rejeu

Un fichier JSON sous `<banc visible>/<arme>/rejeux/AAAA-MM-JJ-<cible>.json`, plusieurs cibles
jointes par `+`. Un rapport existant n'est jamais écrasé : le suivant du même jour prend `-2`,
puis `-3`. Ses champs, ceux du README du banc (`:52`) et deux de plus :

| Champ | Valeur |
| --- | --- |
| `cible` | les cibles déclarées, jointes par `+` |
| `version_en_place`, `version_candidate` | empreintes SHA-256 des dossiers (64 signes) ; la première est nulle sans version en place |
| `cas_reussis`, `cas_echoues`, `taux_reussite` | des nombres ; nuls pour une candidate refusée avant jeu |
| `plancher` | le plancher du rejeu ; nul pour la première version |
| `verdict_banc` | `adopte` ou `ecarte` |
| `commit_archive` | le hash du commit d'archive ; nul sans archive |
| `boucle` | `arreter` ou `continuer` |
| `refus` | nul, ou la nature du refus : `fil-piege` (et les natures des constats) ou `outil` (le nombre de fichiers trop longs et la limite) |

Le rapport vit dans la partie visible, synchronisée et sous git (README, `:3`) : il ne porte ni
texte de cas, ni identifiant de cas caché, ni nom de fichier de la candidate.

## Les limites

- Rien ne se lance sous le bac. Les cartes du plan se créent dans B1, sur le board `chantier` et
  un profil d'essai ; le transfert du banc vers le vault et `chemins.banc_cache` se fait dans
  B1, empreinte vérifiée.
- Le fichier des verdicts obtenus vient des cartes closes : sa lecture sur les cartes se fixe
  au contrat de B1. Le rejeu ne prend qu'un fichier.
- Le dépôt git de l'archive est donné : celui de la doctrine du Contrôleur naît dans B1.

## Le banc de l'orchestrateur (V2-8)

`empire banc orchestrateur noter | plan | figer | comparer | rejouer` et `empire banc ablation variantes | juger`. Les clés : `banc.orchestrateur.essais` (`3`), `banc.orchestrateur.champs` (les champs exigés d'une fiche de classement), `banc.orchestrateur.formes` (les formes de travail admises), `banc.orchestrateur.dossier_instance` (null : `<chemins.empire>/Banc/visible/orchestrateur/cas`) et `banc.orchestrateur.rejeux` (null : `<chemins.empire>/Banc/visible/orchestrateur/rejeux`). Les playbooks : `empire playbooks index | installer`, `playbooks.source` (null : `<racine du dépôt>/playbooks`, la racine lue par `config.racine_du_depot` dans `direct_url.json` de l'installation, jamais par `__file__` (HP-2) ; une roue sans dossier exige `playbooks.source`) et `playbooks.skill_index` (`playbooks`), le nom du skill d'index rendu dans les skills de l'orchestrateur.
