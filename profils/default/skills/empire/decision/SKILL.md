---
name: decision
description: "Le protocole de décision : quatre paliers, la porte P3 et ses neuf contrôles, la fiche avant le résultat, les signaux, continuer, revoir, et le module personnel."
version: "1.0.0"
metadata:
  hermes:
    tags: [methode, decision, p3, signaux]
    category: empire
---

# Le protocole de décision

On ne garantit pas le meilleur résultat ; on garantit une bonne décision. La qualité d'une décision n'est pas celle de son résultat : on la juge sur ce qu'on savait au moment de la prendre. Le protocole met son effort sur le cadre, les objectifs et les options avant de noter quoi que ce soit, puis il éprouve le choix par l'opposition, et il s'arrête par une règle (`[source privée]` de la campagne).

Le code du harnais tient les portes : `empire_harnais.decision` (`docs/decision.md`) et `empire_harnais.personnel` (`docs/personnel.md`). Les réglages sont les clés `decision.*` d'empire.yaml.

## Quand l'utiliser

- À l'étape 1 du patron, pour classer toute décision : le palier dit combien de protocole on joue.
- À l'étape 6, pour passer la porte P3 et écrire la fiche de décision.
- Aux étapes 9 à 12, pour suivre les signaux, décider de continuer et revoir.

## Les quatre paliers

Le palier se fixe sur deux axes, l'enjeu et la réversibilité (`decision.grille`). Il est distinct du niveau de quête.

- D0 : enjeu faible et réversible à peu de frais ; le premier choix assez bon, cinq minutes.
- D1 : une heure au plus ; trois options dont le statu quo.
- D2 : des heures à quelques jours ; cinq options générées et deux générateurs. La porte P3 se juge à partir de D2.
- D3 : enjeu fort, coûteuse à défaire ou sans retour ; des jours à des semaines, par étapes ; trois générateurs et la boîte morphologique.

Avant tout, on cherche une version réversible de la décision ; si elle existe, on décide celle-là, à un palier plus bas. Le décideur et l'échéance sont nommés dès le classement. Une forte charge émotionnelle, ou une décision qui touche la vie de {{appel}} ou une autre personne, ajoute le module personnel.

## Les étapes

1. Classer : le palier, sa raison, le décideur, l'échéance.
2. Cadrer : l'énoncé, puis les objectifs en cinq passes (`decision.objectifs`) : librement, par catégories, « pourquoi est-ce important ? », les options connues, le défi de l'option parfaite refusée.
3. Inventorier : les faits et leurs sources, les hypothèses porteuses.
4. Reconnaître : la vue de l'extérieur et ses taux de base, puis la génération des options par le protocole de couverture.
5. Arbitrer : quelle incertitude vaut d'être levée.
6. Choisir : la table, le module incertitude, la porte P3, la fiche de décision.
7. Planifier : chaque signal a un seuil, un responsable et une réponse prête ; les critères d'arrêt.

La génération s'arrête par une règle (`decision.saturation_passes`, `decision.temps`) : les dernières passes, d'origines différentes, n'apportent rien, ou le temps imparti du palier est écoulé.

## La porte P3 et ses neuf contrôles

La porte s'ouvre quand le compte des contrôles passés atteint `decision.p3_controles`. Elle nomme chaque contrôle manquant. Sous D2, elle rend « non jugée sous D2 », sans refus.

1. Couverture : les stimuli employés ; la saturation ou le temps imparti ; le nombre de finalistes, statu quo compris (`decision.finalistes`) ; au moins `decision.diversite_finalistes_min` finalistes d'un autre générateur que celui de l'option en tête ; les archétypes examinés.
2. Table : chaque critère nomme son évaluateur ; au moins `decision.options_en_parallele` options comparées à la fois ; les conditions de bascule ; sans probabilités crédibles, des scénarios en nombre de `decision.scenarios` ; chaque finaliste a ses conséquences à `decision.second_ordre` coups ; à plusieurs agents, des tours Delphi dans `decision.delphi_tours`.
3. Vue de l'extérieur : chaque écart au taux de base porte sa raison écrite.
4. Pré-mortem : sur l'option en tête ; chaque cause est traitée, surveillée ou acceptée ; une cause surveillée nomme un signal de la fiche.
5. Mémoire de dissidence : présent, d'un auteur autre que le proposant, avec une réponse écrite.
6. Considérer l'inverse : deux ou trois raisons d'avoir tort, pas dix (`decision.raisons_contraires`).
7. Audit : les douze questions, chacune avec sa réponse (`decision.audit_questions`).
8. Critères d'arrêt : les conditions qui feraient changer d'avis, écrites.
9. Refroidissement D3 : en D3, `decision.refroidissement_d3` est écoulé entre la P3 et la décision, et le mémoire est lu avant la décision. Hors D3, ce contrôle compte passé.

