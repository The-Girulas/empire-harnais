# Les routines d'Amadeus (J2, A2)

> **In English.** The routines of Amadeus, the reference orchestrator, on the `default` profile: the board follow-up, the watch, the briefings and two relays. All run without an agent: no model call, no skill. The detailed note below is in French; its codes, such as package or requirement numbers, refer to the private project that built the harness. Read in English: [Modules](reference/modules.md) and the [documentation index](index.md).

Le module `src/empire_harnais/routines/` tient les routines d'Amadeus sur `default` : le suivi du Tableau, la Vigie, les briefings, et deux relais. Toutes tournent sans agent (`no_agent: true`) : aucun appel de modèle, aucun skill cité. La liste des skills que citent ces routines, pour la relève (A7), est vide.

Version de Hermes : v0.22.5. Chaque fait de Hermes cite le code ou la doc installés (`~/.hermes/hermes-agent`).

## Les routines

| Routine | Script | Cadence | `deliver` | `failure_deliver` |
| --- | --- | --- | --- | --- |
| `amadeus-suivi` | `amadeus/suivi.py` | `suivi.intervalle` (`every <n>m`, `h` ou `d`) | `local` | cible de `canaux.urgent` |
| `amadeus-vigie` | `amadeus/vigie.py` | `suivi.intervalle` | cible de `canaux.urgent` | cible de `canaux.urgent` |
| `amadeus-briefing-<moment>` | `amadeus/briefing-<moment>.py` | `briefings.heures`, `M H * * *` | cible de `canaux.quotidien` | cible de `canaux.urgent` |
| `f723721da313` (modifiée) | `amadeus/relais-cost-watchdog.py` | inchangée | `local` | cible de `canaux.urgent` |
| `682ae95e647c` (modifiée) | `amadeus/relais-serve-watch.py` | inchangée | `local` | cible de `canaux.urgent` |

Un moment de `briefings.moments` (matin, midi, soir) donne une routine, à l'heure de même rang de `briefings.heures` : `08:30` donne `30 8 * * *` (forme de `cron.md:160`). Un canal donne une cible de livraison : `desktop` donne `bot-chat` (la Bot Chat du profil, qu'Amadeus reçoit comme un message et à laquelle elle répond, `cron.md:605`, `:637` ; chaque livraison lui coûte un tour, `cron.md:641`), `discord` donne `discord`, `telegram` donne `telegram`. Tout autre canal est refusé. Une cible Discord exige `canaux.bots_discord` d'au moins 1, une cible Telegram exige `canaux.telegram: true`. `suivi.intervalle` se compte en `min`, `h` ou `j`, d'au moins une minute (la passerelle tique toutes les 60 s, `cron.md:356`).

