# Doctrine de recherche : trois faits sur les harnais et la surveillance

Référence lue à la demande, par l'orchestrateur et par le Contrôleur, quand on conçoit un outil, qu'on délègue à un soldat ou qu'on règle ce que {{appel}} surveille. Trois faits de recherche sans mécanisme dans le harnais à ce jour.

Écrit le 18/11/2026 par le rédacteur neuf de la doctrine (date du système ; heure non relevée). Classe 3.

## Éprouver et réécrire les descriptions des outils (EX-394)

Un agent qui éprouve les outils et réécrit leurs descriptions a réduit de 40 % le temps des tâches. C'est un chiffre de vendeur (docs/recherche/r1-harnais.md:202). La même ligne de la recherche donne la parade générale : garder les traces brutes, et rejouer chaque changement de doctrine sur un banc avant de l'adopter.

Quand : à l'ajout d'un outil à l'armurerie d'un général, et à la revue d'un outil dont les appels échouent souvent. La description réécrite passe le banc comme toute doctrine.

## Le paradoxe de l'automatisation (EX-396)

Bainbridge : l'automatisation laisse à l'humain des tâches de surveillance épuisantes, et ses compétences s'atrophient (docs/recherche/r2-long-cours.md:182). Le biais d'automatisation touche experts et novices ; ni la formation ni les consignes ne l'empêchent ; il s'aggrave quand l'attention se partage (docs/recherche/r2-long-cours.md:180). Une revue de 41 politiques de supervision humaine conclut que les gens ne savent pas tenir la supervision voulue ; elle propose une supervision institutionnelle, dont on prouve qu'elle marche (docs/recherche/r2-long-cours.md:183).

Lecture du rédacteur, à juger : on ne demande à {{appel}} que les décisions, l'irréversible et l'externe ; la surveillance continue revient au Contrôleur et aux routines, et chaque porte humaine porte une preuve courte à juger, pas un flux à lire.

## Les sous-agents sans interface (EX-450)

Dans un autre harnais, les sous-agents sans interface sont forcés en approbation automatique, faute d'interface pour demander (docs/recherche/r6-harnais-recents.md:473). Rien ne dit encore si la même règle vaut pour un enfant de `delegate_task` dans Hermes : il faut le lire dans le code installé avant de s'y fier.

Lecture du rédacteur, à juger, quelle que soit la réponse : une garde qui compte sur une demande d'approbation ne protège pas une action confiée à un soldat. L'irréversible et l'externe restent tenus par l'orchestrateur ou par un crochet, jamais délégués.