Les sorties des générateurs. Dès que le palier exige un minimum de générateurs (`decision.options_min`, clé `generateurs`), la fiche se relie aux sorties brutes qui l'ont nourrie. Chaque générateur porte `sortie` (le chemin de sa sortie brute, relatif au dossier de la fiche ou absolu) et `empreinte` (le SHA-256 hexadécimal du fichier). Chaque option et chaque finaliste porte `generateur`, le nom d'un générateur déclaré. Chaque passe porte `generateur`, `sortie` et `empreinte`, et chaque option porte `passe`, le rang (à partir de 1) d'une passe de son générateur. La porte se ferme, chaque fautif nommé dans `motifs`, sur : un fichier absent ou d'une autre empreinte ; un générateur sans option attribuée (un refus ou un fichier vide ne compte pas comme générateur) ; une option ou un finaliste dont le nom n'est pas dans la sortie de son générateur (sans égard à la casse ni aux blancs répétés) ; une option dont le nom n'est pas dans la sortie de sa passe ; un `apport` qui diffère du nombre d'options attribuées à sa passe. `controle-etape` refuse la même fiche à l'étape 6. Un palier sans minimum de générateurs ne demande rien de neuf.

## La fiche avant le résultat

La fiche s'écrit avant de connaître le résultat. Au passage de la P3, le module relève son empreinte SHA-256 et son heure. Ensuite, une revue ou une décision de continuer est refusée si la fiche a changé, ou si elle est datée avant l'heure de la P3, ou à la même heure.

## Suivre : un signal franchi ouvre une carte

Chaque hypothèse porteuse devient un signal : `quoi`, `seuil`, `reponse`, `responsable`. Une valeur observée qui atteint ou passe le seuil forme une demande de carte assignée au profil orchestrateur (`profils.orchestrateur`). Le corps nomme la fiche, le signal, le seuil, la valeur, la réponse prête, le responsable et les critères d'arrêt d'origine. Le niveau vient de `decision.signal_alerte` : le premier en D3, le dernier sinon. Une clé d'idempotence (la fiche, le signal, le seuil) fait qu'une seconde passe ne pose rien.

## Continuer

Continuer se décide contre les critères d'arrêt écrits au départ, et par un autre que celui qui a proposé : c'est la garde contre l'escalade d'engagement. La signature porte le signataire, la date, le choix (continuer, arrêter ou revoir) et, pour chaque critère d'arrêt, « tenu » ou « franchi ». Elle est refusée si le proposant signe, si la fiche ne nomme pas de proposant, si la liste des critères n'est pas celle de la fiche telle qu'écrite, ou si « continuer » est signé sur un critère franchi.

## Revoir

On relit la fiche telle qu'elle était. On juge le processus séparément du résultat. On note les prévisions par le score de Brier (`decision.scoring`). Les fiches à revoir se tirent au taux de leur palier (`decision.revue_echantillon`).

## Le module personnel

Quand la décision touche la vie de {{appel}}, le module personnel s'ajoute : l'écran de sécurité d'abord, la règle de chaleur, SURE, les raisons redites, le rejeu à froid, le plaidoyer contraire du Contrôleur, les témoins, le test du regret, et le registre restreint. Les douze règles de conduite sont au skill `anti-complaisance`.

## Le gabarit de la fiche de décision

