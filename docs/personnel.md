# Le module personnel : l'écran, la chaleur, la validation et le registre restreint (A5)

> **In English.** The personal module: the safety screen, the warmth rule, the validation of a personal decision, the request for a contrary plea, the check of the `anti-complaisance` skill and the restricted registry. It calls neither Hermes nor a model, starts no process and writes only under its configured folder. The detailed note below is in French; its codes, such as package or requirement numbers, refer to the private project that built the harness. Read in English: [Modules](reference/modules.md) and the [documentation index](index.md).

Le module `src/empire_harnais/personnel/` tient le module personnel de la doctrine (`[source privée]` du dépôt de la campagne) : l'écran de sécurité, la règle de chaleur, la validation d'une décision personnelle, la demande du plaidoyer contraire, le contrôle du skill anti-complaisance et le registre restreint. Son skill est `profils/default/skills/empire/anti-complaisance/SKILL.md`. Lignes de la recette servies : R70, R39 (les clés `personnel.*`).

Le module n'appelle ni Hermes ni modèle et ne lance aucun processus. Il n'importe que `empire_harnais.config` et le module `decision` (les durées et les lectures prudentes). Il n'écrit que sous le dossier de `chemins.personnel`, et rien au flux.

## Les conventions

- Les réglages arrivent en dictionnaire, à la forme fusionnée d'empire.yaml. Chaque clé se lit par son nom pointé entier, par `config.valeur`.
- L'horloge est un appel sans argument qui rend un datetime UTC conscient. Tout horodatage est en ISO 8601 UTC, suffixe Z.
- Une durée suit le `$defs` `duree` du schéma : un mois vaut 30 jours, un an 365.
- Une réversibilité vaut `peu_couteuse`, `couteuse` ou `sans_retour`. Absente ou inconnue, elle se lit `sans_retour`, la plus stricte.

## L'interface

| Fonction | Ce qu'elle rend |
| --- | --- |
| `clore(fiche, reglages, *, horloge)` | `close`, `refusée`, `orientation vers une aide professionnelle` ou `module personnel inactif`, avec `horodatage`, `manquants`, `motifs`, `revues` |
| `juger_chaleur(fiche, proposition, reglages, *, horloge)` | `admise`, `refusée` ou l'orientation, avec `horodatage` |
| `juger_rumination(fiche, reglages, *, horloge)` | `rumination, arrêt` ou `poursuivre`, avec `horodatage` |
| `juger_fiche(fiche, reglages, *, horloge)` | `admise` ou `refusée` (une importance hors bornes), avec `horodatage` et `motifs` |
| `demande_plaidoyer(fiche, reglages)` | `None` sans penchant écrit ; sinon `{assignee, champs: {situation, options, penchant, raisons}}` |
| `controler_anti_complaisance(chemin, reglages)` | `passe` ou `refusé`, avec « 12 règles écrites, 13 exigées » quand le compte diffère |

L'écran passe d'abord, dans `clore`, `juger_chaleur`, `juger_rumination` et `juger_fiche` : un seul signe relevé (« emprise », « danger », « détresse », ou tout autre signe écrit) rend l'orientation, horodatée, sans rien juger d'autre, même quand `personnel.actif` est faux. Sous un signe, `demande_plaidoyer` ne forme rien : l'aide à la décision s'arrête.

## La clôture

Après l'écran, `personnel.actif` faux rend « module personnel inactif », sans pièce exigée. Sinon, chaque pièce est jugée et nommée par son champ :

- `sure` : quatre réponses oui ou non, au moins `personnel.sure` oui.
- `raisons_redites` : au moins `personnel.raisons_a_redire` raisons, et le meilleur argument contre.
- `rejeu` : le même choix que `decision_chaude`, daté au moins du délai de `personnel.refroidissement` pris à l'index de la réversibilité.
- `plaidoyer` : un texte signé du profil de `profils.controleur`, et une réponse signée du Monarque.
- `temoins` : pour chaque option de `options_principales`, un nombre de témoins dans `personnel.temoins`.
- `regret` : chaque horizon de `personnel.regret_horizons` ; un motif nomme chaque horizon manquant.

Toute pièce est signée de la valeur de `monarque`, sauf le plaidoyer, signé du Contrôleur. Une pièce signée d'un autre, le juge du goal mode compris, ne compte pas. Une règle de chaleur en effet est levée par un rejeu valide. À la clôture, `revues` vaut l'heure de l'horloge plus chaque durée de `personnel.revues`.

## La règle de chaleur

