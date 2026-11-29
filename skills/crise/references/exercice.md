# S'exercer, et le mode dégradé

## Ce qui doit être vrai

- Un exercice sur table se joue à la cadence de `crise.exercice.cadence`.
- Chaque acte d'un exercice porte `--exercice` : il va au registre d'exercice, et l'état réel ne bouge pas.
- `empire crise verifier <dossier de crise>` rend 0 avant l'exercice : listes d'urgence, marche manuelle, scénario, grille du retour d'expérience, contacts et copie hors ligne tiennent.

## La cadence

À chaque échéance de `crise.exercice.cadence`, le chef de cellule propose un exercice à {{appel}}, avec un scénario et un créneau. {{appel}} joue le décideur. L'exercice ne se joue jamais à l'insu de {{appel}}.

## Le scénario

Sur le gabarit du module, écrit dans le dossier de crise :

- entre `crise.exercice.objectifs.min` et `crise.exercice.objectifs.max` objectifs ;
- une durée d'au moins `crise.exercice.duree_min` ;
- des observateurs qui n'interviennent pas, au plus `crise.exercice.observateurs_passifs_max` ;
- des injects datés, injectés par un agent, tous dans la durée ;
- la liste d'urgence jouée, présente dans le dossier ;
- ce que l'exercice éprouve, les mesures, les preuves attendues.

## Jouer

1. `empire crise etat` : l'état réel, noté avant.
2. Chaque acte avec `--exercice` : `declarer`, `redescendre`, `attente`, `previens`, `logistique`.
3. La main courante de l'exercice : `empire crise main-courante --debut <ISO> --fin <ISO> --exercice`. Elle garde les événements de la source d'exercice ; la main courante réelle les écarte.
4. `empire crise etat` : l'état réel, inchangé. C'est la preuve que l'exercice n'a rien touché.
   Un exercice ne suspend aucune routine réelle : `empire crise silence --exercice` rend une liste vide.
5. Le retour d'expérience de l'exercice, comme pour une crise réelle (`sortir.md`).

## Le mode dégradé

Si Hermes ou les comptes de {{appel}} sont compromis :

- une copie hors ligne, datée, des listes d'urgence, de la marche manuelle et des contacts ;
- la marche manuelle : quand l'appliquer, sans Hermes, contacts hors ligne, étapes, retour à la normale ;
- le second canal, s'il existe, est celui que décrit le dossier de crise. Une instance peut n'en désigner aucun : la copie hors ligne et la marche manuelle le remplacent alors.

`empire crise verifier` juge que la copie hors ligne suit ses sources. Une copie périmée est un manque.

## Les listes d'urgence

Une par scénario, préparée à froid, chacune avec ses déclencheurs, ses horloges, ses premiers gestes, ses branches et leurs heures limites. Elles vivent dans le dossier de crise de l'instance, jamais dans cette skill. Le général du domaine la relit ; le Juriste relit celles qui portent une horloge légale.