Les pièces :
- les scripts sont sous `profils/default/scripts/amadeus/`. Hermes résout un script sous `$HERMES_HOME/scripts/`, sous-dossier compris, et lance un `.py` par son propre interpréteur (`cron.md:932`) ;
- les décisions de relève sont sous `profils/default/routines/amadeus/`, une par fichier, à la forme d'une entrée de `routines:` de `releve.yaml` (`docs/releve.md:64`). Elles sont rendues par `routines.rendre(reglages)` : les mêmes réglages donnent les mêmes octets. Les fichiers versés sont le rendu de l'exemple `empire.yaml` complété de `briefings.heures: ["08:30", "21:30"]` et de `suivi.intervalle: 15min`, les valeurs d'instance du pilote ;
- `routines.doublons(decisions, existantes)` nomme ce qui ferait tourner une routine deux fois : un nom repris, sans égard à la casse (`cron.md:289`), un script repris, un relais posé en « ajouter » (il relance le script d'une routine qui tourne encore), une routine existante qui reçoit deux décisions.

## Le suivi, sorte par sorte

`amadeus-suivi` balaie les boards de `boards.production` et de `boards.campagne`, aux bases que Hermes leur donne : `<chemins.hermes>/kanban.db` pour `default`, `<chemins.hermes>/kanban/boards/<slug>/kanban.db` sinon. Il lit les tables `tasks`, `task_events`, `task_runs` et `kanban_notify_subs` (`hermes_cli/kanban_db.py:776-971`), en lecture seule (`flux.sessions.ouvrir_lecture_seule`, mode `ro`). Seuls la sorte, la carte, le board, les dates et les compteurs servent. Le contenu des charges (`summary`, `reason`, `error`, `worker_output`) n'est ni lu ni recopié. Un curseur par board retient le dernier événement lu ; un signal de carte sort une seule fois par carte.

| Ce que lit le suivi | Signal | Niveau |
| --- | --- | --- |
| `completed` d'une carte abonnée | fin de carte, déjà portée par Hermes | N5 |
| `block_loop_detected` | enlisement : la carte attend au triage | N3 |
| une carte au statut `triage` sans `block_loop_detected` | triage à classer | N3 |
| `skipped_nonspawnable` | assigné inconnu : la carte ne partira pas | N3 |

Les cartes qui ne réveillent personne : une carte sans aucune ligne dans `kanban_notify_subs` (`kanban.md:1251`, `:1291-1293`), par exemple une carte d'`instancier-playbook` ou une carte créée par script.

| Ce que lit le suivi, sur une telle carte | Signal | Niveau |
| --- | --- | --- |
| `created` | carte à suivre | N4 |
| `completed`, `blocked`, `gave_up`, `crashed`, `timed_out`, `review_requested`, `block_loop_detected` | personne ne l'a reçu | N3 |

Deux signaux au même événement n'en font qu'un, au plus haut des deux niveaux. Une sorte hors de ces tableaux et des règles qui suivent ne donne rien.

Sur chaque carte ouverte (ni `done` ni `archived`) :
- le délai : la durée prévue va de la création de la carte à l'`echeance` de sa fiche de classement, en jours. La fiche est la sortie d'étape 1 que nomment les métadonnées d'un run (`metadata.patron.sortie`, lue par `observateur.cloture.arguments_de_cloture` puis `patron.passation.chemin_sortie`, comme `irreversible/branchement.py`). Un temps écoulé au-delà de la durée prévue de plus de `tolerances.ecart_delai_exception` donne « fiche d'exception de délai », N3. Une carte sans fiche connue ne donne rien ;
- l'enlisement, compté sur toute l'histoire de la carte : ses blocages (`blocked`), ses corrections ratées (`changes_requested`) et ses refus (lignes du flux `type: outil`, `statut: bloque` ; un `ok` coupe une suite).

| Seuil | Signal | Niveau |
| --- | --- | --- |
| `enlisement.repetitions` blocages | redirection | N3 |
| au-delà de `enlisement.repetitions` | arrêt | N2 |
| `enlisement.echecs_avant_releve` corrections ratées | relève par un exécutant neuf | N3 |
| `enlisement.corrections_avant_reconception` corrections ratées | reconception | N2 |
| `enlisement.refus` : `consecutifs` refus de suite, ou `total` refus | escalade | N2 |
| sur le board de campagne, `enlisement.pilote.gestes` blocages | changer d'approche | N3 |
| sur le board de campagne, `enlisement.pilote.corrections_ratees` | arrêt et fiche d'exception | N2 |

Sur le board de `boards.campagne`, les seuils du pilote remplacent ceux des blocages et des corrections ratées ; celui des refus reste. L'enlisement qui agit (R34, R80 ; `routines/enlisement.py`, paquet L3 de la fin) : la routine de production passe `actes=True` au suivi, qui appelle `enlisement.agir` sous le verrou. Sur un board de production, il redirige (un commentaire), arrête (un `block` et une alerte N2), relève (une carte neuve et le `block` de l'ancienne) ou fait reconcevoir (une carte de triage), par les commandes kanban de Hermes du profil orchestrateur, une fois par clé ; ses alertes, source `empire_enlisement`, remplacent alors celles du suivi pour ces quatre sortes. `enlisement.agir: false` le met à blanc ; `enlisement.delai_commande_s` borne chaque commande ; `empire enlisement garde-fous` relit les garde-fous natifs de chaque profil exécutant.

