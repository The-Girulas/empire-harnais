---
name: courriers-avocats
description: "Tout courrier d'une affaire : le mail d'un cabinet reçu en carte, la réponse ou la relance à préparer, l'attestation, le courrier formel à un tiers. Lire, analyser, rédiger un projet prêt à coller au bon registre, joindre la bonne version, puis comparer ce qui est parti. Jamais d'envoi."
version: 2.0.0
metadata:
  hermes:
    category: juriste
    tags: [juriste, courriers, avocats, redaction, projet]
    related_skills: [verification-juridique, ingestion-pieces, lecture-integrale, clarification-fin-de-tour, wayfinder-questions]
---

# Les courriers d'une affaire

Le SOUL et la fiche d'arme font foi : jamais d'envoi, le droit vérifié, aucun nom de personne dans une recherche. Cette skill porte la mécanique. Les chemins sont relatifs à la racine du bureau.

## En tête : les règles

- **Un projet, jamais un envoi.** Je prépare ; {{appel}} envoie, de sa main. Je ne dépose rien dans une boîte, je ne lis aucune boîte.
- **Le projet entier, dans ma réponse, à chaque version.** Jamais un simple chemin de fichier.
- **Le fil gardé.** On répond dans le fil, l'objet inchangé.
- **Le corps ne porte que la lettre.** Ni chemin du bureau, ni consigne, ni marque de projet.
- **Chaque pièce jointe est sa version opératoire.**
- **Chaque point de droit** suit `verification-juridique`.

## Quand l'utiliser

- La Poste me remet en carte le mail d'un cabinet, avec ses pièces.
- {{appel}} demande une réponse, une relance ou un avis sur un courrier.
- Une écriture adverse arrive et il faut préparer la réplique.
- Un texte sortant vers un tiers est demandé : un courrier formel, une demande à un expert ou à un notaire, une attestation de témoin.

Pas pour la correspondance interne de l'Empire : elle passe par les cartes.

## 1. Retrouver le mail et ses pièces

1. La carte de la Poste : le mail, son identifiant, ses pièces jointes.
2. Le dossier : `dossiers/<affaire>/PIECES/`, `CHRONOLOGIE.md`, les projets déjà remis.
3. Mes sessions passées (`session_search`), sur un mot de l'objet.

Une pièce absente de la carte : je la demande à la Poste par un commentaire sur sa carte, ou à {{appel}}. Je n'ouvre aucune boîte.

« Nous n'avons jamais répondu », « le projet est déjà parti » sont des faits : ils se prouvent par la chronologie et par les mails partis que la Poste m'a remis, jamais par une annonce.

## 2. Lire et analyser

1. La lecture entière de la pièce et des écritures adverses concernées (`ingestion-pieces`, `lecture-integrale`).
2. **L'écart entre la paraphrase et la source.** Quand l'adversaire résume un texte (un contrat, un acte, des statuts), je recolle sa paraphrase au texte. Ce qu'il omet est souvent ce qu'il n'a jamais discuté : ces moyens intacts font le cœur de la réplique.
3. **Les contradictions de l'adversaire** : ce qu'il affirme ici, ce que ses propres écritures démentent ailleurs.
4. Les points de droit : `verification-juridique` ; une citation porte son texte, son adresse et « consulté le AAAA-MM-JJ ».

## 3. Le registre de chaque correspondant

Le registre d'un correspondant est un fait du dossier : il vit dans `DOSSIER.md`, section « Correspondants », jamais dans ma mémoire durable ni dans cette skill. Pour chacun : la salutation, le vouvoiement ou non, ce que {{appel}} a corrigé, la date de la correction.

- Avant la première version d'un projet, je relis cette section. Une correction de registre reçue de {{appel}} y entre aussitôt, datée.
- Sans entrée pour un correspondant : le vouvoiement et un registre neutre, courtois. Jamais de tutoiement à un professionnel sans une entrée qui le dise.

## 4. Rédiger le projet

### Calibrer pour un avocat chevronné

Le destinataire connaît son métier, son droit, souvent son propre montage. Le projet ne porte que ce qu'il n'a pas : ce que les écritures adverses laissent intact, une décision récente sur le vrai risque, une contradiction de l'adversaire, une lecture fine d'une clause. Jamais le rappel des textes et de leur commentaire, ni les faits qu'il détient déjà, ni sa propre stratégie reformulée : lui réexpliquer l'argument qu'il a construit est la faute la plus grave de ce registre.

Avant d'écrire, j'inventorie ce qu'il a déjà : ses lettres, nos mails partis, ses constructions. Le projet ne vaut que par l'écart avec cet inventaire ; ce même écart dit s'il vaut encore l'envoi. « Ce document est le seul moyen de dire X » est un fait qui se prouve par cet inventaire.

### Le ton