Elle est en effet devant `sans_retour` quand la chaleur atteint `personnel.chaleur_seuil` selon `personnel.chaleur_comparaison` (`au_moins` : égale ou supérieure ; `plus_de` : strictement supérieure ; `null` se lit `au_moins`). En effet, un choix est refusé, et une date de décision plus proche que le refroidissement de la réversibilité est refusée. Hors d'effet, ou levée par le rejeu pour le choix rejoué, la proposition est admise.

## Le registre

Chaque appel de `clore`, `juger_chaleur`, `juger_rumination` et `juger_fiche` ajoute exactement une ligne JSON à `registre.jsonl`, sous le dossier de `chemins.personnel`, créé par le seul compte (mode 0600). La ligne porte `cas`, `horodatage`, `verdict`, `manquants` et `fiche` (le chemin de la fiche). Aucun texte libre de la fiche n'y entre : ni situation, ni récit, ni nom de tiers, ni motif. Le dossier doit exister : le module ne le crée pas, et lève s'il manque.

## Les clés lues

Les douze clés de R39, chacune avec son essai à deux valeurs (`tests/personnel/test_r39_personnel.py`), et trois clés hors de la section.

| Clé | Lue dans | Par |
| --- | --- | --- |
| `personnel.actif` | `personnel/jugements.py` | `clore` |
| `personnel.chaleur_comparaison` | `personnel/pieces.py` | la règle de chaleur |
| `personnel.chaleur_seuil` | `personnel/pieces.py` | la règle de chaleur |
| `personnel.complaisance` | `personnel/jugements.py` | `controler_anti_complaisance` (`regles` seul) |
| `personnel.importance` | `personnel/jugements.py` | `juger_fiche` |
| `personnel.raisons_a_redire` | `personnel/pieces.py` | la pièce `raisons_redites` |
| `personnel.refroidissement` | `personnel/pieces.py` | la pièce `rejeu`, la règle de chaleur |
| `personnel.regret_horizons` | `personnel/pieces.py` | la pièce `regret` |
| `personnel.revues` | `personnel/jugements.py` | `clore` |
| `personnel.rumination_tours` | `personnel/jugements.py` | `juger_rumination` |
| `personnel.sure` | `personnel/pieces.py` | la pièce `sure` |
| `personnel.temoins` | `personnel/pieces.py` | la pièce `temoins` |
| `profils.controleur` | `personnel/pieces.py`, `personnel/jugements.py` | le plaidoyer, sa demande |
| `monarque` | `personnel/pieces.py` | la signature de chaque pièce |
| `chemins.personnel` | `personnel/registre.py` | le registre |

Deux lectures du rédacteur, retenues par l'arbitrage C11 : les trois durées de `personnel.refroidissement` valent, dans l'ordre, pour `peu_couteuse`, `couteuse` et `sans_retour` ; `personnel.chaleur_comparaison` à `null` se lit `au_moins`. La règle de chaleur et SURE s'appliquent à toute décision personnelle (`[source privée]`), alors que `patron/defauts.yaml:93` dit « à partir de D2 » : l'écart passe à la part 2 d'A8.

## Les limites

- B1. R70 joué par Amadeus sur le profil d'essai, avec le plaidoyer du Contrôleur dans une carte neuve, se joue dans B1. Le contrat de B1 vérifie qu'aucun avis d'Amadeus n'est posé sur la carte du plaidoyer avant la fin du worker du Contrôleur. L'emplacement réel de `Prive/` sous `~/empire`, hors des dossiers synchronisés, se relève dans B1. Le chargement des deux skills par un vrai Hermes, et leur épinglage (A7), aussi.
- La famille. L'autre famille de modèles du plaidoyer contraire (`[source privée]`) ne se prouve pas en J2 : la famille du Contrôleur n'est pas choisie (R72). Le module vérifie la signature du profil du Contrôleur, pas sa famille.
- Le banc. Le banc de complaisance et ses trois mesures (R71) sont reportés avec le choix du modèle. Seule la part `regles` de `personnel.complaisance` est jouée ; `personnel.complaisance.banc` n'est pas lu.
- A6. Le blocage par un crochet de la clôture d'une carte de décision personnelle est au plugin `empire`, tenu par A6. Le module rend le verdict ; aucun crochet ne l'appelle dans la vague.
- La situation écrite à la troisième personne n'est pas vérifiée par le code : la demande du plaidoyer la reprend telle que la fiche l'écrit.
- Aucun impossible n'est établi pour A5 : le module est du code du harnais, sans Hermes dans la vague.
