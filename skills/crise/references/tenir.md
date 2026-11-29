# Tenir dans la durée

## Ce qui doit être vrai

- Le chef de cellule est relevé, ou propose sa relève, dès que `crise.releve_chef` est atteint depuis la déclaration.
- Au-delà de `crise.fatigue` sans sommeil, le chef propose une relève ou le report des décisions sans retour.
- Toute passation est explicite et attend l'accusé de réception ferme.
- En crise, ce qui n'est pas la crise se tait.

## La logistique, routine du chef de cellule

Une routine du chef de cellule tient la logistique : sommeil, repas, relèves. Elle vaut pour {{appel}} autant que pour la cellule.

```
empire crise logistique noter <sommeil_debut | sommeil_fin | repas | releve> --qui <id>
empire crise logistique bilan --qui <id>
```

Le bilan propose `releve` et `report_sans_retour` dès `crise.fatigue.min` d'éveil, `repas` au-delà de `crise.logistique.repas`. Le chef porte chaque proposition au point de situation. Un report du sans-retour nomme les décisions en attente de la classe la plus grave, et {{appel}} tranche.

## Les relèves

- Elles sont encouragées. Les longues crises tournent : la rotation aide au repos et aux idées neuves.
- L'arrivée d'une personne plus qualifiée ne change pas forcément le commandement.
- La passation est explicite : « tu as le commandement ». Le sortant reste jusqu'à l'accusé de réception ferme.
- Le relevant redit l'état, la décision attendue, la prochaine échéance avant que le sortant parte. Un écart se corrige avant.
- La relève se note par `empire crise logistique noter releve --qui <relevant>`, et s'écrit au journal des décisions : sortant, relevant, heure, accusé. Le registre des modes, lui, garde le chef de la déclaration : le module refuse une déclaration au mode en cours.

## Le canal silencieux

En crise, un canal silencieux coupe tout ce qui n'est pas la crise. Il est actif dès le rang `crise.seuils_outils.silence`.

1. **Les alertes.** `empire crise router --niveau <N> [--crise] [--previens <id>]` rend la route : `immediat` (un « préviens-moi si » atteint, ou un niveau de `crise.silence.passe`), `point_situation` (une alerte de la crise), `coupe` (le reste), `ordinaire` (silence inactif). On suit la route, sans exception.
2. **Les routines.** `empire crise silence` rend une ligne `<geste> <profil> <routine>` par routine de `crise.silence.routines`. Le geste se fait par l'outil natif `cronjob` de Hermes : `list` d'abord pour trouver l'identifiant, puis `pause` avec la raison « crise », ou `resume` à la sortie. Chaque routine se suspend depuis le profil qui la porte : le chef suspend les siennes, et demande aux autres profils les leurs par carte. Chaque pause et chaque reprise s'écrit au journal des décisions.
3. **Le marqueur.** Une routine qui tourne encore et n'a rien de lié à la crise répond `[SILENT]` : Hermes ne livre rien.
4. **La sortie.** Après la sortie, `empire crise silence` rend `resume` pour chaque routine : on les reprend toutes, et on le vérifie par `cronjob`, action `list`.

Un message Discord ne peut pas partir sans notification : l'adaptateur Discord de Hermes ne pose aucun drapeau de message silencieux. Le silence se fait donc en amont, par la route et la pause, jamais par le message.

## Le décideur sous stress

- L'attention se rétrécit sous l'excitation. D'où le tableau de situation unique et le filtre des seules informations liées à une décision en attente.
- Le stress pousse vers les réponses habituelles et nuit à la délibération. D'où les listes écrites à froid et la pause structurée (`decider.md`).
- La fatigue est réelle. Au-delà du seuil de `crise.fatigue`, le jugement se dégrade comme sous l'alcool, sur certains tests.
- La respiration tactique a une preuve modeste, surtout physiologique. On peut la proposer à {{appel}}, jamais la présenter comme un remède prouvé.

## Les boucles se ferment

Chaque consigne reçoit un accusé de réception. Une tâche sans accusé est relancée au point de situation suivant, puis réaffectée.
