# La Poste rebranchée (C13)

> **In English.** The module of the mail general, `poste`: mail fetching and the digest, as two Hermes routines that write to no bot. It is the only reader of the `generaux.poste.*` keys and the only code of the Empire that speaks IMAP. The detailed note below is in French; its codes, such as package or requirement numbers, refer to the private project that built the harness. Read in English: [Modules](reference/modules.md) and the [documentation index](index.md).

Le module `src/empire_harnais/poste/` tient la relève et le compte rendu de la Poste. Il remplace deux scripts que lançait la table des routines de l'hôte, hors de Hermes : `Officine/messager/mail_watch.py` et `Officine/messager/empire_digest.py`. Tous deux écrivaient directement à un bot. Leurs remplaçants sont deux routines de Hermes, posées par le manifeste de la Poste, et n'écrivent à aucun bot (R19).

C'est le seul lecteur des clés `generaux.poste.*` et le seul code de l'Empire qui parle IMAP.

## Les deux routines

| Routine | Script | Horaire | Agent | Livraison |
| --- | --- | --- | --- | --- |
| `poste-releve` | `poste/releve.py`, pré-vérification | `intervalle_releve` : `5min` donne `every 5m` | la Poste, réveillée s'il reste du neuf | `local` |
| `poste-compte-rendu-<HHMM>` | `poste/compte-rendu.py` | une par heure de `compte_rendu` : `08:30` donne `30 8 * * *` | aucun (`no_agent`) | `local` |

Les décisions de relève sont sous `profils/poste/routines/poste/`, une par fichier. Elles sont le rendu de `empire_harnais.poste.rendre(reglages)` sur l'exemple `empire.yaml` : les mêmes réglages donnent les mêmes octets. Chacune naît en pause (`reprendre: false`). Aucune n'a de `failure_deliver` : l'échec suit `deliver` (cron/scheduler_delivery.py:859-880 de Hermes), personne n'est prévenu, les briefings lisent.

Les scripts sont sous `profils/poste/scripts/poste/`, posés par `fichiers: [scripts/poste/]`. Hermes les résout sous `$HERMES_HOME/scripts/`, sous-dossier compris (website/docs/user-guide/features/cron.md:932), et les lance dans leur dossier (cron/scheduler_script.py:483-489). Chaque script est mince : il rend le harnais importable comme les scripts d'Amadeus, puis appelle `empire_harnais.poste.lancement.principal`.

## La relève

Le script de pré-vérification lit chaque boîte de `boites`, chaque dossier que rend `LIST`, sauf ceux de `dossiers_exclus`. Lecture seule : `EXAMINE`, `BODY.PEEK[...]`, aucune commande d'écriture, aucun mail marqué lu. Une boîte injoignable ou refusée est sautée, ses curseurs intacts.

