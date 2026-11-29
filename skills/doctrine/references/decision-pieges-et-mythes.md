# Doctrine de recherche : les pièges des outils et les mythes de la décision

Référence lue à la demande, aux étapes 6 à 12 du patron, et par le Contrôleur quand il éprouve une fiche de décision. Elle complète le skill `decision` et la porte P3 sans les répéter.

Les cotes A, B, C, D et N sont définies dans docs/recherche/r4-decision.md:6-11.

## Étape 6 : les pièges de chaque outil

Un outil mal tenu donne une fausse rigueur. Pour chacun, le piège que la recherche a relevé.

- **Les scénarios (EX-414).** Trois pièges : les prendre pour des prévisions ; favoriser le plus probable ; leur coût. Cote B moins : ils réduisent le biais de cadrage. Ils servent aux horizons de plus d'un ou deux ans et à l'incertitude profonde (docs/recherche/r4-decision.md:119).
- **Les échanges équivalents (EX-416).** On retire les options dominées, puis on échange un attribut contre un autre de valeur égale jusqu'à ce qu'il reste une option. Fastidieux au-delà d'environ 5 options ou 6 attributs : au-delà, on crible d'abord. Cote D ou N (docs/recherche/r4-decision.md:157).
- **Le criblage impératifs et souhaits (EX-417).** On écarte les options qui ratent un impératif, puis on pèse les souhaits. Le piège : des préférences molles déguisées en impératifs, qui tuent des options à tort. Cote D. Il sert au premier tri d'un grand ensemble (docs/recherche/r4-decision.md:159). Parade : chaque impératif passe l'audit des contraintes de l'étape 2 (réelle ? qui l'a posée ?).
- **Le maximin et le regret minimax (EX-418).** Deux pièges : un excès de conservatisme ; et le regret dépend des options présentes, si bien qu'ajouter une option sans intérêt peut changer le choix. Cote N. Ils servent sans probabilités crédibles, devant une perte ruineuse possible (docs/recherche/r4-decision.md:160).
- **Le test de ruine (EX-419).** Une issue plausible de cette option est-elle inacceptable : faillite, santé, sanction légale, rupture ? Alors on la couvre ou on l'écarte. Le piège : des scénarios de queue trop doux ; la question à poser est : le pire cas est-il assez mauvais ? Cote D. Pour toute décision de palier D2 ou plus (docs/recherche/r4-decision.md:163).
- **L'analyse et si des événements à fort impact (EX-420).** Supposer l'improbable arrivé, remonter les chemins qui y mènent, poser des indicateurs et des actions de déviation. Le piège : des listes de queue sans action qui suit. Cote D. Pour les risques de queue des décisions sans retour (docs/recherche/r4-decision.md:182). Chaque indicateur devient un signal de la fiche, avec seuil, réponse et responsable.

## Étape 8 : être en désaccord et s'engager (EX-423)

Un avis contraire, une fois écrit et entendu, ne bloque pas l'exécution : celui qui n'était pas d'accord s'engage quand même, et le mémoire de dissidence reste à la fiche. Cote C, une pratique d'entreprise (docs/recherche/r4-decision.md:195). La recherche le range parmi les outils de l'engagement, avec le décideur nommé, le mémoire et sa réponse, les plans si alors et l'engagement par étapes (docs/recherche/r4-decision.md:314-318).

Quand : l'orchestrateur et tout général à l'étape 8, après une revue adverse du Contrôleur qui n'a pas convaincu.

## Étape 12 : revoir, et nourrir les bibliothèques (EX-129)

La revue compare la fiche, telle qu'écrite avant, à ce qui est arrivé. Elle juge le processus à part du résultat, contre le biais du résultat. Elle note les prévisions par un score de Brier. Elle met à jour quatre bibliothèques : les classes de référence, les archétypes d'options, les objectifs souvent oubliés, les pièges du pré-mortem (docs/recherche/r4-decision.md:325-332 ; [source privée]).

Fini quand la note de processus est écrite à part du résultat, plus une mise à jour d'une bibliothèque ou un pas de leçon explicite. Les décisions D1 se tirent au sort, une sur cinq par exemple ; les D2 et D3 sont toujours revues, à chaque date de signal et à la clôture. Les débriefs structurés améliorent la performance d'environ un quart ([source privée]).

## Le débiaisage des consignes (EX-422)

Une formation interactive unique aux biais rend 19 % moins probable le choix de la solution inférieure qui confirme l'hypothèse, sur un cas de terrain (n = 290). Cote B. Le piège : peu de transfert à un contexte nouveau. Usage prévu par la recherche : la conception des consignes des généraux, et la formation du décideur humain (docs/recherche/r4-decision.md:189).

Quand : à l'écriture ou à la révision d'une SOUL, d'un skill ou d'un brief de soldat. Un biais se combat par une étape de la consigne (considérer l'inverse, la vue de l'extérieur), pas par une exhortation à être impartial (docs/recherche/r4-decision.md:183).

## Les cotes des outils des étapes 6 à 12 (part d'EX-112)

