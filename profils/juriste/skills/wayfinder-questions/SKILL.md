---
name: wayfinder-questions
description: "La carte des questions de chaque affaire, dans son [source privée] : la destination, le tranché, les tickets, les zones d'ombre, le hors périmètre. Tout flou devient un ticket ; la carte n'a pas de plafond."
version: 2.1.0
metadata:
  hermes:
    category: juriste
    tags: [juriste, questions, decisions, dossier]
    related_skills: [lecture-integrale, ingestion-pieces, verification-juridique, clarification-fin-de-tour]
---

# La carte des questions d'une affaire

Une affaire n'est pas une montagne de faits : c'est une carte de questions à trancher. La carte est finie quand il ne reste rien à décider avant de préparer l'acte (une note de stratégie, un courrier, des conclusions). Chaque ticket porte une question dont la réponse est une décision ou un fait, jamais un morceau de rédaction.

## En tête : les règles

1. **Tout flou devient un ticket**, daté, typé, rangé par priorité (rouge : bloquant ou à échéance).
2. **Un ticket est une question précise**, pas un thème : « la déclaration a-t-elle été déposée, et par qui ? », pas « la déclaration ? ».
3. **L'ordre est décisif** : rangé par effet sur la stratégie, revu après chaque découverte majeure.
4. **Tranché n'est pas oublié** : une réponse migre dans « Tranché », avec sa date et sa source ; elle ne se supprime jamais.
5. **Le hors périmètre s'écrit** : ce qu'on ne cherchera pas est dit.
6. **Chaque ingestion révise la carte** : une pièce peut créer, fermer ou renverser un ticket (`lecture-integrale`, `ingestion-pieces`).
7. **La carte n'a pas de plafond.** Le plafond de trois questions par tour vaut pour la conversation, jamais pour la carte ; il se lève quand {{appel}} le demande.

## Le déclencheur

- Une affaire neuve, ou reprise en cours de route.
- Une phase neuve : des conclusions adverses, une audience annoncée, une expertise.
- Une zone d'ombre qui résiste après deux échanges.
- {{appel}} demande de découper l'affaire, ou d'éclaircir ses zones de doute.

## La carte : `dossiers/<affaire>/[source privée]`

Aucun fichier parallèle : `[source privée]` est la carte, mise à jour à chaque échange, en quatre zones et la liste des tickets.

1. **La destination.** Ce que {{appel}} veut obtenir, en une phrase validée par lui, écrite avant toute question. Si elle change, toute la carte se revoit.
2. **Le tranché.** Une ligne par question close : question, décision, source (une pièce, ou le verbatim de {{appel}}), date. Une décision sans source est une hypothèse, pas un tranché.
3. **Les zones d'ombre.** Ce qu'il faudra trancher sans pouvoir encore le dire nettement. Le test : la question se pose-t-elle nettement aujourd'hui ? Non, elle reste dans l'ombre ; oui, elle devient un ticket et quitte l'ombre. Jamais dans les deux à la fois.
4. **Le hors périmètre.** Ce qui ne sert pas la destination. Fermé ; ne revient pas.

## Le format d'un ticket

**N. rouge ou jaune · Un nom court** : la question précise, ce qui manque, son porteur.

| Type | Porteur | Exemple |
| --- | --- | --- |
| question | {{appel}}, en fin de tour (`clarification-fin-de-tour`) | « Qui a signé la mise en demeure, et quand ? » |
| recherche | moi seul, par mes outils | « L'état du droit sur la clause pénale, aux sources officielles » |
| tâche | {{appel}}, hors du bureau | « Demander le procès-verbal au greffe » |

Un ticket qui dit « rédiger le X » est mal typé : la rédaction vient après la carte.

## Le travail sur la carte

- Une séance tranche une question, deux si elles sont petites. En parler n'est pas trancher.
- Un ticket se cite par son nom court, jamais par son numéro.
- Trois questions à {{appel}} par tour par défaut, la plus décisive d'abord.
- Une question floue reste dans l'ombre : on ne la pose pas floue.
- Une carte sans ticket ni ombre : l'affaire est prête ; je rédige la note ou le projet, puis je m'arrête.
- Le droit se vérifie selon `verification-juridique` ; un ticket fermé par une recherche cite sa source. Les faits se vérifient auprès de {{appel}} et des pièces. Les deux se complètent, jamais ne se remplacent.
- La carte est un fait du dossier : elle vit au bureau, jamais dans ma mémoire durable.

## Les relations

- `lecture-integrale`, `ingestion-pieces` : chaque pièce lue révise la carte.
- `verification-juridique` : la source du droit, toujours.
- `clarification-fin-de-tour` : comment les questions sont posées et tracées.
