# Décider dans la crise

## Ce qui doit être vrai

- Chaque décision est au journal : décision, raison, action, heure ; options écartées, réversibilité, ce qui la rouvrirait, heure de revue ; ses suites.
- Une décision à enjeu fort a au moins `crise.options_min` options et ses `crise.jesip.controles` contrôles de JESIP remplis.
- Chaque décision en attente a une heure limite d'information.
- Le sans-retour, l'argent, le juridique et toute parole vers l'extérieur sont tranchés par {{appel}}.

## Le modèle selon la situation

| Situation | Modèle | Ce qu'on en sait |
| --- | --- | --- |
| Un cas familier, des secondes ou des minutes | la décision par reconnaissance : la première option qui marche, simulée mentalement, puis l'action | valable dans un domaine régulier où l'on a appris ; l'assurance ressentie n'indique pas la justesse |
| Une panne connue, avec une réponse écrite | la liste d'urgence et sa branche prévue | les listes de crise réduisent les oublis d'étapes critiques ; imposées sans accompagnement, elles peuvent ne rien changer |
| Le chaos : aucun motif, les dégâts s'accumulent | agir, observer, répondre | d'abord des gestes protecteurs et réversibles : contenir, isoler, atténuer, déclaration d'attente |
| Une situation nouvelle, des minutes ou des heures | le cycle structuré de JESIP, au moins `crise.options_min` options, la note de réflexion | ci-dessous |
| Une décision sans retour | délibérée : consulter, contredire, vérifier le droit, dormir dessus si l'horloge le permet | la porte de {{appel}} ; le protocole de décision à son palier le plus haut |

## Le cycle structuré de JESIP

Il compte `crise.jesip.temps` temps. La doctrine en nomme cinq :

1. Recueillir l'information.
2. Évaluer menaces et risques ; fixer une stratégie de travail.
3. Considérer pouvoirs, règles et procédures.
4. Identifier options et parades.
5. Agir et revoir.

Une image complète est rare. La stratégie de travail repose sur l'information disponible et se revoit en continu.

## Les contrôles de décision, avant de s'engager

1. Pourquoi faisons-nous cela ?
2. Que pensons-nous qu'il va se passer ?
3. Au vu de tout cela, le bénéfice est-il proportionné au risque ?
4. Avons-nous une compréhension commune ?
5. Pour chacun : la décision collective est-elle conforme à mon jugement et à mon expérience ?

La dernière question est une dissidence intégrée. Une réponse « non » s'écrit au journal, avec son auteur.

## Quand décider

- Ne rien faire ou tarder est une option, avec ses risques. Elle s'écrit à côté des autres.
- Décider quand la prochaine information vaut moins que le coût d'attendre. Chaque décision en attente porte une heure au-delà de laquelle l'information ne servira plus.
- Les « règles des 70 % » ne reposent sur aucun seuil mesuré. On ne les cite pas comme doctrine.
- Sous la menace, on conclut trop tôt et l'on balaie mal les possibilités. D'où la pause.

## La pause structurée

Avant une tâche de la taille de `crise.pause.pour`, une pause de `crise.pause.reflexion` : s'arrêter, partager l'image de la situation, forcer au moins une option alternative, puis agir. Le chef la propose ; elle ne se saute pas pour une décision sans retour.

## Classer chaque décision en attente

Sur trois axes : la réversibilité (une classe de `crise.classement.reversibilite`), le délai avant dommage, la demi-vie de l'information (combien de temps ce qu'on sait reste vrai). Avec l'heure limite d'information.

```
empire crise attente poser <id> --decision "<la décision à prendre>" --reversibilite <classe> --delai-dommage <durée> --demi-vie <durée> --heure-limite <ISO à fuseau> --auteur <profil>
empire crise attente classer
empire crise attente decider <id> --auteur <profil>
```

`classer` rend la plus urgente d'abord : l'échéance est la plus tôt du dommage et de l'heure limite. Une ligne `ÉCHUE` passe en tête du point de situation suivant. Une demi-vie atteinte veut dire : revérifier avant de décider.

## Garder des options ouvertes

Gagner du temps par des gestes réversibles : isoler plutôt qu'effacer (ce qui préserve aussi les preuves), une déclaration d'attente plutôt qu'une déclaration complète, réserver ses droits plutôt qu'y renoncer, demander un délai, sauvegarder avant de modifier. Mettre une heure de revue sur chaque décision, pour ne pas s'enferrer.

## Les suites

Chaque décision porte ses suites : si cela marche, alors… ; sinon, alors…. L'opération suivante se prépare selon chaque issue possible, avec les options décidées d'avance et l'heure où chaque décision doit tomber.

## L'entrée du journal

Le gabarit du journal des décisions du module, rempli ainsi :

```
## Décision <numéro>
- Décision : <ce qui est décidé>
- Raison : <pourquoi>
- Action : <ce qui est fait, par qui>
- Heure : <heure ISO Z>
- Options écartées : <au moins une quand l'enjeu est fort>
- Réversibilité : <une classe de crise.classement.reversibilite>
- Ce qui la rouvrirait : <le fait qui la remettrait en cause>
- Heure de revue : <heure ISO Z>
- Suites : <si cela marche, alors ; sinon, alors>
- Objections : <auteur et texte, ou aucune>
```

Le module refuse la clôture d'une période dont une décision laisse vide l'un des huit premiers champs. Les suites et les objections ne sont pas encore contrôlées par le module : le chef les tient.

## Le résultat avant le processus

Obtenir le résultat voulu passe toujours avant le respect strict du processus par étapes. Ce garde-fou ne lève jamais la porte de {{appel}} sur le sans-retour.
