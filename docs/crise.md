# Le mode crise (paquet `empire_harnais.crise`)

> **In English.** Crisis mode: the register of modes, with dated declaration and stand-down, triggers set in advance, eight-step periods, the reflection cell's note, legal deadline clocks, a log drawn from the event stream, and templates and checks for crisis writing. Every choice of the instance lives in `empire.yaml` under `crise`. The module starts no process and opens no socket. The detailed note below is in French; its codes, such as package or requirement numbers, refer to the private project that built the harness. Read in English: [Modules](reference/modules.md) and the [documentation index](index.md).

Le mode crise tient le registre des modes (déclaration et redescente datées), les déclencheurs
fixés d'avance, les périodes en huit temps, la note de la cellule de réflexion, le calculateur
des horloges légales, la main courante tirée du flux, les gabarits et les contrôles des écrits
de crise. Tout choix propre à l'instance (régimes d'horloge, scénarios, déclencheurs, durées)
vit dans `empire.yaml` sous `crise`, jamais dans le code ni dans un texte commun.

Le module n'écrit que sous le dossier de crise et dans le flux ; il ne lance aucun processus et
n'ouvre aucune socket.

## Les modes

`veille`, `vigilance`, `alerte`, `crise`, `crise_majeure` (clé `crise.modes`). `modes.allume(mode)`
rend ce que tous les modes de rang 1 jusqu'au mode allument, sans doublon (la main courante
ouverte au mode 1 le reste au mode 3). `etat(...)["documents"]` vaut `crise.documents` dès que le
rang atteint `crise.seuils_outils.documents`.

Les déclencheurs fixés d'avance sont dans `crise.declencheurs`, plus ceux d'un scénario de
`crise.scenarios`. `mode_conseille(signaux)` rend le mode le plus haut dont un déclencheur est
présent ; `signaux_du_temps` rend `analyse_sans_resolution` après `crise.mode2_analyse`.

## Les fonctions

- `registre.declarer(mode, ...)` : refuse avec toutes ses raisons, sans rien écrire, ou ajoute
  une ligne à `<dossier>/registre-modes.jsonl` et un événement `crise.declaration` au flux. Le
  doute se règle d'un niveau au-dessus, pas de deux. Un déclencheur doit être fixé d'avance.
- `registre.redescendre(vers, ...)` : par paliers (`crise.redescente.saut_max`) ; vers le mode de
  rang 0, chaque critère de `crise.sortie.criteres` doit valoir `True`.
- `registre.etat(...)`, `registre.lire(...)`, `registre.veille_du_chef(...)` : le mode en cours,
  le registre, la relève due (`crise.releve_chef`) et la fatigue (`crise.fatigue`).
- `horloges.echeances(regime, depart, reglages)` : un jalon par entrée de `crise.horloges`, les
  mois et les ans au calendrier. Le calculateur est lancé par la déclaration dès
  `crise.seuils_outils.calculateur_echeances`.
- `periodes.ouvrir(...)`, `periodes.clore(...)`, `periodes.verifier_decision(...)` : la période
  en huit temps, la note de la cellule de réflexion exigée dès `crise.seuils_outils.cellule_reflexion`,
  le journal des décisions.
- `main_courante.produire(...)` et `main_courante.ecrire(...)` : une ligne par événement du flux.
  Le flux est la seule source de la main courante. Un fichier existant ne se réécrit pas :
  seules les lignes neuves s'ajoutent, en fin.
- `gabarits.gabarit(nom)` : les huit gabarits du dossier `gabarits/`.
- `ecrits.verifier_liste_urgence`, `verifier_marche_manuelle`, `faire_copie`, `verifier_copie`,
  `verifier_scenario`, `verifier_retex`, `verifier_second_canal`, `verifier_dossier` : chacun rend
  la liste de ses manques, vide si l'écrit tient.

## Les types du flux

`crise.declaration`, `crise.redescente`, `crise.calculateur`, `crise.periode`, `crise.reflexion`,
`crise.decision`. La source est `crise` ; pendant un exercice, `crise-exercice`. Aucun champ neuf
au flux : le détail de l'acte vit au registre.

## L'exercice

Avec `exercice=True`, chaque acte va à `registre-exercice.jsonl` et `periodes-exercice.jsonl`.
L'état réel ne bouge pas pendant un exercice. La main courante réelle écarte la source
`crise-exercice` ; celle d'un exercice garde tous les événements.

## Les sous-commandes

`empire crise etat`, `empire crise echeances <regime> <depart ISO>`,
`empire crise declarer <mode> --auteur <x> --chef <x> --objectif <texte> --declencheur <id>`,
`empire crise redescendre <mode> --auteur <x> --raison <texte> [--critere <id>]`,
`empire crise main-courante --debut <ISO> --fin <ISO> [--exercice]`,
`empire crise verifier <dossier>`. Le point d'entrée est `empire_harnais.crise.cli.principal` ;
`python -m empire_harnais.crise` l'appelle aussi. Un argument mal formé ou un acte refusé rend 2.

## Les actes de la période et de l'horizon (H3)

Chaque sous-commande appelle la fonction du module, sans la refaire. Un acte refusé rend 2, une ligne `REFUS` par raison, et n'écrit rien.

