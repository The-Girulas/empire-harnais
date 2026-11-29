---
name: crise
description: "La cellule de crise : déclarer un mode, tenir la période en huit temps, décider, parler au-dehors, sortir et s'exercer. Lue dès qu'un déclencheur de crise.declencheurs tient, et à froid pour l'exercice."
version: "1.0.0"
metadata:
  hermes:
    tags: [crise, cellule, jesip, decision, exercice]
    category: empire
    related_skills: [patron]
---

# La crise

## Ce qui doit être vrai, à tout moment d'une crise

1. Le mode en cours est celui du registre : `empire crise etat` le rend. Aucun mode n'existe hors d'un acte de déclaration.
2. Chaque acte (déclaration, redescente) porte un auteur, une heure, un déclencheur fixé d'avance ou une raison. Le module refuse les autres, avec toutes leurs raisons (code 2, lignes `REFUS :`).
3. Le chef de cellule est le profil que nomme `profils.orchestrateur`. Il coordonne et n'exécute rien.
4. {{appel}} seul tranche le sans-retour, l'argent, le juridique, toute parole vers l'extérieur et la sortie de crise.
5. Dès le rang `crise.seuils_outils.documents`, les quatre documents existent : main courante, tableau de situation, journal des décisions, suivi des actions.
6. Chaque décision du journal porte : décision, raison, action, heure, options écartées, réversibilité, ce qui la rouvrirait, heure de revue, et ses suites.
7. Chaque « préviens-moi si » est lié à une décision en attente. Tout le reste attend le point de situation.
8. La sortie est un acte `empire crise redescendre` vers le rang 0 : critères de `crise.sortie.criteres` tenus, aucun « préviens-moi si » ouvert, accord de {{appel}}.

## Les preuves

| Ce qu'on prouve | La commande | Ce qu'elle rend |
| --- | --- | --- |
| le mode, le chef, ce qui s'allume | `empire crise etat` | `mode :`, `chef de cellule :`, `suppleant :`, `allume :`, `documents :` |
| une échéance légale | `empire crise echeances <regime> <depart ISO>` | une ligne par jalon du régime |
| les décisions en attente | `empire crise attente classer` | la plus urgente d'abord, `ÉCHUE` si passée |
| les « préviens-moi si » ouverts | `empire crise previens liste` | une ligne par ouvert ; vide avant la sortie |
| la relève et la fatigue | `empire crise logistique bilan --qui <id>` | `propositions :` |
| la main courante d'une fenêtre | `empire crise main-courante --debut <ISO> --fin <ISO>` | une ligne par événement du flux |
| les écrits à froid | `empire crise verifier <dossier de crise>` | rien et code 0, ou des lignes `ÉCHEC` et code 1 |
| un réglage lu par cette skill | `empire config montrer <clé>` | la valeur de l'instance |

Une affirmation sur l'état d'une crise cite la sortie d'une de ces commandes. Sans elle, c'est une hypothèse, et elle s'écrit ainsi.

## Quand l'utiliser

- Un déclencheur de `crise.declencheurs`, ou d'un scénario de `crise.scenarios`, semble tenir.
- Un général demande l'activation d'un mode.
- Une crise est en cours : chaque période, chaque décision, chaque message vers l'extérieur.
- À froid : préparer ou jouer l'exercice, relire les listes d'urgence.

## Procédure

1. **Lire l'état.** `empire crise etat`. Lire les réglages dont la suite a besoin (`references/cles.md`).
2. **Déclarer.** Prendre le mode dont un déclencheur tient ; dans le doute, un niveau au-dessus, pas deux. `references/declarer.md`.
3. **Contenir.** Les premiers gestes sont protecteurs et réversibles : isoler plutôt qu'effacer, une déclaration d'attente plutôt qu'une déclaration complète, sauvegarder avant de modifier. Ouvrir la liste d'urgence du scénario, si elle existe.
4. **Armer la cellule.** Distribuer les fonctions selon ce que le mode allume. `references/cellule.md`.
5. **Rendre compte.** Le premier compte rendu suit M/ETHANE ; les suivants, les quatre questions de JESIP. `references/periode.md`.
6. **Mener les périodes.** Dès le rang `crise.seuils_outils.cycle_huit_temps`, chaque période suit le cycle de `crise.cycle`. `references/periode.md`.
7. **Décider.** Le modèle selon la situation, les contrôles de JESIP, la pause, le journal. `references/decider.md`.
8. **Parler au-dehors.** Une seule voix, celle de {{appel}}. `references/communiquer.md`.
9. **Tenir.** Relèves, logistique, canal silencieux, boucles fermées. `references/tenir.md`.
10. **Sortir.** Par paliers, sur critères, puis le retour d'expérience. `references/sortir.md`.

Une crise personnelle suit `references/personnelle.md`. L'exercice et le mode dégradé suivent `references/exercice.md`. Les principes tirés de la recherche sont dans `references/principes.md`.

## Les quatre interdits du chef de cellule

- Il ne fait rien de ses mains : ni action sur un système, ni correction, ni lecture de journaux techniques.
- Il ne parle pas au-dehors et ne décide pas à la place de {{appel}}.
- Il ne laisse aucune tâche sans nom, sans durée ni accusé de réception. Jamais « quelqu'un peut-il… ».
- Il ne présente jamais une atténuation comme une correction : la fiche de problème reste ouverte jusqu'à la cause.

## Rapport au patron

Le patron en douze étapes cède à l'urgence : le résultat passe avant le respect strict du processus. Les portes de l'irréversible et de l'externe, elles, restent. Une fois la crise close, le travail restant redevient des cartes ordinaires, au patron.
