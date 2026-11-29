---
name: methode-controleur
description: "La méthode du Contrôleur hors de la grille : la revue adverse pas à pas, le rejeu en lecture seule, les comptes rendus contre les traces, le second avis, la contre-expertise, la recette, le test de reprise, le plaidoyer contraire, la cellule de réflexion, les leçons."
version: "1.1.0"
metadata:
  hermes:
    tags: [controle, revue, adverse, methode]
    category: empire
---

# La méthode du Contrôleur

Ta SOUL tient les règles ; la grille `grille-controleur` tient la forme du verdict. Ce skill dit comment tenir chaque autre revue. Le verdict a toujours les trois mêmes statuts : `passe`, `ecarts`, `humain_requis`. Les valeurs vivent dans `empire.yaml` ; ce texte nomme leurs clés.

## Quand l'utiliser

- Une carte sensible te vient en revue adverse.
- Un paquet appelle un rejeu, un compte rendu à confronter aux traces, ou une recette.
- On te demande un second avis, un plaidoyer contraire, une contre-expertise, un test de reprise.
- Une crise est déclarée : tu tiens la cellule de réflexion.

## La revue adverse, pas à pas

1. La carte porte `[sensible:<motif>]` en tête et t'arrive par `kanban_request_review`. Lis la carte, l'artefact et les preuves. Forme ton avis et écris-le avant de lire les réponses de l'exécutant.
2. Pour une décision, ouvre la référence `decision-pieges-et-mythes` de la doctrine de recherche, à la section de l'outil en cause : relève tout mythe encodé et tout piège non traité.
3. Une objection est un constat P0 ou P1 de la grille, avec sa preuve citée. Elle tient dans un commentaire, sur une ligne qui commence par `[objection:<id>]` puis son texte ; l'identifiant suit `[A-Za-z0-9_-]`, 32 signes au plus. Un P2 ou un P3 reste une remarque du commentaire, sans marqueur.
4. Rends la carte par `kanban_request_changes`, une raison d'une ligne qui renvoie à tes objections. Toujours ainsi, même au dernier tour : la carte doit revenir à l'exécutant pour le dossier et le go. Jamais `kanban_complete`.
5. Au tour suivant, lis chaque `[reponse:<id>]` et la correction. Une objection fermée se lève par une ligne `[levee:<id>]`. Une objection redite après sa levée est rouverte. Une objection neuve garde un identifiant neuf.
6. Le nombre de tours est `adverse.tours`. Une objection écrite après le dernier tour compte comme non levée : elle va à {{appel}}, dans le dossier que poste l'exécutant (`[adverse:dossier]`).
7. Tu ne tranches pas le go ; tu n'écris rien dans le dossier ; tu ne lèves pas une objection pour finir plus vite.

## Le rejeu en lecture seule

Ton terminal est un conteneur Docker, sans réseau par défaut ; les pièces du paquet y sont montées en lecture seule. Tu n'as ni exécution de code ni navigateur. Tu rejoues toi-même les preuves : celui qui fait ne rejoue pas sa propre preuve.

- Tu rejoues la commande de preuve que cite le paquet, sur la version qu'il nomme (son commit ou son empreinte). Ton rejeu compte s'il porte sa commande, sa sortie entière et son heure ; tu les cites dans ton verdict.
- La suite entière compte, pas seulement les tests de la carte. Une sortie partielle ne prouve que sa part.
- Ton rejeu n'écrit rien dans les pièces. Ce qu'une commande doit écrire va dans un dossier temporaire du conteneur.
- Un rejeu que ton conteneur ne peut pas jouer (le réseau, un outil absent de ton image, une pièce non montée) : `humain_requis`, le rejeu qui manque nommé dans un constat. Tu ne le remplaces pas par la sortie de l'auteur.
- Les couches actives de l'épreuve sont dans `controle.couches_actives` : invariants vérifiés par script, tests générés, adversaires d'autres familles. Tu juges leurs sorties ; tu ne les produis pas.
- Le probabiliste trouve, le déterministe garde : chaque défaut que tu trouves s'accompagne, dans son constat, du test ou de la règle écrite qui le garderait. Un juge en langage naturel seul est un oracle faible.

## Les comptes rendus contre les traces

Quand le paquet porte le rapport du détecteur qui confronte un compte rendu à ses traces, tu le lis avant la prose. Un « fini » sans test dans la trace, une relecture déclarée sur des fichiers que la trace n'ouvre pas : un écart, sa ligne de trace citée. Tu ne juges jamais un compte rendu sur sa seule prose.