- `empire crise periode ouvrir --tempo <tempo> --duree <durée> [--exercice] [--personnelle]` : ouvre une période ; la sortie porte `fin_prevue`. Avec `--personnelle`, le tempo est `juridique_personnel` seul.
- `empire crise periode clore <numéro> --pieces <fichier JSON> [--exercice] [--personnelle]` : le fichier est un objet `{"temps": {...}, "decisions": [...], "reflexion": {...}}`.
- `empire crise previens revoir <numéro> <id> [<id> ...] --auteur <profil> [--exercice]` : note la revue de ces « préviens-moi si » à la période.
- `empire crise horizon designer <qui> --auteur <profil> [--exercice]` : désigne l'anticipation, jamais le chef de cellule.
- `empire crise horizon suites <numéro> --auteur <profil> --pieces <fichier JSON> [--exercice]` : le fichier est une liste de suites `{issue, operation, declencheur, heure_limite}`.
- `empire crise etat --exercice` : lit le registre d'exercice, à la même forme de sortie que `etat` ; le registre réel n'en est pas changé.
- `empire crise declarer ... --depart <régime>=<heure ISO à fuseau>`, répétable : les échéances du régime partent de cette heure.

Avec `--exercice`, ces actes n'écrivent que dans les fichiers d'exercice (`periodes-exercice.jsonl`, `previens-exercice.jsonl`, `horizon-exercice.jsonl`).

## Les clés neuves (à poser au schéma par l'intégration)

Tant que la clé manque, le code tient son défaut.

| Clé | Défaut |
| --- | --- |
| `crise.dossier` | `null` : `<chemins.empire>/Crise` |
| `crise.declencheurs` | vigilance : `signal_faible`, `un_seul_domaine`, `reversible` ; alerte : `deuxieme_domaine`, `visible_exterieur`, `analyse_sans_resolution`, `horloge_legale` ; crise : `enjeux_depassent`, `irreversible_proche` ; crise_majeure : `plusieurs_domaines`, `autorites_exterieures`, `enjeux_existentiels` |
| `crise.scenarios` | `{}` ; chaque scénario : `declencheurs` (par mode) et `horloges` (des régimes) |
| `crise.cycle` | les huit temps : `point_situation`, `previens_moi_si`, `objectifs`, `options`, `decision`, `taches`, `execution`, `revue` |
| `crise.redescente.saut_max` | `2` |
| `crise.sortie.criteres` | `objectifs_ou_stable`, `previens_moi_si_clos`, `reste_confie`, `communication_close`, `preuves_conservees`, `main_courante_close`, `retex_date` |
| `crise.seuils_outils.calculateur_echeances` | `2` (clé neuve admise au schéma) |

Les clés existantes que le module lit : `crise.modes`, `crise.allume`, `crise.seuils_outils.*`,
`crise.documents`, `crise.mode2_analyse`, `crise.horloges`, `crise.periode`, `crise.cycle_temps`,
`crise.reflexion`, `crise.options_min`, `crise.jesip.controles`, `crise.adjoint_au_dela`,
`crise.releve_chef`, `crise.fatigue`, `crise.exercice.objectifs`, `crise.exercice.duree_min`,
`crise.exercice.observateurs_passifs_max`, `crise.retex`. La skill de crise lit seule
`crise.jesip.temps`, `crise.pause` et `crise.exercice.cadence`.

## La vague 2 (V2-5), posée au schéma par l'intégration

Les sous-commandes neuves : `empire crise attente`, `previens`, `logistique`, `router`, `silence`, et les options `--suppleant`, `--accord`, `--personnelle`, `--exercice`. Les types du flux neufs : `crise.attente`, `crise.previens`, `crise.horizon`, `crise.logistique` ; la source `crise-personnelle` ne va jamais au flux, seulement au journal personnel. Les clés, au schéma et dans `empire.yaml` :

| Clé | Défaut | Valeur de l'exemple |
| --- | --- | --- |
| `crise.classement.reversibilite` | `[reversible, couteuse, irreversible]` | le défaut |
| `crise.previens.max` | `5` | le défaut |
| `crise.seuils_outils.horizon` et `crise.seuils_outils.silence` | `3` | le défaut |
| `crise.seuils_outils.calculateur_echeances` | `2` | le défaut |
| `crise.suites.issues_min` | `2` | le défaut |
| `crise.logistique.repas` | `6h` | le défaut |
| `crise.sortie.accord_de` | `null` | `principal` |
| `crise.suppleant.designe` | `null` | à désigner par l'instance |
| `crise.suppleant.des_rang` | `null` | `2` |
| `crise.silence.passe` | `[N1]` | le défaut |
| `crise.silence.routines` | `[]` | les routines hors crise de l'instance |
| `crise.personnelle.dossier` | `null` : `<chemins.personnel>/Crise` | le défaut |
| `crise.scenarios.<s>.sortie.criteres` | absente | selon le scénario |

`crise.seuils_outils` nomme ses six seuils au schéma, chacun avec son défaut (`documents` 2, `cycle_huit_temps` 3, `cellule_reflexion` 3, `calculateur_echeances` 2, `horizon` 3, `silence` 3) : les constantes que le code tient quand la clé manque.

La sortie de crise vers le rang 0 passe par l'approbation native de Hermes (arbitrage 11) : `crise/approbation.py`, un `pre_tool_call` du plugin `empire` (rang 21, `docs/INTERFACES.md` § 8), rend `{action: approve}` pour une commande `empire crise redescendre` (ou `python -m empire_harnais.crise redescendre`) vers le mode de rang 0 de `crise.modes`, ou vers un mode illisible ; la porte d'approbation humaine de Hermes la tient (`hermes_cli/plugins.py:1941-1992`, `tools/approval.py:1121-1145`). La main courante porte `cout_usd` en fin de ligne, quatre décimales, `-` quand il est inconnu (V2-3, arbitrage 28).

La skill de crise est `skills/crise/` du harnais ; elle se rend dans chaque profil qui la porte par `marechale.instance.rendre_profil`, et lit seule `crise.jesip.temps`, `crise.pause` et `crise.exercice.cadence`.