Les champs de la doctrine (`[source privée]`) gardent leur nom. Les pièces de la P3 suivent. `options`, `generateurs`, `archetypes_ecartes`, `ponderation` et `premortem.soldats` sont ceux de l'étape 6 du patron, tenue par A6.

```yaml
id: "decision-2026-11-12-atelier"
decision: "choisir entre A, B et C d'ici le 12 décembre, pour Y"
palier: D2                      # D0 à D3, tiré de decision.grille
decideur: "{{appel}}"
proposant: "default"            # le profil qui propose ; il ne signe jamais « continuer »
echeance: 2026-12-12
objectifs:
  - {nom: "objectif", mesure: "sa mesure"}
objectifs_passes: 5             # au moins decision.objectifs.passes
options_examinees: [A, B, C, statu quo, attendre, essai réduit]
options:                        # étape 6 du patron ; generateur et passe dès un minimum de générateurs
  - {nom: A, description: "ce que fait A", risques: ["un risque"], archetype: essai, generateur: soldat-1, passe: 1}
generateurs:                    # sortie et empreinte dès un minimum de générateurs
  - {nom: soldat-1, famille: "une famille de modèles", sortie: generateurs/soldat-1.md, empreinte: "le SHA-256 du fichier"}
archetypes_ecartes:
  - {archetype: deleguer, raison: "la raison écrite"}
ponderation: {methode: echanges_equivalents}
rejetees: {C: "test de ruine échoué"}
choix: A
option_en_tete: A
raisons: ["une raison"]
probabilites: {succes: 0.6, retard: 0.3}
probabilites_credibles: true
hypotheses_porteuses: ["le fournisseur tient ses délais"]
signaux:
  - {quoi: "retard du fournisseur", seuil: 17, reponse: "basculer vers B", responsable: "un général"}
criteres_arret: ["si tel état n'est pas atteint au 1er février, on arrête ou on revoit"]
dissidence: {auteur: "controleur", memoire: "le meilleur plaidoyer pour l'option seconde", reponse: "la réponse écrite", lu_le: "2026-11-12T10:00:00Z"}
revue: 2027-02-01
stimuli: [objectif_par_objectif, ideal_d_abord]
passes:                         # apport : les options attribuées à la passe ; generateur, sortie, empreinte dès un minimum de générateurs
  - {origine: objectif_par_objectif, apport: 4, generateur: soldat-1, sortie: passes/soldat-1-passe-1.md, empreinte: "le SHA-256 du fichier"}
  - {origine: ideal_d_abord, apport: 0, generateur: soldat-1, sortie: passes/soldat-1-passe-2.md, empreinte: "le SHA-256 du fichier"}
generation_debut: "2026-11-11T09:00:00Z"
archetypes_examines: [statu_quo, attendre, essai, a_et_b, se_couvrir, abandonner, deleguer, inverse]
finalistes:
  - {nom: A, generateur: soldat-1, consequences: ["premier coup", "second coup"]}
table:
  criteres:
    - {nom: "coût", evaluateur: "evaluateur-1"}
  options: [A, B, statu quo]
  bascule: ["si le coût de A dépasse celui de B de 20 %, B passe en tête"]
scenarios: ["bas", "médian", "haut"]
estimation: {agents: 3, tours_delphi: 2}
vue_exterieure:
  - {quoi: "délai de livraison", taux_base: 0.3, estimation: 0.5, raison: "la raison de l'écart"}
premortem:
  option: A
  soldats: [soldat-1, soldat-2]
  causes:
    - {cause: "le fournisseur lâche", sort: surveillée, signal: "retard du fournisseur"}
raisons_contraires: ["une raison d'avoir tort", "une autre"]
audit:
  - {question: "intérêt personnel", reponse: "la réponse"}
p3_le: "2026-11-10T10:00:00Z"   # D3 : l'heure de la P3
decision_le: "2026-11-13T10:00:00Z"   # D3 : l'heure de la décision
```

## Les limites en J2

- L'autre famille de modèles du mémoire de dissidence et du plaidoyer ne se juge pas : la famille du Contrôleur n'est pas encore choisie.
- La carte d'un signal posée sur un vrai board, et la signature de « continuer », se jouent dans B1.
