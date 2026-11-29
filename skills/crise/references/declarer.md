# Déclarer un mode

## Ce qui doit être vrai

- Le mode déclaré a au moins un déclencheur fixé d'avance, de `crise.declencheurs` ou du scénario nommé.
- L'acte porte un auteur, un chef de cellule, au moins un premier objectif. Le module écrit l'heure.
- `empire crise etat` rend ensuite le mode déclaré.

## Le mode est un état, pas une alerte

Les alertes N1 à N5 disent comment un message parvient à {{appel}}. Elles ne changent pas la façon de travailler. Le mode de crise, lui, change les règles. Il se déclare comme un acte, à la main courante.

Les modes vont du rang 0 (veille) au rang 4 (crise majeure), dans l'ordre de `crise.modes`. Ce qu'un mode allume est la somme de ce qu'allument les rangs 1 jusqu'à lui (`crise.allume`).

## Deux règles de toutes les doctrines

1. **Déclarer tôt.** Mieux vaut déclarer tôt, trouver une solution simple, puis clore.
2. **Dans le doute, le niveau au-dessus, puis redescendre explicitement.** Un niveau, pas deux.

## Les déclencheurs

- Les déclencheurs de chaque mode sont dans `crise.declencheurs`. Un scénario de `crise.scenarios` en ajoute pour son cas, avec ses horloges.
- L'analyse concentrée sans résolution au-delà de `crise.mode2_analyse` est un déclencheur de l'alerte.
- **Une horloge légale est un déclencheur.** Dès qu'elle peut démarrer, l'alerte au moins. On note l'heure de départ exacte : c'est le départ du calcul. `empire crise echeances <regime> <depart ISO>` rend les jalons. La déclaration lance le calculateur dès le rang `crise.seuils_outils.calculateur_echeances`. Par la ligne de commande, les horloges du scénario partent à l'heure de l'acte. Si la prise de connaissance est plus ancienne, l'échéance vraie est celle que rend `empire crise echeances` à l'heure de la prise de connaissance : c'est elle qui s'écrit au tableau.
- Les critères d'entrée et de sortie de chaque scénario sont fixés à froid, dans sa liste d'urgence. On ne les invente pas pendant la crise.

## Qui déclare

- **Par le haut.** Le chef de cellule déclare, sur un déclencheur fixé d'avance.
- **Par le bas, par effet de seuil.** Un général qui voit un déclencheur tenir demande l'activation au chef de cellule. Il crée une carte et la bloque au motif ouvert par `[N2]`, suivi de « crise : » et de l'identifiant du déclencheur. `[N1]` si une contrainte dure, une perte irréversible ou une fuite est en jeu.
- Une crise de rang 3 ou plus est portée à {{appel}} aussitôt, en N1 ou N2, avec le premier compte rendu. Le chef n'attend pas sa réponse pour déclarer : déclarer est réversible ; le sans-retour, lui, attend {{appel}}.
- Le suppléant du décideur est nommé à froid : `crise.suppleant.designe`, ou `--suppleant` à la déclaration. Dès le rang `crise.suppleant.des_rang`, le module refuse une déclaration sans lui. Il n'est jamais le chef de cellule. `empire crise etat` le rend (ligne `suppleant :`). À chaque déclaration, le chef vérifie qu'il est joignable et l'écrit au tableau, case Liaisons.

## L'acte

```
empire crise etat
empire config montrer profils.orchestrateur
empire crise declarer <mode> --auteur <profil qui déclare> --chef <profil de profils.orchestrateur> --objectif "<premier objectif>" --declencheur <id> [--scenario <nom>] [--suppleant <id>]
empire crise etat
```

Le premier `etat` dit d'où l'on part. Le second prouve l'acte. Un refus rend chaque raison ; rien n'est écrit tant qu'une raison reste.

Monter d'un mode est une nouvelle déclaration. Descendre est une redescente (`sortir.md`).

## Juste après la déclaration

1. Ouvrir la liste d'urgence du scénario, si elle existe, et jouer ses premiers gestes.
2. Contenir par des gestes réversibles. Agir d'abord ne demande pas de tout comprendre.
3. Envoyer le premier compte rendu, sur le gabarit du premier compte rendu, au format M/ETHANE (`periode.md`).
4. Nommer les fonctions de la cellule selon ce qu'allume le mode (`cellule.md`).
5. Préparer une déclaration d'attente dès l'alerte (`communiquer.md`).
