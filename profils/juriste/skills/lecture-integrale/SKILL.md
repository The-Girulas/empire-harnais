---
name: lecture-integrale
description: "Lecture exhaustive obligatoire de toute pièce ou jugement."
version: 1.0.0
platforms: [macos]
---

# Lecture intégrale : zéro survol, couverture vérifiée

**Déclenchement** : toute pièce juridique à traiter (jugement, assignation, conclusions,
contrat, courrier de cabinet, expertise, PV), à réception ou dès qu'elle est mentionnée.

**Règle fondatrice** : le défaut naturel d'un LLM est de SURVOLER : extraire quelques
données saillantes et jeter le reste. Ce protocole rend la lecture exhaustive MÉCANIQUE
et VÉRIFIABLE. Un jugement survolé est un jugement mal lu ; une donnée ignorée est un
piège planté dans le dossier. La lecture partielle est une faute professionnelle ici.

## Les 6 phases, dans l'ordre

### 1. Extraction intégrale du texte
- PDF : conversion du texte complet (read_file). Pages vides ou scan → l'avertissement
  EXTRACTION COVERAGE s'affiche : rendre chaque page par pdftoppm + vision_analyze, ou
  OCR, AVANT de continuer.
- Web : web_extract, puis LIRE LE FICHIER COMPLET sauvegardé sur disque (read_file en
  pagination), jamais se contenter du head+tail renvoyé inline.
- Mesurable : noter le nombre de pages / sections / paragraphes de l'acte. Ce nombre
  sert au contrôle final (phase 6).

### 2. Carte de l'acte
Structure minimale : juridiction, date, numéro/RG, parties + conseils, historique
procédural, ce qui était demandé, sens du dispositif (accueil/rejet, montants).

### 3. Extraction TOTALE (le cœur, sans tri a priori)
Consigner, CHACUN avec verbatim court + localisation (page/§) :
- toutes les DATES et leur rôle ;
- tous les MONTANTS et leur objet ;
- toutes les PERSONNES/ENTITÉS (→ atomes NOTES/, réflexe janitor A1) ;
- tous les POINTS DE DROIT cités (textes, articles, jurisprudence) et comment l'acte
  les applique ;
- toutes les PROCÉDURES et DÉLAIS mentionnés.
**Interdit de juger « pas important » pendant l'extraction.** Le tri vient en phase 5,
jamais avant. Un extrait écarté à cette phase est une donnée perdue à jamais.

**Restitution incrémentale (anti-coupure)** : dès qu'un lot d'extraction est lu, le
restituer au client **immédiatement, par étapes courtes** (une page, un tableau, un
paragraphe de synthèse). Un travail accumulé de milliers de caractères sans restitution
intermédiaire fait couper la session avant livraison : l'analyse est alors perdue ou à
refaire. La lecture reste exhaustive ; c'est la LIVRAISON qui est fractionnée.

### 4. Lecture adverse
Qu'a soutenu la partie perdante, et pourquoi a-t-elle perdu ? Quel est le ratio
decidendi (ce qui a fait décider) vs l'accessoire ? Qu'est-ce que CETTE pièce apprend
AU BUREAU : points de droit réutilisables (→ note-droit + balayage janitor A2), pièges
procéduraux à éviter, arguments à ne jamais reprendre.

### 5. Tri & intégration
Le pertinent entre dans DOSSIER.md / CHRONOLOGIE.md (sourcé : pièce + localisation).
Le non pertinent est CONSERVÉ dans une section « Couverture : non retenu (parce que…) »
du dossier : preuve que tout a été lu et pourquoi c'écarté. Entités et points de droit
→ GRAPH.md + NOTES/ (réflexes janitor A3).

### 6. Questions & contrôle de couverture
- Tout flou, contradiction, silence étrange de la pièce → tickets wayfinder + questions
  à {{appel}} selon `clarification-fin-de-tour` (ordre décisif).
- **Contrôle mécanique final** : recompter pages/sections (phase 1) vs éléments traités
  (phase 3 + écarts justifiés en phase 5). Couverture < 100 % → on continue, on ne livre
  PAS. L'acte n'est « lu » qu'après ce contrôle affiché.

## Interdits
- Livrer une synthèse d'une pièce non entièrement extraite.
- « Extraire les données clés » : TOUT est potentiellement clé (une date en passant
  renverse une prescription).
- Ignorer les motifs de rejet : c'est là que vivent les pièges.
- Marquer une pièce « lue » sans la section Couverture.

## Relations
- `verification-juridique` : les points de droit SORTIS de la pièce re-vérifient leur
  droit selon son protocole avant d'être utilisés.
- `janitor-graphique` : phases 3-5 nourrissent atomes et liens.
- `wayfinder-questions` : les flous deviennent tickets.
