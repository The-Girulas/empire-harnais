# Les lanceurs de routine sans argument (J2, B1, M2)

> **In English.** No-argument routine launchers. Hermes starts a routine script with no argument, so each launcher takes everything from its own path and from `empire.yaml`. The detailed note below is in French; its codes, such as package or requirement numbers, refer to the private project that built the harness. Read in English: [Modules](reference/modules.md) and the [documentation index](index.md).

Hermes lance un script de routine par `[interpréteur, script]`, sans argument
(`cron/scheduler_script.py:400-429` de Hermes v0.22.5). Le champ `script` d'une routine est un
fichier, jamais une ligne de commande (`website/docs/user-guide/features/cron.md:932`). Un script
de routine ne reçoit donc aucune option : il tire tout de son chemin et de `empire.yaml`. Deux
lanceurs le font, sur le code du module `src/empire_harnais/lanceurs/` :

| Lanceur | Routine | Sert |
| --- | --- | --- |
| `profils/default/scripts/controle/echantillonner.py` | `controle-echantillonnage` (A3) | R68 |
| `profils/default/scripts/decision/suivre-signaux.py` | `decision-signaux` (M2) | R69 |

Les deux tournent comme Hermes les lance : depuis le dossier de travail de la routine
(`workdir`, sinon le dossier du script, `cron/scheduler_script.py:487-489`), dans un
environnement réduit (les secrets retirés, `HERMES_HOME` du profil, `PATH`). Aucun n'ouvre le
réseau, n'appelle un modèle, n'écrit au flux ni ne lit un fichier de secrets.

## Ce que chaque lanceur tire sans argument

Les deux, d'abord :

- **Le foyer** : le dossier deux crans au-dessus du script, `<foyer>/scripts/<sous-dossier>/<script>`.
  Son profil est `<nom>` pour `<racine>/profiles/<nom>`, `default` sinon. Un foyer sans
  `config.yaml` n'est pas un foyer de Hermes : code 2, rien d'écrit. Le script ne tourne donc
  pas en place sous `profils/default/scripts/` du harnais.
- **Les réglages** : `config.charger()`, soit `$EMPIRE_CONFIG`, puis `./empire.yaml` du
  dossier de travail, puis `~/.config/empire/empire.yaml`.
- **Le dossier d'état** : `routines.etat.dossier_etat(reglages, foyer)`, soit
  `$XDG_STATE_HOME/empire-harnais/routines/<profil>-<empreinte du foyer>/`, sous
  `~/.local/state` sans `XDG_STATE_HOME`. Il est hors du vault, de `chemins.hermes` et de tout
  dépôt.
- **Le board** : `boards.campagne`. Nul, ou dans `boards.production` : code 2, la clé nommée,
  rien d'écrit.

`echantillonner.py`, sans argument, joue le passage d'A3 (`controle.routine.passage`) :

- la base `<chemins.hermes>/kanban/boards/<boards.campagne>/kanban.db`, ouverte en lecture
  seule (`mode=ro`) ; absente, il rend 0 et un plan à `lues: 0`, sans rien écrire ;
- sous `<dossier d'état>/controle/` : `curseur.json` (le curseur, `{completed_at, id}`),
  `historique.jsonl` (l'historique d'intensité, où chaque passage qui lit des cartes ajoute ses
  lignes de tirage, J3, C10) et `consignes/` (les paquets consignés) ;
- la graine du système, et l'action comme avec `--executer` ;
- chaque commande : `<commandes.hermes> -p <profil du foyer> kanban --board <board> create
  <titre> --body-file <paquet> --assignee <profils.controleur> --skill <grille> ...
  --idempotency-key revue-<id>`.

Sa sortie est le plan JSON d'A3. Un second passage, le curseur avancé, ne lance rien. Avec des
arguments, le script garde l'interface d'A3, à blanc par défaut (`docs/controle.md`).

`suivre-signaux.py`, sans argument, lit sous `<dossier d'état>/decision/` les trois fichiers de
R69 :

- `fiches/*.yaml` : une fiche de décision par fichier, à la forme que lit
  `decision.suivi.suivre_signaux` (`id`, `palier`, `signaux`, `criteres_arret`, `proposant`) ;
- `observations.jsonl` : une ligne `{"fiche": <id>, "signal": <quoi>, "valeur": <nombre>}`
  par observation ; une observation d'une fiche absente rend 1 ;
- `posees.json` : la liste JSON des clés déjà posées.

