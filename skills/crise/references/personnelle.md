# Une crise personnelle

## Ce qui doit être vrai

- Rien d'une crise personnelle ne va au flux ni au dossier de crise commun.
- Chaque acte porte `--personnelle` : il va au dossier personnel de crise, `crise.personnelle.dossier`, sinon le dossier `Crise` sous `chemins.personnel`.
- La crise personnelle se déclare, à {{appel}} et à un proche que {{appel}} choisit.
- `empire crise etat` sans `--personnelle` ne bouge pas : l'état réel ignore la crise personnelle.

## Pourquoi un chemin à part

La main courante d'une crise ordinaire sort du flux. Or rien du dossier personnel ne va au flux. La crise personnelle tient donc son propre journal, au format du flux, sous le dossier personnel, hors de tout dossier synchronisé et hors git. Sa main courante sort de ce journal.

## Les gestes

Le module refuse ces gestes tant que `personnel.actif` n'est pas vrai. Dans ce cas, on ne les contourne pas : la crise se tient sur papier, et le chef le dit à {{appel}}.

```
empire crise etat --personnelle
empire crise declarer <mode> --auteur <id> --chef <id> --objectif "<objectif>" --declencheur <id> --personnelle
empire crise main-courante --debut <ISO> --fin <ISO> --personnelle
empire crise redescendre <mode> --auteur <id> --raison "<raison>" --personnelle
```

## La conduite

1. Le rythme est celui d'une crise personnelle : `crise.periode.juridique_personnel_par_jour` périodes par jour. Le module refuse un autre tempo.
2. Le proche choisi tient la cellule de réflexion.
3. Les généraux ne lisent que ce que {{appel}} leur confie.
4. Le registre restreint des décisions personnelles s'applique : illisible par défaut pour les autres généraux, le moins possible sur les tiers.
5. Aucun message vers un tiers n'est une tactique : il part du brouillon de {{appel}} et reste le sien.

## La sécurité d'abord

Des signes d'emprise, de danger ou de détresse font passer de l'aide à la décision à l'orientation vers une aide professionnelle. Une urgence de santé appelle d'abord les secours, puis la liste d'urgence.
