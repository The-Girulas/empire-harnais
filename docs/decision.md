# La décision : le protocole, la porte P3 et la fiche avant le résultat (A5)

> **In English.** The decision protocol: classification, gate P3 and its nine checks, the decision record written before the result, signals, the decision to continue, and the review. The module calls neither Hermes nor a model, starts no process and writes no file. The detailed note below is in French; its codes, such as package or requirement numbers, refer to the private project that built the harness. Read in English: [Gates](concepts/gates.md) and the [documentation index](index.md).

Le module `src/empire_harnais/decision/` tient le protocole de décision de la doctrine (`[source privée]` du dépôt de la campagne) : le classement, la porte P3 et ses neuf contrôles, la fiche écrite avant le résultat, les signaux, la décision de continuer et la revue. Son skill est `profils/default/skills/empire/decision/SKILL.md`. Lignes de la recette servies : R03 (les pièces du protocole D2), R69, R39 (les clés `decision.*`).

Le module n'appelle ni Hermes ni modèle, ne lance aucun processus et n'écrit aucun fichier. Il n'importe que `empire_harnais.config` hors de lui-même. Une carte se pose par la fonction que reçoit `suivre_signaux`.

## Les conventions

- Les réglages arrivent en dictionnaire, à la forme fusionnée d'empire.yaml (`config.charger()` les rend ainsi). Chaque clé se lit par son nom pointé entier, par `config.valeur`.
- L'horloge est un appel sans argument qui rend un datetime UTC conscient. Tout horodatage rendu est en ISO 8601 UTC, suffixe Z, à la seconde.
- Une durée suit le `$defs` `duree` du schéma : un mois vaut 30 jours, un an 365 (`decision/durees.py`).
- Un verdict est une table : `verdict`, puis `motifs` ou `manquants`. Un motif commence par le nom de sa cause.

## L'interface

| Fonction | Ce qu'elle rend |
| --- | --- |
| `classer(enjeu, reversibilite, reglages)` | le palier de `decision.grille` ; lève ValueError hors de la grille |
| `juger_palier(fiche, reglages)` | `admis`, ou `refusé` avec « palier inconnu » hors de `decision.paliers` |
| `juger_objectifs(fiche, reglages)` | `acceptés`, ou `refusés` avec « 4 passes, 5 exigées » sous `decision.objectifs` |
| `arret_generation(fiche, reglages, *, horloge)` | la liste des arrêts atteints : `saturation`, `temps imparti` |
| `juger_p3(fiche, reglages, *, horloge, base=None)` | `ouverte`, `fermée` ou `non jugée sous D2`, et `manquants` dans l'ordre de `CONTROLES_P3` ; ouverte, `empreinte` et `heure` ; fermée sur un lien rompu aux générateurs, chacun nommé dans `motifs` (`base` : le dossier de la fiche) |
| `juger_revue(fiche, p3, resultat)` | `acceptée` ou `refusée` ; motifs « empreinte », « date » |
| `juger_continuation(fiche, p3, signature)` | `acceptée` ou `refusée` ; motifs « proposant », « critère », « franchi », « empreinte », « date » |
| `suivre_signaux(fiche, observations, reglages, *, poser, deja=frozenset())` | `deja` plus les clés posées ; appelle `poser(demande)` une fois par clé |
| `noter_previsions(previsions, reglages)` | `notées` avec le score de Brier moyen, ou `refusées` (méthode hors `brier`) |
| `tirer_revues(fiches, reglages, *, graine)` | les `id` tirés au taux de leur palier |

Deux constantes : `CONTROLES_P3`, les neuf noms dans l'ordre ; `CHAMPS_FICHE`, les champs de premier niveau que le module lit. Chacun figure au gabarit du skill. `empreinte(fiche)` rend le SHA-256 du JSON canonique de la fiche entière (clés triées).

## La porte P3

Les neuf contrôles, pour un palier D2 ou D3 admis par `decision.paliers` :

