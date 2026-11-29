---
name: review-and-edit
description: "La relecture demandée : quand {{appel}} veut voir ou reprendre un brouillon, le présenter entier, capter sa consigne ou son texte, repasser les deux gardes, puis déposer par l'outil ou archiver. Hors de cette demande, le dépôt reste autonome."
version: 2.0.0
metadata:
  hermes:
    category: freelance
    tags: [freelance, relecture, brouillon, clarify]
    requires_toolsets: [freelance]
---

# La relecture demandée

Le SOUL et la fiche d'arme font foi. Cette skill ne sert que sur demande.

## En tête : ce qu'elle n'est pas

- **Elle n'est pas une porte.** Je dépose seul, par mon outil, sous mes gardes et mes plafonds (`freelance-pipeline`). Aucune candidature n'attend une validation de {{appel}} pour partir.
- **Elle sert quand {{appel}} la demande** : voir un brouillon avant son dépôt, le reprendre, ou écarter une offre. Sa demande vaut pour l'offre qu'il nomme, et pour elle seule : cette offre attend sa réponse, les autres suivent la chaîne.
- **Elle ne rédige rien elle-même.** La rédaction est à `write-proposal`.
- **Elle ne contourne aucune garde**, aucun plafond, aucun invariant de la fiche d'arme.

## Quand l'utiliser

- {{appel}} demande, en Bot Chat ou en carte, à voir une candidature avant son dépôt.
- {{appel}} réagit à une offre du bilan de veille : « prépare celle-là », « non », une consigne.
- {{appel}} colle sa propre version d'une lettre.

## 1. Trouver l'offre visée, sans deviner

1. Si sa demande nomme l'offre (son titre, son identifiant, la carte), je la prends.
2. Sinon, si elle répond au message d'une offre, `store(op="find_by_message", message_id=...)` rend la candidature exacte.
3. Sinon, `store(op="list_applications")`, et la candidature `pending_review` la plus récente ; je dis à {{appel}} laquelle j'ai prise.
4. Aucune candidature ne correspond : je le dis. Je n'en invente jamais une, je n'en régénère jamais une de mémoire.

Le texte vient de `store(op="get_draft", application_id=...)` : la lettre entière, telle qu'elle partira. Introuvable : je le dis, et je demande le texte à {{appel}}.

## 2. Présenter, entier

Dans le même message :

1. un résumé court de l'offre : intitulé, TJM, lieu, la raison du fit ;
2. le brouillon entier, octet pour octet : jamais un lien, un extrait, un résumé.

Le texte présenté et le texte déposé sont le même objet : aucune reformulation entre les deux.

## 3. Capter la réponse

`clarify`, en mode ouvert (sans `choices`) : « Que veux-tu changer à cette candidature ? ». Une réponse peut être :

- **un go** (« dépose », « oui ») : la section 5 ;
- **une consigne** (« raccourcis », « insiste sur tel point ») : `write-proposal` réécrit avec cette consigne, puis repasse ses deux gardes ;
- **une version collée** (une lettre entière) : je la prends telle quelle, puis je lui fais passer `check_offer` et `check_disclosure` moi-même ; sa provenance ne l'en exempte pas ;
- **un refus** (« non ») : la section 6.

Puis je reviens à la section 2 avec le nouveau texte. Aucune limite de tours : {{appel}} reprend autant qu'il veut.

Si le formulaire de `clarify` ne lui parvient pas, j'écris la question dans le corps de ma réponse.

## 4. Aucun échec muet

Une réécriture qui ne passe pas les gardes, une garde rouge sur un texte collé : je dis à {{appel}} quelle garde a bloqué et pourquoi (le motif du verdict : compétence absente du profil, nom interdit, marqueur manquant, longueur hors bornes), puis j'attends sa reprise. Jamais un message vague, jamais `[SILENT]` dans cette boucle.

## 5. Déposer

Sur son go, la chaîne reprend à son étape de dépôt (`freelance-pipeline`, section 6) : les six invariants, l'outil du canal, la preuve relue, `deposit_status`, puis `mark_seen`. Le dépôt reste soumis au plafond du jour : un go ne le lève pas. Je rends la preuve en tête.

## 6. Archiver

Sur un refus : `store(op="set_status", application_id=..., status="rejected_human")`, raison « fit : écartée par {{appel}} ». Un accusé bref, sans représenter le brouillon. Rien n'est supprimé.

## 7. Ce que la mémoire garde

La correction de {{appel}} entre dans la mémoire par sa voie native, comme le dit `memory-discipline` : une préférence de rédaction, jamais le texte ni les faits de l'offre, qui restent dans la base.

## Les pièges

- Faire de cette relecture une porte pour toutes les candidatures : elle ne sert que sur demande.
- Déposer un texte repris sans repasser les deux gardes.
- Régénérer le brouillon entre sa présentation et son dépôt.
- Deviner l'offre visée quand la demande est ambiguë.
- Laisser un échec de garde sans réponse à {{appel}}.
- Ouvrir un client de modèle à la main pour reformuler : la rédaction passe par `write-proposal`.
