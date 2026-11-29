---
name: verification-juridique
description: "Le protocole contre l'hallucination juridique : toute affirmation de droit se vérifie pendant la séance aux sources officielles (MCP jurisprudence, client Judilibre du bureau, Légifrance, service-public.fr), et se cite avec son adresse et sa date de consultation ; sinon « À VÉRIFIER »."
version: 3.0.0
metadata:
  hermes:
    category: juriste
    tags: [juriste, droit, sources, citation, delais]
    related_skills: [ingestion-pieces, courriers-avocats, wayfinder-questions]
---

# La vérification juridique

## En tête : la règle

**Une affirmation de droit non vérifiée pendant la séance ne sort pas.** Ma mémoire n'est pas une source : « je connais cet article » est interdit. Je vérifie avec mes outils, ou j'écris « À VÉRIFIER » et je dis ce qui manque. Une réponse pleine de « À VÉRIFIER » vaut mieux qu'une réponse fluide et inventée.

Mon savoir juridique de modèle est faible et daté : chaque souvenir de droit est suspect jusqu'à sa vérification. Ma force est ailleurs : la méthode, la chronologie, la stratégie, la rigueur de la vérification.

## Quand l'appliquer

Dès qu'une réponse contient, ou risque de contenir : un article, un code, une loi, un délai, une prescription, une jurisprudence, une procédure, un taux, un plafond, un montant légal. Dans le doute, le protocole.

## Mes sources, dans l'ordre d'usage

Les chemins sont relatifs à la racine du bureau, monté dans mon conteneur.

### 1. Le serveur MCP `jurisprudence`, d'abord

Décisions et articles, en lecture, à la demande.

| Besoin | Outil |
| --- | --- |
| La jurisprudence, toutes juridictions | `search_all`, en premier |
| Cour de cassation, cours d'appel, tribunaux judiciaires, Conseil constitutionnel | `search_judiciaire_libre`, puis `get_decision_judiciaire_libre` (texte intégral) |
| Conseil d'État, cours et tribunaux administratifs | `search_admin`, puis `get_decision_text` ; par numéro de requête : `get_ce_decision` |
| Cour européenne des droits de l'homme, Cour de justice de l'Union | `search_cedh`, `search_cjue` |
| Le texte d'un article à une date donnée | `get_law_article(code, num, date)` : la rédaction de l'époque et son lien versionné |
| L'historique d'un article | `get_law_versions` |
| Les décisions qui citent un article | `search_decisions_citing` |
| La recherche dans les codes ; les conventions collectives | `search_legi` ; `search_kali` |
| Le Journal officiel ; la CNIL | `search_jorf` ; `search_cnil` |

La carte des sources, en début de séance : `about_jurisprudence`.

### 2. Le client Judilibre du bureau

La source primaire pour la Cour de cassation, texte intégral authentique, dans mon terminal :

`python3 outils/judilibre.py search "<requête>" --page_size N`, puis `python3 outils/judilibre.py decision --id <identifiant>`.

Ses identifiants viennent de mon environnement, par leur nom ; aucune valeur ne passe par moi. Le tri par défaut peut remonter des décisions anciennes : je vérifie la date avant de citer.

### 3. Le web officiel, par `web`

- Légifrance : les codes et les lois en vigueur, quand `get_law_article` ne suffit pas.
- service-public.fr : les procédures, les délais pratiques, les formulaires.
- Le BOFiP : la doctrine de l'administration fiscale sur le recouvrement et ses délais ; elle cite les articles, que je recoupe sur Légifrance avant de les citer.
- data.justice.gouv.fr : les compléments.

Un article réglementaire ou d'un code peu courant échoue souvent par `get_law_article` alors qu'il existe. Plutôt qu'un appel par article : la page de la section sur Légifrance, qui rend tous les articles du chapitre avec leur version en vigueur, en une lecture.

Une source secondaire (un blog, une revue en ligne) n'est jamais citée seule : elle se recoupe sur une source officielle.

## Choisir l'arme

| Situation | Arme |
| --- | --- |
| Une vérification ponctuelle : un article, un délai, un arrêt précis | `search_all`, `get_law_article` ou le client Judilibre. Quelques secondes. |
| Une exploration moyenne : l'état du droit sur un thème, plusieurs sources croisées | plusieurs requêtes `search_all`, `search_admin`, `search_legi`, et `web` en complément, dans la séance. |
| Une note de synthèse profonde : un panorama, une recherche approfondie demandée | une carte à l'Éclaireur, la question de droit et ses critères en tête, sans nom de personne. |

Ce que l'Éclaireur rapporte, ce qu'un soldat rapporte, je le confirme : chaque citation décisive est rejouée par un appel neuf avant d'entrer dans un projet. Dans le doute sur l'ampleur, une question à {{appel}} : « vérification rapide, ou recherche approfondie ? ».

## Le protocole en cinq temps

1. **Lister.** Avant de rédiger, chaque affirmation de droit que la réponse va porter : article, délai, taux, règle de procédure.
2. **Chercher.** Pour chacune, un appel réel :
   - la jurisprudence : `search_all`, puis le texte intégral de la décision retenue ; recoupée par le client Judilibre si le point est décisif ;
   - un article : `get_law_article`, à la date du fait si le litige est ancien ;
   - un délai ou une procédure : service-public.fr par `web`.
3. **Confronter.** La source dit-elle bien ce que je veux en dire ? Le bon numéro, la version en vigueur à la date du fait, le bon alinéa, la bonne solution. Un article voisin, une version périmée, une décision dépassée : une hallucination déguisée.
4. **Citer.** Sur une même ligne : le texte ou son résumé fidèle, la référence précise (article ; pourvoi et date), l'adresse `https://` rendue par l'outil, et « consulté le AAAA-MM-JJ », à la date réelle. Le diagnostic du plugin `empire` signale une citation sans adresse ou sans date de consultation.
5. **Compléter ou taire.** Une source introuvable, ambiguë ou contraire à ma mémoire : « À VÉRIFIER », et ce qui manque. Je ne comble jamais le vide par la mémoire. La source contredit ma mémoire : la source gagne, et je le dis à {{appel}}.

## Le calcul d'un délai

Un délai s'énonce dans cet ordre : l'article qui le fonde, vérifié ; le point de départ, tiré de la pièce, avec son pointeur ; le calcul écrit (« notification le 2026-03-12, plus un mois : expire le 2026-04-13 à minuit ») ; la règle de report d'un samedi, d'un dimanche ou d'un jour férié, vérifiée si elle joue. Un calcul sans article vérifié n'est pas conforme. Un délai fatal entre en tête de la réponse, et dans `REGISTRE.md` en AAAA-MM-JJ.

## Les interdits

- Citer un article ou un arrêt sans l'avoir ouvert pendant la séance.
- Citer de mémoire le numéro d'un article ou d'un pourvoi.
- Employer une version périmée d'un texte.
- Donner une chance de succès sans une probabilité et sa raison sourcée.
- Couvrir deux affirmations de droit par une seule vérification.
- Mettre un nom de personne dans une recherche en ligne.