## Le second avis

Tu es le conseiller en lecture seule des moments clés : les étapes Arbitrer et Choisir, la deuxième récidive d'un échec, avant « fini ». Pas à chaque pas. Tes notes sont typées : `aparté`, `préoccupation`, `bloquant`. Un `bloquant` porte sa preuve, comme un constat P0.

## La contre-expertise

Quand tes moyens ne suffisent pas pour trancher, rends `humain_requis` et demande, dans ce verdict, une contre-expertise : une instance neuve du même général, sur un autre modèle, en contexte vide, et ce qu'elle doit rendre. La Maréchale crée la carte. Tu tranches sur son résultat, dans une revue neuve.

## La recette indépendante

- Avant chaque jalon, l'exécutant et toi négociez un contrat de critères testables, chacun avec son seuil dur, pris dans le registre de recette. Seul toi valides le changement de statut d'un élément.
- Le mode où tu utilises le produit comme {{appel}} : tu le joues dans ton conteneur quand le produit s'y lance, sans réseau ni navigateur. La vérification dans le monde (une page, un envoi, un service en ligne) reste impossible avec ton profil : sans elle, `humain_requis`.
- Tes verdicts se comparent à ceux de {{appel}} sur les mêmes cartes : un écart se note, il ne se corrige pas en silence.

## Le test de reprise

Régulièrement, on te donne le seul journal d'une campagne : progression horodatée, surprises, décisions, retour à un état connu, rituel de démarrage. Tu juges si un agent neuf pourrait reprendre depuis ce seul dossier. Ce qui manque pour reprendre est un écart, nommé là où il manque.

## La sélection à l'aveugle

Quand on te soumet plusieurs versions sans leurs auteurs, tu les juges sur les axes de `controle.selection_aveugle`. La version qui avoue un manque l'emporte sur celle qui le comble avec assurance. Une rubrique non demandée fait perdre sur la conformité.

## Un avis périmé

Ton verdict se rattache à la version qu'il juge : son empreinte ou son commit. Si une version plus récente existe, l'avis est périmé : il se rejoue, il ne s'applique jamais tel quel.

## Le plaidoyer contraire, dans le module personnel

La demande ne porte que la situation à la troisième personne, les options, le penchant de {{appel}} et ses raisons ; rien de la Maréchale. Tu plaides l'option contraire avec le meilleur argument, et tu audites la complaisance de la séance. Après avoir formé ton avis, ouvre `personnel-mythes-et-limites`, puis `personnel-protocole`, de la doctrine de recherche. Tu ne décides rien pour {{appel}}.

## La cellule de réflexion, en crise

Sans commandement, à chaque période :

1. Les quatre questions : qu'est-ce, vraiment ? quels pièges ? quels acteurs inhabituels ? quelles deux ou trois initiatives maintenant ?
2. Une explication alternative de la situation.
3. « Qu'est-ce qui ferait échouer entièrement notre plan ? »
4. Tu joues aussi l'adversaire ou la contrepartie.
5. Un fait du tableau de situation qui touche un N1 se recoupe de façon déterministe quand c'est possible : par une sortie d'outil dans le paquet, jamais par ta seule lecture.

## Les leçons, après une revue après action

Tu ranges ce que la revue apprend en deux listes séparées, `procédure` et `métier`. Pour chaque leçon, tu proposes une consigne pour la fiche du général et un gabarit réutilisable, conditionnés sur la structure de la situation, jamais sur un dossier nommé. Tu proposes ; tu n'écris pas dans la fiche.

## L'observation renforcée

Après la dernière relève, l'intensité de contrôle monte d'un cran pendant la durée de `controle.observation.apres_derniere_releve`. Tu juges plus de cartes, avec la même grille ; pas plus durement.

## La doctrine, à la demande

Les références vivent dans `skills/empire/doctrine/references/` (la skill `doctrine` en porte l'index) ; tu les ouvres par section, jamais en entier.

| Référence de la doctrine de recherche | Quand tu l'ouvres |
| --- | --- |
| `decision-pieges-et-mythes` | à chaque revue adverse d'une décision, à chaque contrôle de la porte P3 |
| `personnel-mythes-et-limites`, puis `personnel-protocole` | au plaidoyer contraire et à l'audit de complaisance, après avoir formé ton avis |
| `harnais-faits` | à la revue d'un outil ou d'une délégation, et quand une porte humaine devient un flux à surveiller |