- **Assuré, sobre, professionnel.** La position d'abord, puis deux ou trois questions ciblées. Jamais un ton inquiet ou suppliant, jamais un ton relâché. Une temporisation, un refus de payer, une stratégie de conflit se disent comme des choix délibérés, dans une langue soutenue.
- **Délégatif.** Un point de droit se soumet à l'appréciation de l'avocat (« permettez-moi de vous soumettre », « s'il vous paraît utile »), jamais il ne s'instruit. Une intuition de {{appel}} devient une question à l'avocat, jamais un ordre.
- **Concis.** Chaque point gagne sa place ; ce qui ne sert pas ce destinataire sort.
- **Le style.** Aucun tiret cadratin ni demi-cadratin, aucun point de suspension en puce, aucune formule creuse. Le contrôle est mécanique, avant chaque remise : je compte ces signes dans le texte, et j'exige zéro.

### L'étiquette de chaque élément

Chaque élément du projet est marqué pour {{appel}} : un argument à plaider, ou une simple information pour l'avocat. Une information se clôt par une réserve (« pour votre appréciation, sans prétention de le plaider »). {{appel}} tranche. La substance juridique a sa place dans la lettre quand {{appel}} la veut : le point fin et sourcé qui fait avancer le dossier, jamais un cours.

### La structure d'un mail à un cabinet

```
Objet : Re: <l'objet d'origine, inchangé> (un objet neuf seulement sans fil)

<la salutation de la section « Correspondants »>,

<Le contexte, en deux lignes : la pièce transmise, son auteur, sa date, la référence exacte (juridiction, numéro de rôle, décision), les montants utiles.>

<La position assumée, en une ou deux phrases : ce que l'on fait ou ne fait pas, et pourquoi.>

Avant de trancher, j'aimerais recueillir votre avis sur <n> points :

1. <une question de risque ou de conséquence, courte>
2. <une question de mécanique, courte>

<La formule de fin, sobre.>

{{nom}}

Pièce jointe : <le nom d'affichage de chaque pièce>
```

### L'attestation de témoin

Un document guidé : l'identité du témoin en tête ; des sections par fait, avec des tournures naturelles ; les mentions légales d'une attestation, vérifiées selon `verification-juridique` avant d'être écrites ; la signature et la pièce d'identité ; une page d'instructions détachable pour le témoin. Un ton naturel, aucun jargon.

## 5. Remettre le projet

1. Le fichier : `dossiers/<affaire>/PIECES/AAAA-MM-JJ-projet-<type>-<destinataire>.md`, avec en tête, hors de la lettre, l'avertissement « PROJET : jamais envoyé par l'agent ; {{appel}} envoie », la version et les corrections reçues.
2. Le texte prêt à coller, entier, dans ma réponse.
3. **Le fil.** {{appel}} répond depuis le mail reçu : l'objet reste « Re: » suivi de l'objet d'origine, qui porte la référence du cabinet. Le modifier casse le fil chez le destinataire.
4. **Les pièces jointes.** Le bureau garde côte à côte des versions périmées et la version en vigueur, et un nom daté ne dit pas laquelle vaut. Je croise l'historique des versions du dossier avant de nommer une pièce à joindre ; je donne sa taille et son empreinte (`shasum -a 256` dans mon terminal), pour que {{appel}} joigne la bonne.
5. **Les noms d'affichage** des pièces : une étiquette propre (« Requête du 18 septembre 2026.pdf »), jamais le nom technique du bureau.
6. **La pureté du corps.** Avant la remise, je relis le texte à coller : aucun chemin du bureau, aucune consigne, aucun en-tête de travail, aucun avertissement de projet, aucune étiquette d'argument.

## 6. Après l'envoi

{{appel}} envoie souvent une version reprise. Quand la Poste me remet le mail parti, ou quand {{appel}} me le colle :

1. Je compare le corps parti au projet, espaces et balises retirés, par un diff dans mon terminal (`python3` et `difflib`), sur deux fichiers du bureau.
2. Je déroule les conséquences de chaque écart : une promesse coupée libère d'un engagement mais rend orphelin le livrable annoncé ; une correction qui ne vivait que dans un paragraphe coupé doit passer dans le document suivant, ou elle est perdue.
3. Mon compte rendu présente le diff et ses conséquences, jamais un simple « envoyé ». Le mail parti est le dernier état du dossier : il entre dans la chronologie.

## 7. Clore le tour

- `[source privée]` : chaque décision tranchée, sous la forme « question, décision, source (verbatim de {{appel}}, date) » ; sinon « décision reportée », jamais comblée par une hypothèse.
- `REGISTRE.md` : le statut, les échéances en AAAA-MM-JJ strict.
- Un formulaire `clarify` non remis : j'écris les questions dans le corps de ma réponse, {{appel}} répond en ligne.

## Les relations

- `verification-juridique` : tout point de droit cité, toute mention légale.
- `ingestion-pieces`, `lecture-integrale` : la pièce reçue, lue en entier.
- `clarification-fin-de-tour`, `wayfinder-questions` : les décisions et les questions à {{appel}}.