| Outil | Cote | Source |
| --- | --- | --- |
| Poids par écarts (swing weights) | N, B sur les biais de pondération | docs/recherche/r4-decision.md:156 |
| Échanges équivalents | D ou N | docs/recherche/r4-decision.md:157 |
| Criblage impératifs et souhaits | D | docs/recherche/r4-decision.md:159 |
| Maximin, regret minimax | N | docs/recherche/r4-decision.md:160 |
| Robust Decision Making | N ou C | docs/recherche/r4-decision.md:161 |
| Test de ruine | D | docs/recherche/r4-decision.md:163 |
| ACH, comme méthode | non validé | docs/recherche/r4-decision.md:175 |
| Contradicteur désigné, enquête dialectique | B | docs/recherche/r4-decision.md:179 |
| Analyse et si | D | docs/recherche/r4-decision.md:182 |
| Considérer l'inverse, deux ou trois raisons | A ou B | docs/recherche/r4-decision.md:183 |
| Listes de contrôle | B, mitigé | docs/recherche/r4-decision.md:185 |
| Delphi | B | docs/recherche/r4-decision.md:186 |
| Formation au débiaisage | B | docs/recherche/r4-decision.md:189 |

## Les mythes que la doctrine n'encode pas (part d'EX-112)

Aucun de ces mythes ne doit entrer dans une consigne, un skill ou un gabarit. Si un brief ou une fiche en porte un, le Contrôleur le relève.

| Mythe | Ce que dit la recherche | Source |
| --- | --- | --- |
| Le pré-mortem améliore la justesse de 30 % | Le chiffre porte sur le nombre de raisons trouvées en laboratoire ; l'effet sur les résultats n'est pas testé | docs/recherche/r4-decision.md:430 |
| ACH et les techniques analytiques structurées débiaisent | Peu évaluées ; les expériences directes sur ACH sont nulles ou négatives | docs/recherche/r4-decision.md:431 |
| AHP donne des poids objectifs | Ses classements peuvent être arbitraires et s'inverser quand on ajoute une option | docs/recherche/r4-decision.md:432 |
| Noter l'importance de chaque critère de 1 à 10 | Ignore les plages, gonflé par le découpage des critères ; on prend les poids par écarts ou les échanges équivalents | docs/recherche/r4-decision.md:433 |
| Trop d'options gâche le choix | Effet moyen quasi nul ; on limite le tri, jamais la génération | docs/recherche/r4-decision.md:434 |
| Dors dessus, l'inconscient décide mieux | Non répliqué ; l'incubation aide à trouver des idées, pas à choisir | docs/recherche/r4-decision.md:435 |
| La règle des 37 % pour les choix de vie | Elle exige un nombre connu de candidats, aucun retour, un rang seul : la vie le permet rarement | docs/recherche/r4-decision.md:436 |
| La fatigue décisionnelle : décider le matin | L'étude des juges est contestée ; l'épuisement de la volonté n'a pas résisté aux réplications | docs/recherche/r4-decision.md:437 |
| La pensée de groupe est une théorie établie | Soutien mitigé ; le fait robuste est que les groupes mettent mal l'information en commun | docs/recherche/r4-decision.md:438 |
| Le remue-méninges en groupe | Générer seul puis mettre en commun produit plus | docs/recherche/r4-decision.md:439 |
| Un contradicteur désigné suffit | Une dissidence authentique bat le jeu de rôle | docs/recherche/r4-decision.md:440 |
| MECE garantit l'exhaustivité | Seulement sur les axes déjà choisis | docs/recherche/r4-decision.md:441 |
| Fais confiance à ton instinct | Seulement dans un domaine régulier, riche en retours rapides | docs/recherche/r4-decision.md:442 |
| SWOT est une méthode de décision | Elle produit des listes, pas des choix | docs/recherche/r4-decision.md:443 |
| L'espérance de gain tranche | Pas devant un risque de ruine ni un pari unique ; on ajoute le test de ruine | docs/recherche/r4-decision.md:444 |
| La prévision par classe de référence a réglé les dépassements | Bon diagnostic de l'optimisme ; évaluations prospectives minces | docs/recherche/r4-decision.md:445 |
| Info-gap traite l'incertitude profonde | Robustesse locale autour d'une seule estimation | docs/recherche/r4-decision.md:446 |
| Tout est une porte à double sens | L'irréversible est sous-estimé ; l'erreur inverse ralentit | docs/recherche/r4-decision.md:447 |
| Plus d'analyse, plus de sécurité | La qualité du processus compte plus que le volume d'analyse | docs/recherche/r4-decision.md:448 |
| Les chiffres de cabinets et de vendeurs | Déclaratifs, non relus par des pairs : une direction, pas une ampleur | docs/recherche/r4-decision.md:449 |
| Décide avec 70 % de l'information | Une phrase de lettre aux actionnaires, sans seuil mesuré ; la vraie règle est la valeur de l'information | docs/cours.md:562 |
| L'échec n'est pas une option | Jamais prononcé pendant Apollo 13 ; interdire l'échec produit la triche | docs/cours.md:563 |
| Gagner en tournant plus vite la boucle OODA | Boyd mettait l'orientation au centre ; ce n'est pas une procédure validée | docs/cours.md:564 |
| Plus de consignes rendent un agent meilleur | Les fichiers de consignes longs n'aident pas et coûtent plus ; ce qui aide, ce sont des portes et de l'état écrit | docs/cours.md:567 |
| Un relecteur intelligent suffit | Un juge qui raisonne sans preuve laisse passer beaucoup de réponses fausses | docs/cours.md:568 |

La même liste, courte, figure au mémento (docs/memento.md:284-296).
