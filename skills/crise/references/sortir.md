# Sortir de la crise

## Ce qui doit être vrai

- La sortie est un acte, comme l'entrée : `empire crise redescendre` vers le mode de rang 0, avec un auteur, une raison et chaque critère de `crise.sortie.criteres`.
- Elle reste derrière la porte de {{appel}}, au même titre que l'irréversible, les envois, les dépôts, les paiements et l'effacement. Quand `crise.sortie.accord_de` est posée, le module exige `--accord` à cette valeur.
- Aucun « préviens-moi si » ouvert : le module refuse la sortie tant qu'un seul l'est.
- On redescend par paliers : au plus `crise.redescente.saut_max` rangs par acte.
- Le retour d'expérience est daté avant la sortie.

## Les critères de sortie

Chaque identifiant de `crise.sortie.criteres` est un fait à prouver, pas une case à cocher. Les critères de la doctrine :

| Identifiant | Ce qui le prouve |
| --- | --- |
| `objectifs_ou_stable` | les objectifs atteints, ou la situation stable sous l'autorité normale, au dernier tableau validé |
| `previens_moi_si_clos` | plus aucun « préviens-moi si » ouvert |
| `reste_confie` | le travail restant confié à des responsables nommés, en cartes ordinaires |
| `communication_close` | la communication close ou transmise |
| `preuves_conservees` | les preuves conservées, avec leur lieu |
| `main_courante_close` | la main courante close sur un dernier tableau validé |
| `retex_date` | le retour d'expérience daté, à chaud et à froid |

Une instance peut en ajouter dans `crise.sortie.criteres`, et un scénario dans ses propres critères de sortie (`crise.scenarios`) : le module les exige tous, communs puis propres.

## L'acte de sortie

1. Le chef de cellule rassemble la preuve de chaque critère, au tableau.
2. Il présente la sortie à {{appel}}, qui décide.
3. Sur l'accord de {{appel}}, l'acte. Lancé par un agent, il passe l'approbation de Hermes, comme tout geste irréversible :

```
empire crise etat
empire crise redescendre <mode inférieur> --auteur <profil> --raison "<raison>"
empire crise previens liste
empire crise redescendre <mode de rang 0> --auteur <profil> --raison "<accord de la sortie et sa date>" --critere <id> --critere <id> [--accord <valeur de crise.sortie.accord_de>]
empire crise etat
```

`previens liste` doit être vide. La première redescente n'a lieu que si le rang du mode en cours dépasse `crise.redescente.saut_max`. On en enchaîne autant qu'il faut, chacune avec sa raison. Le dernier `etat` doit rendre le rang 0.

Une redescente intermédiaire (de la crise vers l'alerte, par exemple) n'est pas une sortie : le chef la déclare, avec sa raison, et la porte à {{appel}} au point de situation suivant.

## Après la sortie

Les routines suspendues se reprennent (`tenir.md`, le canal silencieux). Le travail restant part en cartes ordinaires, au patron.

## Le retour d'expérience

- À chaud, dans les bornes de `crise.retex.chaud`. À froid, avec un plan d'action, dans `crise.retex.froid`.
- Il n'est pas un audit. Il est sans blâme.
- Il s'engage sur des changements précis à des dates précises.
- Une leçon se grave dans la liste d'urgence, le gabarit ou le skill qu'elle corrige.
- La grille du retour d'expérience est le gabarit du module de crise.

## Pas de rustine

En crise, une atténuation réversible est légitime. Elle s'écrit comme atténuation, jamais comme correction. La fiche de problème reste ouverte jusqu'à la cause, après la sortie.