1. `couverture` : stimuli non vides ; saturation ou temps imparti (`arret_generation`) ; nombre de finalistes dans `decision.finalistes` ; au moins `decision.diversite_finalistes_min` finalistes d'un autre générateur que celui de l'option en tête ; `archetypes_examines` présent.
2. `table` : chaque critère a un évaluateur ; au moins la borne basse de `decision.options_en_parallele` options ; une bascule écrite ; sans probabilités crédibles, un nombre de scénarios dans `decision.scenarios` ; chaque finaliste a au moins `decision.second_ordre` conséquences ; à plus d'un agent, `tours_delphi` dans `decision.delphi_tours`.
3. `vue de l'extérieur` : chaque écart entre `estimation` et `taux_base` porte une raison.
4. `pré-mortem` : sur `option_en_tete` ; chaque cause a un sort, traitée, surveillée ou acceptée ; une cause surveillée nomme un `quoi` des signaux.
5. `mémoire de dissidence` : présent, d'un auteur autre que le proposant (sans casse ni blancs de bord), avec une réponse non vide. Sans proposant, il ne passe pas.
6. `considérer l'inverse` : un nombre de raisons contraires dans `decision.raisons_contraires`.
7. `audit` : au moins `decision.audit_questions` réponses non vides.
8. `critères d'arrêt` : une liste non vide.
9. `refroidissement D3` : en D3, `decision_le` moins `p3_le` vaut au moins `decision.refroidissement_d3`, et `dissidence.lu_le` est avant `decision_le`. Hors D3, il compte passé.

La porte est ouverte quand le compte des contrôles passés atteint `decision.p3_controles` ; les manquants restent nommés. Sous D2 (D0, D1), elle rend « non jugée sous D2 ». Un palier hors de `decision.paliers` la ferme, avec le motif.

La fiche reliée à ses générateurs (HQ-6, HQ-7 ; R03, R67 ; `decision/generateurs.py`). Dès que le palier exige un minimum de générateurs (`decision.options_min`, clé `generateurs`, le plus fort des paliers inférieurs ou égaux), chaque générateur porte `sortie` (relatif au dossier de la fiche, ou absolu) et `empreinte` (le SHA-256 du fichier), chaque option et chaque finaliste porte `generateur`, chaque passe porte `generateur`, `sortie` et `empreinte`, et chaque option porte `passe`, le rang (à partir de 1) d'une passe de son générateur, compté parmi les passes de ce générateur. La porte se ferme, quel que soit le compte des contrôles, sur : un champ absent ; un fichier absent ou d'une autre empreinte ; un générateur sans option attribuée ; une option ou un finaliste dont le nom n'est pas dans la sortie de son générateur ; une option dont le nom n'est pas dans la sortie de sa passe ; un `apport` qui diffère du nombre d'options attribuées à sa passe. Un nom se cherche sans égard à la casse ni aux blancs répétés, entre deux bornes de mot. Chaque fautif est nommé dans `motifs`. `controle-etape` refuse la même fiche à l'étape 6 (règle `generateurs_relies` du patron, qui appelle ce module). Un palier sans minimum ne demande rien de neuf.

## La fiche avant le résultat

La porte ouverte porte l'empreinte de la fiche et l'heure de l'horloge. `juger_revue` et `juger_continuation` refusent une fiche dont l'empreinte n'est plus celle de la P3, et un résultat ou une signature dont la date n'est pas strictement après l'heure de la P3. Une P3 fermée n'a pas d'empreinte : la revue est refusée.

## Les signaux

Une observation `{signal, valeur}` dont la valeur est égale ou supérieure au seuil d'un signal de même `quoi` forme une demande `{titre, corps, niveau, cle, assignee}`. Le corps nomme la fiche, le signal, le seuil, la valeur, la réponse prête, le responsable et chaque critère d'arrêt. Le niveau est le premier élément de `decision.signal_alerte` en D3, le dernier sinon. `assignee` vaut `profils.orchestrateur`. La clé est faite de l'`id` de la fiche, du `quoi` et du seuil. Une observation d'un signal que la fiche ne porte pas, ou une valeur qui n'est pas un nombre, lève ValueError.

## Les clés lues

Les dix-huit clés de R39, chacune avec son essai à deux valeurs (`tests/decision/test_r39_decision.py`), et une clé du socle.

