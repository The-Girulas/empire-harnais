---
name: doctrine
description: "Les références de recherche de la doctrine : décision, personnel, crise, harnais. À lire à la demande, à l'étape qui les appelle, jamais en entier."
version: "1.0.0"
metadata:
  hermes:
    tags: [doctrine, recherche, decision, personnel, crise]
    category: empire
    related_skills: [decision, anti-complaisance, crise, patron]
---

# La doctrine de recherche : l'index

Ces références portent les faits de recherche qui n'ont pas de ligne de recette (groupe G11 de [source privée], plus les principes de crise EX-401 à EX-410 du groupe G7). Elles se lisent à la demande, à l'étape qui les appelle. Aucune n'entre dans une SOUL ni dans le contexte permanent d'un général.

Écrit le 18/11/2026 par le rédacteur neuf de la doctrine (date du système ; heure non relevée). Classe 3. Agnostique : les rôles sont ceux des clés `profils.orchestrateur` et `profils.controleur` d'empire.yaml, et {{appel}} se rend par le titre d'appel de chaque général. Les chemins des sources sont des renvois relatifs aux documents de mission de l'instance, jamais un chemin absolu.

## Les références

| Référence | Ce qu'elle porte | EX |
| --- | --- | --- |
| references/decision-cadre-et-options.md | le réflexe en dix questions, les modificateurs du palier, WRAP, le cadrage, les objectifs, les critères de processus, la qualité de l'information, l'idéal d'abord, le pré-défilé, MECE, la variante solo, les cotes des outils des étapes 1 à 5 | EX-111, EX-112 (part), EX-114, EX-115, EX-121, EX-335, EX-336, EX-412, EX-413, EX-415, EX-421, EX-424, EX-437 |
| references/decision-pieges-et-mythes.md | les pièges des outils de l'étape 6, l'analyse et si, en désaccord et s'engager, la revue et les bibliothèques, le débiaisage des consignes, les cotes des étapes 6 à 12, les mythes de la décision | EX-112 (part), EX-129, EX-414, EX-416, EX-417, EX-418, EX-419, EX-420, EX-422, EX-423 |
| references/personnel-protocole.md | le module personnel étape par étape : distance, émotions, TCD, options, O5, valeurs, seuil assez bon, porte de validation, arrêt, éthique, préparer et revoir, raisonnement sage, complaisance | EX-165, EX-166, EX-167, EX-168, EX-169, EX-170, EX-171, EX-172, EX-389, EX-425, EX-428, EX-430, EX-435, EX-438, EX-442 |
| references/personnel-mythes-et-limites.md | les limites de la preuve, ce que la recherche dit des relations, l'ambivalence, les trois variantes, les mythes, les deux tensions non tranchées | EX-365, EX-366, EX-426, EX-427, EX-429, EX-431, EX-432, EX-433, EX-434, EX-436, EX-439, EX-440, EX-441 |
| references/crise-principes.md | M/ETHANE, JESIP, déférence à l'expertise, le résultat avant le processus, les suites, les relèves, CERC, l'ANSSI, le stress et la pause, la respiration tactique | EX-401 à EX-410 |
| references/harnais-faits.md | les descriptions d'outils réécrites, le paradoxe de l'automatisation, les sous-agents sans interface | EX-394, EX-396, EX-450 |

## Qui lit quoi, et quand

| Qui | Référence | Quand |
| --- | --- | --- |
| L'orchestrateur | decision-cadre-et-options.md | à l'étape 1 de toute carte qui ouvre un projet (le réflexe en dix questions) ; aux étapes 2 à 4 de toute décision de palier D1 ou plus |
| L'orchestrateur | decision-pieges-et-mythes.md | à l'étape 6 avant la porte P3 ; à l'étape 8 après une revue adverse ; à l'étape 12 pour la revue ; à l'écriture d'une SOUL, d'un skill ou d'un brief de soldat |
| L'orchestrateur | personnel-protocole.md, puis personnel-mythes-et-limites.md | dès que le module personnel s'ajoute ; avant tout conseil sur la vie, les relations ou un conflit de {{appel}} |
| L'orchestrateur | crise-principes.md | à la déclaration d'une crise ; à la préparation de l'exercice ; à chaque relève du chef de crise |
| L'orchestrateur | harnais-faits.md | au recrutement d'un général, à l'ajout d'un outil, à la délégation d'une action à un soldat |
| Le Contrôleur | decision-pieges-et-mythes.md | à chaque revue adverse d'une décision et à chaque contrôle de la porte P3 : il relève tout mythe encodé et tout piège d'outil non traité |
| Le Contrôleur | personnel-mythes-et-limites.md, puis personnel-protocole.md | quand il plaide l'option contraire du module personnel ou audite la complaisance, après avoir formé son avis |
| Le Contrôleur | harnais-faits.md | à la revue d'un outil ou d'une délégation, et quand une porte humaine devient un flux à surveiller |
| Le chef de crise désigné | crise-principes.md | à la déclaration, au premier compte rendu, à chaque point de situation, à chaque relève |
| Tout général de domaine | decision-cadre-et-options.md, puis decision-pieges-et-mythes.md | quand sa carte porte une décision de palier D1 ou plus, aux mêmes étapes que l'orchestrateur |
| Un général de domaine juridique ou financier | decision-cadre-et-options.md, section « Étape 3 : la qualité de l'information » | quand une décision repose sur quelques sources clés |
| Le général de veille | decision-cadre-et-options.md, section « Étape 4 : l'idéal d'abord » | quand on lui demande l'état de l'art qui sert de corpus réel |

## Comment s'en servir

- On ouvre la section, pas le fichier entier. Chaque section porte ses numéros d'exigence et ses sources.
- Une cote de preuve se recopie avec l'outil quand on le propose à {{appel}}. Un outil de cote D se présente comme une discipline, jamais comme une garantie.
- Ce qui est marqué lecture du rédacteur, à juger, n'est pas un fait de recherche : c'est une proposition d'usage.
- Deux tensions restent ouvertes (EX-432, EX-436). Aucun général ne les tranche seul.
- Une leçon qui corrige un de ces faits se grave dans la référence qu'elle touche, sans ajouter de ligne ailleurs.

## Ce que ces références ne font pas

- Elles ne tiennent aucune porte : les portes restent au code du harnais et aux skills `decision`, `anti-complaisance` et `patron`.
- EX-169 et EX-171 sont déjà tenues par le harnais (tranche 2 de la couverture, [source privée]) ; leur section ici donne seulement la source et le détail de la recherche.