- **Les curseurs.** Un par dossier : UIDVALIDITY, plus grand UID examiné, et les mails en attente. La première lecture d'un dossier, ou la première après un changement d'UIDVALIDITY, ne prend que les mails dont la date (en-tête `Date`, sinon date interne) tombe dans `rattrapage`, jugée à la seconde ; le curseur passe alors tout ce qui existe.
- **Le plafond.** Au plus `plafond_passage` mails par dossier et par passage, les plus anciens d'abord.
- **Un expéditeur surveillé.** Un motif de `expediteurs` est un domaine (ou l'un de ses sous-domaines) ou une adresse entière, la casse ignorée ; il juge l'adresse de `From`, jamais le nom affiché. Le mail devient une carte au général du motif, pièces jointes. Il ne réveille pas la Poste.
- **Le reste.** Il réveille la Poste : sa clé, sa boîte, son dossier, sa date, l'adresse, l'objet, ses pièces et son texte, entier jusqu'à `texte_entier_max` signes, sinon coupé et dit tronqué ; et le délai d'alerte, `alerte_echeance`. Sans reste, la seule ligne `{"wakeAgent": false}` (cron/scheduler_prompt.py:21-35).
- **Aucun mail perdu.** Un mail surveillé n'est consommé qu'après sa carte et chacune de ses pièces ; une création ratée se refait au passage suivant, sous la même clé. Un mail du reste n'est consommé qu'au passage suivant, si la routine de la relève a réussi depuis : dans `<foyer>/cron/jobs.json`, `last_status: ok` et un `last_run_at` après la présentation (cron/jobs.py:2337-2348). La présentation se juge au premier passage qui la suit : une relève qui a passé son tour entre les deux, dont le passage muet serait le dernier noté, la fait présenter de nouveau ; un passage qui casse ne pose aucune présentation. Au-delà de `reveils_max` présentations, il est abandonné, et dit au compte rendu.

## La carte

```
<commandes.hermes> -p <profil> kanban --board <board> create "Courrier · <objet>" \
  --body-file <fichier> --assignee <général> --idempotency-key courrier-<identifiant> --json
<commandes.hermes> -p <profil> kanban --board <board> attach <id> <fichier> --name=<nom>
```

Une clé connue rend la même carte (hermes_cli/kanban_parser.py:181-183). L'identifiant fait 32 chiffres hexadécimaux, tiré du nom de la boîte et du Message-ID ; sans Message-ID, de la boîte, du dossier, de l'UIDVALIDITY et de l'UID. Il ne porte ni adresse ni nom ; les deux scripts donnent la même clé au même mail. Le corps s'ouvre sur ses critères. Une pièce prend un nom nu ; une pièce de plus de 25 Mo n'est pas jointe et le corps la nomme (hermes_cli/kanban_db.py:135). Un texte plus long que `texte_entier_max` est coupé dans le corps et joint entier, `texte-entier.txt`.

Sur un foyer d'essai (`<nom><profils.suffixe_essai>`) : le board est `boards.campagne`, l'assigné `<général><suffixe_essai>`. Sinon, le premier de `boards.production` et le général.

## Le compte rendu

Il prend le verrou de l'état, et l'attend s'il est pris (la relève, elle, passe son tour). Il relit la fenêtre `rattrapage` de chaque dossier et route les mails surveillés pas encore consommés, comme la relève. Puis il écrit ce qui s'est passé depuis le précédent : chaque carte (objet, général), chaque mail présenté à la Poste, chaque mail abandonné, chaque boîte en panne, chaque création ratée. Rien de neuf : une sortie vide, un passage muet (cron.md:926-929).

`routines.briefing` lit ces comptes rendus (`src/empire_harnais/routines/comptes_rendus.py`). Pour chaque général dont `compte_rendu` n'est pas vide, il lit les documents de `<chemins.hermes>/profiles/<général>/cron/output/*/` dont l'en-tête nomme une routine `<général>-compte-rendu-*` (cron/jobs.py:3384-3395 ; cron/scheduler.py:1501-1574). Il montre chaque document pas encore montré, muet exclu, échec compris, dans l'ordre des passages, une seule fois.

## Les clés de réglage

| Clé | Défaut | Ce qu'elle règle |
| --- | --- | --- |
| `boites` | `[]` | `{nom, hote, port (993), cle_utilisateur, cle_mot_de_passe, dossiers_exclus ([])}` ; les deux clés sont des noms de variables du `.env` du profil |
| `expediteurs` | `[]` | `{motif, general}` |
| `rattrapage` | `48h` | la fenêtre d'une première lecture et du compte rendu |
| `plafond_passage` | `300` | les mails au plus par dossier et par passage |
| `reveils_max` | `2` | les présentations au plus d'un mail avant son abandon |
| `alerte_echeance` | `48h` | le délai d'alerte, dans le réveil |
| `texte_entier_max` | `2000` | les signes au plus d'un texte entier |
| `compte_rendu` | `["08:30", "17:30"]` | les heures des comptes rendus |
| `intervalle_releve` | `5min` | l'intervalle de la relève |

Les boîtes et les expéditeurs de l'instance vont dans son propre fichier, jamais dans l'exemple ni dans le code.

## Les secrets

Chaque script lit lui-même, dans `$HERMES_HOME/.env`, les seules clés que nomment ses boîtes (`NOM=valeur`, `export ` et guillemets admis). Une clé absente de ce fichier refuse le passage, code 2, la clé nommée, avant toute connexion, même si l'environnement ou le `.env` de la racine la porte. Rien n'entre dans l'environnement du processus. Les noms des clés des boîtes sont retirés de l'environnement passé à `hermes`, même hérités : sur une installation à un seul profil, le script hérite de ce que le `.env` de la passerelle a mis dans l'environnement (cron.md:944). Aucune valeur ne paraît dans une sortie, une erreur, l'état, une carte ou une pièce. La voie de Hermes pour donner une clé à un script passe par le terminal du profil (cron.md:934-944) ; la Poste n'en a pas (P6).

## L'état

Sous `$HERMES_HOME/courrier/`, dossier 0700, fichiers 0600 : `etat.json` (curseurs, mails en cours, clés consommées, journal du compte rendu), `verrou` (`flock` exclusif), `sautee` (l'heure de la dernière relève qui a passé son tour), `pieces/<identifiant>/` (les pièces d'un mail en cours, retirées à sa consommation), `corps/` (le corps d'une carte, le temps de sa création). Rien d'autre n'est écrit. Sans `HERMES_HOME`, ou s'il n'est pas le foyer du script (deux crans au-dessus de son dossier) : code 2, rien de lu ni d'écrit.

## R19

La recherche de R19 (`empire generaux scripts`, `controle.generaux_scripts.chercher`) lit chaque fichier des scripts et du module et n'y trouve aucune écriture directe. Leur seul appel à `hermes` est une commande de carte (`create`, `attach`, `attachments`). La reproduire :

```
empire generaux scripts --racine profils/poste/scripts --racine src/empire_harnais/poste
```

`watchdog.sh` reste la seule exception écrite.

## Au bloc final

Le manifeste de la Poste (`profils/poste/releve.yaml`, `gestes`) porte les gestes du Monarque : retirer de la table des routines de l'hôte les deux lignes Python, après avoir vérifié le nom de chaque script ; vérifier par les noms que le `.env` du profil porte les clés des boîtes ; puis reprendre `poste-releve` et les comptes rendus, le même jour, jamais avant le retrait.

## Hors de C13

- Les pièces d'un mail que la Poste route elle-même : aucune commande ne retrouve une carte par sa clé (kanban_parser.py:234-248).
- `script_muet_max` et un événement de flux de la relève : leur lecteur est la Vigie.
- Les règles fixes de regroupement des notifications : aucune clé ne les porte.
- Une boîte lue par une API et des jetons OAuth : seules les boîtes IMAP sont lues.