| Clé | Lue dans | Par |
| --- | --- | --- |
| `decision.audit_questions` | `decision/p3.py` | le contrôle `audit` |
| `decision.delphi_tours` | `decision/p3.py` | le contrôle `table` |
| `decision.diversite_finalistes_min` | `decision/p3.py` | le contrôle `couverture` |
| `decision.finalistes` | `decision/p3.py` | le contrôle `couverture` |
| `decision.grille` | `decision/p3.py` | `classer` |
| `decision.objectifs` | `decision/p3.py` | `juger_objectifs` (`passes`) |
| `decision.options_en_parallele` | `decision/p3.py` | le contrôle `table` (borne basse) |
| `decision.p3_controles` | `decision/p3.py` | `juger_p3` |
| `decision.paliers` | `decision/p3.py` | `juger_palier`, `juger_p3` |
| `decision.raisons_contraires` | `decision/p3.py` | le contrôle `considérer l'inverse` |
| `decision.refroidissement_d3` | `decision/p3.py` | le contrôle `refroidissement D3` |
| `decision.revue_echantillon` | `decision/suivi.py` | `tirer_revues` |
| `decision.saturation_passes` | `decision/p3.py` | `arret_generation` |
| `decision.scenarios` | `decision/p3.py` | le contrôle `table` |
| `decision.scoring` | `decision/suivi.py` | `noter_previsions` |
| `decision.second_ordre` | `decision/p3.py` | le contrôle `table` |
| `decision.signal_alerte` | `decision/suivi.py` | `suivre_signaux` |
| `decision.temps` | `decision/p3.py` | `arret_generation` |
| `profils.orchestrateur` | `decision/suivi.py` | `suivre_signaux` (l'assigné de la carte) |

Une clé de plus depuis HQ : `decision.options_min` (clé `generateurs`), lue dans `decision/p3.py` par `juger_p3`, pour savoir si la fiche doit se relier à ses générateurs. Ses essais : `tests/patron/test_hq_fiche_generateurs.py` (A6 à A9).

Deux lectures d'A5 (lecture du rédacteur, retenue par l'arbitrage C11) : le niveau d'alerte, premier élément en D3 et dernier en dessous ; seule la borne basse d'`options_en_parallele` refuse. Une valeur nulle de `decision.refroidissement_d3` (« à chiffrer ») ferme le contrôle 9 en D3 : aucune source ne fixe son sens, et le module ne laisse pas passer un refroidissement qu'il ne peut pas mesurer.

## Les limites

- B1. La carte d'un signal posée sur un vrai board d'essai, et la signature de la décision de continuer dans `task_events`, se jouent dans B1 (R69). Le module forme la demande et juge la signature ; il ne pose rien lui-même. La voie de la signature dans `task_events`, ou son impossible, est au contrat de B1.
- B1. R03 sur une vraie D2 se joue dans B1 ; son sujet se choisit au contrat de B1, puisque le choix du modèle est reporté.
- La famille. L'autre famille de modèles du mémoire de dissidence (`[source privée]`) ne se juge pas en J2 : la famille du Contrôleur n'est pas choisie (R72) et les essais tournent sur un seul modèle. Le module vérifie un auteur autre que le proposant, pas sa famille.
- A6. Les refus de `controle-etape` de R67, `decision.options_min`, `decision.archetypes` et la fiche de l'étape 6 du patron (`generateurs`, `options[].archetype`, `archetypes_ecartes`, `ponderation`, `premortem.soldats`) sont à A6. Le module ne lit ni n'écrit `src/empire_harnais/patron/` ; c'est le patron qui appelle `decision/generateurs.py` (HQ).
- A2. Le script de routine qui lit les observations et appelle `suivre_signaux` n'est pas livré : la carte de la vague ne donne à A5 aucun dossier de routine. Il est manquant, au paquet A2, et entre au contrat de B1.
- B1. Le chargement du skill `decision` par un vrai Hermes, et son épinglage (A7), se jouent dans B1.
- Aucun crochet n'appelle le module dans la vague.
- Aucun impossible n'est établi pour A5 : le seul candidat, la part « contre les critères d'arrêt » de la signature dans `task_events`, part au contrat de B1.