## La Vigie

`amadeus-vigie` lit les alertes de la boîte après son curseur et les range par niveau :
- un niveau de `alertes.discord` sort sur sa sortie standard, que Hermes livre à sa cible `deliver` (`cron.md:926`). Sans alerte de ces niveaux, la sortie est vide et Hermes ne livre rien (`cron.md:927`) ;
- un niveau de `alertes.briefing` attend le briefing ;
- un niveau de `alertes.registre` ne garde que sa ligne au flux.

Chaque alerte, de tout niveau, laisse une ligne au flux par `flux.ecrire`, sans texte : `type: alerte`, `statut` son niveau, sa `carte` et son `board` s'il y en a, sa `source` (`amadeus_suivi`, `amadeus_vigie`, `amadeus_relais`, ou celle d'un dépôt). Un bloc de la sortie est un paragraphe, séparé des autres par une ligne vide, ouvert par `[N1]`, `[N2]`… (EX-142). Un niveau à `regroupe: true` sort en un seul bloc par passage, avec son compte ; à `false`, une alerte par bloc. Une alerte sort une seule fois. Un niveau qui n'est dans aucune des trois listes, ou dans deux, est refusé, et le motif nomme le niveau.

Avec `alertes.seuil_incident`, autant d'alertes N1 ou N2 que le seuil, depuis le dernier briefing, donnent une alerte « incident d'alertes », N1, une seule fois jusqu'au briefing suivant. À `null`, aucun incident.

## Les briefings

Le script d'un briefing rend sur sa sortie, dans cet ordre : une ligne par carte ouverte des boards du suivi, avec son estimation courante (le champ `estimation_courante` de la sortie d'étape que nomme le run qui finit le plus tard, `patron/contrats.yaml:506`) et sa date, le jour local de la fin de ce run, ou « sans estimation » ; puis les alertes en attente. Un niveau à `delai: briefing_matin_ou_soir` attend le briefing du matin ou du soir ; tout autre délai, le prochain briefing. Une alerte paraît dans un seul briefing. L'ordre des appels fait foi : une alerte déposée après un briefing est après lui, même dans la même seconde. Les textes passent au masque des secrets du socle (`pulse.masque.masquer_texte`, `secrets.motifs`).

Puis, s'il y en a, les comptes rendus des généraux (C13-10, `routines/comptes_rendus.py`) : pour chaque général dont `generaux.<général>.compte_rendu` n'est pas vide, chaque document de `<chemins.hermes>/profiles/<général>/cron/output/*/` dont l'en-tête nomme une routine `<général>-compte-rendu-*`, pas encore montré, muet exclu, échec compris, dans l'ordre des passages, une seule fois (`docs/poste.md`).

## Les relais