Pour chaque fiche, `suivre_signaux` forme une demande par signal franchi (valeur égale ou
supérieure au seuil), une seule fois par clé. La pose écrit le corps sous
`<dossier d'état>/decision/corps/`, en 0600 : le `corps` de la demande, puis la ligne
« Niveau d'alerte : <niveau> ». Elle lance ensuite `<commandes.hermes> -p <profil du foyer>
kanban --board <boards.campagne> create <titre> --initial-status blocked --body-file <corps>
--assignee <assigné> --idempotency-key <clé> --json`. Une clé n'entre dans `posees.json`
qu'après un code 0. Un échec arrête le passage, code 1, la clé non notée : le passage suivant
la relance. Aucun signal franchi : sortie vide, code 0.

## La carte du signal naît bloquée

La commande porte `--initial-status blocked` (M2-9), l'option de `kanban create` de Hermes
v0.22.5 (`hermes_cli/kanban_parser.py:216`, valeurs de `hermes_cli/kanban_db.py:107`). Sans
elle, la carte naît `ready` (`hermes_cli/kanban_db.py:1173-1174`), et le dispatcher, qui tique
toutes les 60 s, la donnerait à un worker de son assigné : un worker payant, parti avant que
quiconque ait lu le signal. Bloquée, elle attend qu'un humain ou le bloc la débloque
(`hermes kanban unblock <id>`). Raison : l'arbitrage AB2 de la vague A bis et le point 4 du
rédacteur du contrat de B1.

## L'option `--dossier`

`suivre-signaux.py --dossier`, seule, écrit le chemin de `<dossier d'état>/decision` et ne crée
rien. Le bloc de B1 la lance par l'interpréteur de la routine, depuis le dossier de l'instance,
pour y poser la fiche et l'observation. Toute autre option rend 2.

## L'assigné de la carte du signal

La demande nomme `profils.orchestrateur`. Quand le profil du foyer est
`<profils.orchestrateur><profils.suffixe_essai>` (ici `default-essai`), la carte va au profil
du foyer : Amadeus en essai tient le rôle d'Amadeus. Sinon, elle va à `profils.orchestrateur`
(arbitrage AB2).

## La garde des lanceurs

Sous un foyer dont le profil n'est pas dans `garde.profils_en_service`, aucun lanceur ne lance
une commande qui assigne un profil en service. Le refus vient avant toute commande, code 1, et
rien n'est écrit (ni corps, ni curseur, ni clé posée). Sa ligne, sur la sortie d'erreur, porte
`porte garde`, le code `carte_essai_vers_service`, le profil du foyer, le profil visé et
`garde.profils_en_service`. Le profil visé est `profils.controleur` pour l'échantillonnage,
l'assigné de la carte du signal pour le signal. Les noms se comparent par
`garde.reglages.normaliser_profil`, comme le garde. C'est la règle de la garde des cartes
d'essai (`docs/portes.md`), que le plugin ne voit pas : une commande `hermes kanban create`
n'est pas un appel d'outil (arbitrage AB3).

## L'interpréteur de la routine

L'interpréteur est le champ `interpreter` de la routine, sinon le Python de Hermes
(`cron/scheduler_script.py:418-429`). Le Python de Hermes n'a pas le harnais. Aucun lanceur
n'ajoute un arbre de sources aux chemins d'import. Si `empire_harnais` ne s'importe pas, le
lanceur rend 2 et son message nomme le champ `interpreter`. Il faut donc poser l'interpréteur
de chaque routine : à la préparation de la relève (`empire releve preparer
--interpreteur-routines <python>`, M8), ou par `hermes cron edit <id> --interpreter <python>`
(D5).

## Les codes

0 accepté ; 1 refusé par la garde, commande `hermes` ratée ou entrée illisible ; 2 erreur
d'usage ou d'environnement (foyer sans `config.yaml`, board nul ou de production, harnais
introuvable, option inconnue). Toute sortie passe le masque de `secrets.motifs`.

## Les limites

- **Le dossier d'état suit l'environnement du passage, jamais l'instance.** `dossier_etat` lit
  `XDG_STATE_HOME` dans l'environnement du script. Un passage tourne dans la passerelle ou dans
  la ligne de commande (`cron run`), selon sa voie (`tools/cronjob_tools.py:753-807`). Aucune
  clé de `empire.yaml` ne porte ce dossier. Le bloc qui pose une fiche passe donc par
  `--dossier`, lancé dans le même environnement.
- **Les lots de l'historique d'intensité ne viennent que de `--verdict`** (A3-4 ; J3, C10).
  Chaque passage sans argument écrit ses lignes de tirage dans
  `<dossier d'état>/controle/historique.jsonl` : une par général dont une carte est lue, avec
  son intensité et la raison du sort de chaque carte (`docs/controle.md`, « L'historique
  d'intensité et la simulation »). Une ligne de tirage ne compte jamais comme un lot : elle ne
  fait passer aucun général d'un état à un autre. Aucun lanceur ne compte les verdicts des
  cartes de revue.
  `echantillonner.py --verdict <fichier> --historique <dossier d'état>/controle/historique.jsonl
  ...` les verse, un par carte de revue ; sans eux, l'historique ne porte que des tirages.
