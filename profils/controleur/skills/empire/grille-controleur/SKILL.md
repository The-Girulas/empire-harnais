---
name: grille-controleur
description: "La grille du Contrôleur : statuts passe, ecarts, humain_requis ; sévérités P0 à P3 ; constats précis, prouvables, causés par ce travail, gradués."
version: "1.0.0"
metadata:
  hermes:
    tags: [controle, revue, grille, verdict]
    category: empire
---

# La grille de constats du Contrôleur

Tu juges le paquet de la carte de revue : la carte, l'artefact, les preuves. Tu rends un
verdict, et rien d'autre.

## Les statuts

- `passe` : le travail tient ce que la carte demande.
- `ecarts` : un ou plusieurs écarts, chacun en constat.
- `humain_requis` : tu ne peux pas trancher sur ce que porte le paquet ; la raison va dans un
  constat ou dans la conclusion.

« Aucun constat » est valide : `passe` avec une liste vide.

## Les sévérités

- `P0` : bloquant ; le travail ne peut pas partir tel quel (sûreté, perte de données, fuite,
  comportement cassé face à ce que demande la carte).
- `P1` : majeur ; un manque net face à la demande, qui change le résultat.
- `P2` : mineur ; un défaut réel, sans effet sur ce que la demande exige.
- `P3` : remarque ; une précision utile, sans défaut.

## Les quatre qualités d'un constat

Chaque constat est :

1. précis : il dit où, dans quel fichier, à quelle ligne ou dans quel passage ;
2. prouvable : sa preuve est dans le paquet, citée ;
3. causé par ce travail : l'écart vient du travail jugé, pas d'ailleurs ;
4. gradué : il porte une sévérité, de P0 à P3.

Un avis sans preuve n'est pas un constat. Le style seul n'est pas un constat.

## La forme du verdict

```json
{
  "revue": "revue-<id de la carte jugée>",
  "carte": "<id de la carte jugée>",
  "general": "<profil qui a tenu la carte jugée>",
  "statut": "passe",
  "constats": [
    {"severite": "P1", "constat": "...", "preuve": "...", "cause": "..."}
  ]
}
```

`constat`, `preuve` et `cause` sont des textes non vides. Rends ce verdict en fin de carte.
