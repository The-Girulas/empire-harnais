# Demo

This page is a real session. A script plays it on the published tree and writes this page: nothing in it is typed by hand. The script plays the session twice, each time in a fresh environment, and writes nothing unless both give the same bytes.

How it runs:

- From the root of the published tree, with Python 3.14 in a fresh virtual environment that holds PyYAML only and imports the package from `src/`.
- With an empty home directory, written `~` below, and an empty `PATH`: no Hermes, no git, no other program.
- Each `empire` line calls the package's entry point, `empire_harnais.cli:main`. None of these commands starts another process: the script stops the session if one tries.
- The interface is in French. Each step says what its output means; the [glossary](../glossary.md) maps the names.

## 1. Check the configuration

`empire config verifier` validates `empire.yaml` against its closed schema, the defaults of each module included. `accepté` means accepted.

```console
$ empire config verifier empire.yaml
accepté : empire.yaml
```

Exit code 0.

## 2. A bad step output: the blank template

Each step of the 12-step template has a blank template. The blank template of step 1 (`Classer`, classify) is refused: `refusé` and the number of gaps, then one gap per line, up to `patron.sortie_lignes_max` lines, then a pointer to the journal that holds them all. `champ vide` means empty field.

```console
$ empire patron controle-etape skills/patron/templates/etape-01-classer.yaml
refusé : skills/patron/templates/etape-01-classer.yaml (étape 1, Classer), 19 manques
- champ vide : niveau
- source absente : sources (au moins une)
- champ vide : titre
- champ vide : urgence
- champ vide : playbook
- champ vide : terrain
- champ vide : proprietaire
- champ vide : tolerances.delai
… et 11 autres, détail dans ~/.local/state/empire/patron.jsonl
```

Exit code 1.

## 3. A good step output

The script writes this step 1 output to `~/etape-01-classer.md`, and its one source, `~/request.md`, next to it. The front matter fills the fields of the template. The check also reads the level (`eclair`, flash, the smallest), the gate that level requires (P6), and the tools step 1 requires, each with its trace.

`~/request.md`:

```markdown
Please add a dark theme to the documentation site. Every page must stay readable.
```

`~/etape-01-classer.md`:

```markdown
---
etape: 1
niveau: eclair
sources: [request.md]
titre: Add a dark theme to the documentation site
urgence: false
playbook: aucun
terrain: complique
proprietaire: docs
contributeurs: []
irreversibles: []
tolerances:
  delai: two days
  appetit: half a day of agents
  perimetre: the documentation site only
  qualite: every page readable in both themes
intensite_controle: 1
echeance: 2026-12-04
confiance: 0.8
tranche_par: principal
forme: sequentielle
moteur: expert
portes: [P6]
roles_decision:
  recommande: docs
  consent: []
  decide: principal
outils:
  classement: the eight questions, answered in the body
  cynefin: a complicated terrain, so an expert leads
---
One site, one theme, no irreversible act: a flash (eclair), led by an expert.
```

```console
$ empire patron controle-etape ~/etape-01-classer.md
accepté : ~/etape-01-classer.md (étape 1, Classer)
```

Exit code 0.

## 4. The guard refuses a write into a profile in service

`empire garde verifier-bash` reads a shell command without running it and says whether the guard would let it through. This one would delete the skills of `juriste`, a profile the guard's defaults hold in service (`garde.profils_en_service`). The guard refuses it: such a write needs a relief (`relève`) or a valid C2 sheet (`fiche C2`).

```console
$ empire garde verifier-bash 'rm -rf ~/.hermes/profiles/juriste/skills'
Écriture refusée dans un profil en service (profil:juriste, ~/.hermes/profiles/juriste/skills). Il faut une relève ou une fiche C2 en cours de validité. Commande : rm.
```

Exit code 1.

## 5. A dry playbook plan

`empire playbooks instancier` turns the example playbook into the `hermes kanban create` commands of its cards, in dependency order. Without `--executer` it runs nothing: `Plan seul : rien n'est exécuté` means plan only, nothing is run. A parent card has no id before it exists, so the plan writes `<id de …>` in its place. The [playbooks page](playbooks.md) describes the format.