`f723721da313` (`cost-watchdog.py`) et `682ae95e647c` (`serve-watch.py`), sans agent, livraient en `all`, donc sur le Discord de default. Leur décision « modifier » remplace leur script par leur relais et leur `deliver` par `local`. Le relais lance une fois le script d'origine, inchangé, `<foyer>/scripts/<script d'origine>`, par `sys.executable`, depuis son dossier, sous un délai de 600 s (`relais.DELAI_RELAIS_S`) ; au délai, tout son groupe de processus est tué. Une sortie non vide devient une alerte N2 dans la boîte, masquée. Une sortie vide, ou `{"wakeAgent": false}` en dernière ligne (`cron.md:929`), ne donne rien. Le relais n'écrit rien sur sa sortie quand l'origine réussit. Un échec ou un dépassement le fait sortir en échec, et Hermes livre l'alerte d'échec à `failure_deliver` (`cron/scheduler.py:3159-3167`).

## L'environnement et l'état

Hermes lance le script sans les secrets de son environnement (`cron.md:932`). Ni le module ni un script ne lit un fichier de secrets ou une variable de secret ; aucun n'ouvre le réseau, n'appelle un modèle ni ne lance `hermes`. Le script tire son foyer de son propre chemin, `<foyer>/scripts/amadeus/<fichier>`, et trouve `empire.yaml` par `config.charger()`. Il rend le harnais importable comme le plugin `empire` : installé, sinon `EMPIRE_HARNAIS_SRC`, sinon `~/src/empire-harnais/src`.

L'état des routines (la boîte de la Vigie, les alertes en attente, les curseurs, les signaux émis) vit dans `$XDG_STATE_HOME/empire-harnais/routines/<profil>-<empreinte>`, `~/.local/state` sans `XDG_STATE_HOME`, sur le modèle des curseurs du flux. Le profil est `default` pour la racine de Hermes, `<nom>` pour `<racine>/profiles/<nom>` ; l'empreinte est celle du chemin du foyer. Un dossier sous le vault, sous `chemins.hermes`, sous le foyer ou dans un dépôt git est refusé. Tout passage se fait sous un verrou de ce dossier.

## Hors du bac

Rien de ce qui suit ne se joue sous le bac :
- chaque routine neuve et chaque relais, joué une fois par `hermes -p default-essai cron run`, routines créées en pause (`docs/releve.md:90`) ; la relève à blanc ne reprend aucune routine sur le profil d'essai, alors que les fichiers portent `reprendre: true` pour la relève de default (B2) ;
- l'interpréteur réel du script (`cron/scheduler_script.py:141-163` a deux branches) et l'import du harnais depuis cet interpréteur ;
- le dossier d'état, le flux et l'`empire.yaml` que voit l'essai : ils ne doivent pas être ceux de la production ; et la base du Tableau, commune aux profils ;
- le premier passage du suivi lit toute l'histoire des boards : sur la production, il donnerait un signal par événement ancien. Le contrat de B1 dit comment le premier passage se pose ;
- la livraison `bot-chat` d'un briefing : elle échoue si la passerelle du profil visé ne tourne pas (`cron.md:643`) ; le tour d'Amadeus sur le briefing ;
- la livraison Discord de la Vigie sur le profil d'essai est impossible : un clone ne reçoit pas les canaux de messagerie (`hermes_cli/profiles.py:1361-1380`), et le contrôle préalable bloque une plateforme non connectée (`cron/scheduler_preflight.py:236-293`). R22 se prouve après la relève de default.

## Le long cours et le suivi (V2-6)

`routines/contexte.py` (relève de contexte après `long_cours.contexte.compactions_avant_releve` compactions, alerte de remplissage à `long_cours.contexte.alerte_tokens`, source `empire_contexte`), `routines/cartes_datees.py` (les cartes de `suivi.cartes_datees`, source `empire_cartes_datees`), `routines/relance.py` (la relance d'une carte refusée et bloquée, source `empire_relance`), `routines/coordination.py` (la proposition après `suivi.coordination_min` cartes d'un domaine) et `routines/arrets.py` (`empire arrets verifier` : les arrêts natifs de Hermes contre les seuils de l'enlisement ; `hermes.constats.boucle_blocage` est un constat, jamais poussé). La relève pousse `hermes.compression.*` dans chaque profil relevé.

Les branchements de l'intégration de la vague 2 : `routines/silence.py` enveloppe `crise.silence` ; le briefing rend un texte vide dès le rang `crise.seuils_outils.cycle_huit_temps`, et la Vigie retient, sous silence actif, toute alerte de niveau discord que `silence.router` ne rend pas ordinaire ou immédiate (arbitrage 12). `routines/contexte.verifier_compaction` est lue par `empire enlisement garde-fous` quand `hermes.compression` est posée ; la relance de V2-6 saute une carte bloquée dont `block_kind` vaut `needs_input`, que la relance de C2 tient (arbitrage 15). Le suivi qui agit joue `routines/propositions.py` (chaque `organisation.commande_carte`, une fois par clé) et `routines/ledger.py` (une fois par `organisation.ledger_fenetre`, une copie du ledger de chaque profil hors de `chemins.hermes`, puis `relire_ledger`) (arbitrage 16).