```console
$ empire playbooks instancier exemples/playbooks/exemple.yaml --instance demo-1 --board essai --param periode=2026-11
Plan : 8 cartes, playbook « exemple » version 1, instance « demo-1 », board « essai ».
Plan seul : rien n'est exécuté (--executer pour lancer).
 1. cadrage  clé playbook:exemple:demo-1:cadrage
    hermes -p default kanban --board essai create 'Cadrer la demande 2026-11' --assignee default --idempotency-key playbook:exemple:demo-1:cadrage --created-by instancier-playbook '--body=---
playbook: exemple
version: 1
instance: demo-1
carte: cadrage
etape: 2
porte: P1
monarque: false
emergente: false
cle: playbook:exemple:demo-1:cadrage
parametres:
  periode: 2026-11
  echeance: la date fixée au cadrage
---
Carte « cadrage » du playbook « exemple » (version 1), instance « demo-1 ».
' --json
 2. inventaire  clé playbook:exemple:demo-1:inventaire
    hermes -p default kanban --board essai create 'Inventorier les ressources 2026-11' --assignee default --idempotency-key playbook:exemple:demo-1:inventaire --created-by instancier-playbook '--body=---
playbook: exemple
version: 1
instance: demo-1
carte: inventaire
etape: 3
porte: null
monarque: false
emergente: false
cle: playbook:exemple:demo-1:inventaire
parametres:
  periode: 2026-11
  echeance: la date fixée au cadrage
---
Carte « inventaire » du playbook « exemple » (version 1), instance « demo-1 ».

Critères :
- chaque ressource demandée est présente ou marquée manquante
' --json --parent '<id de cadrage>'
 3. reconnaissance  clé playbook:exemple:demo-1:reconnaissance
    hermes -p default kanban --board essai create 'exemple · reconnaissance · demo-1' --assignee default --idempotency-key playbook:exemple:demo-1:reconnaissance --created-by instancier-playbook '--body=---
playbook: exemple
version: 1
instance: demo-1
carte: reconnaissance
etape: 4
porte: null
monarque: false
emergente: false
cle: playbook:exemple:demo-1:reconnaissance
parametres:
  periode: 2026-11
  echeance: la date fixée au cadrage
---
Carte « reconnaissance » du playbook « exemple » (version 1), instance « demo-1 ».
' --json --parent '<id de cadrage>'
 4. arbitrage  clé playbook:exemple:demo-1:arbitrage
    hermes -p default kanban --board essai create 'exemple · arbitrage · demo-1' --assignee default --idempotency-key playbook:exemple:demo-1:arbitrage --created-by instancier-playbook '--body=---
playbook: exemple
version: 1
instance: demo-1
carte: arbitrage
etape: 5
porte: P2
monarque: true
emergente: false
cle: playbook:exemple:demo-1:arbitrage
parametres:
  periode: 2026-11
  echeance: la date fixée au cadrage
---
Carte « arbitrage » du playbook « exemple » (version 1), instance « demo-1 ».
' --initial-status blocked --json --parent '<id de inventaire>' --parent '<id de reconnaissance>'
 5. execution  clé playbook:exemple:demo-1:execution
    hermes -p default kanban --board essai create 'Exécuter 2026-11' --assignee default --idempotency-key playbook:exemple:demo-1:execution --created-by instancier-playbook '--body=---
playbook: exemple
version: 1
instance: demo-1
carte: execution
etape: 9
porte: P6
monarque: false
emergente: false
cle: playbook:exemple:demo-1:execution
parametres:
  periode: 2026-11
  echeance: la date fixée au cadrage
---
Carte « execution » du playbook « exemple » (version 1), instance « demo-1 ».

Critères :
- chaque résultat renvoie à une preuve jointe
- livré avant la date fixée au cadrage
' --goal --goal-max-turns 20 --max-runtime 2h --json --parent '<id de arbitrage>'
 6. verification  clé playbook:exemple:demo-1:verification
    hermes -p default kanban --board essai create 'exemple · verification · demo-1' --assignee default --idempotency-key playbook:exemple:demo-1:verification --created-by instancier-playbook '--body=---
playbook: exemple
version: 1
instance: demo-1
carte: verification
etape: 10
porte: P7
monarque: false
emergente: false
cle: playbook:exemple:demo-1:verification
parametres:
  periode: 2026-11
  echeance: la date fixée au cadrage
---
Carte « verification » du playbook « exemple » (version 1), instance « demo-1 ».
' --json --parent '<id de execution>'
 7. livraison  clé playbook:exemple:demo-1:livraison
    hermes -p default kanban --board essai create 'exemple · livraison · demo-1' --assignee default --idempotency-key playbook:exemple:demo-1:livraison --created-by instancier-playbook '--body=---
playbook: exemple
version: 1
instance: demo-1
carte: livraison
etape: 11
porte: P8
monarque: true
emergente: false
cle: playbook:exemple:demo-1:livraison
parametres:
  periode: 2026-11
  echeance: la date fixée au cadrage
---
Carte « livraison » du playbook « exemple » (version 1), instance « demo-1 ».
' --initial-status blocked --json --parent '<id de verification>'
 8. cloture  clé playbook:exemple:demo-1:cloture
    hermes -p default kanban --board essai create 'exemple · cloture · demo-1' --assignee default --idempotency-key playbook:exemple:demo-1:cloture --created-by instancier-playbook '--body=---
playbook: exemple
version: 1
instance: demo-1
carte: cloture
etape: 12
porte: P9
monarque: false
emergente: false
cle: playbook:exemple:demo-1:cloture
parametres:
  periode: 2026-11
  echeance: la date fixée au cadrage
---
Carte « cloture » du playbook « exemple » (version 1), instance « demo-1 ».
' --json --parent '<id de livraison>'
```

Exit code 0.

## Run it yourself

In a clone, after `uv sync` (see [Install](../../README.md#install)), each line runs as `uv run empire …`. Your own home directory and settings can change some outputs.
